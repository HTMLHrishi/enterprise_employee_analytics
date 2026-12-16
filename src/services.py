import pandas as pd
from src.db_manager import DatabaseManager
from src.models import Employee, PerformanceReview


class EmployeeManager:
    """Handles OLTP CRUD operations, project assignments, and SCD Type 2 warehouse updates."""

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
            WHERE (e.emp_code LIKE :term OR CONCAT(e.first_name, ' ', e.last_name) LIKE :term)
        """
        params = {"term": f"%{search_term}%", "limit": limit}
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
        # Insert initial Version 1 into OLAP Dim_Employee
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
        self.db.call_procedure("sp_update_employee_scd2", (emp_code, new_dept, new_role, float(new_income)))

    def get_scd2_history(self, emp_code: str) -> pd.DataFrame:
        """Fetches all historical and current SCD Type 2 versions for an employee."""
        query = """
            SELECT version_num, emp_code, full_name, department_name, job_role,
                   monthly_income, employment_status, start_date, end_date, is_current
            FROM Dim_Employee
            WHERE emp_code = :emp_code
            ORDER BY version_num ASC;
        """
        return self.db.fetch_dataframe(query, {"emp_code": emp_code})

    def get_projects(self) -> list[dict]:
        """Fetches available projects for assignment dropdowns."""
        query = """
            SELECT p.project_id, p.project_code, p.project_name, p.status, d.dept_name AS department
            FROM projects p
            JOIN departments d ON p.dept_id = d.dept_id
            ORDER BY p.project_code ASC;
        """
        df = self.db.fetch_dataframe(query)
        return df.to_dict("records") if not df.empty else []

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
        return self.db.fetch_dataframe(query, {"emp_code": emp_code})

    def assign_employee_to_project(self, emp_code: str, project_code: str, role_on_project: str) -> str:
        """Assigns an employee to a project, or updates their project role if already assigned."""
        emp_df = self.db.fetch_dataframe(
            "SELECT employee_id, employment_status FROM employees WHERE emp_code = :emp_code LIMIT 1;",
            {"emp_code": emp_code},
        )
        if emp_df.empty:
            raise ValueError(f"Employee `{emp_code}` was not found.")
        if emp_df.iloc[0]["employment_status"] == "Terminated":
            raise ValueError(f"Employee `{emp_code}` is Terminated and cannot be assigned to a project.")

        proj_df = self.db.fetch_dataframe(
            "SELECT project_id FROM projects WHERE project_code = :project_code LIMIT 1;",
            {"project_code": project_code},
        )
        if proj_df.empty:
            raise ValueError(f"Project `{project_code}` was not found.")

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

    def delete_employee(self, emp_code: str) -> None:
        """Soft-terminates in OLTP and expires current Dim_Employee record."""
        self.db.execute_query(
            "UPDATE employees SET employment_status = 'Terminated' WHERE emp_code = :code;",
            {"code": emp_code},
        )
        self.db.execute_query(
            """
            UPDATE Dim_Employee
            SET employment_status = 'Terminated', end_date = CURDATE(), is_current = 0
            WHERE emp_code = :code AND is_current = 1;
            """,
            {"code": emp_code},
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