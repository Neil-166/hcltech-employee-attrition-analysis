#!/usr/bin/env python3
"""Build verified project documentation for Employee Attrition Analysis.

The script consumes the analysis workstream's generated CSV files and images.
It deliberately refuses to create result-bearing reports until raw and cleaned
data are present, so the documents cannot silently contain invented metrics.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Iterable

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs"
DEMO_DIR = ROOT / "demo"
OUTPUTS_DIR = ROOT / "outputs"
CHARTS_DIR = OUTPUTS_DIR / "charts"
DIAGRAMS_DIR = DOCS_DIR / "diagrams"
BUILD_DIR = ROOT / ".docbuild"

NAVY = "0F172A"
BLUE = "2563EB"
TEAL = "0D9488"
ORANGE = "EA580C"
SLATE = "F8FAFC"
DARK = "1E293B"
LIGHT_BORDER = "D9E2F0"


def normalize(value: Any) -> str:
    """Normalize labels enough to compare user-authored output headings."""

    return re.sub(r"[^a-z0-9]+", "", str(value).strip().lower())


def pretty_label(value: Any) -> str:
    """Make dataframe headings readable without changing their meaning."""

    return re.sub(r"_+", " ", str(value)).strip().replace("  ", " ").title()


def safe_text(value: Any, fallback: str = "Not available") -> str:
    if value is None:
        return fallback
    if isinstance(value, float) and pd.isna(value):
        return fallback
    text = str(value).strip()
    return text if text else fallback


def decimal(value: Any, digits: int = 2) -> str:
    """Format a numeric value conservatively and never guess a currency."""

    try:
        number = float(value)
    except (TypeError, ValueError):
        return safe_text(value)
    if pd.isna(number):
        return "Not available"
    return f"{number:,.{digits}f}"


def rate(value: Any) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return safe_text(value)
    if pd.isna(number):
        return "Not available"
    if 0 <= number <= 1:
        number *= 100
    return f"{number:.2f}%"


def find_column(frame: pd.DataFrame, candidates: Iterable[str]) -> str | None:
    """Find the first dataframe column matching an exact normalized candidate."""

    wanted = {normalize(item) for item in candidates}
    for column in frame.columns:
        if normalize(column) in wanted:
            return str(column)
    return None


def find_column_contains(frame: pd.DataFrame, fragments: Iterable[str]) -> str | None:
    """Find a column whose normalized label contains every supplied fragment."""

    pieces = [normalize(item) for item in fragments]
    for column in frame.columns:
        label = normalize(column)
        if all(piece in label for piece in pieces):
            return str(column)
    return None


def read_csv_if_present(path: Path) -> pd.DataFrame:
    if not path.exists() or not path.is_file():
        return pd.DataFrame()
    try:
        return pd.read_csv(path, low_memory=False)
    except UnicodeDecodeError:
        return pd.read_csv(path, encoding="latin-1", low_memory=False)
    except Exception as exc:  # pragma: no cover - defensive reporting for user data
        print(f"Warning: could not read {path.relative_to(ROOT)}: {exc}", file=sys.stderr)
        return pd.DataFrame()


def first_existing(*paths: Path) -> Path | None:
    return next((path for path in paths if path.exists()), None)


def first_by_glob(directory: Path, patterns: Iterable[str]) -> Path | None:
    for pattern in patterns:
        found = sorted(directory.glob(pattern))
        if found:
            return found[0]
    return None


@dataclass
class Evidence:
    """Verified project inputs used in document construction."""

    raw_path: Path
    cleaned_path: Path
    raw: pd.DataFrame
    cleaned: pd.DataFrame
    kpi: pd.DataFrame = field(default_factory=pd.DataFrame)
    department: pd.DataFrame = field(default_factory=pd.DataFrame)
    tenure: pd.DataFrame = field(default_factory=pd.DataFrame)
    salary: pd.DataFrame = field(default_factory=pd.DataFrame)
    role: pd.DataFrame = field(default_factory=pd.DataFrame)
    quality: pd.DataFrame = field(default_factory=pd.DataFrame)
    manual: pd.DataFrame = field(default_factory=pd.DataFrame)
    tests: pd.DataFrame = field(default_factory=pd.DataFrame)
    insights_frame: pd.DataFrame = field(default_factory=pd.DataFrame)
    dictionary: pd.DataFrame = field(default_factory=pd.DataFrame)
    traceability: pd.DataFrame = field(default_factory=pd.DataFrame)
    data_source_text: str = ""
    chart_paths: list[Path] = field(default_factory=list)
    diagram_paths: dict[str, Path] = field(default_factory=dict)
    sql_files: list[Path] = field(default_factory=list)
    powerbi_files: list[Path] = field(default_factory=list)
    project_status: str = ""
    git_url: str | None = None

    @classmethod
    def load(cls) -> "Evidence":
        raw_path = first_existing(
            ROOT / "data/raw/IBM_HR_Employee_Attrition.csv",
            ROOT / "data/raw/WA_Fn-UseC_-HR-Employee-Attrition.csv",
        )
        cleaned_path = first_existing(
            ROOT / "data/processed/Employee_Attrition_Cleaned.csv",
            ROOT / "data/processed/employee_attrition_cleaned.csv",
        )
        if raw_path is None or cleaned_path is None:
            missing = []
            if raw_path is None:
                missing.append("data/raw/IBM_HR_Employee_Attrition.csv")
            if cleaned_path is None:
                missing.append("data/processed/Employee_Attrition_Cleaned.csv")
            raise FileNotFoundError(
                "Cannot build result-bearing documents until verified data exists: "
                + ", ".join(missing)
            )

        charts = sorted(CHARTS_DIR.glob("*.png")) + sorted(CHARTS_DIR.glob("*.jpg"))
        diagrams: dict[str, Path] = {}
        for label, patterns in {
            "Project architecture": ["Project_Architecture.png", "*Architecture*.png"],
            "ER diagram": ["ER_Diagram.png", "*ER*Diagram*.png"],
            "Star schema": ["Star_Schema.png", "*Star*Schema*.png"],
        }.items():
            selected = first_by_glob(DIAGRAMS_DIR, patterns)
            if selected:
                diagrams[label] = selected

        source_path = ROOT / "data/DATA_SOURCE.md"
        status_path = ROOT / "PROJECT_STATUS.md"
        return cls(
            raw_path=raw_path,
            cleaned_path=cleaned_path,
            raw=read_csv_if_present(raw_path),
            cleaned=read_csv_if_present(cleaned_path),
            kpi=read_csv_if_present(OUTPUTS_DIR / "KPI_Summary.csv"),
            department=read_csv_if_present(OUTPUTS_DIR / "Department_Attrition.csv"),
            tenure=read_csv_if_present(OUTPUTS_DIR / "Tenure_Attrition.csv"),
            salary=read_csv_if_present(OUTPUTS_DIR / "Salary_Band_Attrition.csv"),
            role=read_csv_if_present(OUTPUTS_DIR / "Job_Role_Attrition.csv"),
            quality=read_csv_if_present(OUTPUTS_DIR / "Data_Quality_Summary.csv"),
            manual=read_csv_if_present(OUTPUTS_DIR / "Manual_KPI_Verification.csv"),
            tests=read_csv_if_present(OUTPUTS_DIR / "test_results.csv"),
            insights_frame=read_csv_if_present(OUTPUTS_DIR / "Insights_Summary.csv"),
            dictionary=read_csv_if_present(ROOT / "data/data_dictionary.csv"),
            traceability=read_csv_if_present(OUTPUTS_DIR / "Requirement_Traceability_Matrix.csv"),
            data_source_text=source_path.read_text(encoding="utf-8") if source_path.exists() else "",
            chart_paths=charts,
            diagram_paths=diagrams,
            sql_files=sorted((ROOT / "sql").glob("*.sql")) if (ROOT / "sql").exists() else [],
            powerbi_files=sorted((ROOT / "powerbi").glob("*")) if (ROOT / "powerbi").exists() else [],
            project_status=status_path.read_text(encoding="utf-8") if status_path.exists() else "",
            git_url=discover_git_remote(),
        )

    def computed_metrics(self) -> dict[str, Any]:
        """Calculate standard KPIs from the cleaned rows, then apply output evidence."""

        frame = self.cleaned.copy()
        metrics: dict[str, Any] = {}
        attrition_col = find_column(frame, ["Attrition", "attrition"])
        if attrition_col:
            attrition_values = frame[attrition_col].astype(str).str.strip().str.lower()
            left = attrition_values.isin({"yes", "y", "1", "true", "attrited", "left"})
            total = int(len(frame))
            attrited = int(left.sum())
            retained = total - attrited
            metrics.update(
                {
                    "Total Employees": total,
                    "Attrited Employees": attrited,
                    "Retained Employees": retained,
                    "Attrition Rate": (attrited / total * 100) if total else 0.0,
                    "Retention Rate": (retained / total * 100) if total else 0.0,
                }
            )
        for label, candidates in {
            "Average Age": ["Age"],
            "Average Monthly Income": ["MonthlyIncome", "Monthly Income"],
            "Average Tenure": ["YearsAtCompany", "Years At Company", "Tenure"],
            "Average Job Satisfaction": ["JobSatisfaction", "Job Satisfaction"],
        }.items():
            column = find_column(frame, candidates)
            if column:
                values = pd.to_numeric(frame[column], errors="coerce")
                if values.notna().any():
                    metrics[label] = float(values.mean())

        overtime_col = find_column(frame, ["OverTime", "Overtime", "Over Time"])
        if attrition_col and overtime_col:
            overtime = frame[overtime_col].astype(str).str.strip().str.lower()
            left = frame[attrition_col].astype(str).str.strip().str.lower().isin(
                {"yes", "y", "1", "true", "attrited", "left"}
            )
            subset = overtime.isin({"yes", "y", "1", "true"})
            if int(subset.sum()) > 0:
                metrics["Overtime Employee Attrition Rate"] = float(left[subset].mean() * 100)

        for label, value in parse_kpi_frame(self.kpi).items():
            metrics[label] = value
        return metrics

    def quality_checks(self) -> dict[str, Any]:
        """Return evidence-backed quality metrics without treating outliers as invalid."""

        raw = self.raw.copy()
        clean = self.cleaned.copy()
        employee_col = find_column(raw, ["EmployeeNumber", "Employee Number", "EmployeeID"])
        tenure_col = find_column(raw, ["YearsAtCompany", "Years At Company", "Tenure"])
        salary_col = find_column(raw, ["MonthlyIncome", "Monthly Income"])
        attrition_col = find_column(raw, ["Attrition"])
        values: dict[str, Any] = {
            "Raw rows": int(len(raw)),
            "Raw columns": int(len(raw.columns)),
            "Cleaned rows": int(len(clean)),
            "Cleaned columns": int(len(clean.columns)),
            "Raw missing cells": int(raw.isna().sum().sum()),
            "Cleaned missing cells": int(clean.isna().sum().sum()),
            "Duplicate raw rows": int(raw.duplicated().sum()),
            "Duplicate employee identifiers": int(raw[employee_col].duplicated().sum())
            if employee_col
            else "Not available",
            "Missing tenure": int(raw[tenure_col].isna().sum()) if tenure_col else "Not available",
            "Invalid attrition values": "Not available",
            "Invalid salary values": "Not available",
            "Salary IQR outliers": "Not available",
        }
        if attrition_col:
            allowed = {"yes", "no"}
            normalized_values = raw[attrition_col].dropna().astype(str).str.strip().str.lower()
            values["Invalid attrition values"] = int((~normalized_values.isin(allowed)).sum())
        if salary_col:
            salary_values = pd.to_numeric(raw[salary_col], errors="coerce")
            values["Invalid salary values"] = int((salary_values.isna() | (salary_values <= 0)).sum())
            valid_salary = salary_values.dropna()
            valid_salary = valid_salary[valid_salary > 0]
            if not valid_salary.empty:
                q1 = float(valid_salary.quantile(0.25))
                q3 = float(valid_salary.quantile(0.75))
                iqr = q3 - q1
                lower = q1 - 1.5 * iqr
                upper = q3 + 1.5 * iqr
                values["Salary IQR outliers"] = int(
                    ((valid_salary < lower) | (valid_salary > upper)).sum()
                )
        for label, value in parse_kpi_frame(self.quality).items():
            values[label] = value
        return values

    def group_summary(self, frame: pd.DataFrame) -> list[dict[str, Any]]:
        if frame.empty:
            return []
        return frame.fillna("").to_dict(orient="records")

    def insights(self) -> list[str]:
        """Generate compact factual findings, phrased as associations rather than causes."""

        if not self.insights_frame.empty:
            observation_col = find_column(self.insights_frame, ["Observation"])
            evidence_col = find_column(self.insights_frame, ["Evidence"])
            if observation_col and evidence_col:
                extracted: list[str] = []
                for _, row in self.insights_frame.iterrows():
                    observation = safe_text(row[observation_col], "")
                    support = safe_text(row[evidence_col], "")
                    if observation and support:
                        extracted.append(f"{observation} Evidence: {support}")
                if extracted:
                    return extracted[:5]
        results: list[str] = []
        metrics = self.computed_metrics()
        if "Attrition Rate" in metrics:
            results.append(
                f"The cleaned dataset records an overall attrition rate of {rate(metrics['Attrition Rate'])}."
            )
        for label, frame in (
            ("department", self.department),
            ("tenure group", self.tenure),
            ("salary band", self.salary),
            ("job role", self.role),
        ):
            finding = highest_group_rate(frame)
            if finding:
                group, value, count = finding
                extra = f" across {decimal(count, 0)} employees" if count is not None else ""
                results.append(
                    f"{group} has the highest observed {label} attrition rate at {rate(value)}{extra}."
                )
        overtime_finding = overtime_insight(self.cleaned)
        if overtime_finding:
            results.append(overtime_finding)
        return results[:5]


def discover_git_remote() -> str | None:
    """Return a plausible HTTPS remote only when a local Git remote exists."""

    if not (ROOT / ".git").exists():
        return None
    try:
        completed = subprocess.run(
            ["git", "config", "--get", "remote.origin.url"],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    value = completed.stdout.strip()
    if value.startswith("https://"):
        return value.removesuffix(".git")
    return None


def parse_kpi_frame(frame: pd.DataFrame) -> dict[str, Any]:
    """Read common long or wide KPI exports without hard-coding their exact schema."""

    if frame.empty:
        return {}
    result: dict[str, Any] = {}
    metric_col = find_column(frame, ["Metric", "KPI", "Measure", "Check", "Quality Check"])
    value_col = find_column(frame, ["Value", "Result", "Actual", "Metric Value"])
    if metric_col and value_col:
        for _, row in frame.iterrows():
            name = safe_text(row[metric_col], "")
            if name:
                result[name] = row[value_col]
        return result
    if len(frame) == 1:
        for column, value in frame.iloc[0].items():
            result[pretty_label(column)] = value
    return result


def highest_group_rate(frame: pd.DataFrame) -> tuple[str, float, float | None] | None:
    """Select the highest available attrition-rate group from an output table."""

    if frame.empty:
        return None
    rate_col = find_column_contains(frame, ["attrition", "rate"])
    if rate_col is None:
        rate_col = find_column(frame, ["Rate", "Attrition %", "Attrition Percentage"])
    if rate_col is None:
        return None
    values = pd.to_numeric(frame[rate_col], errors="coerce")
    if values.notna().sum() == 0:
        return None
    index = values.idxmax()
    row = frame.loc[index]
    group_col = next(
        (
            column
            for column in frame.columns
            if column != rate_col
            and not any(term in normalize(column) for term in ("count", "total", "attrited", "retained"))
        ),
        None,
    )
    if group_col is None:
        return None
    count_col = next(
        (
            column
            for column in frame.columns
            if normalize(column) in {"totalemployees", "employees", "employeecount", "total"}
        ),
        None,
    )
    count: float | None = None
    if count_col:
        parsed = pd.to_numeric(pd.Series([row[count_col]]), errors="coerce").iloc[0]
        count = None if pd.isna(parsed) else float(parsed)
    return safe_text(row[group_col]), float(values.loc[index]), count


def overtime_insight(frame: pd.DataFrame) -> str | None:
    attrition_col = find_column(frame, ["Attrition"])
    overtime_col = find_column(frame, ["OverTime", "Overtime", "Over Time"])
    if not attrition_col or not overtime_col:
        return None
    attrited = frame[attrition_col].astype(str).str.strip().str.lower().isin(
        {"yes", "y", "1", "true", "attrited", "left"}
    )
    overtime = frame[overtime_col].astype(str).str.strip().str.lower()
    yes = overtime.isin({"yes", "y", "1", "true"})
    no = overtime.isin({"no", "n", "0", "false"})
    if not yes.any() or not no.any():
        return None
    return (
        "Employees marked as working overtime show an attrition rate of "
        f"{rate(attrited[yes].mean() * 100)}, compared with {rate(attrited[no].mean() * 100)} "
        "for employees not marked as working overtime. This comparison shows association, not cause."
    )


class ReportDocument:
    """Small wrapper for consistently styled A4 DOCX reports."""

    def __init__(self, report_title: str) -> None:
        self.document = Document()
        self.report_title = report_title
        self.table_number = 0
        self.figure_number = 0
        self._configure()

    def _configure(self) -> None:
        section = self.document.sections[0]
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(1.8)
        section.bottom_margin = Cm(1.7)
        section.left_margin = Cm(1.9)
        section.right_margin = Cm(1.9)
        section.header_distance = Cm(0.8)
        section.footer_distance = Cm(0.8)

        styles = self.document.styles
        normal = styles["Normal"]
        normal.font.name = "Arial"
        normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
        normal.font.size = Pt(10.5)
        normal.font.color.rgb = RGBColor.from_string(DARK)
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing = 1.12

        for name, size, color, before, after in (
            ("Title", 25, NAVY, 0, 12),
            ("Heading 1", 16, NAVY, 14, 7),
            ("Heading 2", 12.5, TEAL, 10, 5),
            ("Heading 3", 11, NAVY, 8, 3),
        ):
            style = styles[name]
            style.font.name = "Arial"
            style._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
            style.font.size = Pt(size)
            style.font.bold = name != "Heading 2" or True
            style.font.color.rgb = RGBColor.from_string(color)
            style.paragraph_format.space_before = Pt(before)
            style.paragraph_format.space_after = Pt(after)
            style.paragraph_format.keep_with_next = True

        if "Figure Caption" not in styles:
            caption = styles.add_style("Figure Caption", WD_STYLE_TYPE.PARAGRAPH)
            caption.font.name = "Arial"
            caption._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
            caption.font.size = Pt(9)
            caption.font.italic = True
            caption.font.color.rgb = RGBColor.from_string(DARK)
            caption.paragraph_format.space_after = Pt(8)

        header = section.header.paragraphs[0]
        header.text = "HCLTech Data Analytics Project"
        header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        header.runs[0].font.name = "Arial"
        header.runs[0].font.size = Pt(8.5)
        header.runs[0].font.color.rgb = RGBColor.from_string(TEAL)

        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.LEFT
        label = footer.add_run("Employee Attrition Analysis")
        label.font.name = "Arial"
        label.font.size = Pt(8.5)
        label.font.color.rgb = RGBColor.from_string("64748B")
        footer.add_run("\tPage ")
        append_field(footer, "PAGE")

        settings = self.document.settings.element
        update_fields = OxmlElement("w:updateFields")
        update_fields.set(qn("w:val"), "true")
        settings.append(update_fields)

    def paragraph(self, text: str = "", style: str | None = None, *, bold_lead: str | None = None) -> Any:
        paragraph = self.document.add_paragraph(style=style)
        if bold_lead and text.startswith(bold_lead):
            run = paragraph.add_run(bold_lead)
            run.bold = True
            paragraph.add_run(text[len(bold_lead) :])
        else:
            paragraph.add_run(text)
        return paragraph

    def heading(self, text: str, level: int = 1) -> None:
        self.document.add_heading(text, level=level)

    def bullet(self, text: str) -> None:
        self.document.add_paragraph(text, style="List Bullet")

    def page_break(self) -> None:
        self.document.add_page_break()

    def cover(self, title: str, subtitle: str, metadata: list[str]) -> None:
        banner = self.document.add_paragraph()
        shade_paragraph(banner, NAVY)
        banner.paragraph_format.space_after = Pt(26)
        banner.add_run(" ")
        title_p = self.document.add_paragraph(style="Title")
        title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title_p.paragraph_format.space_before = Pt(72)
        title_p.paragraph_format.space_after = Pt(16)
        title_run = title_p.add_run(title)
        title_run.font.size = Pt(27)
        title_run.font.color.rgb = RGBColor.from_string(NAVY)
        subtitle_p = self.document.add_paragraph()
        subtitle_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        subtitle_run = subtitle_p.add_run(subtitle)
        subtitle_run.font.name = "Arial"
        subtitle_run.font.size = Pt(15)
        subtitle_run.font.color.rgb = RGBColor.from_string(TEAL)
        subtitle_p.paragraph_format.space_after = Pt(42)

        card = self.document.add_table(rows=len(metadata), cols=1)
        card.alignment = WD_TABLE_ALIGNMENT.CENTER
        card.autofit = False
        for row, line in zip(card.rows, metadata):
            cell = row.cells[0]
            cell.text = line
            cell.width = Inches(5.8)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            set_cell_shading(cell, SLATE)
            for paragraph in cell.paragraphs:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                paragraph.runs[0].font.name = "Arial"
                paragraph.runs[0].font.size = Pt(11)
                paragraph.runs[0].font.color.rgb = RGBColor.from_string(DARK)
        self.paragraph("")
        footer_p = self.document.add_paragraph()
        footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = footer_p.add_run("Prepared as an academic analytics project submission")
        run.italic = True
        run.font.name = "Arial"
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor.from_string("64748B")
        self.page_break()

    def table(self, headers: list[str], rows: list[list[Any]], caption: str | None = None, max_rows: int | None = None) -> None:
        if caption:
            self.table_number += 1
            cap = self.document.add_paragraph(style="Figure Caption")
            cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
            cap.add_run(f"Table {self.table_number}. {caption}")
        if max_rows is not None:
            rows = rows[:max_rows]
        if not rows:
            self.paragraph("No generated evidence is available for this table.")
            return
        table = self.document.add_table(rows=1, cols=len(headers))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.style = "Table Grid"
        header_cells = table.rows[0].cells
        for index, header in enumerate(headers):
            header_cells[index].text = safe_text(header)
            set_cell_shading(header_cells[index], NAVY)
            for paragraph in header_cells[index].paragraphs:
                for run in paragraph.runs:
                    run.font.name = "Arial"
                    run.font.size = Pt(8.5)
                    run.font.bold = True
                    run.font.color.rgb = RGBColor(255, 255, 255)
        repeat_table_header(table.rows[0])
        for row_index, values in enumerate(rows):
            cells = table.add_row().cells
            for index, value in enumerate(values[: len(headers)]):
                cells[index].text = safe_text(value, "")
                cells[index].vertical_alignment = WD_ALIGN_VERTICAL.TOP
                if row_index % 2 == 1:
                    set_cell_shading(cells[index], "F4F7FB")
                for paragraph in cells[index].paragraphs:
                    paragraph.paragraph_format.space_after = Pt(0)
                    for run in paragraph.runs:
                        run.font.name = "Arial"
                        run.font.size = Pt(8.3)

    def figure(self, path: Path, caption: str, width: float = 6.2) -> bool:
        if not path.exists():
            return False
        try:
            self.document.add_picture(str(path), width=Inches(width))
        except Exception as exc:  # pragma: no cover - image corruption is a user-data condition
            print(f"Warning: could not insert {path.name}: {exc}", file=sys.stderr)
            return False
        self.figure_number += 1
        paragraph = self.document.add_paragraph(style="Figure Caption")
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.add_run(f"Figure {self.figure_number}. {caption}")
        return True

    def toc(self, entries: list[str] | None = None) -> None:
        """Add a visible section-navigation table plus an updatable Word TOC field."""

        self.heading("Table of Contents", level=1)
        paragraph = self.document.add_paragraph()
        append_toc_field(paragraph)
        self.paragraph("The section list below is retained in the exported PDF; open the DOCX in Word or LibreOffice to update the linked TOC field if desired.")
        if entries:
            table = self.document.add_table(rows=0, cols=2)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.autofit = False
            for start in range(0, len(entries), 2):
                cells = table.add_row().cells
                for index, entry in enumerate(entries[start : start + 2]):
                    cell = cells[index]
                    cell.width = Inches(3.05)
                    cell.text = entry
                    if (start // 2) % 2 == 1:
                        set_cell_shading(cell, "F4F7FB")
                    for cell_paragraph in cell.paragraphs:
                        cell_paragraph.paragraph_format.space_after = Pt(0)
                        for run in cell_paragraph.runs:
                            run.font.name = "Arial"
                            run.font.size = Pt(8.3)
                            run.font.color.rgb = RGBColor.from_string(DARK)
        self.page_break()

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.document.save(path)


def shade_paragraph(paragraph: Any, fill: str) -> None:
    properties = paragraph._p.get_or_add_pPr()
    shading = properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        properties.append(shading)
    shading.set(qn("w:fill"), fill)


def set_cell_shading(cell: Any, fill: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        properties.append(shading)
    shading.set(qn("w:fill"), fill)


def repeat_table_header(row: Any) -> None:
    properties = row._tr.get_or_add_trPr()
    marker = OxmlElement("w:tblHeader")
    marker.set(qn("w:val"), "true")
    properties.append(marker)


def append_field(paragraph: Any, instruction: str) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, separate, text, end])


def append_toc_field(paragraph: Any) -> None:
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = 'TOC \\o "1-3" \\h \\z \\u'
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "Contents will update when fields are refreshed."
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instruction, separate, placeholder, end])


def dataframe_rows(frame: pd.DataFrame, *, max_rows: int | None = None) -> tuple[list[str], list[list[str]]]:
    if frame.empty:
        return [], []
    display = frame.copy()
    if max_rows:
        display = display.head(max_rows)
    headers = [pretty_label(column) for column in display.columns]
    rows = [
        [safe_text(value, "") if not isinstance(value, float) else decimal(value) for value in row]
        for row in display.fillna("").itertuples(index=False, name=None)
    ]
    return headers, rows


def metric_table(metrics: dict[str, Any]) -> list[list[str]]:
    entries = []
    order = [
        "Total Employees",
        "Attrited Employees",
        "Retained Employees",
        "Attrition Rate",
        "Retention Rate",
        "Average Age",
        "Average Monthly Income",
        "Average Tenure",
        "Average Job Satisfaction",
        "Overtime Employee Attrition Rate",
    ]
    for key in order:
        if key not in metrics:
            continue
        value = metrics[key]
        if "Rate" in key:
            rendered = rate(value)
        elif key.startswith("Average"):
            rendered = decimal(value)
        else:
            rendered = decimal(value, 0)
        entries.append([key, rendered])
    return entries


def status_phrase(evidence: Evidence, keywords: Iterable[str], completed: str, pending: str) -> str:
    text = evidence.project_status.lower()
    if all(word.lower() in text for word in keywords) and "complete" in text:
        return completed
    return pending


def build_data_quality_report(evidence: Evidence) -> Path:
    report = ReportDocument("Data Quality Report")
    report.cover(
        "Data Quality Report",
        "Employee Attrition Analysis",
        [
            "HCLTech Data Analytics Project",
            "ABES Engineering College",
            "Submitted by: Neil Dua, B.Tech Second Year",
            "Project No. 10",
            f"Generated: {date.today().isoformat()}",
        ],
    )
    report.toc([
        "1. Executive Summary", "2. Dataset Source and Scope", "3. Data Profile", "4. Quality Checks and Findings",
        "5. Cleaning Decisions", "6. Before-and-After Assessment", "7. Remaining Limitations", "8. Final Assessment",
    ])
    quality = evidence.quality_checks()

    report.heading("1. Executive Summary")
    report.paragraph(
        "This report records the checks applied to the supplied IBM HR employee attrition data before analytical use. "
        "The assessment distinguishes invalid records from statistically unusual values so that valid employee records are not removed merely because they are uncommon."
    )
    report.paragraph(
        f"The workflow compared {decimal(quality['Raw rows'], 0)} raw rows and {decimal(quality['Cleaned rows'], 0)} cleaned rows. "
        "All numerical statements in this report come from the generated project files."
    )

    report.heading("2. Dataset Source and Scope")
    if evidence.data_source_text:
        source_excerpt = " ".join(
            line.strip().lstrip("#").strip()
            for line in evidence.data_source_text.splitlines()
            if line.strip() and not line.strip().startswith("|")
        )
        report.paragraph(source_excerpt[:1300])
    else:
        report.paragraph(
            "The data-source record is not yet available. This report uses only the raw and cleaned CSV files present in the workspace."
        )
    report.table(
        ["Dataset version", "Rows", "Columns", "Missing cells"],
        [
            ["Raw dataset", decimal(quality["Raw rows"], 0), decimal(quality["Raw columns"], 0), decimal(quality["Raw missing cells"], 0)],
            ["Cleaned dataset", decimal(quality["Cleaned rows"], 0), decimal(quality["Cleaned columns"], 0), decimal(quality["Cleaned missing cells"], 0)],
        ],
        "Dataset dimensions before and after preparation",
    )

    report.heading("3. Data Profile")
    data_types = pd.DataFrame(
        {
            "Column": evidence.raw.columns,
            "Raw data type": [str(dtype) for dtype in evidence.raw.dtypes],
            "Missing values": [int(value) for value in evidence.raw.isna().sum()],
            "Distinct values": [int(evidence.raw[column].nunique(dropna=True)) for column in evidence.raw.columns],
        }
    )
    headers, rows = dataframe_rows(data_types, max_rows=40)
    report.table(headers, rows, "Raw-data column profile")

    report.heading("4. Quality Checks and Findings")
    check_rows = []
    descriptions = {
        "Raw missing cells": "Blank cells in the source data",
        "Cleaned missing cells": "Blank cells remaining after documented handling",
        "Duplicate raw rows": "Exact duplicate source records",
        "Duplicate employee identifiers": "Repeated employee identifier values",
        "Missing tenure": "Blank YearsAtCompany or tenure values",
        "Invalid attrition values": "Values other than Yes or No in Attrition",
        "Invalid salary values": "Non-numeric, missing, zero, or negative monthly income values",
        "Salary IQR outliers": "Statistically unusual valid salary values under the IQR rule",
    }
    for key, description in descriptions.items():
        value = quality.get(key, "Not available")
        check_rows.append([key, description, decimal(value, 0) if isinstance(value, (int, float)) else safe_text(value)])
    report.table(["Check", "Definition", "Observed result"], check_rows, "Data-quality findings")
    report.paragraph(
        "The IQR result identifies salary values for review. It does not establish that a salary is incorrect, and the cleaning workflow should retain unusual values when the record is otherwise valid."
    )

    if not evidence.quality.empty:
        headers, rows = dataframe_rows(evidence.quality, max_rows=30)
        report.table(headers, rows, "Generated data-quality summary output")

    report.heading("5. Cleaning Decisions")
    decisions = [
        "The original dataset remains separate from the cleaned analytical dataset.",
        "Employee identifiers are checked for duplicates before they are used as a uniqueness key.",
        "Missing tenure is reported explicitly because it affects tenure-band analysis.",
        "Category values are validated before aggregation so that accidental spelling or case differences do not create false groups.",
        "Salary values are converted to numeric form only when conversion is justified by the field definition. Statistical outliers remain available for analysis unless an invalid value is confirmed.",
        "Derived groups such as age groups, salary bands, and tenure groups are analytical features, not replacements for the original values.",
    ]
    for decision in decisions:
        report.bullet(decision)

    report.heading("6. Before-and-After Assessment")
    report.paragraph(
        "The before-and-after comparison below shows observed structure, not an automatic claim that every difference reflects a correction. Any change in row count should be traceable to a documented duplicate or invalid record decision."
    )
    report.table(
        ["Measure", "Raw", "Cleaned"],
        [
            ["Rows", decimal(quality["Raw rows"], 0), decimal(quality["Cleaned rows"], 0)],
            ["Columns", decimal(quality["Raw columns"], 0), decimal(quality["Cleaned columns"], 0)],
            ["Missing cells", decimal(quality["Raw missing cells"], 0), decimal(quality["Cleaned missing cells"], 0)],
        ],
        "Structural comparison between raw and cleaned datasets",
    )
    for path in evidence.chart_paths:
        if "quality" in path.name.lower() or "missing" in path.name.lower():
            report.figure(path, f"Generated chart: {path.stem.replace('_', ' ')}")
            break

    report.heading("7. Remaining Limitations")
    report.bullet("The dataset supports descriptive analysis. It does not prove that a single attribute causes employee attrition.")
    report.bullet("Monthly income is presented as supplied by the dataset. This report does not assume a currency unit that the source does not document.")
    if evidence.git_url:
        report.bullet("External Oracle execution, native Power BI validation, and demo-video recording require their respective tools or services and are documented separately when unavailable. The verified GitHub repository is recorded in the SRS handover section.")
    else:
        report.bullet("External Oracle execution, native Power BI validation, GitHub publication, and demo-video recording require their respective tools or services and are documented separately when unavailable.")

    report.heading("8. Final Assessment")
    report.paragraph(
        "The cleaned dataset is suitable for the project’s descriptive attrition analysis when the generated checks above are reviewed together with the cleaning code and tests. Future refreshes should rerun this report rather than copying values forward."
    )
    target = DOCS_DIR / "Data_Quality_Report.docx"
    report.save(target)
    return target


def build_srs(evidence: Evidence) -> Path:
    report = ReportDocument("Software Requirements Specification")
    report.cover(
        "Employee Attrition Analysis",
        "Software Requirements Specification",
        [
            "HCLTech Data Analytics Project",
            "ABES Engineering College",
            "Submitted by: Neil Dua",
            "B.Tech Second Year",
            "Project No. 10",
            f"Generated: {date.today().isoformat()}",
        ],
    )
    report.toc([
        "1. Executive Summary", "2. Introduction", "3. Purpose and Scope", "4. Project Objectives",
        "5. Problem Statement", "6. Existing System", "7. Proposed System", "8. Stakeholders",
        "9. Functional Requirements", "10. Non-Functional Requirements", "11. Hardware and Software Requirements", "12. Dataset Description",
        "13. Data Dictionary", "14. Project Methodology", "15. System Architecture", "16. ER Diagram and Database Design",
        "17. Data Cleaning and Preprocessing", "18. KPI Definitions and Formulas", "19. Python Implementation", "20. Oracle SQL Implementation",
        "21. Power BI Dashboard Implementation", "22. Testing and Validation", "23. Acceptance Criteria", "24. Requirement Traceability Matrix",
        "25. Results and Visualizations", "26. Business Insights", "27. Recommendations", "28. Limitations",
        "29. Future Scope", "30. Conclusion", "31. References", "32. GitHub Repository Link",
        "33. Responsible Analytics and Data Governance", "34. Reproducibility and Handover Checklist",
    ])
    metrics = evidence.computed_metrics()
    quality = evidence.quality_checks()

    report.heading("1. Executive Summary")
    report.paragraph(
        "Employee Attrition Analysis is a reproducible academic data-analytics project that examines patterns associated with employees leaving an organization. "
        "It combines Python-based data preparation and exploratory analysis with Oracle-compatible SQL assets and Power BI-ready dashboard materials."
    )
    if "Attrition Rate" in metrics:
        report.paragraph(
            f"The generated cleaned dataset contains {decimal(metrics.get('Total Employees'), 0)} employees, of whom {decimal(metrics.get('Attrited Employees'), 0)} are marked as attrited. "
            f"The resulting overall attrition rate is {rate(metrics.get('Attrition Rate'))}."
        )

    report.heading("2. Introduction")
    report.paragraph(
        "Human-resource teams need a clear, repeatable way to examine employee attrition across departments, tenure groups, salary bands, overtime status, job roles, and satisfaction measures. "
        "This project provides a compact analytical workflow that a second-year B.Tech student can explain and rerun."
    )

    report.heading("3. Purpose and Scope")
    report.paragraph(
        "The project calculates descriptive employee-attrition KPIs, validates the source data, creates charts, supplies Oracle-compatible SQL, and defines a Power BI dashboard design. "
        "It does not use machine learning or claim that correlations prove causal effects."
    )
    report.bullet("In scope: CSV validation, cleaning, feature engineering, EDA, SQL scripts, dashboard-ready assets, tests, reports, and presentation materials.")
    report.bullet("Out of scope: predictive deployment, authentication, live HR-system integration, and claims about causal drivers.")

    report.heading("4. Project Objectives")
    for objective in (
        "Calculate the overall attrition rate and retention rate from the cleaned dataset.",
        "Compare attrition across departments, tenure groups, salary bands, genders, job roles, and overtime status.",
        "Provide auditable SQL and Power BI definitions that use the same grouping rules as Python.",
        "Document data quality, edge cases, testing, limitations, and evidence-backed recommendations.",
    ):
        report.bullet(objective)

    report.heading("5. Problem Statement")
    report.paragraph(
        "The project addresses the need to summarize employee attrition consistently from a structured HR dataset. "
        "Without shared KPI definitions and validated grouping rules, summaries can disagree across notebooks, SQL queries, and dashboards."
    )

    report.heading("6. Existing System")
    report.paragraph(
        "The source dataset alone provides rows of employee attributes but does not provide a documented, repeatable analysis workflow, validated grouping definitions, or audience-ready visual outputs."
    )

    report.heading("7. Proposed System")
    report.paragraph(
        "The proposed workflow preserves the source CSV, creates a cleaned analytical dataset, generates derived groups, calculates KPIs, exports summaries and charts, prepares Oracle SQL, and provides Power BI-ready definitions. "
        "Each downstream asset uses the same documented logic."
    )

    report.heading("8. Stakeholders")
    report.table(
        ["Stakeholder", "Need", "Project response"],
        [
            ["Student analyst", "A repeatable project suitable for a viva", "Readable notebook, SQL, reports, and demo guidance"],
            ["Faculty evaluator", "Traceable project evidence", "Requirement matrix, test outputs, and documented limitations"],
            ["HR analyst", "Descriptive attrition patterns", "KPI and group-level visual analysis"],
            ["Power BI user", "Reusable dashboard logic", "DAX, Power Query, theme, and setup guidance"],
        ],
        "Primary stakeholders and project needs",
    )

    report.heading("9. Functional Requirements")
    functional_rows = [
        ["FR-01", "Load and preserve the verified IBM HR source dataset", "Raw CSV and data-source record"],
        ["FR-02", "Create a cleaned analytical dataset without overwriting the source", "Processed CSV"],
        ["FR-03", "Calculate attrition and retention KPIs dynamically", "KPI summary and manual verification"],
        ["FR-04", "Analyze attrition by department, tenure, salary band, gender, overtime, and job role", "Generated CSV summaries and charts"],
        ["FR-05", "Supply Oracle-compatible schema, loading, queries, and views", "SQL scripts and execution notes"],
        ["FR-06", "Provide Power BI-ready dashboard assets with Department and Gender slicers", "Power BI setup assets"],
        ["FR-07", "Test mandatory data-quality and edge-case scenarios", "Executed test output"],
        ["FR-08", "Generate reports, presentation, viva material, and demo guidance", "Documentation deliverables"],
    ]
    report.table(["ID", "Requirement", "Evidence"], functional_rows, "Functional requirements")

    report.heading("10. Non-Functional Requirements")
    report.table(
        ["ID", "Requirement", "Verification approach"],
        [
            ["NFR-01", "Reproducibility", "Use scripts, saved outputs, and repository-relative paths"],
            ["NFR-02", "Accuracy", "Cross-check KPIs and manual arithmetic"],
            ["NFR-03", "Usability", "Use clear labels, accessible colors, and readable documents"],
            ["NFR-04", "Traceability", "Link requirements to outputs and test evidence"],
            ["NFR-05", "Honest status reporting", "Mark unavailable external tools as pending or blocked"],
        ],
        "Non-functional requirements",
    )

    report.heading("11. Hardware and Software Requirements")
    report.table(
        ["Component", "Requirement", "Project status"],
        [
            ["Python", "Python 3 with data-analysis and document libraries", "Used for the local workflow"],
            ["Oracle Database", "Oracle-compatible environment for native SQL execution", "Native execution depends on Oracle availability"],
            ["Power BI Desktop", "Windows Power BI Desktop for .pbix authoring", "Native PBIX work depends on Power BI availability"],
            ["LibreOffice", "Headless document and slide PDF conversion", "Used when available for exports"],
        ],
        "Technology requirements and external dependencies",
    )

    report.heading("12. Dataset Description")
    report.paragraph(
        f"The verified raw dataset contains {decimal(quality['Raw rows'], 0)} rows and {decimal(quality['Raw columns'], 0)} columns. "
        f"The cleaned dataset used for analysis contains {decimal(quality['Cleaned rows'], 0)} rows and {decimal(quality['Cleaned columns'], 0)} columns."
    )
    if evidence.data_source_text:
        report.paragraph("The data-source record is maintained in data/DATA_SOURCE.md and should be consulted for the source URL, access date, and licensing notes.")

    report.heading("13. Data Dictionary")
    if not evidence.dictionary.empty:
        headers, rows = dataframe_rows(evidence.dictionary, max_rows=45)
        report.table(headers, rows, "Data dictionary excerpt")
        if len(evidence.dictionary) > 45:
            report.paragraph("The full generated data dictionary is available in data/data_dictionary.csv.")
    else:
        dictionary_rows = [[column, str(dtype), "See source data dictionary"] for column, dtype in evidence.cleaned.dtypes.items()]
        report.table(["Field", "Data type", "Notes"], dictionary_rows, "Cleaned dataset fields")

    report.heading("14. Project Methodology")
    report.paragraph(
        "The workflow follows five stages: validate the source data, clean and derive analytical fields, calculate KPIs and grouped summaries, create charts and database/dashboard assets, then test and document the result. "
        "The original data remains unchanged."
    )
    if evidence.diagram_paths.get("Project architecture"):
        report.figure(evidence.diagram_paths["Project architecture"], "Project architecture from source data to analytical insights")

    report.heading("15. System Architecture")
    report.paragraph(
        "The architecture moves from the IBM HR dataset through Python cleaning and feature engineering to Oracle-compatible SQL, Power BI-ready dashboard assets, and analytical insights. "
        "The pipeline writes reusable CSV summaries so the presentation and documents do not recalculate figures independently."
    )

    report.heading("16. ER Diagram and Database Design")
    report.paragraph(
        "The relational design uses employee-level data as the analytical fact record and supporting department, job-role, and grouping dimensions where implemented in the SQL schema. "
        "Primary and foreign keys must match the supplied SQL DDL."
    )
    for label in ("ER diagram", "Star schema"):
        if label in evidence.diagram_paths:
            report.figure(evidence.diagram_paths[label], label.title())
    if not evidence.diagram_paths:
        report.paragraph("Diagram rendering is pending until the SQL schema and diagram sources are generated.")

    report.heading("17. Data Cleaning and Preprocessing")
    report.paragraph(
        "The cleaning workflow checks missing values, duplicates, employee identifiers, categorical validity, salary values, tenure values, and derived-field boundaries. "
        "It reports unusual salary values through an IQR check without treating every outlier as an error."
    )
    report.table(
        ["Check", "Result"],
        [[key, decimal(value, 0) if isinstance(value, (int, float)) else safe_text(value)] for key, value in quality.items()],
        "Data-cleaning evidence",
        max_rows=20,
    )

    report.heading("18. KPI Definitions and Formulas")
    report.table(
        ["KPI", "Formula or definition"],
        [
            ["Attrition rate", "Attrited employees / total employees × 100"],
            ["Retention rate", "Retained employees / total employees × 100"],
            ["Salary band", "Below 3,000; 3,000–5,999; 6,000–9,999; 10,000–14,999; 15,000 and above"],
            ["Tenure group", "0–2; 3–5; 6–10; 11–20; above 20 years; Unknown"],
            ["Age group", "Under 25; 25–34; 35–44; 45–54; 55 and above"],
        ],
        "Shared KPI and feature definitions",
    )
    report.table(["KPI", "Calculated value"], metric_table(metrics), "Calculated KPI summary")

    report.heading("19. Python Implementation")
    report.paragraph(
        "The Python implementation uses pandas for tabular processing and generates CSV outputs, visualizations, tests, and notebook evidence. "
        "The workbook uses repository-relative paths so a future user can rerun the project from the workspace root."
    )
    notebook = ROOT / "notebooks/Employee_Attrition_Analysis.ipynb"
    if notebook.exists():
        report.paragraph("The executed analysis notebook is stored at notebooks/Employee_Attrition_Analysis.ipynb.")
    else:
        report.paragraph("Notebook generation remains dependent on the analysis workstream.")

    report.heading("20. Oracle SQL Implementation")
    if evidence.sql_files:
        report.paragraph(
            f"The workspace contains {len(evidence.sql_files)} Oracle-compatible SQL script(s): "
            + ", ".join(path.name for path in evidence.sql_files)
            + "."
        )
    else:
        report.paragraph("Oracle-compatible scripts are pending generation.")
    report.paragraph(
        "Native Oracle Database execution must be marked pending when an Oracle environment is not available. Static SQL review or a separate local validation does not replace native Oracle execution."
    )

    report.heading("21. Power BI Dashboard Implementation")
    if evidence.powerbi_files:
        report.paragraph(
            "Power BI assets present in the workspace: " + ", ".join(path.name for path in evidence.powerbi_files) + "."
        )
    else:
        report.paragraph("Power BI-ready assets are pending generation.")
    report.paragraph(
        "The dashboard specification includes Department and Gender slicers, attrition KPI cards, group-level charts, and drill-down where supported. A native PBIX file can only be claimed after Power BI Desktop authors and validates it."
    )

    report.heading("22. Testing and Validation")
    if not evidence.tests.empty:
        headers, rows = dataframe_rows(evidence.tests, max_rows=30)
        report.table(headers, rows, "Executed test results")
    else:
        report.paragraph("The final test-results CSV is not yet available. Do not mark unexecuted tests as passed.")
    if not evidence.manual.empty:
        headers, rows = dataframe_rows(evidence.manual, max_rows=20)
        report.table(headers, rows, "Manual KPI verification")

    report.heading("23. Acceptance Criteria")
    report.paragraph("The acceptance criteria require correct department and tenure attrition rates, at least three chart-supported insights, and Power BI slicers for Department and Gender.")
    if not evidence.traceability.empty:
        headers, rows = dataframe_rows(evidence.traceability, max_rows=20)
        report.table(headers, rows, "Requirement traceability matrix")

    report.heading("24. Requirement Traceability Matrix")
    report.paragraph(
        "The full requirement traceability matrix is maintained as outputs/Requirement_Traceability_Matrix.csv. The matrix identifies the evidence expected for each functional and non-functional requirement."
    )

    report.heading("25. Results and Visualizations")
    report.paragraph(
        "The figures below use generated project chart assets. Where charts are unavailable, this document does not substitute invented visual results."
    )
    for path in select_document_charts(evidence.chart_paths, limit=4):
        report.figure(path, f"Generated analytical chart: {path.stem.replace('_', ' ')}")

    report.heading("26. Business Insights")
    for insight in evidence.insights():
        report.bullet(insight)
    if not evidence.insights():
        report.paragraph("Insights will be added after the group-level analysis outputs are generated.")

    report.heading("27. Recommendations")
    report.paragraph(
        "HR should use the observed group-level patterns to decide where deeper investigation is needed. "
        "Potential actions include reviewing the employee experience in higher-observed-attrition groups, examining overtime workload patterns, and validating retention initiatives with future data. These are investigation priorities, not causal conclusions."
    )

    report.heading("28. Limitations")
    for limitation in (
        "The dataset supports descriptive analysis and cannot prove causal relationships.",
        "The source documentation controls the meaning and units of source fields, including monthly income.",
        "Native Oracle, Power BI, and screen-recording outcomes require their respective external tools or services.",
        "Small groups should be interpreted carefully because a single attrition event can materially change a percentage.",
    ):
        report.bullet(limitation)

    report.heading("29. Future Scope")
    for future in (
        "Refresh the workflow with documented current HR data under approved privacy controls.",
        "Execute the SQL scripts in an Oracle environment and reconcile them with Python outputs.",
        "Author and validate the native Power BI dashboard when Power BI Desktop is available.",
        "Consider predictive modelling only after the descriptive workflow, data governance, and validation requirements are complete.",
    ):
        report.bullet(future)

    report.heading("30. Conclusion")
    report.paragraph(
        "The project defines a complete, evidence-led attrition-analysis workflow with shared calculations across Python, SQL, dashboard, documentation, and presentation deliverables. "
        "Its central value is repeatability: the same source and feature definitions can regenerate the analysis rather than relying on hard-coded figures."
    )

    report.heading("31. References")
    report.paragraph("IBM HR employee attrition dataset source and licensing notes: data/DATA_SOURCE.md.")
    report.paragraph("Project requirement brief: HCLTech Employee Attrition Analysis master development prompt.")
    report.paragraph("Generated project outputs: data/, outputs/, sql/, powerbi/, docs/, and presentation/ directories.")

    report.heading("32. GitHub Repository Link")
    if evidence.git_url:
        report.paragraph(f"Verified repository remote: {evidence.git_url}")
        report.paragraph("The repository is private; provide the reviewer with access before assessment.")
    else:
        report.paragraph(
            "Repository publication has not been verified in this workspace. Add the actual verified GitHub URL only after authenticated publishing and accessibility checks succeed."
        )

    # These final two sections make the SRS useful as a handover document,
    # not merely a description of the charts. They also record the responsible
    # use constraints that are important for an employee-data case study.
    report.page_break()
    report.heading("33. Responsible Analytics and Data Governance")
    report.paragraph(
        "Employee-related analysis needs safeguards even when the source is a fictional learning sample. "
        "This project therefore reports aggregate patterns, preserves the source separately, avoids individual predictions, and distinguishes observed associations from demonstrated causes."
    )
    report.table(
        ["Consideration", "Project control", "Residual limitation"],
        [
            ["Individual decision risk", "No employee-level prediction or automated employment decision is produced.", "Aggregate results can still be misinterpreted without human review."],
            ["Causality", "Charts and recommendations use association-based wording.", "The undated snapshot cannot establish why employees left."],
            ["Data provenance", "The source hash, schema, licensing notes, and raw/cleaned separation are documented.", "The sample is fictional and may not represent a local workforce."],
            ["Sensitive interpretation", "Small-group rates are paired with employee counts and caveats.", "A small denominator can still change a percentage sharply."],
            ["External access", "No live HR system, personal credentials, or confidential employee file is included.", "A future real-data project would need approved governance and privacy controls."],
        ],
        "Responsible analytics controls and limitations",
    )
    report.paragraph(
        "Before applying the workflow to a real organization, obtain the required data-access approval, minimize fields to the stated purpose, document retention rules, validate fairness and data quality, and require human review of any action informed by the analysis."
    )

    report.page_break()
    report.heading("34. Reproducibility and Handover Checklist")
    report.paragraph(
        "The project is delivered as source code plus generated evidence so a reviewer can trace each published number. "
        "The checklist below identifies what to rerun and what must be performed in a separate native environment."
    )
    report.table(
        ["Handover item", "Evidence or command", "Expected verification"],
        [
            ["Python analysis", "scripts/run_analysis.py or python -m src.main", "Recreates the cleaned CSV, KPI tables, chart PNGs, and analytical summaries."],
            ["Automated tests", "scripts/run_tests.py", "Produces JUnit evidence, CSV results, and the test report; all 16 current tests should pass."],
            ["Executed notebook", "scripts/export_notebook.py", "Runs the notebook and stores recorded code outputs plus an HTML review copy."],
            ["Documents and presentation", "scripts/build_documents.py; scripts/build_presentation.mjs", "Rebuilds result-bearing documents and the editable PPTX/PDF from project outputs."],
            ["Portal package", "scripts/prepare_submission.py and scripts/verify_submission.py", "Confirms exactly four named files, valid formats, dimensions, page counts, and portal-size limits."],
            ["Native Oracle", "Run sql/ in an Oracle environment", "Retain genuine execution output and reconcile it to the Python group totals."],
            ["Native Power BI", "Follow powerbi/Dashboard_Setup_Guide.md on Windows", "Create and visually validate a real PBIX with Department and Gender slicers."],
        ],
        "Reproducibility and external-environment handover",
    )
    if evidence.git_url:
        report.paragraph(
            f"Verified GitHub repository: {evidence.git_url}. A genuine recording file remains intentionally absent until a screen recording is completed. The supplied demo script and acceptance report explain that remaining step without claiming it as done."
        )
    else:
        report.paragraph(
            "A GitHub URL and recording file remain intentionally absent until authenticated publication and a genuine screen recording are completed. The supplied README, status record, demo script, and acceptance report explain those next steps without claiming them as done."
        )

    target = DOCS_DIR / "SRS_Employee_Attrition_Analysis.docx"
    report.save(target)
    return target


def select_document_charts(paths: list[Path], limit: int) -> list[Path]:
    preferred_words = ["overview", "department", "tenure", "salary", "overtime", "role"]
    selected: list[Path] = []
    remaining = paths.copy()
    for word in preferred_words:
        match = next((path for path in remaining if word in path.name.lower()), None)
        if match:
            selected.append(match)
            remaining.remove(match)
        if len(selected) >= limit:
            return selected
    selected.extend(remaining[: max(0, limit - len(selected))])
    return selected[:limit]


def viva_questions(evidence: Evidence) -> list[tuple[str, str]]:
    metrics = evidence.computed_metrics()
    insight_text = evidence.insights()
    finding = insight_text[1] if len(insight_text) > 1 else "Use the generated grouped CSV outputs to identify the highest observed rate."
    total = decimal(metrics.get("Total Employees"), 0) if "Total Employees" in metrics else "the cleaned dataset total"
    attrition = rate(metrics.get("Attrition Rate")) if "Attrition Rate" in metrics else "the calculated rate"
    return [
        ("What is employee attrition?", "Employee attrition is the reduction in employees when people leave an organization and are not immediately replaced. In this project, the Attrition field identifies employees who left."),
        ("What is the aim of this project?", "The project measures and visualizes patterns associated with employee attrition using the verified IBM HR dataset. It helps compare groups but does not prove why people leave."),
        ("Which dataset did you use?", "The analysis uses the IBM HR Employee Attrition dataset preserved in the raw-data folder. The project records its source, access date, schema, and licensing notes in DATA_SOURCE.md."),
        ("Why did you keep raw and cleaned data separately?", "Keeping them separately protects the original evidence. It also lets a reviewer see exactly what the cleaning process changed."),
        ("What is exploratory data analysis?", "Exploratory data analysis, or EDA, is the process of summarizing and visualizing data to understand distributions, quality issues, and patterns before drawing conclusions."),
        ("Which Python libraries are important here?", "Pandas handles tables and grouping, NumPy supports numerical work, Matplotlib and Seaborn create charts, and pytest checks expected behavior. The project uses only the libraries needed for the workflow."),
        ("What is a pandas DataFrame?", "A DataFrame is a two-dimensional table with rows and named columns. It is useful for filtering employee records, creating groups, and calculating KPIs."),
        ("What is the difference between pandas and NumPy?", "Pandas provides labelled tables and data-cleaning tools. NumPy provides efficient numerical arrays and operations that pandas can use underneath."),
        ("What data-quality checks did you perform?", "The workflow checks missing values, duplicate rows, duplicate employee IDs, invalid attrition labels, salary validity, negative or missing tenure, and unusual salaries using the IQR rule."),
        ("How did you handle missing values?", "The workflow first counts and identifies missing values. It handles them only when the field and business rule justify it, and it records missing tenure explicitly because tenure analysis depends on it."),
        ("What is a duplicate record?", "A duplicate record repeats the same full row of data. A duplicate employee ID is different: it means two records share an identifier that should normally be unique."),
        ("What is an outlier?", "An outlier is a value that is far from most other values. It can be an error or a valid unusual observation, so this project flags outliers for review instead of automatically deleting them."),
        ("What is the IQR rule?", "The interquartile range, or IQR, is Q3 minus Q1. A common review rule flags values below Q1 minus 1.5 times IQR or above Q3 plus 1.5 times IQR."),
        ("Why should salary outliers not be removed blindly?", "A high salary can be valid for a senior role. Removing it without evidence would distort the data and the analysis."),
        ("What is feature engineering?", "Feature engineering creates useful analytical fields from existing data. This project creates AttritionFlag, EmployeeStatus, AgeGroup, SalaryBand, and TenureGroup while preserving original columns."),
        ("What is AttritionFlag?", "AttritionFlag is a numeric representation of Attrition, usually 1 for Yes and 0 for No. It makes counts and average-based rates easier to calculate."),
        ("How is the attrition rate calculated?", "Attrition rate equals attrited employees divided by total employees multiplied by 100. The code protects the calculation from division by zero."),
        ("How is retention rate calculated?", "Retention rate equals retained employees divided by total employees multiplied by 100. For a complete dataset, attrition rate plus retention rate equals 100 percent."),
        ("What was the overall attrition rate in your generated output?", f"The generated cleaned-data output reports an overall attrition rate of {attrition}. The total number of employees used in that calculation is {total}."),
        ("What are salary bands in this project?", "Salary bands group MonthlyIncome values into Below 3,000, 3,000–5,999, 6,000–9,999, 10,000–14,999, and 15,000 and above. The report does not assume a currency unless the source documents it."),
        ("What are tenure groups in this project?", "Tenure groups are 0–2 years, 3–5 years, 6–10 years, 11–20 years, above 20 years, and Unknown. Unknown makes missing tenure visible rather than hiding it."),
        ("Why are boundary conditions important?", "Every value must belong to exactly one group. Clear boundaries prevent a value such as 3 years from appearing in two groups or no group."),
        ("What did the department analysis show?", finding),
        ("Does a higher group-level attrition rate prove causation?", "No. It only shows an association in this dataset. A separate study would be needed to test why the difference appears."),
        ("What is Oracle SQL?", "Oracle SQL is the language used to define, load, query, and manage data in an Oracle database. This project supplies Oracle-compatible scripts for the same analytical logic."),
        ("What is SELECT in SQL?", "SELECT chooses the columns or calculations that a query returns. For example, it can return Department and an attrition-rate calculation."),
        ("What is WHERE in SQL?", "WHERE filters rows before aggregation. For example, it can select only employees whose Attrition value is Yes."),
        ("What is GROUP BY?", "GROUP BY collects rows with the same value, such as the same department, so aggregate functions can calculate counts and rates for each group."),
        ("What is ORDER BY?", "ORDER BY sorts query results, for example from the highest attrition rate to the lowest."),
        ("What is CASE WHEN in SQL?", "CASE WHEN applies conditional logic in a query. The project uses it to create salary bands, tenure groups, and attrition indicators."),
        ("What is a JOIN?", "A JOIN combines related tables using matching keys. In a star-schema design, a fact table can join to dimensions such as Department or Job Role."),
        ("What is a common table expression?", "A common table expression, or CTE, is a named temporary result inside one SQL statement. It can make a multi-step calculation easier to read."),
        ("What is an SQL view?", "A view is a saved query that presents a consistent result. The project defines views such as VW_ATTRITION_KPI and group-level attrition views."),
        ("What is a primary key?", "A primary key uniquely identifies each row in a table. EmployeeNumber is the natural employee identifier when it is unique and valid."),
        ("What is a foreign key?", "A foreign key links a row to a related table. It protects the relationship between a fact table and a dimension table in a relational design."),
        ("What is an ER diagram?", "An entity-relationship diagram shows database entities, key fields, and how tables relate to each other."),
        ("What is a star schema?", "A star schema puts a central fact table around supporting dimension tables. It simplifies reporting and is commonly used in BI tools."),
        ("Why is Power BI useful for this project?", "Power BI makes the KPI cards, charts, slicers, and drill-down easier for a business audience to explore."),
        ("What is DAX?", "DAX is the formula language used in Power BI for measures and calculated columns. A DAX attrition-rate measure should use the same formula as Python and SQL."),
        ("What is a slicer?", "A slicer is an interactive filter. The dashboard design includes Department and Gender slicers so users can focus on a selected group."),
        ("What is drill-down?", "Drill-down lets users move from a higher-level category to a more detailed level, such as from department to job role, when the visual hierarchy supports it."),
        ("Which edge cases are mandatory in this project?", "The mandatory cases are missing tenure, salary outliers, and single-employee departments. The test suite also checks duplicates, invalid values, boundaries, empty data, and zero denominators."),
        ("How did you manually verify a KPI?", "The project records the numerator, denominator, formula, calculated percentage, and comparison against the program output in the manual-verification CSV."),
        ("Why must Python, SQL, and Power BI use the same definitions?", "If each tool uses different salary bands or tenure boundaries, their totals and rates will disagree. Shared definitions make reconciliation possible."),
        ("What are the main limitations?", "The data describes patterns in one dataset and does not establish causality. Native Oracle, Power BI, GitHub publication, and a recorded video depend on their separate environments."),
        ("What future work would you propose?", "Future work could refresh the analysis with governed current data, run the SQL in Oracle, validate a native PBIX dashboard, and consider predictive modelling only after the descriptive workflow is complete."),
        ("How would you explain the Python KPI code to a beginner?", "First, load the cleaned DataFrame. Next, count all rows, filter Attrition equals Yes to count leavers, subtract to get retained employees, and divide leavers by total with a zero-denominator check."),
        ("How would you explain the department SQL query to a beginner?", "The query groups employees by Department, counts all employees, counts Attrition equals Yes with CASE WHEN, and divides the two counts safely to calculate the department rate."),
    ]


def build_viva_pdf(evidence: Evidence) -> Path:
    target = DOCS_DIR / "Viva_Preparation.pdf"
    target.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="VivaTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=24, leading=29, textColor=colors.HexColor("#0F172A"), alignment=TA_CENTER, spaceAfter=14))
    styles.add(ParagraphStyle(name="VivaSubtitle", parent=styles["Normal"], fontName="Helvetica", fontSize=13, leading=17, textColor=colors.HexColor("#0D9488"), alignment=TA_CENTER, spaceAfter=20))
    styles.add(ParagraphStyle(name="VivaH1", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=colors.HexColor("#0F172A"), spaceBefore=12, spaceAfter=7))
    styles.add(ParagraphStyle(name="VivaQ", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=10.5, leading=13.5, textColor=colors.HexColor("#0F172A"), spaceBefore=7, spaceAfter=2))
    styles.add(ParagraphStyle(name="VivaA", parent=styles["BodyText"], fontName="Helvetica", fontSize=9.3, leading=12.4, textColor=colors.HexColor("#1E293B"), spaceAfter=5))

    def footer(canvas: Any, doc: Any) -> None:
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
        canvas.line(1.7 * cm, 1.45 * cm, 19.3 * cm, 1.45 * cm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(1.7 * cm, 0.95 * cm, "Employee Attrition Analysis | Viva Preparation")
        canvas.drawRightString(19.3 * cm, 0.95 * cm, f"Page {doc.page}")
        canvas.restoreState()

    document = SimpleDocTemplate(
        str(target),
        pagesize=A4,
        rightMargin=1.7 * cm,
        leftMargin=1.7 * cm,
        topMargin=1.65 * cm,
        bottomMargin=1.8 * cm,
        title="Viva Preparation - Employee Attrition Analysis",
        author="Neil Dua",
    )
    story: list[Any] = []
    story.extend(
        [
            Spacer(1, 2.8 * cm),
            Paragraph("Employee Attrition Analysis", styles["VivaTitle"]),
            Paragraph("Viva Preparation: Questions, Answers, and Presentation Guide", styles["VivaSubtitle"]),
            Spacer(1, 0.8 * cm),
            Paragraph("HCLTech Data Analytics Project", styles["VivaSubtitle"]),
            Paragraph("ABES Engineering College | Neil Dua | B.Tech Second Year | Project No. 10", styles["VivaSubtitle"]),
            PageBreak(),
            Paragraph("Two-Minute Project Introduction", styles["VivaH1"]),
        ]
    )
    metrics = evidence.computed_metrics()
    intro = (
        "Good morning. My project is Employee Attrition Analysis. I used the verified IBM HR employee attrition dataset to study patterns in employees who left the organization. "
        "I preserved the source data, created a cleaned dataset, checked missing values, duplicate IDs, salary validity, and tenure quality, then built standard analytical groups for age, salary, and tenure. "
        f"The cleaned dataset contains {decimal(metrics.get('Total Employees'), 0) if 'Total Employees' in metrics else 'the verified employee count'} records. "
        f"The overall calculated attrition rate is {rate(metrics.get('Attrition Rate')) if 'Attrition Rate' in metrics else 'available in the KPI summary'}. "
        "I analyzed attrition by department, tenure group, salary band, job role, overtime, and other fields. The project uses the same definitions in Python, Oracle-compatible SQL, and Power BI-ready assets so results can be reconciled. "
        "The results describe associations in the dataset. They do not claim that any one field causes attrition. I also prepared data-quality evidence, test cases, an SRS, a dashboard setup guide, and this viva guide."
    )
    story.append(Paragraph(intro, styles["VivaA"]))
    story.append(Spacer(1, 0.2 * cm))
    story.append(Paragraph("Tip: while speaking, point to the notebook or dashboard output that supports each number you mention.", styles["VivaA"]))
    story.append(PageBreak())
    story.append(Paragraph("Important Viva Questions and Answers", styles["VivaH1"]))
    for number, (question, answer) in enumerate(viva_questions(evidence), start=1):
        story.append(KeepTogether([Paragraph(f"{number}. {question}", styles["VivaQ"]), Paragraph(answer, styles["VivaA"])]))
    story.append(PageBreak())
    story.append(Paragraph("Beginner-Friendly Code Explanation", styles["VivaH1"]))
    code_rows = [
        ["Python step", "Simple explanation"],
        ["Load CSV", "pandas.read_csv reads the file into a DataFrame so rows and columns can be checked."],
        ["Create AttritionFlag", "A conditional conversion changes Yes and No into 1 and 0 for clear calculations."],
        ["Group data", "groupby places employees with the same department, salary band, or tenure group together."],
        ["Calculate a rate", "Count attrited employees, divide by the group total, and multiply by 100 after checking the denominator."],
        ["Plot a chart", "A chart uses the grouped table so labels and values agree with the CSV output."],
        ["SQL CASE WHEN", "CASE WHEN applies the same salary-band or tenure-group rule inside a query."],
        ["SQL view", "A view saves a validated query so future reports can use the same result definition."],
    ]
    table = Table(code_rows, colWidths=[4.0 * cm, 13.2 * cm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.8),
        ("LEADING", (0, 0), (-1, -1), 11),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F8FAFC")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(table)
    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph("Final reminder", styles["VivaH1"]))
    story.append(Paragraph("Use the actual generated CSVs and charts when answering questions about results. If a native Oracle database, Power BI Desktop, GitHub publication, or a recorded video was not available, say so honestly and explain the prepared implementation or recording steps.", styles["VivaA"]))
    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return target


def build_demo_materials(evidence: Evidence) -> tuple[Path, Path]:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    metrics = evidence.computed_metrics()
    insights = evidence.insights()
    chart_names = [path.name for path in select_document_charts(evidence.chart_paths, 4)]
    sql_state = "Show the prepared SQL files and state that native Oracle execution is pending unless an Oracle run log is available."
    powerbi_state = "Show the Power BI setup assets and state that a native PBIX file is pending unless Power BI Desktop has created and validated one."
    if any(path.suffix.lower() == ".pbix" for path in evidence.powerbi_files):
        powerbi_state = "Show the validated PBIX dashboard, including Department and Gender slicers, and explain the DAX measures."
    script = f"""# Employee Attrition Analysis Demo Video Script

