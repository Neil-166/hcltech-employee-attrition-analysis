"""Tests for empty inputs and invalid numerical values."""

import math

import pandas as pd

from src.data_cleaning import clean_data
from src.feature_engineering import engineer_features
from src.kpi_calculation import calculate_kpis


def test_empty_dataset_does_not_crash(raw_data: pd.DataFrame) -> None:
    """An empty but valid-schema dataset returns safe zero/unknown outputs."""

    empty = raw_data.iloc[0:0].copy()
    cleaned = clean_data(empty)
    engineered, _ = engineer_features(cleaned.data)
    kpis = calculate_kpis(engineered).set_index("Metric")["Value"]
    assert len(engineered) == 0
    assert kpis["Total Employees"] == 0
    assert math.isnan(kpis["Attrition Rate"])


def test_negative_tenure_and_invalid_salary_become_unknown(small_raw_data: pd.DataFrame) -> None:
    """Bad numeric values are made missing but their employees remain counted."""

    row = small_raw_data.index[0]
    small_raw_data.loc[row, "YearsAtCompany"] = -1
    small_raw_data.loc[row, "MonthlyIncome"] = 0
    cleaned = clean_data(small_raw_data)
    engineered, _ = engineer_features(cleaned.data)

    assert pd.isna(cleaned.data.loc[row, "YearsAtCompany"])
    assert pd.isna(cleaned.data.loc[row, "MonthlyIncome"])
    assert engineered.loc[row, "TenureGroup"] == "Unknown"
    assert engineered.loc[row, "SalaryBand"] == "Unknown"
    assert len(engineered) == len(small_raw_data)
