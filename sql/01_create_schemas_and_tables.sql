CREATE DATABASE IF NOT EXISTS hr_enterprise_dw;
USE hr_enterprise_dw;

-- 1. STAGING LAYER (Matches src/data_synthesizer.py CSV outputs 1:1)
DROP TABLE IF EXISTS stg_reviews;
DROP TABLE IF EXISTS stg_projects;
DROP TABLE IF EXISTS stg_employees;

CREATE TABLE stg_employees (
    employee_id VARCHAR(20),
    first_name VARCHAR(50),
    last_name VARCHAR(50),
    email VARCHAR(100),
    age INT,
    gender VARCHAR(20),
    department VARCHAR(100),
    job_role VARCHAR(100),
    job_level INT,
    monthly_income DECIMAL(10, 2),
    attrition VARCHAR(10),
    performance_rating INT,
    job_satisfaction INT,
    years_at_company INT,
    effective_start_date DATE,
    effective_end_date DATE NULL,
    is_current TINYINT(1)
);

CREATE TABLE stg_projects (
    project_id VARCHAR(20),
    project_name VARCHAR(150),
    department VARCHAR(100),
    budget DECIMAL(12, 2),
    status VARCHAR(30),
    start_date DATE,
    end_date DATE
);

CREATE TABLE stg_reviews (
    review_id VARCHAR(20),
    employee_id VARCHAR(20),
    project_id VARCHAR(20),
    review_date DATE,
    kpi_score DECIMAL(5, 2),
    performance_rating INT,
    hours_allocated INT
);

-- 2. OLTP LAYER (3NF Normalized Transactional Schema)
DROP TABLE IF EXISTS performance_reviews;
DROP TABLE IF EXISTS project_assignments;
DROP TABLE IF EXISTS projects;
DROP TABLE IF EXISTS employees;
DROP TABLE IF EXISTS departments;

CREATE TABLE departments (
    dept_id INT AUTO_INCREMENT PRIMARY KEY,
    dept_code VARCHAR(20) NOT NULL UNIQUE,
    dept_name VARCHAR(100) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE employees (
    employee_id INT AUTO_INCREMENT PRIMARY KEY,
    emp_code VARCHAR(20) NOT NULL UNIQUE,
    dept_id INT NOT NULL,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    gender VARCHAR(20),
    hire_date DATE NOT NULL,
    job_role VARCHAR(100) NOT NULL,
    job_level INT NOT NULL,
    monthly_income DECIMAL(10, 2) NOT NULL,
    employment_status VARCHAR(30) DEFAULT 'Active',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (dept_id) REFERENCES departments(dept_id)
);

CREATE TABLE projects (
    project_id INT AUTO_INCREMENT PRIMARY KEY,
    project_code VARCHAR(20) NOT NULL UNIQUE,
    dept_id INT NOT NULL,
    project_name VARCHAR(150) NOT NULL,
    start_date DATE,
    end_date DATE,
    budget DECIMAL(12, 2),
    status VARCHAR(30) DEFAULT 'Active',
    FOREIGN KEY (dept_id) REFERENCES departments(dept_id)
);

CREATE TABLE project_assignments (
    assignment_id INT AUTO_INCREMENT PRIMARY KEY,
    employee_id INT NOT NULL,
    project_id INT NOT NULL,
    assigned_date DATE DEFAULT (CURRENT_DATE),
    role_on_project VARCHAR(100),
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id),
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);

CREATE TABLE performance_reviews (
    review_id INT AUTO_INCREMENT PRIMARY KEY,
    review_code VARCHAR(20) NOT NULL UNIQUE,
    employee_id INT NOT NULL,
    project_id INT NOT NULL,
    review_date DATE NOT NULL,
    kpi_score DECIMAL(5, 2) NOT NULL,
    performance_rating INT NOT NULL,
    hours_logged DECIMAL(6, 2) DEFAULT 40.00,
    attrition_risk_score DECIMAL(5, 2),
    FOREIGN KEY (employee_id) REFERENCES employees(employee_id),
    FOREIGN KEY (project_id) REFERENCES projects(project_id)
);

-- 3. OLAP LAYER (Kimball Star Schema Data Warehouse)
DROP TABLE IF EXISTS Fact_PerformanceReviews;
DROP TABLE IF EXISTS Dim_Date;
DROP TABLE IF EXISTS Dim_Project;
DROP TABLE IF EXISTS Dim_Department;
DROP TABLE IF EXISTS Dim_Employee;

CREATE TABLE Dim_Department (
    dept_sk INT AUTO_INCREMENT PRIMARY KEY,
    dept_id INT NOT NULL UNIQUE,
    dept_code VARCHAR(20) NOT NULL,
    dept_name VARCHAR(100) NOT NULL
);

CREATE TABLE Dim_Project (
    project_sk INT AUTO_INCREMENT PRIMARY KEY,
    project_id INT NOT NULL UNIQUE,
    project_code VARCHAR(20) NOT NULL,
    project_name VARCHAR(150) NOT NULL,
    budget DECIMAL(12, 2),
    status VARCHAR(30)
);

CREATE TABLE Dim_Date (
    date_key INT PRIMARY KEY,
    full_date DATE NOT NULL UNIQUE,
    year_num INT NOT NULL,
    quarter_num INT NOT NULL,
    quarter_label VARCHAR(10) NOT NULL,
    month_num INT NOT NULL,
    month_name VARCHAR(20) NOT NULL
);

CREATE TABLE Dim_Employee (
    employee_sk INT AUTO_INCREMENT PRIMARY KEY,
    emp_code VARCHAR(20) NOT NULL,
    full_name VARCHAR(105) NOT NULL,
    department_name VARCHAR(100) NOT NULL,
    job_role VARCHAR(100) NOT NULL,
    job_level INT NOT NULL,
    monthly_income DECIMAL(10, 2) NOT NULL,
    employment_status VARCHAR(30) NOT NULL,
    version_num INT NOT NULL DEFAULT 1,
    start_date DATE NOT NULL,
    end_date DATE NULL,
    is_current TINYINT(1) NOT NULL DEFAULT 1,
    INDEX idx_emp_code_current (emp_code, is_current)
);

CREATE TABLE Fact_PerformanceReviews (
    review_fact_id INT AUTO_INCREMENT PRIMARY KEY,
    review_code VARCHAR(20) NOT NULL UNIQUE,
    employee_sk INT NOT NULL,
    dept_sk INT NOT NULL,
    project_sk INT NOT NULL,
    date_key INT NOT NULL,
    kpi_score DECIMAL(5, 2) NOT NULL,
    performance_rating INT NOT NULL,
    hours_logged DECIMAL(6, 2) NOT NULL,
    attrition_risk_score DECIMAL(5, 2) NOT NULL,
    FOREIGN KEY (employee_sk) REFERENCES Dim_Employee(employee_sk),
    FOREIGN KEY (dept_sk) REFERENCES Dim_Department(dept_sk),
    FOREIGN KEY (project_sk) REFERENCES Dim_Project(project_sk),
    FOREIGN KEY (date_key) REFERENCES Dim_Date(date_key)
);