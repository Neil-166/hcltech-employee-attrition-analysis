"""Statically validate the Oracle SQL and Power BI preparation assets.

This check does not execute Oracle SQL or create a PBIX file. It verifies the
CSV-to-SQL*Loader field mapping, shared business labels, Power BI export keys,
and calculated row/KPI reconciliation using the generated CSV assets.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def read_rows(path: Path) -> list[dict[str, str]]:
    """Read a UTF-8 CSV as a list of string dictionaries."""

    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def normalise_field_name(field_name: str) -> str:
    """Match snake-case SQL Loader fields to camel-case CSV headers."""

    without_prefix = re.sub(r"^source_", "", field_name.lower())
    return re.sub(r"[^a-z0-9]", "", without_prefix)


def parse_staging_columns(sql_text: str) -> list[str]:
    """Return positional staging columns, excluding the database timestamp."""

    match = re.search(
        r"CREATE TABLE stg_employee_attrition \((.*?)\n\);", sql_text, re.DOTALL | re.IGNORECASE
    )
    if not match:
        raise AssertionError("The staging-table DDL was not found.")
    columns = [
        result.group(1).lower()
        for result in re.finditer(
            r"^\s{4}([a-z][a-z0-9_]*)\s+(?:VARCHAR2|TIMESTAMP)",
            match.group(1),
            re.MULTILINE | re.IGNORECASE,
        )
    ]
    return [column for column in columns if column != "load_timestamp"]


def parse_loader_columns(control_text: str) -> list[str]:
    """Return the ordered SQL*Loader target columns."""

    body = re.search(r"\(\n(.*?)\n\)\s*$", control_text, re.DOTALL)
    if not body:
        raise AssertionError("The SQL*Loader field list was not found.")
    return [
        result.group(1).lower()
        for result in re.finditer(
            r"^\s{2}([a-z][a-z0-9_]*)\s+CHAR\(", body.group(1), re.MULTILINE | re.IGNORECASE
        )
    ]


def main() -> None:
    """Run the static cross-tool validation and print observed results."""

    sql_path = PROJECT_ROOT / "sql" / "01_create_tables.sql"
    control_path = PROJECT_ROOT / "sql" / "employee_data.ctl"
    power_query_path = PROJECT_ROOT / "powerbi" / "Power_Query.m"
    feature_path = PROJECT_ROOT / "src" / "feature_engineering.py"
    cleaned_path = PROJECT_ROOT / "data" / "processed" / "Employee_Attrition_Cleaned.csv"
    fact_path = PROJECT_ROOT / "powerbi" / "data" / "Employee_Analytics_PowerBI.csv"
    department_path = PROJECT_ROOT / "powerbi" / "data" / "Dim_Department_PowerBI.csv"
    role_path = PROJECT_ROOT / "powerbi" / "data" / "Dim_Job_Role_PowerBI.csv"

    staging_columns = parse_staging_columns(sql_path.read_text(encoding="utf-8"))
    loader_columns = parse_loader_columns(control_path.read_text(encoding="utf-8"))
    cleaned_rows = read_rows(cleaned_path)
    fact_rows = read_rows(fact_path)
    department_rows = read_rows(department_path)
    role_rows = read_rows(role_path)
    csv_columns = list(cleaned_rows[0]) if cleaned_rows else []

    assert len(csv_columns) == 42, f"Expected 42 cleaned-CSV columns; found {len(csv_columns)}."
    assert len(loader_columns) == len(staging_columns) == len(csv_columns), (
        "CSV, SQL*Loader, and staging field counts must match."
    )
    assert staging_columns == loader_columns, "Staging and SQL*Loader fields differ."
    assert [normalise_field_name(column) for column in loader_columns] == [
        normalise_field_name(column) for column in csv_columns
    ], "SQL*Loader field order differs from the cleaned CSV header."

    # Grouping labels belong to analytical query/view scripts, not only the
    # table DDL. Validate the complete Oracle-compatible SQL package.
    sql_text = "\n".join(
        path.read_text(encoding="utf-8")
        for path in sorted((PROJECT_ROOT / "sql").glob("*.sql"))
    )
    power_query_text = power_query_path.read_text(encoding="utf-8")
    feature_text = feature_path.read_text(encoding="utf-8")
    canonical_labels = (
        "Below 3,000",
        "3,000–5,999",
        "6,000–9,999",
        "10,000–14,999",
        "15,000 and above",
        "0–2 years",
        "3–5 years",
        "6–10 years",
        "11–20 years",
        "Above 20 years",
        "Unknown",
    )
    for label in canonical_labels:
        assert label in sql_text, f"SQL is missing canonical label: {label}"
        assert label in power_query_text, f"Power Query is missing canonical label: {label}"
        assert label in feature_text, f"Python is missing canonical label: {label}"

    cleaned_ids = [row["EmployeeNumber"] for row in cleaned_rows]
    fact_ids = [row["EmployeeNumber"] for row in fact_rows]
    assert len(cleaned_ids) == len(fact_ids), "Power BI fact export row count differs from the cleaned CSV."
    assert len(set(cleaned_ids)) == len(cleaned_ids), "Cleaned CSV has repeated EmployeeNumber values."
    assert len(set(fact_ids)) == len(fact_ids), "Power BI fact export has repeated EmployeeNumber values."

    department_keys = {row["DepartmentKey"] for row in department_rows}
    role_keys = {row["JobRoleKey"] for row in role_rows}
    assert all(row["DepartmentKey"] in department_keys for row in fact_rows)
    assert all(row["JobRoleKey"] in role_keys for row in fact_rows)
    assert len(role_keys) == len(role_rows), "Dim Job Role contains repeated role keys."
    assert all(row["JobRoleKey"] == row["JobRole"] for row in fact_rows), (
        "Power BI job-role keys must match the global job-role dimensional grain."
    )
    manager_departments = {
        row["Department"] for row in fact_rows if row["JobRole"] == "Manager"
    }
    assert len(manager_departments) > 1, "Expected shared Manager role was not found."

    total = len(fact_rows)
    attrited = sum(row["AttritionFlag"] == "1" for row in fact_rows)
    retained = sum(row["AttritionFlag"] == "0" for row in fact_rows)
    assert total == attrited + retained, "Power BI fact KPI components do not reconcile."
    assert Counter(row["Attrition"] for row in fact_rows) == Counter(
        {"No": retained, "Yes": attrited}
    ), "Attrition labels and flags do not reconcile."

    print("STATIC_AUDIT=PASS")
    print(f"CSV_LOADER_STAGING_FIELDS={len(csv_columns)}")
    print(f"POWERBI_FACT_ROWS={total}")
    print(f"POWERBI_DEPARTMENTS={len(department_rows)}")
    print(f"POWERBI_JOB_ROLES={len(role_rows)}")
    print(f"POWERBI_MANAGER_DEPARTMENTS={len(manager_departments)}")
    print(f"ATTRITED={attrited}")
    print(f"ATTRITION_RATE_PCT={100 * attrited / total:.12f}")
    print("NATIVE_ORACLE_EXECUTION=PENDING")
    print("NATIVE_POWER_BI_PBIX=PENDING")


if __name__ == "__main__":
    main()
