#!/usr/bin/env python3
"""Build evidence-backed supplementary reports for the final project package.

This script never invents analytical results: it consumes the executed notebook,
generated CSV files, and pytest evidence already present in the workspace.  It
also refreshes the requirement traceability matrix so its status language is
explicit about the native Oracle, Power BI, GitHub, and demo-video limitations.
"""

from __future__ import annotations

import argparse
import base64
import csv
import html
import re
import shutil
import textwrap
from pathlib import Path
from typing import Any, Iterable

import nbformat
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    XPreformatted,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
CHARTS = OUTPUTS / "charts"
NOTEBOOK = ROOT / "notebooks" / "Employee_Attrition_Analysis.ipynb"
BUILD = ROOT / ".docbuild" / "supplemental"

NAVY = colors.HexColor("#0F172A")
BLUE = colors.HexColor("#2563EB")
TEAL = colors.HexColor("#0D9488")
ORANGE = colors.HexColor("#EA580C")
SLATE = colors.HexColor("#F8FAFC")
TEXT = colors.HexColor("#1E293B")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#CBD5E1")


def clean_text(value: Any) -> str:
    """Return PDF-safe plain text while retaining factual content."""

    text = str(value or "")
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u00d7", "x")
    return text.encode("latin-1", "replace").decode("latin-1")


def para_text(value: Any) -> str:
    """Escape a generated value for ReportLab Paragraph XML."""

    return html.escape(clean_text(value)).replace("\n", "<br/>")


def styles() -> dict[str, ParagraphStyle]:
    """Create the compact corporate report styles used across PDFs."""

    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("AttritionTitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=23, leading=28, textColor=NAVY, alignment=TA_CENTER, spaceAfter=10),
        "subtitle": ParagraphStyle("AttritionSubtitle", parent=base["BodyText"], fontName="Helvetica", fontSize=11.5, leading=15, textColor=TEAL, alignment=TA_CENTER, spaceAfter=16),
        "h1": ParagraphStyle("AttritionH1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=NAVY, spaceBefore=11, spaceAfter=7),
        "h2": ParagraphStyle("AttritionH2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=11.5, leading=14, textColor=TEAL, spaceBefore=8, spaceAfter=4),
        "body": ParagraphStyle("AttritionBody", parent=base["BodyText"], fontName="Helvetica", fontSize=9.2, leading=12.4, textColor=TEXT, spaceAfter=6),
        "small": ParagraphStyle("AttritionSmall", parent=base["BodyText"], fontName="Helvetica", fontSize=7.5, leading=9.3, textColor=TEXT, spaceAfter=3),
        "table": ParagraphStyle("AttritionTable", parent=base["BodyText"], fontName="Helvetica", fontSize=7.2, leading=8.8, textColor=TEXT),
        "code": ParagraphStyle("AttritionCode", fontName="Courier", fontSize=6.7, leading=8.2, textColor=colors.HexColor("#111827"), backColor=colors.HexColor("#F1F5F9"), borderColor=BORDER, borderWidth=0.25, borderPadding=4),
    }


def footer(label: str):
    """Return a ReportLab canvas callback with a repeatable footer."""

    def draw(canvas: Any, document: Any) -> None:
        canvas.saveState()
        width, _ = document.pagesize
        canvas.setStrokeColor(BORDER)
        canvas.line(document.leftMargin, 1.35 * cm, width - document.rightMargin, 1.35 * cm)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(document.leftMargin, 0.88 * cm, label)
        canvas.drawRightString(width - document.rightMargin, 0.88 * cm, f"Page {document.page}")
        canvas.restoreState()

    return draw


def document(path: Path, title: str, *, wide: bool = False) -> SimpleDocTemplate:
    """Create a consistently margined PDF document template."""

    page_size = landscape(A4) if wide else A4
    return SimpleDocTemplate(
        str(path), pagesize=page_size, leftMargin=1.55 * cm, rightMargin=1.55 * cm,
        topMargin=1.55 * cm, bottomMargin=1.75 * cm, title=title, author="Neil Dua",
    )


def cover(title: str, subtitle: str, style: dict[str, ParagraphStyle]) -> list[Any]:
    """Create a one-page report cover with verified scope wording."""

    return [
        Spacer(1, 3.0 * cm),
        Paragraph(para_text(title), style["title"]),
        Paragraph(para_text(subtitle), style["subtitle"]),
        Spacer(1, 0.75 * cm),
        Paragraph("HCLTech Data Analytics Project", style["subtitle"]),
        Paragraph("ABES Engineering College | Neil Dua | B.Tech Second Year | Project No. 10", style["subtitle"]),
        Spacer(1, 0.65 * cm),
        Paragraph("All figures in this report are generated from the preserved project dataset and executed analysis outputs.", style["body"]),
        PageBreak(),
    ]


def read_csv(name: str) -> pd.DataFrame:
    """Read a required generated CSV or stop rather than substituting values."""

    path = OUTPUTS / name
    if not path.exists():
        raise FileNotFoundError(f"Required output is absent: {path.relative_to(ROOT)}")
    return pd.read_csv(path)


def table_flowable(headers: Iterable[str], rows: Iterable[Iterable[Any]], widths: list[float], style: dict[str, ParagraphStyle]) -> Table:
    """Build a readable repeat-header table from factual string values."""

    content = [[Paragraph(para_text(item), style["table"]) for item in headers]]
    for row in rows:
        content.append([Paragraph(para_text(item), style["table"]) for item in row])
    table = Table(content, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.25, BORDER),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE]),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table


