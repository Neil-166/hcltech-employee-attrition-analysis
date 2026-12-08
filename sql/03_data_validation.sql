-- Employee Attrition Analysis | Data-quality checks for the staging CSV and fact table
-- These queries are read-only. They preserve unusual but valid salaries and expose
-- potential issues for review before interpreting business results.

SET DEFINE OFF
SET PAGESIZE 200
SET LINESIZE 220

PROMPT === Row counts ===
SELECT 'STAGING_ROWS' AS metric, COUNT(*) AS value FROM stg_employee_attrition
UNION ALL
SELECT 'FACT_ROWS', COUNT(*) FROM fact_employee_attrition;

PROMPT === Missing or blank employee identifiers ===
SELECT COUNT(*) AS missing_employee_number_count
FROM stg_employee_attrition
WHERE NULLIF(TRIM(employee_number), '') IS NULL;

PROMPT === Duplicate employee identifiers in the source ===
SELECT TRIM(employee_number) AS employee_number, COUNT(*) AS duplicate_count
FROM stg_employee_attrition
WHERE NULLIF(TRIM(employee_number), '') IS NOT NULL
GROUP BY TRIM(employee_number)
HAVING COUNT(*) > 1
ORDER BY duplicate_count DESC, employee_number;

PROMPT === Invalid Attrition categories ===
SELECT NVL(NULLIF(TRIM(attrition), ''), '<blank>') AS attrition_value,
       COUNT(*) AS row_count
FROM stg_employee_attrition
WHERE UPPER(TRIM(attrition)) NOT IN ('YES', 'NO') OR attrition IS NULL
GROUP BY NVL(NULLIF(TRIM(attrition), ''), '<blank>')
ORDER BY row_count DESC;

PROMPT === Missing, non-numeric, or negative tenure ===
SELECT TRIM(employee_number) AS employee_number,
       years_at_company,
       CASE
           WHEN NULLIF(TRIM(years_at_company), '') IS NULL THEN 'Missing tenure'
           WHEN NOT REGEXP_LIKE(TRIM(years_at_company), '^[-+]?[0-9]+([.][0-9]+)?$') THEN 'Non-numeric tenure'
           WHEN TO_NUMBER(TRIM(years_at_company)) < 0 THEN 'Negative tenure'
       END AS issue
FROM stg_employee_attrition
WHERE NULLIF(TRIM(years_at_company), '') IS NULL
   OR NOT REGEXP_LIKE(TRIM(years_at_company), '^[-+]?[0-9]+([.][0-9]+)?$')
   OR (REGEXP_LIKE(TRIM(years_at_company), '^[-+]?[0-9]+([.][0-9]+)?$')
       AND TO_NUMBER(TRIM(years_at_company)) < 0)
ORDER BY employee_number;

PROMPT === Invalid monthly income values (monthly income must be positive) ===
SELECT TRIM(employee_number) AS employee_number,
       monthly_income,
       CASE
           WHEN NULLIF(TRIM(monthly_income), '') IS NULL THEN 'Missing salary'
           WHEN NOT REGEXP_LIKE(TRIM(monthly_income), '^[-+]?[0-9]+([.][0-9]+)?$') THEN 'Non-numeric salary'
           WHEN TO_NUMBER(TRIM(monthly_income)) <= 0 THEN 'Non-positive salary'
       END AS issue
FROM stg_employee_attrition
WHERE NULLIF(TRIM(monthly_income), '') IS NULL
   OR NOT REGEXP_LIKE(TRIM(monthly_income), '^[-+]?[0-9]+([.][0-9]+)?$')
   OR (REGEXP_LIKE(TRIM(monthly_income), '^[-+]?[0-9]+([.][0-9]+)?$')
       AND TO_NUMBER(TRIM(monthly_income)) <= 0)
ORDER BY employee_number;

PROMPT === IQR salary-outlier check (flagged for review; not deleted) ===
WITH typed_salary AS (
    SELECT TRIM(employee_number) AS employee_number,
           TO_NUMBER(TRIM(monthly_income)) AS monthly_income
    FROM stg_employee_attrition
    WHERE REGEXP_LIKE(TRIM(monthly_income), '^[0-9]+([.][0-9]+)?$')
      AND TO_NUMBER(TRIM(monthly_income)) > 0
),
quartiles AS (
    SELECT PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY monthly_income) AS q1,
           PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY monthly_income) AS q3
    FROM typed_salary
)
SELECT s.employee_number,
       s.monthly_income,
       q.q1,
       q.q3,
       q.q1 - 1.5 * (q.q3 - q.q1) AS lower_fence,
       q.q3 + 1.5 * (q.q3 - q.q1) AS upper_fence,
       CASE
           WHEN s.monthly_income < q.q1 - 1.5 * (q.q3 - q.q1) THEN 'Low outlier'
           WHEN s.monthly_income > q.q3 + 1.5 * (q.q3 - q.q1) THEN 'High outlier'
       END AS outlier_type
FROM typed_salary s
CROSS JOIN quartiles q
WHERE s.monthly_income < q.q1 - 1.5 * (q.q3 - q.q1)
   OR s.monthly_income > q.q3 + 1.5 * (q.q3 - q.q1)
ORDER BY s.monthly_income DESC;

PROMPT === Source outlier flag reconciliation (if provided by the cleaning pipeline) ===
SELECT NVL(source_monthly_income_outlier, '<blank>') AS source_outlier_flag,
       COUNT(*) AS row_count
FROM stg_employee_attrition
GROUP BY NVL(source_monthly_income_outlier, '<blank>')
ORDER BY source_outlier_flag;

PROMPT === Single-employee departments ===
SELECT d.department_name,
       COUNT(*) AS employee_count,
       SUM(f.attrition_flag) AS attrited_employees,
       ROUND(100 * SUM(f.attrition_flag) / NULLIF(COUNT(*), 0), 2) AS attrition_rate_pct,
       CASE WHEN COUNT(*) = 1 THEN 'Small group: interpret cautiously' END AS note
FROM fact_employee_attrition f
JOIN dim_department d ON d.department_key = f.department_key
GROUP BY d.department_name
HAVING COUNT(*) = 1
ORDER BY d.department_name;

PROMPT === Fact-level integrity summary ===
SELECT 'Rows with unknown tenure' AS check_name,
       COUNT(*) AS issue_count
FROM fact_employee_attrition
WHERE tenure_group = 'Unknown'
UNION ALL
SELECT 'Rows with unknown salary band', COUNT(*)
FROM fact_employee_attrition
WHERE salary_band = 'Unknown'
UNION ALL
SELECT 'Rows with unknown department', COUNT(*)
FROM fact_employee_attrition f
JOIN dim_department d ON d.department_key = f.department_key
WHERE d.department_name = 'Unknown'
UNION ALL
SELECT 'Rows with unknown job role', COUNT(*)
FROM fact_employee_attrition f
JOIN dim_job_role j ON j.job_role_key = f.job_role_key
WHERE j.job_role_name = 'Unknown';
