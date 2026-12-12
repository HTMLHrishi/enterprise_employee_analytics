USE hr_enterprise_dw;

DELIMITER //

DROP PROCEDURE IF EXISTS sp_run_full_etl //
CREATE PROCEDURE sp_run_full_etl()
BEGIN
    -- 1. Load OLTP Departments
    INSERT IGNORE INTO departments (dept_code, dept_name)
    SELECT DISTINCT
        UPPER(LEFT(REPLACE(department, ' ', ''), 6)),
        department
    FROM stg_employees
    WHERE department IS NOT NULL;

    -- 2. Load OLTP Employees (Active current snapshot per employee)
    INSERT IGNORE INTO employees (
        emp_code, dept_id, first_name, last_name, email, gender,
        hire_date, job_role, job_level, monthly_income, employment_status
    )
    SELECT
        s.employee_id,
        d.dept_id,
        s.first_name,
        s.last_name,
        s.email,
        s.gender,
        h.initial_hire_date,
        s.job_role,
        s.job_level,
        s.monthly_income,
        CASE WHEN s.attrition = 'Yes' THEN 'Terminated' ELSE 'Active' END
    FROM stg_employees s
    JOIN departments d ON s.department = d.dept_name
    JOIN (
        SELECT employee_id, MIN(effective_start_date) AS initial_hire_date
        FROM stg_employees
        GROUP BY employee_id
    ) h ON s.employee_id = h.employee_id
    WHERE s.is_current = 1;

    -- 3. Load OLTP Projects
    INSERT IGNORE INTO projects (
        project_code, dept_id, project_name, start_date, end_date, budget, status
    )
    SELECT
        p.project_id,
        d.dept_id,
        p.project_name,
        p.start_date,
        p.end_date,
        p.budget,
        p.status
    FROM stg_projects p
    JOIN departments d ON p.department = d.dept_name;

    -- 4. Load OLTP Performance Reviews (Derives attrition_risk_score from KPI & satisfaction)
    INSERT IGNORE INTO performance_reviews (
        review_code, employee_id, project_id, review_date,
        kpi_score, performance_rating, hours_logged, attrition_risk_score
    )
    SELECT
        r.review_id,
        e.employee_id,
        p.project_id,
        r.review_date,
        r.kpi_score,
        r.performance_rating,
        r.hours_allocated,
        ROUND(
            GREATEST(5.0, LEAST(95.0,
                (100.0 - r.kpi_score) * 0.65
                + (5 - s.job_satisfaction) * 6.5
                + (CASE WHEN s.attrition = 'Yes' THEN 18.0 ELSE 0.0 END)
            )), 2
        )
    FROM stg_reviews r
    JOIN employees e ON r.employee_id = e.emp_code
    JOIN projects p ON r.project_id = p.project_code
    JOIN stg_employees s ON r.employee_id = s.employee_id AND s.is_current = 1;

    -- 5. Populate OLAP Dim_Department
    INSERT IGNORE INTO Dim_Department (dept_id, dept_code, dept_name)
    SELECT dept_id, dept_code, dept_name
    FROM departments;

    -- 6. Populate OLAP Dim_Project
    INSERT IGNORE INTO Dim_Project (project_id, project_code, project_name, budget, status)
    SELECT project_id, project_code, project_name, budget, status
    FROM projects;

    -- 7. Populate OLAP Dim_Date
    INSERT IGNORE INTO Dim_Date (
        date_key, full_date, year_num, quarter_num, quarter_label, month_num, month_name
    )
    SELECT DISTINCT
        CAST(DATE_FORMAT(review_date, '%Y%m%d') AS UNSIGNED),
        review_date,
        YEAR(review_date),
        QUARTER(review_date),
        CONCAT('Q', QUARTER(review_date)),
        MONTH(review_date),
        MONTHNAME(review_date)
    FROM performance_reviews;

    -- 8. Populate OLAP Dim_Employee (Preserves all SCD Type 2 versions 1, 2, ... from staging)
    INSERT INTO Dim_Employee (
        emp_code, full_name, department_name, job_role, job_level,
        monthly_income, employment_status, version_num, start_date, end_date, is_current
    )
    SELECT
        s.employee_id,
        CONCAT(s.first_name, ' ', s.last_name),
        s.department,
        s.job_role,
        s.job_level,
        s.monthly_income,
        CASE WHEN s.attrition = 'Yes' THEN 'Terminated' ELSE 'Active' END,
        ROW_NUMBER() OVER (
            PARTITION BY s.employee_id
            ORDER BY s.effective_start_date ASC
        ),
        s.effective_start_date,
        s.effective_end_date,
        s.is_current
    FROM stg_employees s
    WHERE NOT EXISTS (
        SELECT 1 FROM Dim_Employee de WHERE de.emp_code = s.employee_id
    );

    -- 9. Populate OLAP Fact_PerformanceReviews
    INSERT IGNORE INTO Fact_PerformanceReviews (
        review_code, employee_sk, dept_sk, project_sk, date_key,
        kpi_score, performance_rating, hours_logged, attrition_risk_score
    )
    SELECT
        pr.review_code,
        de.employee_sk,
        dd.dept_sk,
        dp.project_sk,
        CAST(DATE_FORMAT(pr.review_date, '%Y%m%d') AS UNSIGNED),
        pr.kpi_score,
        pr.performance_rating,
        pr.hours_logged,
        pr.attrition_risk_score
    FROM performance_reviews pr
    JOIN employees e ON pr.employee_id = e.employee_id
    JOIN Dim_Employee de ON e.emp_code = de.emp_code AND de.is_current = 1
    JOIN Dim_Department dd ON e.dept_id = dd.dept_id
    JOIN Dim_Project dp ON pr.project_id = dp.project_id;
