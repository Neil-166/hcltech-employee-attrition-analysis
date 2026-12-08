"""Exploratory analysis tables, manual checks, and evidence-based insights."""

from __future__ import annotations

from typing import Any

import pandas as pd

from .feature_engineering import AGE_GROUP_ORDER, SALARY_BAND_ORDER, TENURE_GROUP_ORDER
from .kpi_calculation import calculate_group_attrition


def _scoped_distance_band(distance: object) -> str:
    """Create readable DistanceFromHome bands for the EDA table only."""

    if pd.isna(distance) or float(distance) < 0:
        return "Unknown"
    if distance <= 5:
        return "0–5"
    if distance <= 10:
        return "6–10"
    if distance <= 20:
        return "11–20"
    return "21 and above"


def build_analysis_tables(data: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Calculate all requested EDA group tables from one processed dataset."""

    distance_data = data.copy()
    distance_data["DistanceBand"] = distance_data["DistanceFromHome"].map(_scoped_distance_band)
    return {
        "Department": calculate_group_attrition(data, "Department"),
        "Tenure": calculate_group_attrition(data, "TenureGroup", TENURE_GROUP_ORDER),
        "Salary Band": calculate_group_attrition(data, "SalaryBand", SALARY_BAND_ORDER),
        "Age Group": calculate_group_attrition(data, "AgeGroup", AGE_GROUP_ORDER),
        "Gender": calculate_group_attrition(data, "Gender", ["Female", "Male", "Unknown"]),
        "Job Role": calculate_group_attrition(data, "JobRole"),
        "Overtime": calculate_group_attrition(data, "OverTime", ["Yes", "No", "Unknown"]),
        "Job Satisfaction": calculate_group_attrition(data, "JobSatisfaction", ["1", "2", "3", "4", "Unknown"]),
        "Work-Life Balance": calculate_group_attrition(data, "WorkLifeBalance", ["1", "2", "3", "4", "Unknown"]),
        "Business Travel": calculate_group_attrition(
            data, "BusinessTravel", ["Non-Travel", "Travel_Rarely", "Travel_Frequently", "Unknown"]
        ),
        "Distance From Home": calculate_group_attrition(
            distance_data, "DistanceBand", ["0–5", "6–10", "11–20", "21 and above", "Unknown"]
        ),
    }


def monthly_income_by_attrition(data: pd.DataFrame) -> pd.DataFrame:
    """Create income summaries for the distribution and box-plot interpretation."""

    summary = (
        data.groupby("EmployeeStatus", dropna=False, observed=False)["MonthlyIncome"]
        .agg(EmployeeCount="size", Mean="mean", Median="median", Minimum="min", Maximum="max")
        .reset_index()
    )
    return summary.sort_values("EmployeeStatus", kind="stable").reset_index(drop=True)


def _eligible_highest(table: pd.DataFrame) -> pd.Series:
    """Choose a reliable leading group, excluding unknown and tiny groups when possible."""

    eligible = table.loc[(table["Group"] != "Unknown") & (table["TotalEmployees"] >= 5)]
    if eligible.empty:
        eligible = table.loc[table["Group"] != "Unknown"]
    if eligible.empty:
        eligible = table
    return eligible.sort_values(["AttritionRate", "TotalEmployees"], ascending=[False, False], kind="stable").iloc[0]


def _format_group_evidence(row: pd.Series) -> str:
    """Format count-plus-rate evidence consistently for a narrative insight."""

    return (
        f"{row['Group']}: {int(row['AttritedEmployees'])} attrited out of "
        f"{int(row['TotalEmployees'])} employees ({row['AttritionRate']:.2f}%)."
    )


def build_insights(
    kpis: pd.DataFrame, analysis_tables: dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """Produce conservative, chart-linked insights from calculated group tables.

    Every insight describes an observed association in a fictional, undated
    snapshot.  The function intentionally avoids claims of causation.
    """

    kpi_values = kpis.set_index("Metric")["Value"]
    overtime = analysis_tables["Overtime"]
    overtime_yes = overtime.loc[overtime["Group"] == "Yes"].iloc[0]
    overtime_no = overtime.loc[overtime["Group"] == "No"].iloc[0]
    department = _eligible_highest(analysis_tables["Department"])
    tenure = _eligible_highest(analysis_tables["Tenure"])
    role = _eligible_highest(analysis_tables["Job Role"])
    salary = _eligible_highest(analysis_tables["Salary Band"])
    travel = _eligible_highest(analysis_tables["Business Travel"])

    common_limitation = (
        "The fictional dataset is an undated cross-sectional sample. Associations do not establish causation."
    )
    records: list[dict[str, Any]] = [
        {
            "InsightID": "I-01",
            "Observation": "Overall attrition is a minority outcome in the analysed sample.",
            "Evidence": (
                f"{int(kpi_values['Attrited Employees'])} of {int(kpi_values['Total Employees'])} employees "
                f"are marked as attrited ({kpi_values['Attrition Rate']:.2f}%)."
            ),
            "SupportingChart": "01_attrition_donut.png",
            "BusinessInterpretation": "The headline rate should be interpreted alongside segment sizes before prioritising interventions.",
            "RecommendedHRAction": "Review segment-level evidence and validate it against local HR context before acting.",
            "Limitation": common_limitation,
        },
        {
            "InsightID": "I-02",
            "Observation": "Employees marked as working overtime have a different attrition rate from those not marked for overtime.",
            "Evidence": f"{_format_group_evidence(overtime_yes)} {_format_group_evidence(overtime_no)}",
            "SupportingChart": "07_overtime_attrition.png",
            "BusinessInterpretation": "Overtime is a useful segment for further workload and scheduling review, not proof of a cause.",
            "RecommendedHRAction": "Review workload planning, overtime approval, and recovery-time practices with affected teams.",
            "Limitation": common_limitation,
        },
        {
            "InsightID": "I-03",
            "Observation": "One department has the highest observed attrition rate among non-tiny department groups.",
            "Evidence": _format_group_evidence(department),
            "SupportingChart": "02_department_attrition.png",
            "BusinessInterpretation": "Department-level comparison can focus discovery conversations where the observed rate is highest.",
            "RecommendedHRAction": "Run a department-specific listening and retention review while protecting confidentiality.",
            "Limitation": common_limitation,
        },
        {
            "InsightID": "I-04",
            "Observation": "A tenure group has the highest observed attrition rate among interpretable tenure groups.",
            "Evidence": _format_group_evidence(tenure),
            "SupportingChart": "03_tenure_attrition.png",
            "BusinessInterpretation": "Tenure cohorts can guide onboarding, development, and career-conversation reviews.",
            "RecommendedHRAction": "Assess early- and mid-tenure support milestones using qualitative feedback as well as this aggregate evidence.",
            "Limitation": common_limitation,
        },
        {
            "InsightID": "I-05",
            "Observation": "A job role has the highest observed attrition rate among roles with at least five employees.",
            "Evidence": _format_group_evidence(role),
            "SupportingChart": "06_job_role_attrition.png",
            "BusinessInterpretation": "Role-specific conditions may warrant follow-up, but rate differences need contextual verification.",
            "RecommendedHRAction": "Review role design, progression paths, staffing levels, and voluntary feedback for this role.",
            "Limitation": common_limitation,
        },
        {
            "InsightID": "I-06",
            "Observation": "A monthly-income band has the highest observed attrition rate among interpretable salary groups.",
            "Evidence": _format_group_evidence(salary),
            "SupportingChart": "04_salary_band_attrition.png",
            "BusinessInterpretation": "Income bands are descriptive source units, not a causal explanation or a currency-adjusted compensation benchmark.",
            "RecommendedHRAction": "Review compensation fairness and total-reward context using local market and job-level information.",
            "Limitation": common_limitation,
        },
        {
            "InsightID": "I-07",
            "Observation": "A business-travel category has the highest observed attrition rate among interpretable travel groups.",
            "Evidence": _format_group_evidence(travel),
            "SupportingChart": "13_business_travel_attrition.png",
            "BusinessInterpretation": "Travel patterns may signal a useful focus area for wellbeing and flexibility discussions.",
            "RecommendedHRAction": "Review travel expectations, recovery time, and flexibility options with the relevant employee groups.",
            "Limitation": common_limitation,
        },
    ]
    return pd.DataFrame(records)


def manual_kpi_verification(
    kpis: pd.DataFrame, analysis_tables: dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """Show arithmetic evidence for the overall and required subgroup checks."""

    kpi_values = kpis.set_index("Metric")["Value"]
    checks = [("Overall", None)]
    checks.extend(
        [
            ("Department", _eligible_highest(analysis_tables["Department"])),
            ("Tenure group", _eligible_highest(analysis_tables["Tenure"])),
            ("Salary band", _eligible_highest(analysis_tables["Salary Band"])),
        ]
    )
    records: list[dict[str, Any]] = []
    for scope, row in checks:
        if row is None:
            numerator = int(kpi_values["Attrited Employees"])
            denominator = int(kpi_values["Total Employees"])
            group = "All employees"
        else:
            numerator = int(row["AttritedEmployees"])
            denominator = int(row["TotalEmployees"])
            group = str(row["Group"])
        rate = (numerator / denominator * 100) if denominator else float("nan")
        records.append(
            {
                "Scope": scope,
                "Group": group,
                "AttritedEmployees": numerator,
                "TotalEmployees": denominator,
                "Arithmetic": f"{numerator} ÷ {denominator} × 100",
                "CalculatedAttritionRate": rate,
            }
        )
    return pd.DataFrame(records)
