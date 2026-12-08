"""Build, execute, and HTML-export the employee-attrition notebook."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbconvert import HTMLExporter


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_PATH = ROOT / "notebooks" / "Employee_Attrition_Analysis.ipynb"
OUTPUT_HTML = ROOT / "outputs" / "Employee_Attrition_Analysis.html"
KERNEL_ROOT = ROOT / ".tmp" / "jupyter"
KERNEL_NAME = "attrition-analysis"


def install_local_kernel() -> None:
    """Create a workspace-local kernelspec tied to the current virtualenv Python."""

    kernel_dir = KERNEL_ROOT / "kernels" / KERNEL_NAME
    kernel_dir.mkdir(parents=True, exist_ok=True)
    kernel = {
        "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
        "display_name": "Employee Attrition Analysis (.venv)",
        "language": "python",
    }
    (kernel_dir / "kernel.json").write_text(json.dumps(kernel), encoding="utf-8")


def main() -> None:
    """Execute every notebook cell and save embedded outputs plus an HTML review copy."""

    from create_notebook import main as create_notebook  # Local sibling script.

    create_notebook()
    install_local_kernel()
    os.environ["JUPYTER_PATH"] = str(KERNEL_ROOT)
    notebook = nbformat.read(NOTEBOOK_PATH, as_version=4)
    client = NotebookClient(notebook, timeout=900, kernel_name=KERNEL_NAME, resources={"metadata": {"path": str(ROOT)}})
    executed = client.execute()
    nbformat.write(executed, NOTEBOOK_PATH)
    html_exporter = HTMLExporter()
    html_exporter.exclude_input_prompt = True
    html_exporter.exclude_output_prompt = True
    html, _ = html_exporter.from_notebook_node(executed)
    OUTPUT_HTML.write_text(html, encoding="utf-8")
    errors = [
        output
        for cell in executed.cells
        if cell.cell_type == "code"
        for output in cell.get("outputs", [])
        if output.output_type == "error"
    ]
    if errors:
        raise RuntimeError(f"Notebook execution completed with {len(errors)} error outputs.")
    print(f"Executed notebook: {NOTEBOOK_PATH}")
    print(f"HTML review copy: {OUTPUT_HTML}")


if __name__ == "__main__":
    main()
