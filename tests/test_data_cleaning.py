"""Tests for conservative cleaning decisions and required edge cases."""

import numpy as np
import pandas as pd

from src.data_cleaning import clean_data
from src.feature_engineering import engineer_features
from src.kpi_calculation import calculate_kpis


def test_missing_tenure_is_detected_retained_and_grouped_unknown(small_raw_data: pd.DataFrame) -> None:
    """TC-01: a missing tenure does not remove the employee or break the KPI."""

    record_index = small_raw_data.index[0]
    small_raw_data.loc[record_index, "YearsAtCompany"] = np.nan
    cleaned = clean_data(small_raw_data)
    engineered, _ = engineer_features(cleaned.data)
    kpis = calculate_kpis(engineered).set_index("Metric")["Value"]

    assert pd.isna(cleaned.data.loc[record_index, "YearsAtCompany"])
    assert engineered.loc[record_index, "TenureGroup"] == "Unknown"
    assert len(engineered) == len(small_raw_data)
    assert kpis["Total Employees"] == len(small_raw_data)


def test_exact_duplicate_row_is_removed(small_raw_data: pd.DataFrame) -> None:
    """Fully duplicate records are removed once to prevent double counting."""

    duplicate_data = pd.concat([small_raw_data, small_raw_data.iloc[[0]]], ignore_index=True)
    result = clean_data(duplicate_data)

    assert len(result.data) == len(small_raw_data)
    summary = result.summary.set_index("Action")
    assert summary.loc["Exact duplicate rows removed", "Count"] == 1


def test_repeated_employee_id_keeps_first_record(small_raw_data: pd.DataFrame) -> None:
    """A non-identical repeated employee ID is resolved deterministically."""

    repeated = small_raw_data.iloc[[0]].copy()
    repeated["Age"] = repeated["Age"] + 1
    duplicate_id_data = pd.concat([small_raw_data, repeated], ignore_index=True)
    result = clean_data(duplicate_id_data)

    assert len(result.data) == len(small_raw_data)
    summary = result.summary.set_index("Action")
    assert summary.loc["Duplicate EmployeeNumber records removed", "Count"] == 1


def test_blank_department_is_explicitly_unknown(small_raw_data: pd.DataFrame) -> None:
    """Missing department does not cause an employee to disappear from analysis."""

    small_raw_data.loc[small_raw_data.index[0], "Department"] = "  "
    result = clean_data(small_raw_data)

    assert result.data.loc[small_raw_data.index[0], "Department"] == "Unknown"
    assert len(result.data) == len(small_raw_data)


def test_invalid_attrition_is_not_coerced_to_a_real_status(small_raw_data: pd.DataFrame) -> None:
    """Invalid labels remain missing instead of inflating either KPI numerator."""

    small_raw_data.loc[small_raw_data.index[0], "Attrition"] = "Maybe"
    result = clean_data(small_raw_data)
    engineered, _ = engineer_features(result.data)

    assert pd.isna(result.data.loc[small_raw_data.index[0], "Attrition"])
    assert pd.isna(engineered.loc[small_raw_data.index[0], "AttritionFlag"])
