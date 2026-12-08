-- Employee Attrition Analysis | SQL acceptance checks
-- Execute after the schema, load, and views have been created. A PASS is an
-- observed result in the connected Oracle database, not a substitute for execution.

SET DEFINE OFF
SET PAGESIZE 200
SET LINESIZE 220

PROMPT === SQL acceptance test results ===
SELECT 'AT-SQL-01' AS test_id,
       'At least one employee was loaded' AS expected_result,
       CASE WHEN COUNT(*) > 0 THEN 'PASS' ELSE 'FAIL' END AS status,
       TO_CHAR(COUNT(*)) AS observed_value
FROM fact_employee_attrition
UNION ALL
SELECT 'AT-SQL-02',
       'Each loaded employee has a valid Attrition/AttritionFlag mapping',
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       TO_CHAR(COUNT(*))
FROM fact_employee_attrition
WHERE (attrition = 'Yes' AND attrition_flag <> 1)
   OR (attrition = 'No' AND attrition_flag <> 0)
UNION ALL
SELECT 'AT-SQL-03',
       'No fact row lacks a department or job-role key',
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       TO_CHAR(COUNT(*))
FROM fact_employee_attrition
WHERE department_key IS NULL OR job_role_key IS NULL
UNION ALL
SELECT 'AT-SQL-04',
       'Each fact row has a documented canonical tenure group',
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       TO_CHAR(COUNT(*))
FROM fact_employee_attrition
WHERE tenure_group NOT IN ('0–2 years', '3–5 years', '6–10 years',
                           '11–20 years', 'Above 20 years', 'Unknown')
UNION ALL
SELECT 'AT-SQL-05',
       'Each fact row has a documented canonical salary band',
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       TO_CHAR(COUNT(*))
FROM fact_employee_attrition
WHERE salary_band NOT IN ('Below 3,000', '3,000–5,999', '6,000–9,999',
                           '10,000–14,999', '15,000 and above', 'Unknown')
UNION ALL
SELECT 'AT-SQL-06',
       'KPI numerator plus retained employees equals total employees',
       CASE WHEN total_employees = attrited_employees + retained_employees THEN 'PASS' ELSE 'FAIL' END,
       TO_CHAR(total_employees) || ' = ' || TO_CHAR(attrited_employees) || ' + ' || TO_CHAR(retained_employees)
FROM vw_attrition_kpi
UNION ALL
SELECT 'AT-SQL-07',
       'Department rates reconcile to department counts',
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       TO_CHAR(COUNT(*)) || ' mismatched row(s)'
FROM vw_department_attrition
WHERE attrition_rate_pct <> ROUND(100 * attrited_employees / NULLIF(total_employees, 0), 2)
UNION ALL
SELECT 'AT-SQL-08',
       'Tenure rates reconcile to tenure counts, including Unknown when present',
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       TO_CHAR(COUNT(*)) || ' mismatched row(s)'
FROM vw_tenure_attrition
WHERE attrition_rate_pct <> ROUND(100 * attrited_employees / NULLIF(total_employees, 0), 2)
UNION ALL
SELECT 'AT-SQL-09',
       'Salary-band rates reconcile to salary-band counts',
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       TO_CHAR(COUNT(*)) || ' mismatched row(s)'
FROM vw_salary_attrition
WHERE attrition_rate_pct <> ROUND(100 * attrited_employees / NULLIF(total_employees, 0), 2)
UNION ALL
SELECT 'AT-SQL-10',
       'Gender is available for a mandatory Power BI slicer',
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
       TO_CHAR(COUNT(*)) || ' null gender value(s)'
FROM fact_employee_attrition
WHERE gender IS NULL;

PROMPT === Required edge-case visibility ===
SELECT 'Missing tenure staged' AS check_name,
       COUNT(*) AS row_count,
       CASE WHEN COUNT(*) > 0 THEN 'REVIEW: mapped to Unknown by load rule' ELSE 'No missing-tenure rows found' END AS result
FROM stg_employee_attrition
WHERE NULLIF(TRIM(years_at_company), '') IS NULL
   OR NOT REGEXP_LIKE(TRIM(years_at_company), '^[-+]?[0-9]+([.][0-9]+)?$')
UNION ALL
SELECT 'Single-employee departments',
       COUNT(*),
       CASE WHEN COUNT(*) > 0 THEN 'REVIEW: see 03_data_validation.sql' ELSE 'No single-employee department in this dataset' END
FROM (
    SELECT department_key
    FROM fact_employee_attrition
    GROUP BY department_key
    HAVING COUNT(*) = 1
);