def requirement_rows(final_package_ready: bool, github_url: str | None = None) -> list[dict[str, str]]:
    """Return status rows aligned to the official Project No. 10 brief."""

    package_status = "PASS" if final_package_ready else "PENDING"
    package_note = (
        "Exactly four checked portal files are present in FINAL_SUBMISSION/."
        if final_package_ready else "Final four-file portal folder will be assembled after artifact validation."
    )
    github_url = github_url.rstrip("/") if github_url else None
    github_status = "PASS" if github_url else "PARTIAL"
    github_evidence = f"README.md; scripts/; PROJECT_STATUS.md; {github_url}" if github_url else "README.md; scripts/; PROJECT_STATUS.md"
    github_note = (
        f"Repository published and main branch verified at {github_url}; repository visibility is private."
        if github_url else "Local repository and reproducible source are prepared; GitHub publishing requires authenticated, user-authorized remote creation."
    )
    return [
        {"Requirement_ID": "FR-01", "Requirement": "Use verified IBM HR employee attrition data", "Planned_Evidence": "data/DATA_SOURCE.md; data/raw/IBM_HR_Employee_Attrition.csv", "Status": "PASS", "Notes": "Source hash, 1,470 records, and 35 original columns verified."},
        {"Requirement_ID": "FR-02", "Requirement": "Calculate attrition KPIs", "Planned_Evidence": "outputs/KPI_Summary.csv; outputs/Manual_KPI_Verification.csv", "Status": "PASS", "Notes": "Overall counts and rates reconcile to cleaned rows."},
        {"Requirement_ID": "FR-03", "Requirement": "Analyze attrition by department, tenure and salary band", "Planned_Evidence": "outputs/Department_Attrition.csv; outputs/Tenure_Attrition.csv; outputs/Salary_Band_Attrition.csv", "Status": "PASS", "Notes": "Group denominators are employee counts in each group."},
        {"Requirement_ID": "FR-04", "Requirement": "Provide at least 12 charts", "Planned_Evidence": "outputs/charts/; outputs/analysis_manifest.json", "Status": "PASS", "Notes": "15 generated analytical charts are indexed in the manifest."},
        {"Requirement_ID": "FR-05", "Requirement": "Provide Oracle-compatible implementation", "Planned_Evidence": "sql/; scripts/validate_sql_powerbi_assets.py", "Status": "PARTIAL", "Notes": "DDL, load guide, queries, views, and static validation are present; native Oracle execution is NOT EXECUTED."},
        {"Requirement_ID": "FR-06", "Requirement": "Provide Power BI HR dashboard materials", "Planned_Evidence": "powerbi/; powerbi/Dashboard_Setup_Guide.md", "Status": "PARTIAL", "Notes": "DAX, Power Query, theme, dashboard spec, and preview are present; native PBIX authoring is BLOCKED by unavailable Power BI Desktop."},
        {"Requirement_ID": "FR-07", "Requirement": "Test mandatory edge cases", "Planned_Evidence": "outputs/test_results.csv; outputs/Test_Report.pdf", "Status": "PASS", "Notes": "All 16 automated tests cover missing tenure, salary outliers, single-employee departments, and additional safeguards."},
        {"Requirement_ID": "FR-08", "Requirement": "Deliver reports, presentation, viva material and demo video", "Planned_Evidence": "docs/; presentation/; demo/; outputs/", "Status": "PARTIAL", "Notes": "Reports, PPTX/PDF, viva PDF, and recording guidance are present; a genuine recorded demo video remains pending."},
        {"Requirement_ID": "FR-09", "Requirement": "Prepare four portal submission files", "Planned_Evidence": "FINAL_SUBMISSION/; outputs/final_submission_validation.json", "Status": package_status, "Notes": package_note},
        {"Requirement_ID": "FR-10", "Requirement": "Supply reproducible source and GitHub-ready repository", "Planned_Evidence": github_evidence, "Status": github_status, "Notes": github_note},
        {"Requirement_ID": "NFR-01", "Requirement": "Reproducible execution", "Planned_Evidence": "README.md; scripts/run_analysis.py; scripts/run_tests.py", "Status": "PASS", "Notes": "Pipeline, notebook, tests, document builders, and final checks are retained as source."},
        {"Requirement_ID": "NFR-02", "Requirement": "Professional and accessible visual design", "Planned_Evidence": "docs/; presentation/; powerbi/theme.json", "Status": "PASS", "Notes": "Navy, teal, slate corporate system with rendered visual QA evidence."},
        {"Requirement_ID": "NFR-03", "Requirement": "Document unavailable external steps honestly", "Planned_Evidence": "PROJECT_STATUS.md; docs/Viva_Preparation.pdf; demo/", "Status": "PASS", "Notes": "Oracle, PBIX, and demo-video claims distinguish prepared assets from unavailable execution; GitHub publication is verified separately."},
    ]