Target duration: 4–6 minutes  
Status: recording script only. Do not claim that an MP4 exists unless a genuine screen recording has been made.

## 0:00–0:25 — Introduction

Say: “Hello, I am Neil Dua. This is my HCLTech Employee Attrition Analysis project for Project No. 10. I built a reproducible workflow to validate IBM HR data and study employee attrition patterns.”

Show: the project root and the README or project overview.

## 0:25–0:50 — Problem and objective

Say: “The objective is to calculate attrition accurately and compare it across departments, tenure groups, salary bands, job roles, overtime status, and other available HR fields. The results describe associations, not causes.”

Show: `docs/SRS_Employee_Attrition_Analysis.pdf` or the notebook introduction.

## 0:50–1:20 — Dataset and data quality

Say: “The original IBM HR dataset is kept separately from the cleaned dataset. The workflow checks missing values, duplicate employee IDs, duplicate rows, invalid attrition values, salary values, missing tenure, and salary outliers.”

Show: `data/DATA_SOURCE.md`, the raw/processed folders, then `docs/Data_Quality_Report.pdf`.

## 1:20–1:55 — Python workflow and KPIs

Say: “Python loads the data, validates it, creates analytical groups, and calculates KPIs dynamically. The overall output contains {decimal(metrics.get('Total Employees'), 0) if 'Total Employees' in metrics else 'the verified total'} employees and an attrition rate of {rate(metrics.get('Attrition Rate')) if 'Attrition Rate' in metrics else 'the value in KPI_Summary.csv'}.”

