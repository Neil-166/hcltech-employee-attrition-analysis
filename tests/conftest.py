"""Shared fixtures for the attrition analysis test suite."""

from pathlib import Path

import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def raw_data() -> pd.DataFrame:
    """Load the preserved source sample for integration-style tests."""

    return pd.read_csv(ROOT / "data" / "raw" / "IBM_HR_Employee_Attrition.csv", encoding="utf-8-sig")


@pytest.fixture()
def small_raw_data(raw_data: pd.DataFrame) -> pd.DataFrame:
    """Return a compact valid fixture that can be safely mutated by each test."""

    return raw_data.head(6).copy(deep=True)
