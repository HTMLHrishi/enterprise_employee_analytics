USE hr_enterprise_dw;

DELIMITER //

DROP PROCEDURE IF EXISTS sp_run_full_etl //
CREATE PROCEDURE sp_run_full_etl()
BEGIN
    -- 1. Load OLTP Departments
    INSERT IGNORE INTO departments (dept_code, dept_name)
    SELECT DISTINCT dept_code, dept_name
    FROM stg_employees
    WHERE dept_name IS NOT NULL;

    -- 2. Load OLTP Employees
    INSERT IGNORE INTO employees (
        emp_code, dept_id, first_name, last_name, email, gender,
        hire_date, job_role, job_level, monthly_income, employment_status
    )
    SELECT
        s.emp_code, d.dept_id, s.first_name, s.last_name, s.email, s.gender,
        s.hire_date, s.job_role, s.job_level, s.monthly_income, s.employment_status
    FROM stg_employees s
    JOIN departments d ON s.dept_name = d.dept_name;

    -- 3. Load OLTP Projects
    INSERT IGNORE INTO projects (
        project_code, dept_id, project_name, start_date, end_date, budget, status
    )
    SELECT
        p.project_code, d.dept_id, p.project_name, p.start_date, p.end_date, p.budget, p.status
    FROM stg_projects p
    JOIN departments d ON p.dept_name = d.dept_name;

    -- 4. Load OLTP Performance Reviews
    INSERT IGNORE INTO performance_reviews (
        review_code, employee_id, project_id, review_date,
        kpi_score, performance_rating, hours_logged, attrition_risk_score
    )
    SELECT
        r.review_code, e.employee_id, p.project_id, r.review_date,
        r.kpi_score, r.performance_rating, r.hours_logged, r.attrition_risk_score
    FROM stg_reviews r
    JOIN employees e ON r.emp_code = e.emp_code
    JOIN projects p ON r.project_code = p.project_code;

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

    -- 8. Populate OLAP Dim_Employee (Initial Version 1)
    INSERT INTO Dim_Employee (
        emp_code, full_name, department_name, job_role, job_level,
        monthly_income, employment_status, version_num, start_date, end_date, is_current
    )
    SELECT
        e.emp_code,
        CONCAT(e.first_name, ' ', e.last_name),
        d.dept_name,
        e.job_role,
        e.job_level,
        e.monthly_income,
        e.employment_status,
        1,
        e.hire_date,
        NULL,
        1
    FROM employees e
    JOIN departments d ON e.dept_id = d.dept_id
    WHERE NOT EXISTS (
        SELECT 1 FROM Dim_Employee de WHERE de.emp_code = e.emp_code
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
