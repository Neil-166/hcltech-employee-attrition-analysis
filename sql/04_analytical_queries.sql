-- Employee Attrition Analysis | Oracle analytical queries
-- Every rate uses the number of employees in its own displayed group as the denominator.

SET DEFINE OFF
SET PAGESIZE 200
SET LINESIZE 220

PROMPT === Overall HR KPIs ===
SELECT COUNT(*) AS total_employees,
       SUM(attrition_flag) AS attrited_employees,
       COUNT(*) - SUM(attrition_flag) AS retained_employees,
       ROUND(100 * SUM(attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct,
       ROUND(100 * (COUNT(*) - SUM(attrition_flag)) / NULLIF(COUNT(*), 0), 2) AS retention_rate_pct,
       ROUND(AVG(monthly_income), 2) AS average_monthly_income,
       ROUND(AVG(years_at_company), 2) AS average_tenure_years,
       ROUND(AVG(job_satisfaction), 2) AS average_job_satisfaction
FROM fact_employee_attrition;

PROMPT === Department-wise attrition ===
SELECT d.department_name AS department,
       COUNT(*) AS total_employees,
       SUM(f.attrition_flag) AS attrited_employees,
       COUNT(*) - SUM(f.attrition_flag) AS retained_employees,
       ROUND(100 * SUM(f.attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct
FROM fact_employee_attrition f
JOIN dim_department d ON d.department_key = f.department_key
GROUP BY d.department_name
ORDER BY attrition_rate_pct DESC NULLS LAST, total_employees DESC;

PROMPT === Tenure-wise attrition ===
SELECT tenure_group,
       COUNT(*) AS total_employees,
       SUM(attrition_flag) AS attrited_employees,
       ROUND(100 * SUM(attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct
FROM fact_employee_attrition
GROUP BY tenure_group
ORDER BY CASE tenure_group
             WHEN '0–2 years' THEN 1
             WHEN '3–5 years' THEN 2
             WHEN '6–10 years' THEN 3
             WHEN '11–20 years' THEN 4
             WHEN 'Above 20 years' THEN 5
             WHEN 'Unknown' THEN 6
             ELSE 7
         END;

PROMPT === Salary-band attrition ===
SELECT salary_band,
       COUNT(*) AS total_employees,
       SUM(attrition_flag) AS attrited_employees,
       ROUND(100 * SUM(attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct
FROM fact_employee_attrition
GROUP BY salary_band
ORDER BY CASE salary_band
             WHEN 'Below 3,000' THEN 1
             WHEN '3,000–5,999' THEN 2
             WHEN '6,000–9,999' THEN 3
             WHEN '10,000–14,999' THEN 4
             WHEN '15,000 and above' THEN 5
             WHEN 'Unknown' THEN 6
             ELSE 7
         END;

PROMPT === Gender-wise attrition ===
SELECT gender,
       COUNT(*) AS total_employees,
       SUM(attrition_flag) AS attrited_employees,
       ROUND(100 * SUM(attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct
FROM fact_employee_attrition
GROUP BY gender
ORDER BY attrition_rate_pct DESC NULLS LAST, gender;

PROMPT === Overtime-related attrition ===
SELECT over_time,
       COUNT(*) AS total_employees,
       SUM(attrition_flag) AS attrited_employees,
       ROUND(100 * SUM(attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct
FROM fact_employee_attrition
GROUP BY over_time
ORDER BY attrition_rate_pct DESC NULLS LAST, over_time;

PROMPT === Job-role attrition ===
SELECT j.job_role_name AS job_role,
       COUNT(*) AS total_employees,
       SUM(f.attrition_flag) AS attrited_employees,
       ROUND(100 * SUM(f.attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct
FROM fact_employee_attrition f
JOIN dim_job_role j ON j.job_role_key = f.job_role_key
GROUP BY j.job_role_name
ORDER BY attrition_rate_pct DESC NULLS LAST, total_employees DESC;

PROMPT === Job-satisfaction attrition ===
SELECT job_satisfaction,
       COUNT(*) AS total_employees,
       SUM(attrition_flag) AS attrited_employees,
       ROUND(100 * SUM(attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct
FROM fact_employee_attrition
GROUP BY job_satisfaction
ORDER BY job_satisfaction NULLS LAST;

PROMPT === Salary comparison by employee status ===
SELECT employee_status,
       COUNT(*) AS total_employees,
       ROUND(AVG(monthly_income), 2) AS average_monthly_income,
       ROUND(MIN(monthly_income), 2) AS minimum_monthly_income,
       ROUND(MAX(monthly_income), 2) AS maximum_monthly_income
FROM fact_employee_attrition
GROUP BY employee_status
ORDER BY employee_status;

PROMPT === CTE example: groups with both count and rate, including small-group indicator ===
WITH role_summary AS (
    SELECT d.department_name,
           j.job_role_name,
           COUNT(*) AS total_employees,
           SUM(f.attrition_flag) AS attrited_employees
    FROM fact_employee_attrition f
    JOIN dim_department d ON d.department_key = f.department_key
    JOIN dim_job_role j ON j.job_role_key = f.job_role_key
    GROUP BY d.department_name, j.job_role_name
)
SELECT department_name,
       job_role_name,
       total_employees,
       attrited_employees,
       ROUND(100 * attrited_employees / NULLIF(total_employees, 0), 2) AS attrition_rate_pct,
       CASE WHEN total_employees = 1 THEN 'Single-employee group' ELSE 'Multiple employees' END AS group_size_note
FROM role_summary
ORDER BY attrition_rate_pct DESC NULLS LAST, total_employees ASC, department_name, job_role_name;
