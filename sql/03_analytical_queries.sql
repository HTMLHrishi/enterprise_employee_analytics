USE hr_enterprise_dw;


-- 1. EXECUTIVE KPI SUMMARY (Star Schema Aggregation)

SELECT
    (SELECT COUNT(*) FROM Dim_Employee WHERE is_current = 1) AS active_headcount,
    (SELECT ROUND(AVG(monthly_income), 2) FROM Dim_Employee WHERE is_current = 1) AS avg_income,
    ROUND(AVG(kpi_score), 2) AS avg_kpi,
    ROUND(AVG(attrition_risk_score), 2) AS avg_attrition_risk
FROM Fact_PerformanceReviews;


-- 2. TOP PERFORMERS BY DEPARTMENT (CTE + DENSE_RANK Window Function)

WITH DeptPerformance AS (
    SELECT
        dd.dept_name AS department_name,
        de.emp_code,
        de.full_name,
        de.job_role,
        ROUND(AVG(f.kpi_score), 2) AS avg_kpi,
        DENSE_RANK() OVER (
            PARTITION BY dd.dept_name
            ORDER BY AVG(f.kpi_score) DESC
        ) AS dept_rank
    FROM Fact_PerformanceReviews f
    JOIN Dim_Employee de ON f.employee_sk = de.employee_sk
    JOIN Dim_Department dd ON f.dept_sk = dd.dept_sk
    WHERE de.is_current = 1
    GROUP BY dd.dept_name, de.emp_code, de.full_name, de.job_role
)
SELECT *
FROM DeptPerformance
WHERE dept_rank <= 5;

-- 3. QUARTERLY PERFORMANCE & ATTRITION RISK TRENDS
===
SELECT
    dt.year_num,
    dt.quarter_label,
    dd.dept_name,
    COUNT(f.review_fact_id) AS total_reviews,
    ROUND(AVG(f.kpi_score), 2) AS avg_kpi,
    ROUND(AVG(f.attrition_risk_score), 2) AS avg_attrition_risk
FROM Fact_PerformanceReviews f
JOIN Dim_Date dt ON f.date_key = dt.date_key
JOIN Dim_Department dd ON f.dept_sk = dd.dept_sk
GROUP BY dt.year_num, dt.quarter_label, dd.dept_name
ORDER BY dt.year_num, dt.quarter_label, dd.dept_name;

-- 4. SCD TYPE 2 HISTORICAL VERSION AUDIT TRAIL

SELECT
    version_num,
    emp_code,
    full_name,
    department_name,
    job_role,
    monthly_income,
    employment_status,
    start_date,
    end_date,
    is_current
FROM Dim_Employee
WHERE emp_code = 'EMP000001'
ORDER BY version_num ASC;
