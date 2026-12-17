from datetime import date
import pandas as pd
from src.db_manager import DatabaseManager
from src.models import Employee


class EmployeeManager:
    """Handles OLTP CRUD operations, project management, reviews, and SCD Type 2 updates."""

    def __init__(self, db: DatabaseManager):
        self.db = db

    def get_departments(self) -> list[str]:
        df = self.db.fetch_dataframe("SELECT dept_name FROM departments ORDER BY dept_name;")
        return df["dept_name"].tolist()

    def search_employees(self, search_term: str = "", department: str = "All", limit: int = 50) -> pd.DataFrame:
        query = """
            SELECT e.emp_code, e.first_name, e.last_name, e.email,
                   d.dept_name AS department, e.job_role, e.job_level,
                   e.monthly_income, e.employment_status, e.hire_date
            FROM employees e
            JOIN departments d ON e.dept_id = d.dept_id
            WHERE (
                e.emp_code LIKE :term
                OR CONCAT(e.first_name, ' ', e.last_name) LIKE :term
                OR e.email LIKE :term
            )
        """
        params = {"term": f"%{search_term.strip()}%", "limit": limit}
        if department != "All":
            query += " AND d.dept_name = :dept"
            params["dept"] = department
        query += " ORDER BY e.employee_id DESC LIMIT :limit;"
        return self.db.fetch_dataframe(query, params)

    def create_employee(self, emp: Employee) -> None:
        emp.validate()
        dept_code = emp.department_name.replace(" ", "").upper()[:6]
        self.db.execute_query(
            """
            INSERT IGNORE INTO departments (dept_code, dept_name)
            VALUES (:dcode, :dname);
            """,
            {"dcode": dept_code, "dname": emp.department_name},
        )
        self.db.execute_query(
            """
            INSERT INTO employees (
                emp_code, dept_id, first_name, last_name, email, gender,
                hire_date, job_role, job_level, monthly_income, employment_status
            )
            SELECT :emp_code, dept_id, :fname, :lname, :email, :gender,
                   COALESCE(:hire_date, CURDATE()), :role, :level, :income, :status
            FROM departments WHERE dept_name = :dname;
            """,
            {
                "emp_code": emp.emp_code,
                "fname": emp.first_name,
                "lname": emp.last_name,
                "email": emp.email,
                "gender": emp.gender,
                "hire_date": emp.hire_date,
                "role": emp.job_role,
                "level": emp.job_level,
                "income": emp.monthly_income,
                "status": emp.employment_status,
                "dname": emp.department_name,
            },
        )
        self.db.execute_query(
            """
            INSERT INTO Dim_Employee (
                emp_code, full_name, department_name, job_role, job_level,
                monthly_income, employment_status, version_num, start_date, is_current
            )
            VALUES (
                :emp_code, :full_name, :dname, :role, :level,
                :income, :status, 1, COALESCE(:hire_date, CURDATE()), 1
            );
            """,
            {
                "emp_code": emp.emp_code,
                "full_name": f"{emp.first_name} {emp.last_name}",
                "dname": emp.department_name,
                "role": emp.job_role,
                "level": emp.job_level,
                "income": emp.monthly_income,
                "status": emp.employment_status,
                "hire_date": emp.hire_date,
            },
        )

    def update_employee_scd2(self, emp_code: str, new_dept: str, new_role: str, new_income: float) -> None:
        """Triggers MySQL SCD Type 2 stored procedure to update OLTP + preserve Dim_Employee history."""
        if new_income < 0:
            raise ValueError("Monthly income cannot be negative.")
        self.db.call_procedure("sp_update_employee_scd2", (emp_code.strip().upper(), new_dept, new_role, float(new_income)))

    def get_scd2_history(self, emp_code: str) -> pd.DataFrame:
        """Fetches all historical and current SCD Type 2 versions for an employee."""
        query = """
            SELECT version_num, emp_code, full_name, department_name, job_role,
                   job_level, monthly_income, employment_status, start_date, end_date, is_current
            FROM Dim_Employee
            WHERE emp_code = :emp_code
            ORDER BY version_num ASC;
        """
        return self.db.fetch_dataframe(query, {"emp_code": emp_code.strip().upper()})

    # --------------------------------------------------------------------------
    # PROJECTS & ASSIGNMENTS (OLTP + Dim_Project SYNC)
    # --------------------------------------------------------------------------
    def get_projects(self) -> list[dict]:
        """Fetches all projects with department, budget, schedule, and status."""
        query = """
            SELECT p.project_id, p.project_code, p.project_name, p.status,
                   d.dept_name AS department, p.budget, p.start_date, p.end_date
            FROM projects p
            JOIN departments d ON p.dept_id = d.dept_id
            ORDER BY p.project_code ASC;
        """
        df = self.db.fetch_dataframe(query)
        return df.to_dict("records") if not df.empty else []

    def check_project_code_exists(self, project_code: str) -> bool:
        """Returns True if a project code already exists in OLTP projects."""
        clean_code = project_code.strip().upper()
        df = self.db.fetch_dataframe(
            "SELECT project_id FROM projects WHERE UPPER(project_code) = :pcode LIMIT 1;",
            {"pcode": clean_code},
        )
        return not df.empty

    def create_project(
        self,
        project_code: str,
        project_name: str,
        department_name: str,
        start_date: date,
        end_date: date,
        budget: float,
        status: str = "Active",
    ) -> None:
        """Inserts a new project into OLTP `projects` and syncs it to OLAP `Dim_Project`."""
        clean_code = project_code.strip().upper()
        clean_name = project_name.strip()

        if self.check_project_code_exists(clean_code):
            raise ValueError(f"Project `{clean_code}` already exists.")
        if end_date < start_date:
            raise ValueError("End Date cannot be earlier than Start Date.")
        if budget <= 0:
            raise ValueError("Project budget must be greater than $0.00.")

        dept_df = self.db.fetch_dataframe(
            "SELECT dept_id FROM departments WHERE dept_name = :dname LIMIT 1;",
            {"dname": department_name},
        )
        if dept_df.empty:
            raise ValueError(f"Department `{department_name}` was not found.")
        dept_id = int(dept_df.iloc[0]["dept_id"])

        start_str = start_date.strftime("%Y-%m-%d")
        end_str = end_date.strftime("%Y-%m-%d")

        self.db.execute_query(
            """
            INSERT INTO projects (project_code, dept_id, project_name, start_date, end_date, budget, status)
            VALUES (:pcode, :dept_id, :pname, :start_date, :end_date, :budget, :status);
            """,
            {
                "pcode": clean_code,
                "dept_id": dept_id,
                "pname": clean_name,
                "start_date": start_str,
                "end_date": end_str,
                "budget": float(budget),
                "status": status,
            },
        )

        proj_df = self.db.fetch_dataframe(
            "SELECT project_id FROM projects WHERE project_code = :pcode LIMIT 1;",
            {"pcode": clean_code},
        )
        if proj_df.empty:
            raise RuntimeError(
                f"Project `{clean_code}` was saved in `projects`, but could not be reloaded for `Dim_Project` sync."
            )

        project_id = int(proj_df.iloc[0]["project_id"])
        self.db.execute_query(
            """
            INSERT INTO Dim_Project (project_id, project_code, project_name, budget, status)
            VALUES (:project_id, :pcode, :pname, :budget, :status)
            ON DUPLICATE KEY UPDATE
                project_code = VALUES(project_code),
                project_name = VALUES(project_name),
                budget = VALUES(budget),
                status = VALUES(status);
            """,
            {
                "project_id": project_id,
                "pcode": clean_code,
                "pname": clean_name,
                "budget": float(budget),
                "status": status,
            },
        )

    def get_employee_projects(self, emp_code: str) -> pd.DataFrame:
        """Fetches all projects assigned to a given employee code."""
        query = """
            SELECT
                e.emp_code AS `Employee Code`,
                CONCAT(e.first_name, ' ', e.last_name) AS `Employee Name`,
                p.project_code AS `Project Code`,
                p.project_name AS `Project Name`,
                d.dept_name AS `Department`,
                pa.role_on_project AS `Project Role`,
                pa.assigned_date AS `Assigned Date`,
                p.status AS `Project Status`
            FROM project_assignments pa
            JOIN employees e ON pa.employee_id = e.employee_id
            JOIN projects p ON pa.project_id = p.project_id
            JOIN departments d ON p.dept_id = d.dept_id
            WHERE e.emp_code = :emp_code
            ORDER BY pa.assigned_date DESC, p.project_code ASC;
        """
        return self.db.fetch_dataframe(query, {"emp_code": emp_code.strip().upper()})

    def assign_employee_to_project(self, emp_code: str, project_code: str, role_on_project: str) -> str:
        """Assigns an employee to a project, or updates their project role if already assigned."""
        clean_emp = emp_code.strip().upper()
        clean_proj = project_code.strip().upper()

        emp_df = self.db.fetch_dataframe(
            "SELECT employee_id, employment_status FROM employees WHERE emp_code = :emp_code LIMIT 1;",
            {"emp_code": clean_emp},
        )
        if emp_df.empty:
            raise ValueError(f"Employee `{clean_emp}` was not found.")
        if emp_df.iloc[0]["employment_status"] == "Terminated":
            raise ValueError(f"Employee `{clean_emp}` is Terminated and cannot be assigned to a project.")

        proj_df = self.db.fetch_dataframe(
            "SELECT project_id FROM projects WHERE project_code = :project_code LIMIT 1;",
            {"project_code": clean_proj},
        )
        if proj_df.empty:
            raise ValueError(f"Project `{clean_proj}` was not found.")

        emp_id = int(emp_df.iloc[0]["employee_id"])
        project_id = int(proj_df.iloc[0]["project_id"])

        existing_df = self.db.fetch_dataframe(
            """
            SELECT assignment_id FROM project_assignments
            WHERE employee_id = :emp_id AND project_id = :project_id
            LIMIT 1;
            """,
            {"emp_id": emp_id, "project_id": project_id},
        )

        if not existing_df.empty:
            self.db.execute_query(
                """
                UPDATE project_assignments
                SET role_on_project = :role, assigned_date = CURDATE()
                WHERE assignment_id = :aid;
                """,
                {"role": role_on_project, "aid": int(existing_df.iloc[0]["assignment_id"])},
            )
            return "updated"

        self.db.execute_query(
            """
            INSERT INTO project_assignments (employee_id, project_id, assigned_date, role_on_project)
            VALUES (:emp_id, :project_id, CURDATE(), :role);
            """,
            {"emp_id": emp_id, "project_id": project_id, "role": role_on_project},
        )
        return "created"

    # --------------------------------------------------------------------------
    # PERFORMANCE REVIEWS (OLTP + OLAP STAR SCHEMA SYNC)
    # --------------------------------------------------------------------------
    def check_review_code_exists(self, review_code: str) -> bool:
        """Returns True if review_code already exists in OLTP or OLAP."""
        clean_rcode = review_code.strip().upper()
        oltp = self.db.fetch_dataframe(
            "SELECT review_id FROM performance_reviews WHERE UPPER(review_code) = :rcode LIMIT 1;",
            {"rcode": clean_rcode},
        )
        if not oltp.empty:
            return True
        olap = self.db.fetch_dataframe(
            "SELECT review_fact_id FROM Fact_PerformanceReviews WHERE UPPER(review_code) = :rcode LIMIT 1;",
            {"rcode": clean_rcode},
        )
        return not olap.empty

    def get_employee_reviews(self, emp_code: str, limit: int = 20) -> pd.DataFrame:
        """Fetches submitted performance reviews for a given employee code."""
        query = """
            SELECT
                pr.review_code AS `Review Code`,
                CONCAT(p.project_code, ' — ', p.project_name) AS `Project`,
                pr.review_date AS `Review Date`,
                pr.kpi_score AS `KPI Score`,
                pr.performance_rating AS `Rating`,
                pr.hours_logged AS `Hours Logged`,
                pr.attrition_risk_score AS `Attrition Risk`
            FROM performance_reviews pr
            JOIN employees e ON pr.employee_id = e.employee_id
            JOIN projects p ON pr.project_id = p.project_id
            WHERE e.emp_code = :emp_code
            ORDER BY pr.review_date DESC, pr.review_id DESC
            LIMIT :limit;
        """
        return self.db.fetch_dataframe(query, {"emp_code": emp_code.strip().upper(), "limit": limit})

    def submit_performance_review(
        self,
        review_code: str,
        emp_code: str,
        project_code: str,
        review_date: date,
        kpi_score: float,
        performance_rating: int,
        hours_logged: float,
        attrition_risk_score: float,
    ) -> None:
        """Writes a review to OLTP `performance_reviews` and syncs into OLAP `Fact_PerformanceReviews`."""
        clean_rcode = review_code.strip().upper()
        clean_ecode = emp_code.strip().upper()
        clean_pcode = project_code.strip().upper()

        if self.check_review_code_exists(clean_rcode):
            raise ValueError(f"Review Code `{clean_rcode}` already exists.")

        emp_df = self.db.fetch_dataframe(
            """
            SELECT e.employee_id, e.dept_id, e.employment_status, d.dept_code, d.dept_name
            FROM employees e
            JOIN departments d ON e.dept_id = d.dept_id
            WHERE e.emp_code = :emp_code
            LIMIT 1;
            """,
            {"emp_code": clean_ecode},
        )
        if emp_df.empty:
            raise ValueError(f"Employee `{clean_ecode}` was not found.")
        if emp_df.iloc[0]["employment_status"] == "Terminated":
            raise ValueError(f"Employee `{clean_ecode}` is Terminated and cannot receive a new review.")

        # Verify active OLAP dimension row exists before inserting into OLTP
        emp_sk_df = self.db.fetch_dataframe(
            "SELECT employee_sk FROM Dim_Employee WHERE emp_code = :emp_code AND is_current = 1 LIMIT 1;",
            {"emp_code": clean_ecode},
        )
        if emp_sk_df.empty:
            raise ValueError(
                f"Employee `{clean_ecode}` has no active record (`is_current = 1`) in `Dim_Employee`."
            )

        proj_df = self.db.fetch_dataframe(
            """
            SELECT project_id, project_code, project_name, budget, status
            FROM projects
            WHERE project_code = :pcode
            LIMIT 1;
            """,
            {"pcode": clean_pcode},
        )
        if proj_df.empty:
            raise ValueError(f"Project `{clean_pcode}` was not found.")

        emp_id = int(emp_df.iloc[0]["employee_id"])
        dept_id = int(emp_df.iloc[0]["dept_id"])
        dept_code = str(emp_df.iloc[0]["dept_code"])
        dept_name = str(emp_df.iloc[0]["dept_name"])
        proj_id = int(proj_df.iloc[0]["project_id"])
        rdate_str = review_date.strftime("%Y-%m-%d")

        # 1. Insert into OLTP transactional table
        self.db.execute_query(
            """
            INSERT INTO performance_reviews (
                review_code, employee_id, project_id, review_date,
                kpi_score, performance_rating, hours_logged, attrition_risk_score
            )
            VALUES (
                :rcode, :emp_id, :proj_id, :rdate,
                :kpi, :rating, :hours, :risk
            );
            """,
            {
                "rcode": clean_rcode,
                "emp_id": emp_id,
                "proj_id": proj_id,
                "rdate": rdate_str,
                "kpi": float(kpi_score),
                "rating": int(performance_rating),
                "hours": float(hours_logged),
                "risk": float(attrition_risk_score),
            },
        )

        # 2. Ensure OLAP Dimensions exist (Date, Department, Project)
        quarter_num = (review_date.month - 1) // 3 + 1
        self.db.execute_query(
            """
            INSERT IGNORE INTO Dim_Date (
                date_key, full_date, year_num, quarter_num, quarter_label, month_num, month_name
            )
            VALUES (
                :date_key, :full_date, :year_num, :quarter_num, :quarter_label, :month_num, :month_name
            );
            """,
            {
                "date_key": int(review_date.strftime("%Y%m%d")),
                "full_date": rdate_str,
                "year_num": review_date.year,
                "quarter_num": quarter_num,
                "quarter_label": f"Q{quarter_num}",
                "month_num": review_date.month,
                "month_name": review_date.strftime("%B"),
            },
        )
        self.db.execute_query(
            """
            INSERT IGNORE INTO Dim_Department (dept_id, dept_code, dept_name)
            VALUES (:dept_id, :dept_code, :dept_name);
            """,
            {"dept_id": dept_id, "dept_code": dept_code, "dept_name": dept_name},
        )
        self.db.execute_query(
            """
            INSERT IGNORE INTO Dim_Project (project_id, project_code, project_name, budget, status)
            VALUES (:project_id, :pcode, :pname, :budget, :status);
            """,
            {
                "project_id": proj_id,
                "pcode": str(proj_df.iloc[0]["project_code"]),
                "pname": str(proj_df.iloc[0]["project_name"]),
                "budget": float(proj_df.iloc[0]["budget"]) if pd.notna(proj_df.iloc[0]["budget"]) else 0.0,
                "status": str(proj_df.iloc[0]["status"]),
            },
        )

        # 3. Resolve surrogate keys & insert into Fact_PerformanceReviews
        dept_sk_df = self.db.fetch_dataframe(
            "SELECT dept_sk FROM Dim_Department WHERE dept_id = :dept_id LIMIT 1;",
            {"dept_id": dept_id},
        )
        proj_sk_df = self.db.fetch_dataframe(
            "SELECT project_sk FROM Dim_Project WHERE project_id = :proj_id LIMIT 1;",
            {"proj_id": proj_id},
        )
        date_sk_df = self.db.fetch_dataframe(
            "SELECT date_key FROM Dim_Date WHERE full_date = :full_date LIMIT 1;",
            {"full_date": rdate_str},
        )

        missing = []
        if dept_sk_df.empty:
            missing.append("Dim_Department")
        if proj_sk_df.empty:
            missing.append("Dim_Project")
        if date_sk_df.empty:
            missing.append("Dim_Date")

        if missing:
            raise RuntimeError(
                f"Review `{clean_rcode}` was saved to `performance_reviews`, "
                f"but OLAP sync failed — missing dimension key(s) in: {', '.join(missing)}."
            )

        self.db.execute_query(
            """
            INSERT INTO Fact_PerformanceReviews (
                review_code, employee_sk, dept_sk, project_sk, date_key,
                kpi_score, performance_rating, hours_logged, attrition_risk_score
            )
            VALUES (
                :rcode, :emp_sk, :dept_sk, :proj_sk, :date_key,
                :kpi, :rating, :hours, :risk
            );
            """,
            {
                "rcode": clean_rcode,
                "emp_sk": int(emp_sk_df.iloc[0]["employee_sk"]),
                "dept_sk": int(dept_sk_df.iloc[0]["dept_sk"]),
                "proj_sk": int(proj_sk_df.iloc[0]["project_sk"]),
                "date_key": int(date_sk_df.iloc[0]["date_key"]),
                "kpi": float(kpi_score),
                "rating": int(performance_rating),
                "hours": float(hours_logged),
                "risk": float(attrition_risk_score),
            },
        )

    def delete_employee(self, emp_code: str) -> None:
        """Soft-terminates in OLTP and expires current Dim_Employee record."""
        clean_code = emp_code.strip().upper()
        self.db.execute_query(
            "UPDATE employees SET employment_status = 'Terminated' WHERE emp_code = :code;",
            {"code": clean_code},
        )
        self.db.execute_query(
            """
            UPDATE Dim_Employee
            SET employment_status = 'Terminated', end_date = CURDATE(), is_current = 0
            WHERE emp_code = :code AND is_current = 1;
            """,
            {"code": clean_code},
        )


