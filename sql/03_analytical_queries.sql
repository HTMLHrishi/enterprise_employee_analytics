USE hr_enterprise_dw;

-- 1. Top 5 Performing Employees per Department using DENSE_RANK()
WITH DeptPerformance AS (
    SELECT
        dd.dept_name AS department_name,
        de.emp_code,
        de.full_name,
        de.job_role,
        ROUND(AVG(f.kpi_score), 2) AS avg_kpi_score,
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
SELECT * FROM DeptPerformance WHERE dept_rank <= 5;

-- 2. Quarterly Performance & Attrition Risk Trend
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