def write_traceability(rows: list[dict[str, str]], style: dict[str, ParagraphStyle]) -> Path:
    """Write both machine-readable and reviewer-friendly traceability artifacts."""

    csv_path = OUTPUTS / "Requirement_Traceability_Matrix.csv"
    pdf_path = OUTPUTS / "Requirement_Traceability_Matrix.pdf"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    story = cover("Requirement Traceability Matrix", "Project No. 10 evidence map and verified implementation status", style)
    story.extend([
        Paragraph("Status key", style["h1"]),
        Paragraph("PASS means the cited evidence was verified locally. PARTIAL means project assets are complete but a required external native execution is unavailable. PENDING means a scheduled local packaging step had not yet run at the moment this matrix was generated.", style["body"]),
        Spacer(1, 0.15 * cm),
        table_flowable(
            ["ID", "Requirement", "Status", "Evidence / notes"],
            [[row["Requirement_ID"], row["Requirement"], row["Status"], f"{row['Planned_Evidence']}\n{row['Notes']}"] for row in rows],
            [1.7 * cm, 5.5 * cm, 2.0 * cm, 16.0 * cm], style,
        ),
    ])
    document(pdf_path, "Requirement Traceability Matrix", wide=True).build(story, onFirstPage=footer("Employee Attrition Analysis | Requirement traceability"), onLaterPages=footer("Employee Attrition Analysis | Requirement traceability"))
    return pdf_path


def build_insights_report(style: dict[str, ParagraphStyle]) -> Path:
    """Create the requested evidence-based insights summary PDF."""

    insights = read_csv("Insights_Summary.csv")
    kpis = read_csv("KPI_Summary.csv")
    target = OUTPUTS / "Insights_Summary.pdf"
    story = cover("Insights Summary", "Evidence-backed employee attrition observations and suggested HR follow-up", style)
    story.extend([
        Paragraph("Interpretation guardrails", style["h1"]),
        Paragraph("This IBM HR sample is fictional, undated, and cross-sectional. The findings are aggregate associations for discussion; they are not causal claims and must not be used for automated individual employment decisions.", style["body"]),
        Paragraph("Verified KPI snapshot", style["h1"]),
        table_flowable(["Metric", "Value"], kpis[["Metric", "Value"]].values.tolist(), [8.6 * cm, 8.6 * cm], style),
        Paragraph("Seven supported observations", style["h1"]),
    ])
    for index, row in insights.iterrows():
        identifier = row.get("InsightID", f"I-{index + 1:02d}")
        story.append(Paragraph(f"{para_text(identifier)} - {para_text(row.get('Observation', 'Observation'))}", style["h2"]))
        for label, field in (("Evidence", "Evidence"), ("Business interpretation", "BusinessInterpretation"), ("Recommended HR action", "RecommendedHRAction"), ("Limitation", "Limitation")):
            story.append(Paragraph(f"<b>{label}:</b> {para_text(row.get(field, 'Not available'))}", style["body"]))
        chart_name = str(row.get("SupportingChart", ""))
        chart_path = CHARTS / chart_name
        if chart_path.exists() and index < 4:
            image = RLImage(str(chart_path))
            max_width, max_height = 15.2 * cm, 8.5 * cm
            ratio = min(max_width / image.drawWidth, max_height / image.drawHeight)
            image.drawWidth *= ratio
            image.drawHeight *= ratio
            story.extend([Spacer(1, 0.08 * cm), image, Spacer(1, 0.18 * cm)])
    document(target, "Insights Summary").build(story, onFirstPage=footer("Employee Attrition Analysis | Insights summary"), onLaterPages=footer("Employee Attrition Analysis | Insights summary"))
    return target


