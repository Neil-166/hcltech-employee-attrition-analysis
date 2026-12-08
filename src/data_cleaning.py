"""Data loading, validation, cleaning, and dictionary generation utilities.

The IBM sample is kept unchanged in ``data/raw``.  This module returns a
separate, analysis-ready copy and records each cleaning decision so that the
pipeline is reproducible and auditable.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


SOURCE_COLUMNS = [
    "Age",
    "Attrition",
    "BusinessTravel",
    "DailyRate",
    "Department",
    "DistanceFromHome",
    "Education",
    "EducationField",
    "EmployeeCount",
    "EmployeeNumber",
    "EnvironmentSatisfaction",
    "Gender",
    "HourlyRate",
    "JobInvolvement",
    "JobLevel",
    "JobRole",
    "JobSatisfaction",
    "MaritalStatus",
    "MonthlyIncome",
    "MonthlyRate",
    "NumCompaniesWorked",
    "Over18",
    "OverTime",
    "PercentSalaryHike",
    "PerformanceRating",
    "RelationshipSatisfaction",
    "StandardHours",
    "StockOptionLevel",
    "TotalWorkingYears",
    "TrainingTimesLastYear",
    "WorkLifeBalance",
    "YearsAtCompany",
    "YearsInCurrentRole",
    "YearsSinceLastPromotion",
    "YearsWithCurrManager",
]

NUMERIC_COLUMNS = [
    "Age",
    "DailyRate",
    "DistanceFromHome",
    "Education",
    "EmployeeCount",
    "EmployeeNumber",
    "EnvironmentSatisfaction",
    "HourlyRate",
    "JobInvolvement",
    "JobLevel",
    "JobSatisfaction",
    "MonthlyIncome",
    "MonthlyRate",
    "NumCompaniesWorked",
    "PercentSalaryHike",
    "PerformanceRating",
    "RelationshipSatisfaction",
    "StandardHours",
    "StockOptionLevel",
    "TotalWorkingYears",
    "TrainingTimesLastYear",
    "WorkLifeBalance",
    "YearsAtCompany",
    "YearsInCurrentRole",
    "YearsSinceLastPromotion",
    "YearsWithCurrManager",
]

TEXT_COLUMNS = [column for column in SOURCE_COLUMNS if column not in NUMERIC_COLUMNS]

ALLOWED_CATEGORIES: dict[str, set[str]] = {
    "Attrition": {"Yes", "No"},
    "BusinessTravel": {"Non-Travel", "Travel_Rarely", "Travel_Frequently"},
    "Department": {"Human Resources", "Research & Development", "Sales"},
    "Gender": {"Female", "Male"},
    "OverTime": {"Yes", "No"},
    "Over18": {"Y"},
    "MaritalStatus": {"Single", "Married", "Divorced"},
}

CONSTANT_COLUMNS = ["EmployeeCount", "Over18", "StandardHours"]

COLUMN_DEFINITIONS = {
    "Age": "Employee age in years.",
    "Attrition": "Whether the employee left the organisation in the sample snapshot (Yes or No).",
    "BusinessTravel": "Business-travel frequency category.",
    "DailyRate": "Daily rate supplied by the sample; the source does not document a currency.",
    "Department": "Employee department.",
    "DistanceFromHome": "Distance from home supplied by the sample; the unit is not documented.",
    "Education": "Education level coded from 1 to 5 in the source.",
    "EducationField": "Employee education field.",
    "EmployeeCount": "Constant source field with value 1 for every record.",
    "EmployeeNumber": "Unique employee identifier in the source sample.",
    "EnvironmentSatisfaction": "Environment-satisfaction score coded from 1 to 4.",
    "Gender": "Gender category supplied by the sample.",
    "HourlyRate": "Hourly rate supplied by the sample; the source does not document a currency.",
    "JobInvolvement": "Job-involvement score coded from 1 to 4.",
    "JobLevel": "Job level coded from 1 to 5.",
    "JobRole": "Employee job role.",
    "JobSatisfaction": "Job-satisfaction score coded from 1 to 4.",
    "MaritalStatus": "Marital-status category supplied by the sample.",
    "MonthlyIncome": "Monthly income supplied by the sample; the source does not document a currency.",
    "MonthlyRate": "Monthly rate supplied by the sample; the source does not document a currency.",
    "NumCompaniesWorked": "Number of companies worked for before the current employer.",
    "Over18": "Constant source field indicating employees are over 18.",
    "OverTime": "Whether the employee works overtime (Yes or No).",
    "PercentSalaryHike": "Percent salary-hike value supplied by the sample.",
    "PerformanceRating": "Performance-rating score coded from 3 to 4 in the source.",
    "RelationshipSatisfaction": "Relationship-satisfaction score coded from 1 to 4.",
    "StandardHours": "Constant source field with value 80 for every record.",
    "StockOptionLevel": "Stock-option level coded from 0 to 3.",
    "TotalWorkingYears": "Total years of work experience.",
    "TrainingTimesLastYear": "Training events completed in the last year.",
    "WorkLifeBalance": "Work-life-balance score coded from 1 to 4.",
    "YearsAtCompany": "Years employed at the current company; used as tenure.",
    "YearsInCurrentRole": "Years in the current role.",
    "YearsSinceLastPromotion": "Years since the last promotion.",
    "YearsWithCurrManager": "Years with the current manager.",
    "AttritionFlag": "Derived indicator: 1 when Attrition is Yes, 0 when Attrition is No, otherwise blank.",
    "EmployeeStatus": "Derived employee status: Attrited, Retained, or Unknown.",
    "AgeGroup": "Derived age group: Under 25, 25–34, 35–44, 45–54, 55 and above, or Unknown.",
    "SalaryBand": "Derived MonthlyIncome band using documented inclusive lower bounds; Unknown for missing or invalid income.",
    "TenureGroup": "Derived YearsAtCompany band; Unknown for missing or negative tenure.",
    "SatisfactionLevel": "Derived JobSatisfaction category: Low (1–2), Medium (3), High (4), or Unknown.",
    "MonthlyIncomeOutlier": "Derived IQR flag: 1 when valid MonthlyIncome is below Q1 − 1.5×IQR or above Q3 + 1.5×IQR; flagged values are retained.",
}


@dataclass(frozen=True)
class CleaningResult:
    """A cleaned table and the factual summary of cleaning actions."""

    data: pd.DataFrame
    summary: pd.DataFrame


def load_raw_data(path: str | Path) -> pd.DataFrame:
    """Read the raw CSV without changing the source file."""

    return pd.read_csv(Path(path), encoding="utf-8-sig")


def _blank_to_na(series: pd.Series) -> pd.Series:
    """Trim text values and make empty strings missing values."""

    values = series.astype("string").str.strip()
    return values.mask(values.eq(""), pd.NA)


def validate_schema(data: pd.DataFrame) -> None:
    """Raise a clear error when the required IBM source columns are absent."""

    missing = [column for column in SOURCE_COLUMNS if column not in data.columns]
    if missing:
        raise ValueError(f"The input is missing required IBM columns: {missing}")


def _quality_rows(data: pd.DataFrame, stage: str) -> list[dict[str, Any]]:
    """Create source-data quality checks suitable for CSV reporting."""

    known_columns = [column for column in SOURCE_COLUMNS if column in data.columns]
    missing_total = int(data[known_columns].isna().sum().sum()) if known_columns else 0
    duplicate_id_count = (
        int(data["EmployeeNumber"].duplicated(keep=False).sum() - data["EmployeeNumber"].isna().sum())
        if "EmployeeNumber" in data
        else 0
    )
    duplicate_rows = int(data.duplicated().sum())
    missing_tenure = int(data["YearsAtCompany"].isna().sum()) if "YearsAtCompany" in data else 0
    invalid_salary = (
        int((pd.to_numeric(data["MonthlyIncome"], errors="coerce") <= 0).sum())
        if "MonthlyIncome" in data
        else 0
    )
    negative_tenure = (
        int((pd.to_numeric(data["YearsAtCompany"], errors="coerce") < 0).sum())
        if "YearsAtCompany" in data
        else 0
    )
    invalid_attrition = 0
    if "Attrition" in data:
        attrition = _blank_to_na(data["Attrition"])
        invalid_attrition = int((attrition.notna() & ~attrition.isin(ALLOWED_CATEGORIES["Attrition"])).sum())

    rows = [
        {"Stage": stage, "Check": "Rows", "Count": int(len(data)), "Status": "Pass", "Notes": "Record count."},
        {"Stage": stage, "Check": "Columns", "Count": int(data.shape[1]), "Status": "Pass", "Notes": "Column count."},
        {"Stage": stage, "Check": "Missing values", "Count": missing_total, "Status": "Pass" if missing_total == 0 else "Review", "Notes": "Blank or null cell count."},
        {"Stage": stage, "Check": "Missing tenure", "Count": missing_tenure, "Status": "Pass" if missing_tenure == 0 else "Review", "Notes": "YearsAtCompany missing values."},
        {"Stage": stage, "Check": "Duplicate EmployeeNumber records", "Count": duplicate_id_count, "Status": "Pass" if duplicate_id_count == 0 else "Review", "Notes": "Records participating in a repeated nonblank identifier."},
        {"Stage": stage, "Check": "Exact duplicate rows", "Count": duplicate_rows, "Status": "Pass" if duplicate_rows == 0 else "Review", "Notes": "Fully repeated records."},
        {"Stage": stage, "Check": "Invalid salary values", "Count": invalid_salary, "Status": "Pass" if invalid_salary == 0 else "Review", "Notes": "MonthlyIncome values less than or equal to zero."},
        {"Stage": stage, "Check": "Negative tenure", "Count": negative_tenure, "Status": "Pass" if negative_tenure == 0 else "Review", "Notes": "YearsAtCompany values below zero."},
        {"Stage": stage, "Check": "Invalid Attrition values", "Count": invalid_attrition, "Status": "Pass" if invalid_attrition == 0 else "Review", "Notes": "Values other than Yes or No."},
    ]
    return rows


def assess_data_quality(data: pd.DataFrame, stage: str = "Raw") -> pd.DataFrame:
    """Return transparent quality checks without mutating the input table."""

    return pd.DataFrame(_quality_rows(data, stage))


def clean_data(data: pd.DataFrame) -> CleaningResult:
    """Clean data using documented, conservative rules.

    Policy decisions:
    * Remove exact duplicate rows and later duplicate employee identifiers, keeping the
      first occurrence in source order.
    * Keep employees with missing tenure and represent their derived band as ``Unknown``.
    * Change invalid salaries (less than or equal to zero) and negative tenure to
      missing values; do not delete the employee.
    * Keep statistically unusual but valid salaries.  The feature-engineering step
      flags them with the IQR rule rather than removing them.
    * Replace a blank Department with ``Unknown`` so the employee remains counted.
    """

    validate_schema(data)
    clean = data.copy(deep=True)
    clean.columns = [str(column).strip() for column in clean.columns]
    initial_rows = len(clean)

    for column in TEXT_COLUMNS:
        clean[column] = _blank_to_na(clean[column])

    numeric_conversion_issues = 0
    for column in NUMERIC_COLUMNS:
        converted = pd.to_numeric(clean[column], errors="coerce")
        numeric_conversion_issues += int(clean[column].notna().sum() - converted.notna().sum())
        clean[column] = converted

    exact_duplicate_rows = int(clean.duplicated().sum())
    clean = clean.drop_duplicates(keep="first").copy()

    invalid_employee_id = int(clean["EmployeeNumber"].isna().sum() + (clean["EmployeeNumber"] <= 0).sum())
    clean.loc[clean["EmployeeNumber"] <= 0, "EmployeeNumber"] = np.nan
    duplicate_employee_ids = int(clean["EmployeeNumber"].duplicated(keep="first").sum())
    clean = clean.loc[~clean["EmployeeNumber"].duplicated(keep="first")].copy()

    invalid_salary = int((clean["MonthlyIncome"] <= 0).sum())
    clean.loc[clean["MonthlyIncome"] <= 0, "MonthlyIncome"] = np.nan
    negative_tenure = int((clean["YearsAtCompany"] < 0).sum())
    clean.loc[clean["YearsAtCompany"] < 0, "YearsAtCompany"] = np.nan

    invalid_attrition = int(
        (clean["Attrition"].notna() & ~clean["Attrition"].isin(ALLOWED_CATEGORIES["Attrition"])).sum()
    )
    clean.loc[
        clean["Attrition"].notna() & ~clean["Attrition"].isin(ALLOWED_CATEGORIES["Attrition"]),
        "Attrition",
    ] = pd.NA

    missing_department = int(clean["Department"].isna().sum())
    clean["Department"] = clean["Department"].fillna("Unknown")

    # Integer-valued source fields retain nullable integer types where possible.
    for column in NUMERIC_COLUMNS:
        if column in clean.columns and np.all(np.isclose(clean[column].dropna() % 1, 0)):
            clean[column] = clean[column].astype("Int64")

    summary = pd.DataFrame(
        [
            {"Action": "Source rows", "Count": initial_rows, "Decision": "Preserved raw file unchanged", "Rationale": "The original CSV remains in data/raw."},
            {"Action": "Trim text values", "Count": len(TEXT_COLUMNS), "Decision": "Applied", "Rationale": "Removes accidental surrounding whitespace while retaining categories."},
            {"Action": "Numeric conversion issues", "Count": numeric_conversion_issues, "Decision": "Converted to missing", "Rationale": "Non-numeric values cannot support numerical analysis."},
            {"Action": "Exact duplicate rows removed", "Count": exact_duplicate_rows, "Decision": "Removed", "Rationale": "Fully repeated records would double-count employees."},
            {"Action": "Duplicate EmployeeNumber records removed", "Count": duplicate_employee_ids, "Decision": "Kept first source-order record", "Rationale": "EmployeeNumber must identify one employee."},
            {"Action": "Invalid EmployeeNumber values", "Count": invalid_employee_id, "Decision": "Set invalid values to missing", "Rationale": "Missing IDs are visible for review; records are retained."},
            {"Action": "Invalid salary values", "Count": invalid_salary, "Decision": "Set to missing", "Rationale": "MonthlyIncome must be positive when supplied."},
            {"Action": "Negative tenure values", "Count": negative_tenure, "Decision": "Set to missing", "Rationale": "YearsAtCompany cannot be negative."},
            {"Action": "Invalid Attrition values", "Count": invalid_attrition, "Decision": "Set to missing", "Rationale": "Only Yes and No are valid for the defined KPI."},
            {"Action": "Missing Department values", "Count": missing_department, "Decision": "Mapped to Unknown", "Rationale": "Keeps the employee in headcount and makes the gap visible."},
            {"Action": "Constant columns", "Count": len(CONSTANT_COLUMNS), "Decision": "Retained in cleaned CSV", "Rationale": "Retained for source traceability; they are excluded from derived analysis."},
            {"Action": "Final rows", "Count": len(clean), "Decision": "Produced", "Rationale": "Analysis-ready employee records."},
        ]
    )
    return CleaningResult(data=clean, summary=summary)


def create_data_dictionary(data: pd.DataFrame) -> pd.DataFrame:
    """Build a complete data dictionary from the produced cleaned dataset."""

    records: list[dict[str, Any]] = []
    for column in data.columns:
        if column in SOURCE_COLUMNS:
            role = "Source"
        else:
            role = "Derived"
        allowed = ""
        if column in ALLOWED_CATEGORIES:
            allowed = ", ".join(sorted(ALLOWED_CATEGORIES[column]))
        elif column == "SalaryBand":
            allowed = "Below 3,000; 3,000–5,999; 6,000–9,999; 10,000–14,999; 15,000 and above; Unknown"
        elif column == "TenureGroup":
            allowed = "0–2 years; 3–5 years; 6–10 years; 11–20 years; Above 20 years; Unknown"
        elif column == "AgeGroup":
            allowed = "Under 25; 25–34; 35–44; 45–54; 55 and above; Unknown"
        elif column == "SatisfactionLevel":
            allowed = "Low (1–2); Medium (3); High (4); Unknown"
        elif column == "AttritionFlag":
            allowed = "1 = Yes; 0 = No; blank = unknown"
        records.append(
            {
                "Column": column,
                "Role": role,
                "DataType": str(data[column].dtype),
                "Description": COLUMN_DEFINITIONS.get(column, "Source field retained for traceability."),
                "AllowedValuesOrRule": allowed,
                "MissingValues": int(data[column].isna().sum()),
                "UniqueValues": int(data[column].nunique(dropna=True)),
            }
        )
    return pd.DataFrame(records)
