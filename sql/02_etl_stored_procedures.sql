USE hr_enterprise_dw;

DELIMITER //

-- 1. ETL PROCEDURE: Staging -> OLTP -> OLAP Star Schema

DROP PROCEDURE IF EXISTS sp_run_full_etl //
CREATE PROCEDURE sp_run_full_etl()
BEGIN
    -- A. Populate OLTP Departments
    INSERT IGNORE INTO oltp_departments (department_name)
    SELECT DISTINCT department FROM stg_employees WHERE department IS NOT NULL;

    -- B. Populate OLTP Employees (Active records only) using CTE & ROW_NUMBER
    INSERT IGNORE INTO oltp_employees (
        employee_id, first_name, last_name, email, age, gender,
        department_id, job_role, job_level, monthly_income, attrition, hire_date
    )
    WITH RankedStaging AS (
        SELECT s.*, d.department_id,
               ROW_NUMBER() OVER(PARTITION BY s.employee_id ORDER BY s.effective_start_date DESC) AS rn
        FROM stg_employees s
        JOIN oltp_departments d ON s.department = d.department_name
        WHERE s.is_current = 1
    )
    SELECT employee_id, first_name, last_name, email, age, gender,
           department_id, job_role, job_level, monthly_income, attrition, effective_start_date
    FROM RankedStaging
    WHERE rn = 1;

    -- C. Populate OLTP Projects
    INSERT IGNORE INTO oltp_projects (project_id, project_name, department_id, budget, status, start_date, end_date)
    SELECT p.project_id, p.project_name, d.department_id, p.budget, p.status, p.start_date, p.end_date
    FROM stg_projects p
    JOIN oltp_departments d ON p.department = d.department_name;

    -- D. Populate OLTP Reviews & Assignments
    INSERT IGNORE INTO oltp_reviews (review_id, employee_id, project_id, review_date, kpi_score, performance_rating, job_satisfaction)
    SELECT r.review_id, r.employee_id, r.project_id, r.review_date, r.kpi_score, r.performance_rating, 3
    FROM stg_reviews r
    JOIN oltp_employees e ON r.employee_id = e.employee_id;

    INSERT IGNORE INTO oltp_assignments (employee_id, project_id, hours_allocated, assigned_date)
    SELECT employee_id, project_id, hours_allocated, review_date
    FROM stg_reviews;

    -- E. Populate OLAP Dimensions
    INSERT IGNORE INTO Dim_Department (department_name)
    SELECT department_name FROM oltp_departments;

    INSERT IGNORE INTO Dim_Project (project_id, project_name, budget, status)
    SELECT project_id, project_name, budget, status FROM oltp_projects;

    INSERT IGNORE INTO Dim_Date (date_sk, full_date, year, quarter, month, month_name)
    SELECT DISTINCT
        CAST(DATE_FORMAT(review_date, '%Y%m%d') AS UNSIGNED),
        review_date,
        YEAR(review_date),
        QUARTER(review_date),
        MONTH(review_date),
        MONTHNAME(review_date)
    FROM oltp_reviews
    WHERE review_date IS NOT NULL;

    -- F. Populate Dim_Employee (Includes BOTH historical & current SCD Type 2 rows)
    INSERT INTO Dim_Employee (
        employee_id, full_name, email, age, gender, department_name,
        job_role, job_level, monthly_income, attrition, start_date, end_date, is_current
    )
    SELECT
        employee_id,
        CONCAT(first_name, ' ', last_name),
        email, age, gender, department, job_role, job_level,
        monthly_income, attrition, effective_start_date, effective_end_date, is_current
    FROM stg_employees;

    -- G. Populate Fact_PerformanceReviews (Join with active Dim_Employee Surrogate Key)
    INSERT IGNORE INTO Fact_PerformanceReviews (
        review_id, emp_sk, dept_sk, project_sk, date_sk,
        kpi_score, performance_rating, hours_allocated, monthly_income
    )
    SELECT
        r.review_id,
        de.emp_sk,
        dd.dept_sk,
        dp.project_sk,
        CAST(DATE_FORMAT(r.review_date, '%Y%m%d') AS UNSIGNED),
        r.kpi_score,
        r.performance_rating,
        r.hours_allocated,
        de.monthly_income
    FROM stg_reviews r
    JOIN Dim_Employee de ON r.employee_id = de.employee_id AND de.is_current = 1
    JOIN Dim_Department dd ON de.department_name = dd.department_name
    JOIN Dim_Project dp ON r.project_id = dp.project_id;
END //


-- 2. SCD TYPE 2 UPDATE PROCEDURE (Triggered by Streamlit UI)

DROP PROCEDURE IF EXISTS sp_update_employee_scd2 //
CREATE PROCEDURE sp_update_employee_scd2(
    IN p_employee_id VARCHAR(20),
    IN p_new_department VARCHAR(50),
    IN p_new_job_role VARCHAR(100),
    IN p_new_income DECIMAL(10, 2)
)
BEGIN
    DECLARE v_dept_id INT;

    -- Ensure department exists in OLTP & OLAP
    INSERT IGNORE INTO oltp_departments (department_name) VALUES (p_new_department);
    INSERT IGNORE INTO Dim_Department (department_name) VALUES (p_new_department);
    SELECT department_id INTO v_dept_id FROM oltp_departments WHERE department_name = p_new_department;

    -- 1. Update live OLTP record
    UPDATE oltp_employees
    SET department_id = v_dept_id,
        job_role = p_new_job_role,
        monthly_income = p_new_income
    WHERE employee_id = p_employee_id;

    -- 2. Expire old active record in Dim_Employee (SCD Type 2)
    UPDATE Dim_Employee
    SET end_date = CURDATE() - INTERVAL 1 DAY,
        is_current = 0
    WHERE employee_id = p_employee_id AND is_current = 1;

    -- 3. Insert new active version into Dim_Employee
    INSERT INTO Dim_Employee (
        employee_id, full_name, email, age, gender, department_name,
        job_role, job_level, monthly_income, attrition, start_date, end_date, is_current
    )
    SELECT
        e.employee_id,
        CONCAT(e.first_name, ' ', e.last_name),
        e.email, e.age, e.gender, p_new_department,
        p_new_job_role, e.job_level, p_new_income, e.attrition,
        CURDATE(), NULL, 1
    FROM oltp_employees e
    WHERE e.employee_id = p_employee_id;
END //

DELIMITER ;