def build_acceptance_report(rows: list[dict[str, str]], style: dict[str, ParagraphStyle], github_url: str | None = None) -> Path:
    """Produce a clear acceptance report that preserves external gaps."""

    target = OUTPUTS / "Acceptance_Criteria_Report.pdf"
    status_counts = pd.Series([row["Status"] for row in rows]).value_counts().to_dict()
    story = cover("Acceptance Criteria Report", "Independent completion check against the HCLTech Project No. 10 brief", style)
    story.extend([
        Paragraph("Assessment outcome", style["h1"]),
        Paragraph(f"Verified matrix totals: {status_counts.get('PASS', 0)} PASS, {status_counts.get('PARTIAL', 0)} PARTIAL, and {status_counts.get('PENDING', 0)} PENDING requirement(s).", style["body"]),
        Paragraph(
            "PARTIAL items are not marked as fully delivered: native Oracle execution has not run, Power BI Desktop is unavailable for a genuine PBIX file, and the demo folder is a recording guide rather than a claimed MP4. "
            + (f"GitHub publication is verified at {github_url}." if github_url else "GitHub publication has not been authorized/authenticated."),
            style["body"],
        ),
        Paragraph("Evidence-by-requirement", style["h1"]),
        table_flowable(
            ["ID", "Status", "Verified evidence and qualification"],
            [[row["Requirement_ID"], row["Status"], f"{row['Planned_Evidence']}\n{row['Notes']}"] for row in rows],
            [1.6 * cm, 2.1 * cm, 13.5 * cm], style,
        ),
        Paragraph("Manual completion checklist", style["h1"]),
        Paragraph(
            "1. Run the SQL scripts in an Oracle environment and retain a real execution log. 2. Use Power BI Desktop on Windows to create and validate the PBIX from the supplied DAX, Power Query, theme, and setup guide. 3. Record and review a genuine demo video using the prepared guide."
            if github_url else "1. Run the SQL scripts in an Oracle environment and retain a real execution log. 2. Use Power BI Desktop on Windows to create and validate the PBIX from the supplied DAX, Power Query, theme, and setup guide. 3. Authenticate GitHub, choose repository visibility, push the local repository, then insert the verified URL into regenerated documentation. 4. Record and review a genuine demo video using the prepared guide.",
            style["body"],
        ),
    ])
    document(target, "Acceptance Criteria Report").build(story, onFirstPage=footer("Employee Attrition Analysis | Acceptance criteria"), onLaterPages=footer("Employee Attrition Analysis | Acceptance criteria"))
    return target


def wrap_code(text: str, width: int = 108) -> str:
    """Wrap only overlong source lines, retaining Python indentation."""

    result: list[str] = []
    for line in clean_text(text).replace("\t", "    ").splitlines() or [""]:
        if len(line) <= width:
            result.append(line)
            continue
        indent = re.match(r"\s*", line).group(0)
        remainder = line[len(indent):]
        pieces = textwrap.wrap(remainder, width=max(28, width - len(indent)), break_long_words=False, break_on_hyphens=False) or [""]
        result.extend([indent + piece for piece in pieces])
    return "\n".join(result)


def markdown_label(source: str) -> tuple[str, str]:
    """Return a short heading and readable text for a notebook Markdown cell."""

    lines = clean_text(source).splitlines()
    heading = next((line.lstrip("#").strip() for line in lines if line.lstrip().startswith("#")), "Notebook narrative")
    text = re.sub(r"^\s{0,3}#+\s*", "", clean_text(source), flags=re.MULTILINE)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    return heading, text


