#!/usr/bin/env python3
"""Assemble the exact four-file HCLTech portal submission package safely."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "FINAL_SUBMISSION"
MANIFEST = ROOT / "outputs" / "final_submission_manifest.json"
FILES = {
    "01_SRS_Employee_Attrition.docx": ROOT / "docs" / "SRS_Employee_Attrition_Analysis.docx",
    "02_Project_Presentation.pdf": ROOT / "presentation" / "Employee_Attrition_Presentation.pdf",
    "03_Python_Code_With_Output.pdf": ROOT / "outputs" / "Python_Code_With_Output.pdf",
    "04_Employee_Attrition_Dataset.csv": ROOT / "data" / "processed" / "Employee_Attrition_Cleaned.csv",
}


def sha256(path: Path) -> str:
    """Return a reproducible file digest without loading an artifact at once."""

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_copy(source: Path, destination: Path) -> None:
    """Copy a verified artifact atomically into the submission folder."""

    descriptor, temporary = tempfile.mkstemp(prefix=f".{destination.name}.", dir=destination.parent)
    try:
        with os.fdopen(descriptor, "wb") as target, source.open("rb") as input_stream:
            shutil.copyfileobj(input_stream, target)
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main() -> int:
    """Validate input paths, copy the four exact files, and write a manifest."""

    missing = [str(path.relative_to(ROOT)) for path in FILES.values() if not path.is_file() or path.stat().st_size == 0]
    if missing:
        raise FileNotFoundError("Refusing to assemble an incomplete portal package: " + ", ".join(missing))
    DESTINATION.mkdir(exist_ok=True)
    unexpected = sorted(path.name for path in DESTINATION.iterdir() if path.name not in FILES)
    if unexpected:
        raise RuntimeError("FINAL_SUBMISSION contains unexpected files; review them instead of deleting automatically: " + ", ".join(unexpected))
    for name, source in FILES.items():
        atomic_copy(source, DESTINATION / name)
    actual = sorted(path.name for path in DESTINATION.iterdir() if path.is_file())
    if actual != sorted(FILES):
        raise RuntimeError("Portal folder does not contain exactly the required four files after assembly.")
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "status": "ASSEMBLED",
        "files": [
            {"name": name, "source": str(source.relative_to(ROOT)), "bytes": (DESTINATION / name).stat().st_size, "sha256": sha256(DESTINATION / name)}
            for name, source in FILES.items()
        ],
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