Show: `notebooks/Employee_Attrition_Analysis.ipynb`, then `outputs/KPI_Summary.csv` and `outputs/Manual_KPI_Verification.csv`.

## 1:55–2:35 — Charts and insights

Say: “The charts use the same grouped CSVs that power the KPI summaries. I interpret a higher observed rate as a pattern to investigate, not proof that the category caused attrition.”

Show: {', '.join(chart_names) if chart_names else 'the generated files in outputs/charts/'}.

Say these evidence-backed insights:
{chr(10).join(f'- {item}' for item in insights) if insights else '- Read the top observed groups directly from the generated CSV outputs.'}

## 2:35–3:10 — Oracle SQL implementation

Say: “The SQL package includes DDL, loading guidance, validation, analytical queries, and views. It uses Oracle syntax, CASE WHEN, GROUP BY, CTEs, joins, and zero-denominator protection.”

Show: `sql/` and the view definitions.

Status statement: {sql_state}

## 3:10–3:40 — Power BI dashboard design

Say: “The dashboard design includes KPI cards, attrition charts, Department and Gender slicers, and drill-down paths. The DAX measures follow the same KPI definitions as Python and SQL.”

Show: `powerbi/` setup assets.

Status statement: {powerbi_state}

## 3:40–4:15 — Testing and acceptance checks

