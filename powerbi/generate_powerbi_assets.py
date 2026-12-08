"""Export Power BI-ready CSVs and a data-driven dashboard design preview.

This utility does not create a PBIX file. It takes the verified cleaned dataset
and produces convenient import tables plus a clearly labelled static preview for
the dashboard setup guide.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "Employee_Attrition_Cleaned.csv"
EXPORT_DIR = Path(__file__).resolve().parent / "data"
PREVIEW_PATH = Path(__file__).resolve().parent / "Dashboard_Design_Preview.png"
PREVIEW_PDF_PATH = Path(__file__).resolve().parent / "Dashboard_Design_Preview.pdf"
PREVIEW_DATA_PATH = Path(__file__).resolve().parent / "Dashboard_Preview_Data.csv"

NAVY = "#0F172A"
BLUE = "#2563EB"
TEAL = "#0D9488"
SLATE = "#F8FAFC"
TEXT = "#1E293B"
MUTED = "#64748B"
ORANGE = "#EA580C"
GREEN = "#16A34A"
BORDER = "#E2E8F0"

REQUIRED_COLUMNS = {
    "EmployeeNumber",
    "Attrition",
    "AttritionFlag",
    "Department",
    "JobRole",
    "Gender",
    "AgeGroup",
    "MonthlyIncome",
    "SalaryBand",
    "TenureGroup",
    "OverTime",
    "YearsAtCompany",
    "JobSatisfaction",
    "WorkLifeBalance",
    "EmployeeStatus",
    "MonthlyIncomeOutlier",
}


def _require_columns(frame: pd.DataFrame) -> None:
    """Raise a readable error when the canonical cleaned CSV is incomplete."""
    missing = sorted(REQUIRED_COLUMNS.difference(frame.columns))
    if missing:
        raise ValueError(
            "The cleaned dataset is missing required Power BI columns: "
            + ", ".join(missing)
        )


def _safe_rate(numerator: float, denominator: float) -> float:
    """Return a percentage safely, matching DAX DIVIDE-style zero handling."""
    return 0.0 if denominator == 0 else 100.0 * numerator / denominator


def export_powerbi_tables(frame: pd.DataFrame) -> None:
    """Write fact and dimension CSVs that can be imported directly into Power BI."""
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    fact = frame.copy()
    fact["Department"] = fact["Department"].fillna("Unknown").astype(str).str.strip()
    fact.loc[fact["Department"].eq(""), "Department"] = "Unknown"
    fact["JobRole"] = fact["JobRole"].fillna("Unknown").astype(str).str.strip()
    fact.loc[fact["JobRole"].eq(""), "JobRole"] = "Unknown"
    fact["DepartmentKey"] = fact["Department"]
    # Job roles are shared across departments (for example, Manager), so use a
    # normalized role key rather than a department-role combination. This keeps
    # the export at the same dimensional grain as Oracle dim_job_role.
    fact["JobRoleKey"] = fact["JobRole"]

    department = (
        fact[["DepartmentKey", "Department"]]
        .drop_duplicates()
        .sort_values("Department")
    )
    job_role = fact[["JobRoleKey", "JobRole"]].drop_duplicates().sort_values("JobRole")

    fact.to_csv(EXPORT_DIR / "Employee_Analytics_PowerBI.csv", index=False, encoding="utf-8")
    department.to_csv(EXPORT_DIR / "Dim_Department_PowerBI.csv", index=False, encoding="utf-8")
    job_role.to_csv(EXPORT_DIR / "Dim_Job_Role_PowerBI.csv", index=False, encoding="utf-8")


def _draw_card(ax: plt.Axes, label: str, value: str, accent: str) -> None:
    """Draw one dashboard KPI card on a transparent matplotlib axes."""
    card = FancyBboxPatch(
        (0.02, 0.08),
        0.96,
        0.84,
        boxstyle="round,pad=0.012,rounding_size=0.045",
        linewidth=1.3,
        edgecolor=BORDER,
        facecolor="#FFFFFF",
        transform=ax.transAxes,
    )
    ax.add_patch(card)
    ax.add_patch(
        Rectangle((0.02, 0.08), 0.025, 0.84, transform=ax.transAxes, color=accent, linewidth=0)
    )
    ax.text(0.11, 0.70, label, color=MUTED, fontsize=9, fontweight="bold", transform=ax.transAxes)
    ax.text(0.11, 0.31, value, color=TEXT, fontsize=20, fontweight="bold", transform=ax.transAxes)
    ax.axis("off")


def _style_chart(ax: plt.Axes, title: str) -> None:
    """Apply consistent readable styling to a preview chart."""
    ax.set_facecolor("#FFFFFF")
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(BORDER)
    ax.grid(axis="x", color=BORDER, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title(title, loc="left", color=NAVY, fontsize=11, fontweight="bold", pad=12)
    ax.tick_params(colors=TEXT, labelsize=8)


def create_preview(frame: pd.DataFrame) -> None:
    """Create a data-driven static executive-dashboard design preview."""
    total = int(frame["EmployeeNumber"].nunique())
    attrited = int((frame["AttritionFlag"] == 1).sum())
    retained = total - attrited
    attrition_rate = _safe_rate(attrited, total)
    retention_rate = _safe_rate(retained, total)
    income = pd.to_numeric(frame["MonthlyIncome"], errors="coerce")
    tenure = pd.to_numeric(frame["YearsAtCompany"], errors="coerce")

    department = (
        frame.groupby("Department", dropna=False)
        .agg(TotalEmployees=("EmployeeNumber", "nunique"), AttritedEmployees=("AttritionFlag", "sum"))
        .assign(AttritionRate=lambda x: 100 * x["AttritedEmployees"] / x["TotalEmployees"])
        .sort_values("AttritionRate", ascending=True)
    )
    role = (
        frame.groupby("JobRole", dropna=False)
        .agg(TotalEmployees=("EmployeeNumber", "nunique"), AttritedEmployees=("AttritionFlag", "sum"))
        .assign(AttritionRate=lambda x: 100 * x["AttritedEmployees"] / x["TotalEmployees"])
        .sort_values("AttritionRate", ascending=True)
    )
    age_order = ["Under 25", "25–34", "35–44", "45–54", "55 and above", "Unknown"]
    age = frame.groupby(["AgeGroup", "EmployeeStatus"]).size().unstack(fill_value=0).reindex(age_order, fill_value=0)
    preview_rows = pd.DataFrame(
        [
            {"Metric": "Total Employees", "Value": total, "Unit": "employees"},
            {"Metric": "Attrited Employees", "Value": attrited, "Unit": "employees"},
            {"Metric": "Attrition Rate", "Value": round(attrition_rate, 4), "Unit": "%"},
            {"Metric": "Retention Rate", "Value": round(retention_rate, 4), "Unit": "%"},
            {"Metric": "Average Monthly Income", "Value": round(float(income.mean()), 2), "Unit": "source units"},
            {"Metric": "Average Tenure", "Value": round(float(tenure.mean()), 2), "Unit": "years"},
        ]
    )
    preview_rows.to_csv(PREVIEW_DATA_PATH, index=False, encoding="utf-8")

    fig = plt.figure(figsize=(17, 10), facecolor=SLATE, layout="constrained")
    grid = fig.add_gridspec(nrows=15, ncols=24)
    header_ax = fig.add_subplot(grid[0:2, :])
    header_ax.set_facecolor(NAVY)
    header_ax.text(0.025, 0.62, "Employee Attrition Analysis", color="#FFFFFF", fontsize=25, fontweight="bold", transform=header_ax.transAxes)
    header_ax.text(0.025, 0.26, "Executive HR Overview · Real cleaned IBM HR data", color="#CBD5E1", fontsize=11, transform=header_ax.transAxes)
    header_ax.text(0.975, 0.62, "Department  ▾    Gender  ▾", color="#FFFFFF", fontsize=10, ha="right", transform=header_ax.transAxes)
    header_ax.text(0.975, 0.26, "Static design preview — not a Power BI screenshot", color="#CBD5E1", fontsize=9, ha="right", transform=header_ax.transAxes)
    header_ax.set_xticks([])
    header_ax.set_yticks([])
    for spine in header_ax.spines.values():
        spine.set_visible(False)

    cards = [
        ("Total Employees", f"{total:,}", BLUE),
        ("Attrited Employees", f"{attrited:,}", ORANGE),
        ("Attrition Rate", f"{attrition_rate:.2f}%", ORANGE),
        ("Retention Rate", f"{retention_rate:.2f}%", GREEN),
        ("Average Monthly Income", f"{income.mean():,.0f}", TEAL),
        ("Average Tenure", f"{tenure.mean():.2f} years", BLUE),
    ]
    for index, (label, value, accent) in enumerate(cards):
        _draw_card(fig.add_subplot(grid[2:4, index * 4 : (index + 1) * 4]), label, value, accent)

    donut_ax = fig.add_subplot(grid[5:11, 0:7])
    donut_ax.set_facecolor("#FFFFFF")
    donut_ax.pie(
        [attrited, retained],
        colors=[ORANGE, TEAL],
        startangle=90,
        wedgeprops={"width": 0.42, "edgecolor": "#FFFFFF"},
        autopct=lambda pct: f"{pct:.1f}%",
        textprops={"color": TEXT, "fontsize": 10},
    )
    donut_ax.text(0, 0.07, "Attrition", ha="center", va="center", color=MUTED, fontsize=10)
    donut_ax.text(0, -0.11, f"{attrition_rate:.2f}%", ha="center", va="center", color=NAVY, fontsize=18, fontweight="bold")
    donut_ax.set_title("Employee Attrition Mix", loc="left", color=NAVY, fontsize=11, fontweight="bold", pad=12)
    donut_ax.legend(["Attrited", "Retained"], loc="lower center", bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False, fontsize=9)

    department_ax = fig.add_subplot(grid[5:11, 8:15])
    _style_chart(department_ax, "Attrition Rate by Department")
    department_ax.barh(department.index, department["AttritionRate"], color=[BLUE, TEAL, ORANGE][: len(department)])
    department_ax.set_xlabel("Attrition rate (%)", fontsize=9, color=TEXT)
    department_ax.set_xlim(0, max(35, float(department["AttritionRate"].max()) + 5))
    for row, (name, values) in enumerate(department.iterrows()):
        department_ax.text(values["AttritionRate"] + 0.45, row, f"{values['AttritionRate']:.1f}%  (n={int(values['TotalEmployees'])})", va="center", fontsize=8, color=TEXT)

    role_ax = fig.add_subplot(grid[5:11, 16:24])
    _style_chart(role_ax, "Attrition Rate by Job Role")
    role_ax.barh(role.index, role["AttritionRate"], color=BLUE)
    role_ax.set_xlabel("Attrition rate (%)", fontsize=9, color=TEXT)
    role_ax.set_xlim(0, max(45, float(role["AttritionRate"].max()) + 6))
    for row, (name, values) in enumerate(role.iterrows()):
        role_ax.text(values["AttritionRate"] + 0.5, row, f"{values['AttritionRate']:.1f}%", va="center", fontsize=7.5, color=TEXT)

    age_ax = fig.add_subplot(grid[12:15, 0:15])
    _style_chart(age_ax, "Employee Age Distribution by Status")
    x_values = range(len(age.index))
    retained_values = age.get("Retained", pd.Series(0, index=age.index))
    attrited_values = age.get("Attrited", pd.Series(0, index=age.index))
    age_ax.bar(x_values, retained_values, color=TEAL, label="Retained")
    age_ax.bar(x_values, attrited_values, bottom=retained_values, color=ORANGE, label="Attrited")
    age_ax.set_xticks(list(x_values), age.index, rotation=0)
    age_ax.set_ylabel("Employees", fontsize=9, color=TEXT)
    age_ax.legend(frameon=False, ncol=2, fontsize=8, loc="upper right")

    note_ax = fig.add_subplot(grid[12:15, 16:24])
    note_ax.set_facecolor("#FFFFFF")
    for spine in note_ax.spines.values():
        spine.set_color(BORDER)
    note_ax.text(0.06, 0.79, "Dashboard completion note", color=NAVY, fontsize=11, fontweight="bold", transform=note_ax.transAxes)
    note_ax.text(0.06, 0.53, "Use the supplied DAX, M query, and theme to create the native dashboard in Windows Power BI Desktop.", color=TEXT, fontsize=9, wrap=True, transform=note_ax.transAxes)
    note_ax.text(0.06, 0.23, "Mandatory slicers: Department and Gender. Values shown here are from the verified cleaned CSV.", color=MUTED, fontsize=8.5, wrap=True, transform=note_ax.transAxes)
    note_ax.set_xticks([])
    note_ax.set_yticks([])

    fig.savefig(PREVIEW_PATH, dpi=180, bbox_inches="tight", facecolor=fig.get_facecolor())
    fig.savefig(PREVIEW_PDF_PATH, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def main() -> None:
    """Run the export and preview build against the canonical cleaned CSV."""
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Cleaned dataset not found: {INPUT_PATH}")
    frame = pd.read_csv(INPUT_PATH)
    _require_columns(frame)
    export_powerbi_tables(frame)
    create_preview(frame)
    print(f"Exported Power BI CSVs to {EXPORT_DIR}")
    print(f"Created data-driven preview: {PREVIEW_PATH}")


if __name__ == "__main__":
    main()
