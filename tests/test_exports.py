"""Tests for generated CSV integrity and analytical pipeline exports."""

from pathlib import Path

import pandas as pd

from src.main import run_analysis


def test_pipeline_exports_required_analytical_csvs(tmp_path: Path) -> None:
    """A data-only run creates readable, nonempty required analytical outputs."""

    paths = run_analysis(output_root=tmp_path, generate_visuals=False)
    required = [
        paths["processed_data"],
        paths["data_dictionary"],
        paths["kpis"],
        paths["quality"],
        tmp_path / "Department_Attrition.csv",
        tmp_path / "Tenure_Attrition.csv",
        tmp_path / "Salary_Band_Attrition.csv",
        tmp_path / "Job_Role_Attrition.csv",
        tmp_path / "Manual_KPI_Verification.csv",
    ]
    assert all(path.exists() and path.stat().st_size > 0 for path in required)
    processed = pd.read_csv(paths["processed_data"])
    assert processed.shape == (1470, 42)
    assert processed["EmployeeNumber"].is_unique
    assert set(processed["AttritionFlag"].unique()) == {0, 1}