END //

DROP PROCEDURE IF EXISTS sp_update_employee_scd2 //
CREATE PROCEDURE sp_update_employee_scd2(
    IN p_emp_code VARCHAR(20),
    IN p_new_dept_name VARCHAR(100),
    IN p_new_job_role VARCHAR(100),
    IN p_new_monthly_income DECIMAL(10, 2)
)
BEGIN
    DECLARE v_new_dept_id INT;
    DECLARE v_full_name VARCHAR(105);
    DECLARE v_job_level INT;
    DECLARE v_status VARCHAR(30);
    DECLARE v_next_version INT;

    -- Ensure target department exists
    INSERT IGNORE INTO departments (dept_code, dept_name)
    VALUES (UPPER(LEFT(REPLACE(p_new_dept_name, ' ', ''), 6)), p_new_dept_name);

    SELECT dept_id INTO v_new_dept_id
    FROM departments
    WHERE dept_name = p_new_dept_name
    LIMIT 1;

    -- Update OLTP employees table
    UPDATE employees
    SET dept_id = v_new_dept_id,
        job_role = p_new_job_role,
        monthly_income = p_new_monthly_income
    WHERE emp_code = p_emp_code;

    -- Fetch current active version details from Dim_Employee
    SELECT full_name, job_level, employment_status, version_num + 1
    INTO v_full_name, v_job_level, v_status, v_next_version
    FROM Dim_Employee
    WHERE emp_code = p_emp_code AND is_current = 1
    LIMIT 1;

    -- Expire the current active dimension row
    UPDATE Dim_Employee
    SET end_date = CURDATE(),
        is_current = 0
    WHERE emp_code = p_emp_code AND is_current = 1;

    -- Insert the new active SCD Type 2 version row
    INSERT INTO Dim_Employee (
        emp_code, full_name, department_name, job_role, job_level,
        monthly_income, employment_status, version_num, start_date, end_date, is_current
    )
    VALUES (
        p_emp_code, v_full_name, p_new_dept_name, p_new_job_role, v_job_level,
        p_new_monthly_income, v_status, v_next_version, CURDATE(), NULL, 1
    );
END //

DELIMITER ;


CALL sp_run_full_etl();



USE hr_enterprise_dw;



-- 2. Execute the full ETL pipeline
CALL sp_run_full_etl();

-- 3. Verify all target tables are populated
SELECT 'departments' AS tbl, COUNT(*) AS cnt FROM departments
UNION ALL
SELECT 'employees', COUNT(*) FROM employees
UNION ALL
SELECT 'Dim_Employee', COUNT(*) FROM Dim_Employee
UNION ALL
SELECT 'Fact_PerformanceReviews', COUNT(*) FROM Fact_PerformanceReviews;