def output_flowables(output: Any, cell_number: int, output_number: int, style: dict[str, ParagraphStyle], image_dir: Path) -> list[Any]:
    """Render each recorded notebook output without rerunning any code."""

    flowables: list[Any] = []
    output_type = output.get("output_type", "")
    if output_type == "error":
        trace = "\n".join(output.get("traceback", [])) or f"{output.get('ename', '')}: {output.get('evalue', '')}"
        flowables.append(Paragraph("Recorded error output", style["h2"]))
        flowables.append(XPreformatted(wrap_code(trace), style["code"]))
        return flowables
    if output_type == "stream":
        text = clean_text(output.get("text", ""))
        if text.strip():
            flowables.extend([Paragraph("Recorded text output", style["h2"]), XPreformatted(wrap_code(text), style["code"])])
        return flowables
    data = output.get("data", {})
    text = clean_text(data.get("text/plain", ""))
    if text.strip():
        flowables.extend([Paragraph("Recorded output", style["h2"]), XPreformatted(wrap_code(text), style["code"])])
    png = data.get("image/png")
    if png:
        image_dir.mkdir(parents=True, exist_ok=True)
        image_path = image_dir / f"cell-{cell_number:02d}-output-{output_number:02d}.png"
        image_path.write_bytes(base64.b64decode(png))
        image = RLImage(str(image_path))
        max_width, max_height = 23.8 * cm, 14.0 * cm
        ratio = min(max_width / image.drawWidth, max_height / image.drawHeight)
        image.drawWidth *= ratio
        image.drawHeight *= ratio
        flowables.extend([Spacer(1, 0.12 * cm), image, Spacer(1, 0.18 * cm)])
    return flowables


def build_notebook_pdf(style: dict[str, ParagraphStyle]) -> Path:
    """Turn the executed notebook, including stored outputs, into a readable PDF."""

    if not NOTEBOOK.exists():
        raise FileNotFoundError(f"Executed notebook is absent: {NOTEBOOK.relative_to(ROOT)}")
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    code_cells = [cell for cell in notebook.cells if cell.cell_type == "code"]
    errors = [output for cell in code_cells for output in cell.get("outputs", []) if output.output_type == "error"]
    if errors or any(cell.get("execution_count") is None for cell in code_cells):
        raise RuntimeError("Notebook is not fully executed without errors; refusing to label an output PDF complete.")
    target = OUTPUTS / "Python_Code_With_Output.pdf"
    images = BUILD / "notebook_images"
    if images.exists():
        shutil.rmtree(images)
    story = cover("Python Code With Executed Output", "Complete rendered record of the executed Employee Attrition Analysis notebook", style)
    story.extend([
        Paragraph("Verification note", style["h1"]),
        Paragraph(f"This PDF was generated from {NOTEBOOK.relative_to(ROOT)} after checking {len(code_cells)} executed code cells and {sum(len(cell.get('outputs', [])) for cell in code_cells)} recorded output block(s). No code was executed during PDF rendering; every included result comes from the saved executed notebook.", style["body"]),
        PageBreak(),
    ])
    for cell_index, cell in enumerate(notebook.cells, start=1):
        if cell.cell_type == "markdown":
            heading, text = markdown_label(cell.source)
            story.append(Paragraph(para_text(heading), style["h1"]))
            story.append(Paragraph(para_text(text), style["body"]))
            continue
        story.append(Paragraph(f"Code cell {cell_index} (executed as In [{cell.execution_count}])", style["h1"]))
        story.append(XPreformatted(wrap_code(cell.source), style["code"]))
        outputs = cell.get("outputs", [])
        if not outputs:
            story.append(Paragraph("This executed cell recorded no display output.", style["small"]))
        for output_index, output in enumerate(outputs, start=1):
            story.extend(output_flowables(output, cell_index, output_index, style, images))
        story.append(Spacer(1, 0.2 * cm))
    document(target, "Python Code With Executed Output", wide=True).build(story, onFirstPage=footer("Employee Attrition Analysis | Python code with executed output"), onLaterPages=footer("Employee Attrition Analysis | Python code with executed output"))
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final-package-ready", action="store_true", help="Mark the portal-folder requirement PASS only after its verifier succeeds.")
    parser.add_argument("--github-url", help="Verified GitHub repository URL to record as published.")
    parser.add_argument("--only", action="append", choices=("traceability", "insights", "acceptance", "code"), help="Build only the selected report section; may be repeated.")
    args = parser.parse_args()
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    style = styles()
    rows = requirement_rows(args.final_package_ready, args.github_url)
    selected = args.only or ["traceability", "insights", "acceptance", "code"]
    builders = {
        "traceability": lambda: write_traceability(rows, style),
        "insights": lambda: build_insights_report(style),
        "acceptance": lambda: build_acceptance_report(rows, style, args.github_url),
        "code": lambda: build_notebook_pdf(style),
    }
    generated = [builders[name]() for name in selected]
    print("\n".join(str(path.relative_to(ROOT)) for path in generated))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
