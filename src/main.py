"""Command-line entry point for the reproducible attrition analysis pipeline."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .analysis import build_analysis_tables, build_insights, manual_kpi_verification, monthly_income_by_attrition
from .data_cleaning import assess_data_quality, clean_data, create_data_dictionary, load_raw_data
from .feature_engineering import engineer_features
from .kpi_calculation import calculate_kpis, correlation_matrix
from .visualization import generate_charts


def project_root() -> Path:
    """Return the repository root independently of the caller's current directory."""

    return Path(__file__).resolve().parents[1]


def _write_csv(data: pd.DataFrame, path: Path) -> None:
    """Write reproducible UTF-8 CSV output with no index column."""

    path.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(path, index=False, encoding="utf-8")


def run_analysis(
    raw_path: str | Path | None = None,
    output_root: str | Path | None = None,
    *,
    generate_visuals: bool = True,
) -> dict[str, Path]:
    """Run the whole Python analysis layer and return the generated file paths."""

    root = project_root()
    raw = Path(raw_path) if raw_path else root / "data" / "raw" / "IBM_HR_Employee_Attrition.csv"
    outputs = Path(output_root) if output_root else root / "outputs"
    processed = root / "data" / "processed" / "Employee_Attrition_Cleaned.csv"
    dictionary_path = root / "data" / "data_dictionary.csv"
    charts = outputs / "charts"
    outputs.mkdir(parents=True, exist_ok=True)
    charts.mkdir(parents=True, exist_ok=True)

    raw_data = load_raw_data(raw)
    raw_quality = assess_data_quality(raw_data, stage="Raw")
    cleaning_result = clean_data(raw_data)
    engineered, outlier_summary = engineer_features(cleaning_result.data)
    processed_quality = assess_data_quality(engineered, stage="Processed")
    quality = pd.concat([raw_quality, processed_quality], ignore_index=True)
    kpis = calculate_kpis(engineered)
    analysis_tables = build_analysis_tables(engineered)
    income_summary = monthly_income_by_attrition(engineered)
    correlations = correlation_matrix(engineered)
    insights = build_insights(kpis, analysis_tables)
    verification = manual_kpi_verification(kpis, analysis_tables)
    data_dictionary = create_data_dictionary(engineered)

    _write_csv(engineered, processed)
    _write_csv(data_dictionary, dictionary_path)
    _write_csv(kpis, outputs / "KPI_Summary.csv")
    _write_csv(analysis_tables["Department"], outputs / "Department_Attrition.csv")
    _write_csv(analysis_tables["Tenure"], outputs / "Tenure_Attrition.csv")
    _write_csv(analysis_tables["Salary Band"], outputs / "Salary_Band_Attrition.csv")
    _write_csv(analysis_tables["Job Role"], outputs / "Job_Role_Attrition.csv")
    _write_csv(analysis_tables["Age Group"], outputs / "Age_Group_Attrition.csv")
    _write_csv(analysis_tables["Gender"], outputs / "Gender_Attrition.csv")
    _write_csv(analysis_tables["Overtime"], outputs / "Overtime_Attrition.csv")
    _write_csv(analysis_tables["Job Satisfaction"], outputs / "Job_Satisfaction_Attrition.csv")
    _write_csv(analysis_tables["Work-Life Balance"], outputs / "Work_Life_Balance_Attrition.csv")
    _write_csv(analysis_tables["Business Travel"], outputs / "Business_Travel_Attrition.csv")
    _write_csv(analysis_tables["Distance From Home"], outputs / "Distance_From_Home_Attrition.csv")
    _write_csv(income_summary, outputs / "Monthly_Income_By_Attrition.csv")
    _write_csv(correlations.reset_index().rename(columns={"index": "Variable"}), outputs / "Numerical_Correlation_Matrix.csv")
    _write_csv(quality, outputs / "Data_Quality_Summary.csv")
    _write_csv(cleaning_result.summary, outputs / "Cleaning_Summary.csv")
    _write_csv(outlier_summary, outputs / "Salary_Outlier_Summary.csv")
    _write_csv(insights, outputs / "Insights_Summary.csv")
    _write_csv(verification, outputs / "Manual_KPI_Verification.csv")

    chart_paths: list[Path] = []
    if generate_visuals:
        chart_paths = generate_charts(engineered, analysis_tables, charts)
        _write_csv(
            pd.DataFrame(
                {
                    "Chart": [path.name for path in chart_paths],
                    "Path": [str(path.relative_to(root)) for path in chart_paths],
                    "Resolution": ["300 DPI" for _ in chart_paths],
                }
            ),
            outputs / "Chart_Index.csv",
        )

    manifest = {
        "run_utc": datetime.now(timezone.utc).isoformat(),
        "raw_path": str(raw),
        "raw_rows": int(len(raw_data)),
        "raw_columns": int(raw_data.shape[1]),
        "processed_rows": int(len(engineered)),
        "processed_columns": int(engineered.shape[1]),
        "chart_count": len(chart_paths),
        "overall_attrition_rate": float(kpis.loc[kpis["Metric"] == "Attrition Rate", "Value"].iloc[0]),
    }
    manifest_path = outputs / "analysis_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {
        "processed_data": processed,
        "data_dictionary": dictionary_path,
        "kpis": outputs / "KPI_Summary.csv",
        "quality": outputs / "Data_Quality_Summary.csv",
        "manifest": manifest_path,
        "charts": charts,
    }


def main() -> None:
    """Run the pipeline as ``python -m src.main``."""

    parser = argparse.ArgumentParser(description="Run the IBM HR Attrition analysis pipeline.")
    parser.add_argument("--raw", type=Path, help="Optional raw CSV path.")
    parser.add_argument("--output-root", type=Path, help="Optional output folder.")
    parser.add_argument("--skip-charts", action="store_true", help="Skip chart generation for a faster data-only run.")
    args = parser.parse_args()
    paths = run_analysis(args.raw, args.output_root, generate_visuals=not args.skip_charts)
    print("Analysis complete.")
    for name, path in paths.items():
        print(f"{name}: {path}")


if __name__ == "__main__":
    main()
