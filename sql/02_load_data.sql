-- Employee Attrition Analysis | Transform staging rows into the star schema
-- Prerequisite: run SQL*Loader with employee_data.ctl after 01_create_tables.sql.
-- The canonical band definitions are deliberately recomputed here, rather than
-- trusted from a CSV, so Python, Oracle SQL and Power BI can be reconciled.

SET DEFINE OFF
SET SERVEROUTPUT ON

PROMPT Loading dimension members from validated staging values...
MERGE INTO dim_department d
USING (
    SELECT DISTINCT NVL(NULLIF(TRIM(department), ''), 'Unknown') AS department_name
    FROM stg_employee_attrition
) s
ON (d.department_name = s.department_name)
WHEN NOT MATCHED THEN
    INSERT (department_name) VALUES (s.department_name);

MERGE INTO dim_job_role j
USING (
    SELECT DISTINCT NVL(NULLIF(TRIM(job_role), ''), 'Unknown') AS job_role_name
    FROM stg_employee_attrition
) s
ON (j.job_role_name = s.job_role_name)
WHEN NOT MATCHED THEN
    INSERT (job_role_name) VALUES (s.job_role_name);

PROMPT Transforming employee rows...
MERGE INTO fact_employee_attrition f
USING (
    WITH typed_source AS (
        SELECT
            TRIM(employee_number) AS employee_number,
            CASE WHEN UPPER(TRIM(attrition)) = 'YES' THEN 'Yes'
                 WHEN UPPER(TRIM(attrition)) = 'NO' THEN 'No' END AS attrition,
            -- Negative or malformed source values remain visible in staging but
            -- become NULL here so an employee is retained in analysis as Unknown.
            CASE WHEN REGEXP_LIKE(TRIM(age), '^[0-9]+$')
                 THEN TO_NUMBER(TRIM(age)) END AS age,
            NVL(NULLIF(TRIM(department), ''), 'Unknown') AS department_name,
            NVL(NULLIF(TRIM(job_role), ''), 'Unknown') AS job_role_name,
            NVL(NULLIF(TRIM(gender), ''), 'Unknown') AS gender,
            CASE WHEN REGEXP_LIKE(TRIM(monthly_income), '^[0-9]+([.][0-9]+)?$')
                 THEN NULLIF(TO_NUMBER(TRIM(monthly_income)), 0) END AS monthly_income,
            CASE WHEN UPPER(TRIM(over_time)) = 'YES' THEN 'Yes'
                 WHEN UPPER(TRIM(over_time)) = 'NO' THEN 'No'
                 ELSE 'Unknown' END AS over_time,
            CASE WHEN REGEXP_LIKE(TRIM(years_at_company), '^[0-9]+([.][0-9]+)?$')
                 THEN TO_NUMBER(TRIM(years_at_company)) END AS years_at_company,
            CASE WHEN REGEXP_LIKE(TRIM(total_working_years), '^[0-9]+([.][0-9]+)?$')
                 THEN TO_NUMBER(TRIM(total_working_years)) END AS total_working_years,
            CASE WHEN REGEXP_LIKE(TRIM(job_satisfaction), '^[0-9]+$')
                 THEN TO_NUMBER(TRIM(job_satisfaction)) END AS job_satisfaction,
            CASE WHEN REGEXP_LIKE(TRIM(environment_satisfaction), '^[0-9]+$')
                 THEN TO_NUMBER(TRIM(environment_satisfaction)) END AS environment_satisfaction,
            CASE WHEN REGEXP_LIKE(TRIM(work_life_balance), '^[0-9]+$')
                 THEN TO_NUMBER(TRIM(work_life_balance)) END AS work_life_balance,
            CASE WHEN REGEXP_LIKE(TRIM(distance_from_home), '^[0-9]+([.][0-9]+)?$')
                 THEN TO_NUMBER(TRIM(distance_from_home)) END AS distance_from_home,
            NULLIF(TRIM(business_travel), '') AS business_travel,
            CASE WHEN REGEXP_LIKE(TRIM(education), '^[0-9]+$')
                 THEN TO_NUMBER(TRIM(education)) END AS education,
            NULLIF(TRIM(education_field), '') AS education_field,
            NULLIF(TRIM(marital_status), '') AS marital_status,
            CASE WHEN REGEXP_LIKE(TRIM(performance_rating), '^[0-9]+$')
                 THEN TO_NUMBER(TRIM(performance_rating)) END AS performance_rating,
            CASE WHEN REGEXP_LIKE(TRIM(years_since_last_promotion), '^[0-9]+([.][0-9]+)?$')
                 THEN TO_NUMBER(TRIM(years_since_last_promotion)) END AS years_since_last_promotion,
            NULLIF(TRIM(source_monthly_income_outlier), '') AS monthly_income_outlier,
            load_timestamp
        FROM stg_employee_attrition
    ),
    enriched_source AS (
        SELECT
            t.*,
            CASE WHEN t.attrition = 'Yes' THEN 1 ELSE 0 END AS attrition_flag,
            CASE
                WHEN t.age IS NULL THEN 'Unknown'
                WHEN t.age < 25 THEN 'Under 25'
                WHEN t.age BETWEEN 25 AND 34 THEN '25–34'
                WHEN t.age BETWEEN 35 AND 44 THEN '35–44'
                WHEN t.age BETWEEN 45 AND 54 THEN '45–54'
                ELSE '55 and above'
            END AS age_group,
            CASE
                WHEN t.monthly_income IS NULL OR t.monthly_income <= 0 THEN 'Unknown'
                WHEN t.monthly_income < 3000 THEN 'Below 3,000'
                WHEN t.monthly_income < 6000 THEN '3,000–5,999'
                WHEN t.monthly_income < 10000 THEN '6,000–9,999'
                WHEN t.monthly_income < 15000 THEN '10,000–14,999'
                ELSE '15,000 and above'
            END AS salary_band,
            CASE
                WHEN t.years_at_company IS NULL OR t.years_at_company < 0 THEN 'Unknown'
                WHEN t.years_at_company <= 2 THEN '0–2 years'
                WHEN t.years_at_company <= 5 THEN '3–5 years'
                WHEN t.years_at_company <= 10 THEN '6–10 years'
                WHEN t.years_at_company <= 20 THEN '11–20 years'
                ELSE 'Above 20 years'
            END AS tenure_group,
            CASE WHEN t.attrition = 'Yes' THEN 'Attrited' ELSE 'Retained' END AS employee_status
        FROM typed_source t
    )
    SELECT
        e.employee_number,
        d.department_key,
        j.job_role_key,
        e.age,
        e.attrition,
        e.attrition_flag,
        e.gender,
        e.monthly_income,
        e.over_time,
        e.years_at_company,
        e.total_working_years,
        e.job_satisfaction,
        e.environment_satisfaction,
        e.work_life_balance,
        e.distance_from_home,
        e.business_travel,
        e.education,
        e.education_field,
        e.marital_status,
        e.performance_rating,
        e.years_since_last_promotion,
        e.age_group,
        e.salary_band,
        e.tenure_group,
        e.employee_status,
        e.monthly_income_outlier,
        e.load_timestamp
    FROM enriched_source e
    JOIN dim_department d ON d.department_name = e.department_name
    JOIN dim_job_role j ON j.job_role_name = e.job_role_name
    WHERE e.employee_number IS NOT NULL
      AND e.attrition IS NOT NULL
) s
ON (f.employee_number = s.employee_number)
WHEN MATCHED THEN UPDATE SET
    f.department_key = s.department_key,
    f.job_role_key = s.job_role_key,
    f.age = s.age,
    f.attrition = s.attrition,
    f.attrition_flag = s.attrition_flag,
    f.gender = s.gender,
    f.monthly_income = s.monthly_income,
    f.over_time = s.over_time,
    f.years_at_company = s.years_at_company,
    f.total_working_years = s.total_working_years,
    f.job_satisfaction = s.job_satisfaction,
    f.environment_satisfaction = s.environment_satisfaction,
    f.work_life_balance = s.work_life_balance,
    f.distance_from_home = s.distance_from_home,
    f.business_travel = s.business_travel,
    f.education = s.education,
    f.education_field = s.education_field,
    f.marital_status = s.marital_status,
    f.performance_rating = s.performance_rating,
    f.years_since_last_promotion = s.years_since_last_promotion,
    f.age_group = s.age_group,
    f.salary_band = s.salary_band,
    f.tenure_group = s.tenure_group,
    f.employee_status = s.employee_status,
    f.monthly_income_outlier = s.monthly_income_outlier,
    f.source_load_timestamp = s.load_timestamp
WHEN NOT MATCHED THEN INSERT (
    employee_number, department_key, job_role_key, age, attrition, attrition_flag,
    gender, monthly_income, over_time, years_at_company, total_working_years,
    job_satisfaction, environment_satisfaction, work_life_balance, distance_from_home,
    business_travel, education, education_field, marital_status, performance_rating,
    years_since_last_promotion, age_group, salary_band, tenure_group, employee_status,
    monthly_income_outlier, source_load_timestamp
) VALUES (
    s.employee_number, s.department_key, s.job_role_key, s.age, s.attrition, s.attrition_flag,
    s.gender, s.monthly_income, s.over_time, s.years_at_company, s.total_working_years,
    s.job_satisfaction, s.environment_satisfaction, s.work_life_balance, s.distance_from_home,
    s.business_travel, s.education, s.education_field, s.marital_status, s.performance_rating,
    s.years_since_last_promotion, s.age_group, s.salary_band, s.tenure_group, s.employee_status,
    s.monthly_income_outlier, s.load_timestamp
);

COMMIT;
PROMPT Fact load completed. Run 03_data_validation.sql and 06_acceptance_tests.sql next.
