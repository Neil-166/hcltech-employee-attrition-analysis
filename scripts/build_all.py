#!/usr/bin/env python3
"""Run the reproducible local build without claiming unavailable native tools.

This helper intentionally does not download data, publish to GitHub, create a
PBIX file, execute Oracle SQL, or record a video.  Those activities need their
own authenticated/native environments.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = Path("/Users/neildua/.cache/codex-runtimes/codex-primary-runtime/dependencies")
DOC_PYTHON = RUNTIME / "python/bin/python3"
NODE = RUNTIME / "node/bin/node"


def executable(preferred: Path, fallback: str) -> str:
    """Use the bundled document runtime when available, otherwise a fallback."""

    return str(preferred) if preferred.is_file() else fallback


def run(label: str, command: list[str]) -> None:
    """Run one evidence-producing stage and stop on the first genuine failure."""

    print(f"\n== {label} ==")
    completed = subprocess.run(command, cwd=ROOT, check=False)
    if completed.returncode:
        raise SystemExit(f"{label} failed with exit code {completed.returncode}.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite-presentation", action="store_true", help="Deliberately regenerate the editable PPTX/PDF.")
    parser.add_argument("--skip-presentation", action="store_true", help="Reuse an already validated presentation instead of rebuilding it.")
    args = parser.parse_args()
    if args.overwrite_presentation and args.skip_presentation:
        parser.error("Choose either --overwrite-presentation or --skip-presentation, not both.")

    py = sys.executable
    doc_py = executable(DOC_PYTHON, py)
    node = executable(NODE, "node")
    presentation = ROOT / "presentation/Employee_Attrition_Presentation.pptx"
    if presentation.exists() and not args.skip_presentation and not args.overwrite_presentation:
        parser.error("Presentation already exists. Use --skip-presentation or --overwrite-presentation explicitly.")

    run("Python analysis", [py, "scripts/run_analysis.py"])
    run("Automated tests", [py, "scripts/run_tests.py"])
    run("Executed notebook", [py, "scripts/export_notebook.py"])
    run("SQL and Power BI static audit", [py, "scripts/validate_sql_powerbi_assets.py"])
    run("Supplementary reports", [py, "scripts/build_supplemental_reports.py"])
    run("SRS, quality, viva, and demo documents", [doc_py, "scripts/build_documents.py", "--only", "all"])
    run("Analytical Excel workbook", [node, "scripts/build_excel_report.mjs"])
    if not args.skip_presentation:
        run("Presentation", [node, "scripts/build_presentation.mjs", "--overwrite"])
    run("Initial portal assembly", [py, "scripts/prepare_submission.py"])
    run("Initial portal verification", [py, "scripts/verify_submission.py"])
    run("Final traceability report", [py, "scripts/build_supplemental_reports.py", "--final-package-ready"])
    run("Final SRS refresh", [doc_py, "scripts/build_documents.py", "--only", "srs"])
    run("Final portal assembly", [py, "scripts/prepare_submission.py"])
    run("Final portal verification", [py, "scripts/verify_submission.py"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
