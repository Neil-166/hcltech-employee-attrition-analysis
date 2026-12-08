"""Documented feature engineering for attrition analysis."""

from __future__ import annotations

import numpy as np
import pandas as pd


AGE_GROUP_ORDER = ["Under 25", "25–34", "35–44", "45–54", "55 and above", "Unknown"]
SALARY_BAND_ORDER = [
    "Below 3,000",
    "3,000–5,999",
    "6,000–9,999",
    "10,000–14,999",
    "15,000 and above",
    "Unknown",
]
TENURE_GROUP_ORDER = [
    "0–2 years",
    "3–5 years",
    "6–10 years",
    "11–20 years",
    "Above 20 years",
    "Unknown",
]
SATISFACTION_LEVEL_ORDER = ["Low (1–2)", "Medium (3)", "High (4)", "Unknown"]


def categorise_age(age: object) -> str:
    """Return the project-standard age group for a supplied age."""

    if pd.isna(age) or float(age) < 0:
        return "Unknown"
    if age < 25:
        return "Under 25"
    if age <= 34:
        return "25–34"
    if age <= 44:
        return "35–44"
    if age <= 54:
        return "45–54"
    return "55 and above"


def categorise_salary(income: object) -> str:
    """Return the project-standard monthly-income band.

    Boundaries are: below 3,000; 3,000–5,999; 6,000–9,999;
    10,000–14,999; and 15,000 or above.  Missing and non-positive values are
    intentionally shown as Unknown instead of being forced into a low band.
    """

    if pd.isna(income) or float(income) <= 0:
        return "Unknown"
    if income < 3000:
        return "Below 3,000"
    if income < 6000:
        return "3,000–5,999"
    if income < 10000:
        return "6,000–9,999"
    if income < 15000:
        return "10,000–14,999"
    return "15,000 and above"


def categorise_tenure(years: object) -> str:
    """Return the project-standard YearsAtCompany group."""

    if pd.isna(years) or float(years) < 0:
        return "Unknown"
    if years <= 2:
        return "0–2 years"
    if years <= 5:
        return "3–5 years"
    if years <= 10:
        return "6–10 years"
    if years <= 20:
        return "11–20 years"
    return "Above 20 years"


def categorise_satisfaction(score: object) -> str:
    """Group the 1–4 job-satisfaction score into readable levels."""

    if pd.isna(score) or float(score) not in {1, 2, 3, 4}:
        return "Unknown"
    if score <= 2:
        return "Low (1–2)"
    if score == 3:
        return "Medium (3)"
    return "High (4)"


def detect_income_outliers(income: pd.Series) -> tuple[pd.Series, float, float, float, float]:
    """Flag valid monthly incomes outside the standard 1.5×IQR fences.

    The function reports flags rather than filtering records because a high income
    can be a legitimate employee value.
    """

    numeric = pd.to_numeric(income, errors="coerce")
    valid = numeric.where(numeric > 0)
    if valid.dropna().empty:
        return pd.Series(0, index=income.index, dtype="Int64"), np.nan, np.nan, np.nan, np.nan
    q1 = float(valid.quantile(0.25))
    q3 = float(valid.quantile(0.75))
    iqr = q3 - q1
    lower_fence = q1 - 1.5 * iqr
    upper_fence = q3 + 1.5 * iqr
    flags = ((valid < lower_fence) | (valid > upper_fence)).fillna(False).astype("Int64")
    return flags, q1, q3, lower_fence, upper_fence


def engineer_features(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Append project-standard features without changing source fields.

    Returns the enriched table and a small IQR-method table for the data-quality
    report.  Derived columns are deliberately appended in a stable order shared
    with the Oracle and Power BI workstreams.
    """

    engineered = data.copy(deep=True)
    engineered["AttritionFlag"] = engineered["Attrition"].map({"Yes": 1, "No": 0}).astype("Int64")
    # Map directly from the validated label so a nullable AttritionFlag never
    # reaches a NumPy boolean condition with an ambiguous missing value.
    engineered["EmployeeStatus"] = engineered["Attrition"].map(
        {"Yes": "Attrited", "No": "Retained"}
    ).fillna("Unknown")
    engineered["AgeGroup"] = pd.Categorical(
        engineered["Age"].map(categorise_age), categories=AGE_GROUP_ORDER, ordered=True
    )
    engineered["SalaryBand"] = pd.Categorical(
        engineered["MonthlyIncome"].map(categorise_salary), categories=SALARY_BAND_ORDER, ordered=True
    )
    engineered["TenureGroup"] = pd.Categorical(
        engineered["YearsAtCompany"].map(categorise_tenure), categories=TENURE_GROUP_ORDER, ordered=True
    )
    engineered["SatisfactionLevel"] = pd.Categorical(
        engineered["JobSatisfaction"].map(categorise_satisfaction),
        categories=SATISFACTION_LEVEL_ORDER,
        ordered=True,
    )
    flags, q1, q3, lower_fence, upper_fence = detect_income_outliers(engineered["MonthlyIncome"])
    engineered["MonthlyIncomeOutlier"] = flags
    outlier_summary = pd.DataFrame(
        [
            {"Metric": "MonthlyIncome Q1", "Value": q1},
            {"Metric": "MonthlyIncome Q3", "Value": q3},
            {"Metric": "MonthlyIncome IQR", "Value": q3 - q1 if pd.notna(q1) and pd.notna(q3) else np.nan},
            {"Metric": "Lower IQR fence", "Value": lower_fence},
            {"Metric": "Upper IQR fence", "Value": upper_fence},
            {"Metric": "Flagged salary outliers", "Value": int(flags.sum())},
            {"Metric": "Policy", "Value": "Flagged values are retained; valid unusual salaries are not removed."},
        ]
    )
    return engineered, outlier_summary
