"""KPI and group-level attrition calculations with safe denominators."""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd


def safe_percentage(numerator: float | int, denominator: float | int) -> float:
    """Return a percentage or NaN when no denominator exists."""

    if denominator is None or pd.isna(denominator) or denominator == 0:
        return float("nan")
    return float(numerator) / float(denominator) * 100


def calculate_kpis(data: pd.DataFrame) -> pd.DataFrame:
    """Calculate project KPIs from the supplied processed employee records."""

    total = int(len(data))
    attrition = pd.to_numeric(data.get("AttritionFlag", pd.Series(dtype="Int64")), errors="coerce")
    attrited = int(attrition.eq(1).sum())
    retained = int(attrition.eq(0).sum())
    overtime = data.loc[data.get("OverTime", pd.Series(dtype="string")).eq("Yes")]
    overtime_attrited = int(pd.to_numeric(overtime.get("AttritionFlag", pd.Series(dtype="Int64")), errors="coerce").eq(1).sum())
    rows = [
        ("Total Employees", total, "employees", "Count of processed employee records."),
        ("Attrited Employees", attrited, "employees", "Employees with AttritionFlag = 1."),
        ("Retained Employees", retained, "employees", "Employees with AttritionFlag = 0."),
        ("Attrition Rate", safe_percentage(attrited, total), "%", "Attrited Employees ÷ Total Employees × 100."),
        ("Retention Rate", safe_percentage(retained, total), "%", "Retained Employees ÷ Total Employees × 100."),
        ("Average Age", data.get("Age", pd.Series(dtype="float")).mean(), "years", "Mean employee age, excluding missing values."),
        ("Average Monthly Income", data.get("MonthlyIncome", pd.Series(dtype="float")).mean(), "source units", "Mean valid MonthlyIncome; source currency is undocumented."),
        ("Average Tenure", data.get("YearsAtCompany", pd.Series(dtype="float")).mean(), "years", "Mean YearsAtCompany, excluding missing values."),
        ("Average Job Satisfaction", data.get("JobSatisfaction", pd.Series(dtype="float")).mean(), "score (1–4)", "Mean JobSatisfaction score, excluding missing values."),
        ("Overtime Employee Attrition Rate", safe_percentage(overtime_attrited, len(overtime)), "%", "Attrited overtime employees ÷ overtime employees × 100."),
    ]
    return pd.DataFrame(rows, columns=["Metric", "Value", "Unit", "Definition"])


def calculate_group_attrition(
    data: pd.DataFrame,
    group_column: str,
    category_order: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Calculate employee counts and attrition rates for every group.

    The group denominator is its own employee count, not the whole dataset.  A
    small-group marker makes percentages based on fewer than five employees easy
    to identify without suppressing them.
    """

    if group_column not in data.columns:
        raise KeyError(f"{group_column!r} is not present in the dataset.")
    frame = data[[group_column, "AttritionFlag"]].copy()
    frame[group_column] = frame[group_column].astype("string").fillna("Unknown")
    grouped = frame.groupby(group_column, dropna=False, observed=False)["AttritionFlag"].agg(
        TotalEmployees="size",
        AttritedEmployees=lambda values: int(values.eq(1).sum()),
        RetainedEmployees=lambda values: int(values.eq(0).sum()),
    )
    result = grouped.reset_index().rename(columns={group_column: "Group"})
    result["AttritionRate"] = result.apply(
        lambda row: safe_percentage(row["AttritedEmployees"], row["TotalEmployees"]), axis=1
    )
    result["SmallGroupFlag"] = result["TotalEmployees"].lt(5)
    if category_order is not None:
        ordering = {label: index for index, label in enumerate(category_order)}
        result["_sort_order"] = result["Group"].map(ordering).fillna(len(ordering) + 1)
        result = result.sort_values(["_sort_order", "Group"], kind="stable").drop(columns="_sort_order")
    else:
        result = result.sort_values("AttritionRate", ascending=False, kind="stable")
    return result.reset_index(drop=True)


def correlation_matrix(data: pd.DataFrame) -> pd.DataFrame:
    """Return numerical correlations including the derived attrition indicator."""

    numeric = data.select_dtypes(include=["number"]).copy()
    if "AttritionFlag" in data and "AttritionFlag" not in numeric:
        numeric["AttritionFlag"] = pd.to_numeric(data["AttritionFlag"], errors="coerce")
    return numeric.corr(numeric_only=True)
