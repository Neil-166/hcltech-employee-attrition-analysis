-- SQL*Loader control file for the canonical cleaned CSV.
-- Run from the repository root after 01_create_tables.sql:
-- sqlldr user/password@service control=sql/employee_data.ctl log=outputs/oracle_sqlldr.log bad=outputs/oracle_sqlldr.bad
OPTIONS (SKIP=1, ERRORS=0)
LOAD DATA
CHARACTERSET AL32UTF8
INFILE 'data/processed/Employee_Attrition_Cleaned.csv'
APPEND
INTO TABLE stg_employee_attrition
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  age                         CHAR(40),
  attrition                   CHAR(20),
  business_travel             CHAR(100),
  daily_rate                  CHAR(40),
  department                  CHAR(100),
  distance_from_home          CHAR(40),
  education                   CHAR(40),
  education_field             CHAR(100),
  employee_count              CHAR(40),
  employee_number             CHAR(80),
  environment_satisfaction    CHAR(40),
  gender                      CHAR(30),
  hourly_rate                 CHAR(40),
  job_involvement             CHAR(40),
  job_level                   CHAR(40),
  job_role                    CHAR(100),
  job_satisfaction            CHAR(40),
  marital_status              CHAR(50),
  monthly_income              CHAR(40),
  monthly_rate                CHAR(40),
  num_companies_worked        CHAR(40),
  over18                      CHAR(20),
  over_time                   CHAR(20),
  percent_salary_hike         CHAR(40),
  performance_rating          CHAR(40),
  relationship_satisfaction   CHAR(40),
  standard_hours              CHAR(40),
  stock_option_level          CHAR(40),
  total_working_years         CHAR(40),
  training_times_last_year    CHAR(40),
  work_life_balance           CHAR(40),
  years_at_company            CHAR(40),
  years_in_current_role       CHAR(40),
  years_since_last_promotion  CHAR(40),
  years_with_curr_manager     CHAR(40),
  source_attrition_flag       CHAR(40),
  source_employee_status      CHAR(40),
  source_age_group            CHAR(40),
  source_salary_band          CHAR(100),
  source_tenure_group         CHAR(100),
  source_satisfaction_level   CHAR(100),
  source_monthly_income_outlier CHAR(100)
)
