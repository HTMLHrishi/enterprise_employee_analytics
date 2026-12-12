CREATE DATABASE IF NOT EXISTS hr_enterprise_dw;
USE hr_enterprise_dw;


DROP TABLE IF EXISTS stg_employees;
CREATE TABLE stg_employees (
    employee_id VARCHAR(20),
    first_name VARCHAR(50),
    last_name VARCHAR(50),
    email VARCHAR(100),
    age INT,
    gender VARCHAR(20),
    department VARCHAR(50),
    job_role VARCHAR(100),
    job_level INT,
    monthly_income DECIMAL(10, 2),
    attrition VARCHAR(10),
    performance_rating INT,
    job_satisfaction INT,
    years_at_company INT,
    effective_start_date DATE,
    effective_end_date DATE,
    is_current TINYINT(1)
);

DROP TABLE IF EXISTS stg_projects;
CREATE TABLE stg_projects (
    project_id VARCHAR(20),
    project_name VARCHAR(150),
    department VARCHAR(50),
    budget DECIMAL(12, 2),
    status VARCHAR(30),
    start_date DATE,
    end_date DATE
);

DROP TABLE IF EXISTS stg_reviews;
CREATE TABLE stg_reviews (
    review_id VARCHAR(20),
    employee_id VARCHAR(20),
    project_id VARCHAR(20),
    review_date DATE,
    kpi_score DECIMAL(5, 2),
    performance_rating INT,
    hours_allocated INT
);