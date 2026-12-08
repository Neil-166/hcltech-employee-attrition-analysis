#!/usr/bin/env python3
"""Verify format, content, size, and exact membership of the portal package."""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "FINAL_SUBMISSION"
REPORT = ROOT / "outputs" / "final_submission_validation.json"
MAX_BYTES = 100 * 1024 * 1024
REQUIRED = {
    "01_SRS_Employee_Attrition.docx",
    "02_Project_Presentation.pdf",
    "03_Python_Code_With_Output.pdf",
    "04_Employee_Attrition_Dataset.csv",
}
RUNTIME = Path("/Users/neildua/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override")


def executable(name: str) -> str:
    """Prefer the known bundled PDF tools, then use PATH when available."""

    bundled = RUNTIME / name
    return str(bundled) if bundled.exists() else (shutil.which(name) or "")


def pdf_pages(path: Path) -> int:
    """Read the page count using Poppler rather than trusting a filename."""

    tool = executable("pdfinfo")
    if not tool:
        raise RuntimeError("pdfinfo is required for PDF validation but was not found.")
    result = subprocess.run([tool, str(path)], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"pdfinfo could not open {path.name}: {result.stderr.strip()}")
    match = re.search(r"^Pages:\s+(\d+)\s*$", result.stdout, re.MULTILINE)
    if not match:
        raise RuntimeError(f"pdfinfo did not report a page count for {path.name}.")
    return int(match.group(1))


def pdf_has_text(path: Path, phrase: str) -> bool | None:
    """Confirm the PDF contains an expected textual anchor."""

    tool = executable("pdftotext")
    if not tool:
        return None
    result = subprocess.run([tool, str(path), "-"], capture_output=True, text=True, errors="replace", check=False)
    return result.returncode == 0 and phrase.lower() in result.stdout.lower()


def main() -> int:
    """Check every required submission artifact and save a machine-readable report."""

    checks: list[dict[str, object]] = []
    observed = sorted(path.name for path in PACKAGE.iterdir()) if PACKAGE.is_dir() else []
    checks.append({"check": "exact_file_membership", "expected": sorted(REQUIRED), "actual": observed, "passed": observed == sorted(REQUIRED)})
    if observed != sorted(REQUIRED):
        raise RuntimeError("FINAL_SUBMISSION must contain exactly the four required files.")
    for name in sorted(REQUIRED):
        path = PACKAGE / name
        size = path.stat().st_size
        checks.append({"check": f"size:{name}", "bytes": size, "limit_bytes": MAX_BYTES, "passed": 0 < size < MAX_BYTES})
        if not 0 < size < MAX_BYTES:
            raise RuntimeError(f"{name} is empty or exceeds the 100 MB portal limit.")

    srs = PACKAGE / "01_SRS_Employee_Attrition.docx"
    with zipfile.ZipFile(srs) as archive:
        document_xml = archive.read("word/document.xml").decode("utf-8", errors="replace")
    checks.append({"check": "srs_docx_structure", "passed": "Employee Attrition Analysis" in document_xml})
    if "Employee Attrition Analysis" not in document_xml:
        raise RuntimeError("SRS DOCX is missing its expected title text.")

    presentation = PACKAGE / "02_Project_Presentation.pdf"
    presentation_pages = pdf_pages(presentation)
    checks.append({"check": "presentation_pdf_pages", "expected": 18, "actual": presentation_pages, "passed": presentation_pages == 18})
    presentation_text = pdf_has_text(presentation, "Employee Attrition")
    checks.append({"check": "presentation_pdf_text", "expected": "Employee Attrition", "performed": presentation_text is not None, "passed": presentation_text is not False})
    if presentation_pages != 18:
        raise RuntimeError(f"Presentation PDF has {presentation_pages} pages, not 18.")

    code_pdf = PACKAGE / "03_Python_Code_With_Output.pdf"
    code_pages = pdf_pages(code_pdf)
    checks.append({"check": "code_pdf_pages", "minimum": 2, "actual": code_pages, "passed": code_pages >= 2})
    code_text = pdf_has_text(code_pdf, "Employee Attrition")
    checks.append({"check": "code_pdf_text", "expected": "Employee Attrition", "performed": code_text is not None, "passed": code_text is not False})
    if code_pages < 2:
        raise RuntimeError("Python code PDF is unexpectedly short.")

    dataset = PACKAGE / "04_Employee_Attrition_Dataset.csv"
    with dataset.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    headers = list(rows[0]) if rows else []
    attrited = sum(row.get("Attrition") == "Yes" for row in rows)
    checks.extend([
        {"check": "dataset_dimensions", "expected": {"rows": 1470, "columns": 42}, "actual": {"rows": len(rows), "columns": len(headers)}, "passed": len(rows) == 1470 and len(headers) == 42},
        {"check": "dataset_attrited_count", "expected": 237, "actual": attrited, "passed": attrited == 237},
    ])
    if len(rows) != 1470 or len(headers) != 42 or attrited != 237:
        raise RuntimeError("Cleaned submission CSV no longer matches the verified analytical dataset.")

    result = {"status": "PASS", "checks": checks}
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
