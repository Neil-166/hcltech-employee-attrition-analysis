"""Tests for required engineered fields and boundary definitions."""

import numpy as np
import pandas as pd

from src.data_cleaning import clean_data
from src.feature_engineering import (
    categorise_age,
    categorise_salary,
    categorise_tenure,
    detect_income_outliers,
    engineer_features,
)


def test_salary_band_boundary_conditions() -> None:
    """Project salary bands use documented lower-inclusive boundaries."""

    cases = {
        1: "Below 3,000",
        2999: "Below 3,000",
        3000: "3,000–5,999",
        5999: "3,000–5,999",
        6000: "6,000–9,999",
        9999: "6,000–9,999",
        10000: "10,000–14,999",
        14999: "10,000–14,999",
        15000: "15,000 and above",
    }
    assert {value: categorise_salary(value) for value in cases} == cases
    assert categorise_salary(0) == "Unknown"
    assert categorise_salary(np.nan) == "Unknown"


def test_tenure_group_boundary_conditions() -> None:
    """Project tenure groups follow the documented inclusive upper bounds."""

    cases = {
        0: "0–2 years",
        2: "0–2 years",
        3: "3–5 years",
        5: "3–5 years",
        6: "6–10 years",
        10: "6–10 years",
        11: "11–20 years",
        20: "11–20 years",
        21: "Above 20 years",
    }
    assert {value: categorise_tenure(value) for value in cases} == cases
    assert categorise_tenure(-1) == "Unknown"
    assert categorise_tenure(np.nan) == "Unknown"


def test_age_group_boundaries() -> None:
    """Age groups are transparent at their published boundaries."""

    assert categorise_age(24) == "Under 25"
    assert categorise_age(25) == "25–34"
    assert categorise_age(35) == "35–44"
    assert categorise_age(45) == "45–54"
    assert categorise_age(55) == "55 and above"


def test_iqr_outlier_rule_is_correct_and_does_not_remove_record(small_raw_data: pd.DataFrame) -> None:
    """TC-02: a valid high salary is flagged, retained, and auditable."""

    flags, q1, q3, lower, upper = detect_income_outliers(pd.Series([1, 2, 3, 4, 100]))
    assert q1 == 2
    assert q3 == 4
    assert lower == -1
    assert upper == 7
    assert flags.tolist() == [0, 0, 0, 0, 1]

    small_raw_data.loc[small_raw_data.index[0], "MonthlyIncome"] = 1_000_000
    cleaned = clean_data(small_raw_data)
    engineered, _ = engineer_features(cleaned.data)
    assert len(engineered) == len(small_raw_data)
    assert engineered.loc[small_raw_data.index[0], "MonthlyIncome"] == 1_000_000
    assert engineered.loc[small_raw_data.index[0], "MonthlyIncomeOutlier"] == 1


def test_required_derived_column_order_is_stable(small_raw_data: pd.DataFrame) -> None:
    """CSV and SQL Loader can rely on the published derived-field order."""

    cleaned = clean_data(small_raw_data)
    engineered, _ = engineer_features(cleaned.data)
    assert list(engineered.columns[-7:]) == [
        "AttritionFlag",
        "EmployeeStatus",
        "AgeGroup",
        "SalaryBand",
        "TenureGroup",
        "SatisfactionLevel",
        "MonthlyIncomeOutlier",
    ]
