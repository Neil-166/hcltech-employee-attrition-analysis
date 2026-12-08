"""Tests for KPI mathematics and required single-employee group scenarios."""

import math

import pandas as pd

from src.kpi_calculation import calculate_group_attrition, calculate_kpis, safe_percentage


def _test_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "AttritionFlag": pd.Series([1, 0, 0, 1], dtype="Int64"),
            "Age": [25, 35, 45, 55],
            "MonthlyIncome": [3000, 6000, 9000, 12000],
            "YearsAtCompany": [1, 3, 6, 11],
            "JobSatisfaction": [1, 2, 3, 4],
            "OverTime": ["Yes", "No", "Yes", "Yes"],
            "Department": ["A", "A", "B", "C"],
        }
    )


def test_kpis_are_calculated_from_rows() -> None:
    """KPI values match hand-checkable input data and do not rely on constants."""

    kpis = calculate_kpis(_test_frame()).set_index("Metric")["Value"]
    assert kpis["Total Employees"] == 4
    assert kpis["Attrited Employees"] == 2
    assert kpis["Retained Employees"] == 2
    assert kpis["Attrition Rate"] == 50
    assert kpis["Retention Rate"] == 50
    assert kpis["Overtime Employee Attrition Rate"] == 2 / 3 * 100


def test_safe_percentage_handles_zero_denominator() -> None:
    """A zero denominator stays unavailable rather than producing an error."""

    assert math.isnan(safe_percentage(0, 0))


def test_single_employee_department_rates_are_valid() -> None:
    """TC-03: single-employee departments yield exact 100% and 0% rates."""

    table = calculate_group_attrition(_test_frame(), "Department").set_index("Group")
    assert table.loc["C", "TotalEmployees"] == 1
    assert table.loc["C", "AttritionRate"] == 100
    assert table.loc["B", "TotalEmployees"] == 1
    assert table.loc["B", "AttritionRate"] == 0
    assert bool(table.loc["C", "SmallGroupFlag"])