class AnalyticsService:
    """Queries the OLAP Star Schema for executive KPIs, rankings, and trends."""

    def __init__(self, db: DatabaseManager):
        self.db = db

    def get_executive_kpis(self) -> dict:
        query = """
            SELECT
                (SELECT COUNT(*) FROM Dim_Employee WHERE is_current = 1) AS active_headcount,
                (SELECT ROUND(AVG(monthly_income), 2) FROM Dim_Employee WHERE is_current = 1) AS avg_income,
                ROUND(AVG(kpi_score), 2) AS avg_kpi,
                ROUND(AVG(attrition_risk_score), 2) AS avg_attrition_risk
            FROM Fact_PerformanceReviews;
        """
        df = self.db.fetch_dataframe(query)
        return df.iloc[0].to_dict()

    def get_department_summary(self) -> pd.DataFrame:
        query = """
            SELECT
                dd.dept_name AS Department,
                COUNT(DISTINCT de.emp_code) AS Employees,
                ROUND(AVG(de.monthly_income), 2) AS Avg_Income,
                ROUND(AVG(f.kpi_score), 2) AS Avg_KPI,
                ROUND(AVG(f.attrition_risk_score), 2) AS Avg_Attrition_Risk
            FROM Fact_PerformanceReviews f
            JOIN Dim_Employee de ON f.employee_sk = de.employee_sk
            JOIN Dim_Department dd ON f.dept_sk = dd.dept_sk
            WHERE de.is_current = 1
            GROUP BY dd.dept_name
            ORDER BY Avg_KPI DESC;
        """
        return self.db.fetch_dataframe(query)

    def get_top_performers_by_dept(self, top_n: int = 5) -> pd.DataFrame:
        query = """
            WITH DeptPerformance AS (
                SELECT
                    dd.dept_name AS Department,
                    de.emp_code AS Emp_Code,
                    de.full_name AS Full_Name,
                    de.job_role AS Job_Role,
                    ROUND(AVG(f.kpi_score), 2) AS Avg_KPI,
                    DENSE_RANK() OVER (
                        PARTITION BY dd.dept_name
                        ORDER BY AVG(f.kpi_score) DESC
                    ) AS Dept_Rank
                FROM Fact_PerformanceReviews f
                JOIN Dim_Employee de ON f.employee_sk = de.employee_sk
                JOIN Dim_Department dd ON f.dept_sk = dd.dept_sk
                WHERE de.is_current = 1
                GROUP BY dd.dept_name, de.emp_code, de.full_name, de.job_role
            )
            SELECT * FROM DeptPerformance WHERE Dept_Rank <= :top_n;
        """
        return self.db.fetch_dataframe(query, {"top_n": top_n})

    def get_quarterly_trends(self) -> pd.DataFrame:
        query = """
            SELECT
                CONCAT(dt.year_num, '-', dt.quarter_label) AS Period,
                dd.dept_name AS Department,
                COUNT(f.review_fact_id) AS Reviews,
                ROUND(AVG(f.kpi_score), 2) AS Avg_KPI,
                ROUND(AVG(f.attrition_risk_score), 2) AS Avg_Attrition_Risk
            FROM Fact_PerformanceReviews f
            JOIN Dim_Date dt ON f.date_key = dt.date_key
            JOIN Dim_Department dd ON f.dept_sk = dd.dept_sk
            GROUP BY dt.year_num, dt.quarter_label, dd.dept_name
            ORDER BY dt.year_num, dt.quarter_label;
        """
        return self.db.fetch_dataframe(query)