Say: “The project tests missing tenure, salary outliers, single-employee departments, duplicate data, invalid values, band boundaries, KPI accuracy, and zero denominators. Test evidence is stored separately from the narrative reports.”

Show: `outputs/test_results.csv`, `outputs/Test_Report.pdf`, and the requirement traceability matrix.

## 4:15–4:40 — Conclusion

Say: “The project delivers a repeatable employee-attrition analysis workflow with traceable data-quality checks, consistent calculations, visual evidence, and documented external limitations. Thank you.”

Show: the presentation closing slide and project folder structure.
"""
    guide = """# Demo Recording Guide

## What this guide provides

This guide provides exact preparation and recording steps. It does not claim that a video has been recorded.

## Before recording

1. Rerun the analysis and document builders so the CSVs, PDFs, and charts agree.
2. Open the project root, raw and cleaned data folders, notebook, KPI CSV, charts folder, SQL folder, Power BI setup folder, test results, and final presentation in separate tabs.
3. Close unrelated apps and notifications. Do not show passwords, private files, or browser tabs containing personal information.
4. Use a readable display scale and a minimum 1080p recording resolution when possible.
5. Practice the script once with a timer. Aim for 4–6 minutes, not a rushed reading.

## Suggested screen order

1. Project title and folder structure.
2. Dataset source and raw/cleaned files.
3. Notebook quality checks and KPI calculation.
4. Generated charts and grouped CSVs.
5. Oracle SQL scripts and views.
6. Power BI-ready assets or the genuine PBIX dashboard if available.
7. Test results and requirement traceability matrix.
8. Presentation conclusion.

