-- Employee Attrition Analysis | Reusable Oracle reporting views
-- Create after 01_create_tables.sql and 02_load_data.sql.

SET DEFINE OFF

CREATE OR REPLACE VIEW vw_attrition_kpi AS
SELECT COUNT(*) AS total_employees,
       SUM(attrition_flag) AS attrited_employees,
       COUNT(*) - SUM(attrition_flag) AS retained_employees,
       ROUND(100 * SUM(attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct,
       ROUND(100 * (COUNT(*) - SUM(attrition_flag)) / NULLIF(COUNT(*), 0), 2) AS retention_rate_pct,
       ROUND(AVG(monthly_income), 2) AS average_monthly_income,
       ROUND(AVG(years_at_company), 2) AS average_tenure_years,
       ROUND(AVG(job_satisfaction), 2) AS average_job_satisfaction,
       ROUND(
           100 * SUM(CASE WHEN over_time = 'Yes' THEN attrition_flag END)
           / NULLIF(SUM(CASE WHEN over_time = 'Yes' THEN 1 ELSE 0 END), 0),
           2
       ) AS overtime_employee_attrition_rate_pct
FROM fact_employee_attrition;

CREATE OR REPLACE VIEW vw_department_attrition AS
SELECT d.department_name AS department,
       COUNT(*) AS total_employees,
       SUM(f.attrition_flag) AS attrited_employees,
       COUNT(*) - SUM(f.attrition_flag) AS retained_employees,
       ROUND(100 * SUM(f.attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct
FROM fact_employee_attrition f
JOIN dim_department d ON d.department_key = f.department_key
GROUP BY d.department_name;

CREATE OR REPLACE VIEW vw_tenure_attrition AS
SELECT tenure_group,
       COUNT(*) AS total_employees,
       SUM(attrition_flag) AS attrited_employees,
       COUNT(*) - SUM(attrition_flag) AS retained_employees,
       ROUND(100 * SUM(attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct,
       CASE tenure_group
           WHEN '0–2 years' THEN 1
           WHEN '3–5 years' THEN 2
           WHEN '6–10 years' THEN 3
           WHEN '11–20 years' THEN 4
           WHEN 'Above 20 years' THEN 5
           WHEN 'Unknown' THEN 6
           ELSE 7
       END AS display_sort_order
FROM fact_employee_attrition
GROUP BY tenure_group;

CREATE OR REPLACE VIEW vw_salary_attrition AS
SELECT salary_band,
       COUNT(*) AS total_employees,
       SUM(attrition_flag) AS attrited_employees,
       COUNT(*) - SUM(attrition_flag) AS retained_employees,
       ROUND(100 * SUM(attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct,
       CASE salary_band
           WHEN 'Below 3,000' THEN 1
           WHEN '3,000–5,999' THEN 2
           WHEN '6,000–9,999' THEN 3
           WHEN '10,000–14,999' THEN 4
           WHEN '15,000 and above' THEN 5
           WHEN 'Unknown' THEN 6
           ELSE 7
       END AS display_sort_order
FROM fact_employee_attrition
GROUP BY salary_band;

CREATE OR REPLACE VIEW vw_employee_analytics AS
SELECT f.employee_number,
       d.department_name AS department,
       j.job_role_name AS job_role,
       f.age,
       f.age_group,
       f.attrition,
       f.attrition_flag,
       f.employee_status,
       f.gender,
       f.monthly_income,
       f.salary_band,
       f.monthly_income_outlier,
       f.over_time,
       f.years_at_company,
       f.tenure_group,
       f.total_working_years,
       f.job_satisfaction,
       f.environment_satisfaction,
       f.work_life_balance,
       f.distance_from_home,
       f.business_travel,
       f.education,
       f.education_field,
       f.marital_status,
       f.performance_rating,
       f.years_since_last_promotion,
       f.source_load_timestamp
FROM fact_employee_attrition f
JOIN dim_department d ON d.department_key = f.department_key
JOIN dim_job_role j ON j.job_role_key = f.job_role_key;

PROMPT Views created: VW_ATTRITION_KPI, VW_DEPARTMENT_ATTRITION, VW_TENURE_ATTRITION, VW_SALARY_ATTRITION, VW_EMPLOYEE_ANALYTICS.
