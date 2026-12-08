"""Execute pytest and turn its real JUnit evidence into project deliverables."""

from __future__ import annotations

import csv
import subprocess
import sys
import xml.etree.ElementTree as element_tree
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
JUNIT_PATH = OUTPUTS / "pytest_results.xml"
LOG_PATH = OUTPUTS / "pytest_run.log"
CSV_PATH = OUTPUTS / "test_results.csv"
PDF_PATH = OUTPUTS / "Test_Report.pdf"

EXPECTATIONS = {
    "test_missing_tenure_is_detected_retained_and_grouped_unknown": "Missing tenure is retained, grouped as Unknown, and does not break KPI counting.",
    "test_exact_duplicate_row_is_removed": "A fully repeated employee record is removed once.",
    "test_repeated_employee_id_keeps_first_record": "A repeated EmployeeNumber keeps the first source-order record.",
    "test_blank_department_is_explicitly_unknown": "A blank department maps to Unknown and the employee remains counted.",
    "test_invalid_attrition_is_not_coerced_to_a_real_status": "An invalid attrition label remains unknown rather than Yes or No.",
    "test_empty_dataset_does_not_crash": "An empty valid-schema data set returns a safe unavailable rate.",
    "test_negative_tenure_and_invalid_salary_become_unknown": "Negative tenure and non-positive salary become Unknown group values without deleting the employee.",
    "test_pipeline_exports_required_analytical_csvs": "The data-only pipeline creates readable required analytical CSVs with the verified schema.",
    "test_salary_band_boundary_conditions": "Every salary-band boundary maps to the specified label.",
    "test_tenure_group_boundary_conditions": "Every tenure-group boundary maps to the specified label.",
    "test_age_group_boundaries": "Every age-group boundary maps to the specified label.",
    "test_iqr_outlier_rule_is_correct_and_does_not_remove_record": "The 1.5×IQR rule flags unusual income while retaining the record.",
    "test_required_derived_column_order_is_stable": "The seven derived fields are appended in the published order.",
    "test_kpis_are_calculated_from_rows": "KPI totals and rates equal hand-checkable source-row arithmetic.",
    "test_safe_percentage_handles_zero_denominator": "A zero denominator returns unavailable rather than an error.",
    "test_single_employee_department_rates_are_valid": "One-person departments yield exact 100% or 0% attrition rates and a small-group marker.",
}

DISPLAY_NAMES = {
    "test_missing_tenure_is_detected_retained_and_grouped_unknown": "TC-01 Missing tenure",
    "test_exact_duplicate_row_is_removed": "Exact duplicate row",
    "test_repeated_employee_id_keeps_first_record": "Duplicate employee ID",
    "test_blank_department_is_explicitly_unknown": "Missing department",
    "test_invalid_attrition_is_not_coerced_to_a_real_status": "Invalid attrition label",
    "test_empty_dataset_does_not_crash": "Empty dataset",
    "test_negative_tenure_and_invalid_salary_become_unknown": "Negative tenure and invalid salary",
    "test_pipeline_exports_required_analytical_csvs": "Analytical CSV exports",
    "test_salary_band_boundary_conditions": "Salary-band boundaries",
    "test_tenure_group_boundary_conditions": "Tenure-group boundaries",
    "test_age_group_boundaries": "Age-group boundaries",
    "test_iqr_outlier_rule_is_correct_and_does_not_remove_record": "TC-02 Salary outlier handling",
    "test_required_derived_column_order_is_stable": "Derived-field order",
    "test_kpis_are_calculated_from_rows": "KPI arithmetic",
    "test_safe_percentage_handles_zero_denominator": "Zero denominator",
    "test_single_employee_department_rates_are_valid": "TC-03 Single-employee department",
}


def parse_junit(path: Path) -> list[dict[str, str]]:
    """Parse the test outcome emitted by pytest instead of assuming a result."""

    root = element_tree.parse(path).getroot()
    results: list[dict[str, str]] = []
    for case in root.iter("testcase"):
        name = case.attrib.get("name", "Unnamed test")
        failure = case.find("failure")
        error = case.find("error")
        skipped = case.find("skipped")
        if failure is not None:
            status, actual = "Failed", (failure.attrib.get("message") or "Assertion failure")[:250]
        elif error is not None:
            status, actual = "Error", (error.attrib.get("message") or "Execution error")[:250]
        elif skipped is not None:
            status, actual = "Skipped", (skipped.attrib.get("message") or "Skipped by pytest")[:250]
        else:
            status, actual = "Passed", "All assertions passed in pytest."
        results.append(
            {
                "TestName": DISPLAY_NAMES.get(name, name),
                "ExpectedResult": EXPECTATIONS.get(name, "All assertions in the test pass."),
                "ActualResult": actual,
                "Status": status,
                "DurationSeconds": case.attrib.get("time", ""),
                "Evidence": "outputs/pytest_results.xml",
            }
        )
    return results


def write_pdf(results: list[dict[str, str]], return_code: int) -> None:
    """Create a compact report that faithfully reflects the parsed pytest result."""

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=7.5, leading=9))
    document = SimpleDocTemplate(
        str(PDF_PATH), pagesize=A4, leftMargin=1.25 * cm, rightMargin=1.25 * cm, topMargin=1.25 * cm, bottomMargin=1.25 * cm
    )
    passed = sum(row["Status"] == "Passed" for row in results)
    status = "PASS" if return_code == 0 and passed == len(results) else "REVIEW"
    story = [
        Paragraph("Employee Attrition Analysis: Automated Test Report", styles["Title"]),
        Paragraph(
            f"Executed {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}. "
            f"Pytest exit code: {return_code}. Overall status: {status}. "
            f"Passed: {passed}/{len(results)}.",
            styles["BodyText"],
        ),
        Spacer(1, 0.35 * cm),
    ]
    table_rows = [["Test", "Expected", "Actual", "Status"]]
    for row in results:
        table_rows.append(
            [
                Paragraph(row["TestName"], styles["Small"]),
                Paragraph(row["ExpectedResult"], styles["Small"]),
                Paragraph(row["ActualResult"], styles["Small"]),
                Paragraph(row["Status"], styles["Small"]),
            ]
        )
    table = Table(table_rows, colWidths=[4.1 * cm, 7.1 * cm, 5.2 * cm, 1.5 * cm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("ALIGN", (-1, 1), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(table)
    story.extend(
        [
            Spacer(1, 0.35 * cm),
            Paragraph("Evidence: outputs/pytest_results.xml and outputs/pytest_run.log", styles["Small"]),
        ]
    )
    document.build(story)


def main() -> int:
    """Run the tests and return pytest's genuine exit status."""

    OUTPUTS.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, "-m", "pytest", "--junitxml", str(JUNIT_PATH)]
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    LOG_PATH.write_text(completed.stdout + "\n" + completed.stderr, encoding="utf-8")
    if not JUNIT_PATH.exists():
        raise RuntimeError("pytest did not create JUnit evidence; refusing to create a test report.")
    results = parse_junit(JUNIT_PATH)
    with CSV_PATH.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(results[0]) if results else ["TestName", "Status"])
        writer.writeheader()
        writer.writerows(results)
    write_pdf(results, completed.returncode)
    print(completed.stdout, end="")
    if completed.stderr:
        print(completed.stderr, file=sys.stderr, end="")
    print(f"Wrote {CSV_PATH.relative_to(ROOT)} and {PDF_PATH.relative_to(ROOT)}")
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
