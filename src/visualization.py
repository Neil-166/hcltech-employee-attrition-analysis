"""Consistent, 300-DPI charts for the attrition analysis."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from .kpi_calculation import correlation_matrix


NAVY = "#0F172A"
BLUE = "#2563EB"
TEAL = "#0D9488"
ORANGE = "#EA580C"
SLATE = "#1E293B"
BACKGROUND = "#F8FAFC"
LIGHT_GRID = "#CBD5E1"


def configure_style() -> None:
    """Set a readable project-wide Matplotlib and Seaborn theme."""

    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update(
        {
            "figure.facecolor": BACKGROUND,
            "axes.facecolor": BACKGROUND,
            "axes.edgecolor": "#94A3B8",
            "axes.labelcolor": SLATE,
            "text.color": NAVY,
            "xtick.color": SLATE,
            "ytick.color": SLATE,
            "font.size": 10,
            "axes.titleweight": "bold",
        }
    )


def _save(fig: plt.Figure, output_dir: Path, filename: str) -> Path:
    """Save and close one chart using the required 300-DPI output quality."""

    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    fig.savefig(path, dpi=300, bbox_inches="tight", facecolor=BACKGROUND)
    plt.close(fig)
    return path


def _annotate_rates(ax: plt.Axes, table: pd.DataFrame, horizontal: bool = False) -> None:
    """Show both count and attrition-rate context on each rate bar."""

    for index, row in table.reset_index(drop=True).iterrows():
        label = f"{row['AttritionRate']:.1f}% (n={int(row['TotalEmployees'])})"
        if horizontal:
            ax.text(float(row["AttritionRate"]) + 0.3, index, label, va="center", fontsize=8, color=SLATE)
        else:
            ax.text(index, float(row["AttritionRate"]) + 0.6, label, ha="center", va="bottom", fontsize=8, color=SLATE)


def _rate_bar(
    table: pd.DataFrame,
    title: str,
    filename: str,
    output_dir: Path,
    *,
    horizontal: bool = False,
    rotate_labels: int = 0,
) -> Path:
    """Draw an attrition-rate bar chart with group-size annotations."""

    plot = table.copy()
    fig, ax = plt.subplots(figsize=(11, 6.2))
    if horizontal:
        sns.barplot(data=plot, y="Group", x="AttritionRate", color=BLUE, ax=ax)
        ax.set_xlabel("Attrition rate (%)")
        ax.set_ylabel("")
        ax.set_xlim(0, max(5, float(plot["AttritionRate"].max()) * 1.25))
    else:
        sns.barplot(data=plot, x="Group", y="AttritionRate", color=BLUE, ax=ax)
        ax.set_xlabel("")
        ax.set_ylabel("Attrition rate (%)")
        ax.set_ylim(0, max(5, float(plot["AttritionRate"].max()) * 1.25))
        ax.tick_params(axis="x", rotation=rotate_labels)
    _annotate_rates(ax, plot, horizontal=horizontal)
    ax.set_title(title, pad=14)
    ax.grid(axis="y" if not horizontal else "x", color=LIGHT_GRID, linewidth=0.7)
    ax.grid(axis="x" if not horizontal else "y", visible=False)
    return _save(fig, output_dir, filename)


def generate_charts(data: pd.DataFrame, tables: dict[str, pd.DataFrame], output_dir: str | Path) -> list[Path]:
    """Generate the required 12 charts plus focused supporting charts."""

    configure_style()
    output = Path(output_dir)
    paths: list[Path] = []

    # 1: attrition composition donut
    counts = data["EmployeeStatus"].value_counts().reindex(["Retained", "Attrited"], fill_value=0)
    fig, ax = plt.subplots(figsize=(7.5, 6.2))
    wedges, _ = ax.pie(
        counts.values,
        colors=[TEAL, ORANGE],
        startangle=90,
        wedgeprops={"width": 0.45, "edgecolor": BACKGROUND},
    )
    total = int(counts.sum())
    ax.text(0, 0.08, f"{total:,}", ha="center", va="center", fontsize=22, fontweight="bold", color=NAVY)
    ax.text(0, -0.12, "employees", ha="center", va="center", fontsize=10, color=SLATE)
    labels = [f"{status}: {int(value):,} ({value / total * 100:.1f}%)" for status, value in counts.items()]
    ax.legend(wedges, labels, loc="lower center", bbox_to_anchor=(0.5, -0.18), frameon=False)
    ax.set_title("Employee attrition composition", pad=14)
    paths.append(_save(fig, output, "01_attrition_donut.png"))

    paths.append(_rate_bar(tables["Department"], "Attrition rate by department", "02_department_attrition.png", output, rotate_labels=15))
    paths.append(_rate_bar(tables["Tenure"], "Attrition rate by tenure group", "03_tenure_attrition.png", output, rotate_labels=15))
    paths.append(_rate_bar(tables["Salary Band"], "Attrition rate by monthly-income band", "04_salary_band_attrition.png", output, rotate_labels=15))
    paths.append(_rate_bar(tables["Age Group"], "Attrition rate by age group", "05_age_group_attrition.png", output, rotate_labels=15))
    role_table = tables["Job Role"].sort_values("AttritionRate", ascending=True)
    paths.append(_rate_bar(role_table, "Attrition rate by job role", "06_job_role_attrition.png", output, horizontal=True))
    paths.append(_rate_bar(tables["Overtime"], "Attrition rate by overtime status", "07_overtime_attrition.png", output))
    paths.append(_rate_bar(tables["Job Satisfaction"], "Attrition rate by job-satisfaction score", "08_job_satisfaction_attrition.png", output))
    paths.append(_rate_bar(tables["Work-Life Balance"], "Attrition rate by work-life-balance score", "09_work_life_balance_attrition.png", output))

    # 10: income distribution
    fig, ax = plt.subplots(figsize=(10, 6.2))
    sns.histplot(
        data=data,
        x="MonthlyIncome",
        hue="EmployeeStatus",
        hue_order=["Retained", "Attrited"],
        bins=30,
        multiple="layer",
        stat="count",
        common_norm=False,
        palette={"Retained": TEAL, "Attrited": ORANGE},
        alpha=0.55,
        ax=ax,
    )
    ax.set_title("Monthly-income distribution by employee status", pad=14)
    ax.set_xlabel("Monthly income (source units; currency not documented)")
    ax.set_ylabel("Employees")
    paths.append(_save(fig, output, "10_monthly_income_distribution.png"))

    # 11: income box plot
    fig, ax = plt.subplots(figsize=(8.5, 6.2))
    sns.boxplot(
        data=data,
        x="EmployeeStatus",
        y="MonthlyIncome",
        order=["Retained", "Attrited"],
        hue="EmployeeStatus",
        palette={"Retained": TEAL, "Attrited": ORANGE},
        legend=False,
        ax=ax,
    )
    ax.set_title("Monthly income by employee status", pad=14)
    ax.set_xlabel("")
    ax.set_ylabel("Monthly income (source units; currency not documented)")
    paths.append(_save(fig, output, "11_income_by_attrition_boxplot.png"))

    # 12: correlation heatmap
    corr = correlation_matrix(data)
    fig, ax = plt.subplots(figsize=(14, 11))
    sns.heatmap(corr, cmap="vlag", center=0, square=False, linewidths=0.15, cbar_kws={"label": "Pearson correlation"}, ax=ax)
    ax.set_title("Numerical feature correlation heatmap", pad=14)
    paths.append(_save(fig, output, "12_correlation_heatmap.png"))

    paths.append(_rate_bar(tables["Business Travel"], "Attrition rate by business-travel category", "13_business_travel_attrition.png", output, rotate_labels=15))
    paths.append(_rate_bar(tables["Gender"], "Attrition rate by gender", "14_gender_attrition.png", output))
    paths.append(_rate_bar(tables["Distance From Home"], "Attrition rate by distance-from-home band", "15_distance_from_home_attrition.png", output, rotate_labels=15))
    return paths