## Recording steps

1. Start a genuine screen recorder and verify that the microphone level is clear.
2. Record using the timeline in `Demo_Video_Script.md`.
3. Pause briefly before moving between files so the viewer can read titles.
4. Say “pending” when an external tool was unavailable. Do not replace a missing dashboard or database run with a screenshot that looks real.
5. Stop recording, play back the file, and check that the audio, cursor, text, and transitions are clear.
6. Name a real recording `Employee_Attrition_Demo.mp4` only after it has been created and reviewed.

## Recording quality checklist

- Audio is understandable without background noise.
- Each shown number matches the saved CSV or chart.
- The narration distinguishes association from causation.
- External limitations are stated honestly.
- No fake dashboard, database output, repository URL, or video status is claimed.
"""
    script_path = DEMO_DIR / "Demo_Video_Script.md"
    guide_path = DEMO_DIR / "Demo_Recording_Guide.md"
    script_path.write_text(script, encoding="utf-8")
    guide_path.write_text(guide, encoding="utf-8")
    return script_path, guide_path


def convert_docx_to_pdf(docx_path: Path) -> Path:
    """Convert a final DOCX to PDF via the bundled LibreOffice command when present."""

    bundled_soffice = Path("/Users/neildua/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice")
    located_soffice = shutil.which("soffice")
    soffice = bundled_soffice if bundled_soffice.exists() else (Path(located_soffice) if located_soffice else None)
    if soffice is None or not soffice.exists():
        raise RuntimeError("LibreOffice/soffice is unavailable; DOCX-to-PDF conversion cannot run.")
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    # LibreOffice can leave a locked or corrupt user profile after an interrupted
    # headless run. A fresh writable profile and conversion directory also avoid
    # a runtime issue with this bundled LibreOffice build when its output path
    # contains the workspace's space-containing directory name.
    profile = Path(tempfile.mkdtemp(prefix=f"attrition_lo_profile_{docx_path.stem}_"))
    conversion_dir = Path(tempfile.mkdtemp(prefix=f"attrition_pdf_{docx_path.stem}_"))
    completed = subprocess.run(
        [
            str(soffice),
            "--headless",
            f"-env:UserInstallation=file://{profile}",
            "--convert-to",
            "pdf",
            "--outdir",
            str(conversion_dir),
            str(docx_path),
        ],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "HOME": str(profile)},
    )
    converted = conversion_dir / docx_path.with_suffix(".pdf").name
    target = docx_path.with_suffix(".pdf")
    if completed.returncode != 0 or not converted.exists() or converted.stat().st_size == 0:
        raise RuntimeError(
            f"DOCX-to-PDF conversion failed for {docx_path.name}: {completed.stderr or completed.stdout}"
        )
    shutil.copy2(converted, target)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-pdf", action="store_true", help="Build DOCX and viva PDF without converting DOCX files.")
    parser.add_argument("--only", choices=["all", "quality", "srs", "viva", "demo"], default="all")
    args = parser.parse_args()
    evidence = Evidence.load()
    generated: list[Path] = []
    if args.only in {"all", "quality"}:
        generated.append(build_data_quality_report(evidence))
    if args.only in {"all", "srs"}:
        generated.append(build_srs(evidence))
    if args.only in {"all", "viva"}:
        generated.append(build_viva_pdf(evidence))
    if args.only in {"all", "demo"}:
        generated.extend(build_demo_materials(evidence))
    if not args.skip_pdf:
        for path in list(generated):
            if path.suffix.lower() == ".docx":
                generated.append(convert_docx_to_pdf(path))
    print(json.dumps({"generated": [str(path.relative_to(ROOT)) for path in generated]}, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Document build failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
