# Oracle SQL delivery notes

These scripts implement the project’s Oracle-compatible reporting layer. They
have been statically reviewed against the cleaned CSV and project definitions,
but they have **not** been run against an Oracle database in this development
environment. A native Oracle connection, SQL*Loader, and SQLcl/SQL*Plus were
not available on 8 December 2026.

## Safe execution order

Run the scripts only in a dedicated schema. `01_create_tables.sql` drops and
recreates only this project’s four tables, so it should not be pointed at a
shared schema without checking the table names first.

1. Run `01_create_tables.sql`.
2. From the repository root, load the cleaned CSV with:

   ```text
   sqlldr user/password@service control=sql/employee_data.ctl log=outputs/oracle_sqlldr.log bad=outputs/oracle_sqlldr.bad
   ```

3. Run `03_data_validation.sql` and resolve any staging issues before loading
   the fact table.
4. Run `02_load_data.sql`, then `05_create_views.sql`.
5. Run `04_analytical_queries.sql` and `06_acceptance_tests.sql`.

The loader control file deliberately targets
`data/processed/Employee_Attrition_Cleaned.csv`, not the immutable raw CSV.
It accepts UTF-8 and the 42 CSV fields in their documented order.

## Cross-tool definitions

- Attrition rate is `attrited employees / total employees * 100`.
- Salary bands and tenure groups are recomputed in `02_load_data.sql`; zero,
  missing, malformed, or negative salary/tenure values are made visible as
  `Unknown` rather than silently assigned to a valid band.
- The fact table has one row per `employee_number`. Department and job role are
  separate dimensions; a role such as **Manager** can occur in multiple
  departments without duplicating the role dimension.
- Salary outliers are exposed for review, not deleted.

## Static validation record

The following checks were completed against the supplied cleaned CSV on
8 December 2026:

| Check | Result |
|---|---|
| Cleaned CSV row count and field count | 1,470 rows and 42 columns |
| Loader field order against CSV header | 42 positional fields matched |
| Staging-column coverage against loader fields | 42 fields matched; `load_timestamp` is database-generated |
| Canonical salary/tenure labels | Present and identical in Python, Oracle SQL, and Power BI assets |
| Required KPI rate formula | Uses the displayed group denominator with `NULLIF` protection |
| Employee identifier uniqueness in cleaned CSV | 0 repeated `EmployeeNumber` values |
| Native Oracle execution | Pending an Oracle environment; no PASS results are claimed |

When Oracle is available, preserve the generated SQL*Loader log/bad files and
the output of `06_acceptance_tests.sql` as execution evidence.
