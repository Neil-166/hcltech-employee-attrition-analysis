#!/usr/bin/env python3
"""Make Artifact Tool's chart Edit Data workbooks readable and source-labelled.

Artifact Tool exports real editable chart workbooks, but its minimal workbook
styles omit an effective typeface.  This narrow post-export step keeps every
value and chart reference intact while setting the workbook's default font and
adding a source note outside each plotted range.  It is deliberately limited
to embedded ``.xlsx`` chart data packages inside a PPTX produced by the local
presentation builder.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


SHEET_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
XML_NS = "http://www.w3.org/XML/1998/namespace"


def qname(name: str) -> str:
    """Build an Office SpreadsheetML qualified XML name."""

    return f"{{{SHEET_NS}}}{name}"


def safe_xml(data: bytes, label: str) -> ET.Element:
    """Parse a bounded trusted Office XML member with a useful error."""

    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError(f"Unable to parse {label}.") from exc


def maximum_row(sheet: ET.Element) -> int:
    """Return the last populated row number in a chart workbook sheet."""

    observed = [int(row.get("r", "0")) for row in sheet.findall(f".//{qname('row')}")]
    return max(observed, default=1)


def inline_cell(address: str, text: str) -> ET.Element:
    """Create a simple inline-string cell without changing shared strings."""

    cell = ET.Element(qname("c"), {"r": address, "t": "inlineStr"})
    inline = ET.SubElement(cell, qname("is"))
    value = ET.SubElement(inline, qname("t"))
    value.set(f"{{{XML_NS}}}space", "preserve")
    value.text = text
    return cell


def set_default_font(styles_xml: bytes, font_family: str) -> bytes:
    """Set the default font used by all existing chart-workbook cells."""

    root = safe_xml(styles_xml, "chart workbook styles")
    fonts = root.find(qname("fonts"))
    if fonts is None:
        fonts = ET.Element(qname("fonts"), {"count": "1"})
        root.insert(0, fonts)
    for child in list(fonts):
        fonts.remove(child)
    font = ET.SubElement(fonts, qname("font"))
    ET.SubElement(font, qname("name"), {"val": font_family})
    ET.SubElement(font, qname("sz"), {"val": "10"})
    ET.SubElement(font, qname("family"), {"val": "2"})
    fonts.set("count", "1")

    for section_name in ("cellStyleXfs", "cellXfs"):
        section = root.find(qname(section_name))
        if section is None:
            section = ET.SubElement(root, qname(section_name), {"count": "1"})
            ET.SubElement(section, qname("xf"))
        for xf in section.findall(qname("xf")):
            xf.set("fontId", "0")
            xf.set("applyFont", "1")
    ET.register_namespace("x", SHEET_NS)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def patch_workbook(data: bytes, font_family: str, source_note: str) -> bytes:
    """Patch styles and append a plain-text source note to an embedded XLSX."""

    with zipfile.ZipFile(io.BytesIO(data)) as source:
        names = source.namelist()
        if "xl/styles.xml" not in names or "xl/worksheets/sheet1.xml" not in names:
            raise ValueError("Embedded chart workbook lacks required styles or sheet data.")
        modified = {
            "xl/styles.xml": set_default_font(source.read("xl/styles.xml"), font_family),
        }
        sheet = safe_xml(source.read("xl/worksheets/sheet1.xml"), "chart workbook sheet")
        sheet_data = sheet.find(qname("sheetData"))
        if sheet_data is None:
            sheet_data = ET.SubElement(sheet, qname("sheetData"))
        note_row_number = maximum_row(sheet) + 2
        note_row = ET.SubElement(sheet_data, qname("row"), {"r": str(note_row_number)})
        note_row.append(inline_cell(f"A{note_row_number}", source_note))
        ET.register_namespace("x", SHEET_NS)
        modified["xl/worksheets/sheet1.xml"] = ET.tostring(sheet, encoding="utf-8", xml_declaration=True)

        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as destination:
            for info in source.infolist():
                destination.writestr(info, modified.get(info.filename, source.read(info.filename)))
    return output.getvalue()


def patch_presentation(source_path: Path, destination_path: Path, font_family: str, sources: dict[str, str]) -> int:
    """Write a new PPTX with source-labelled, font-resolved chart workbooks."""

    if source_path.resolve() == destination_path.resolve():
        raise ValueError("Source and destination PPTX paths must differ.")
    with zipfile.ZipFile(source_path) as source:
        workbook_parts = [name for name in source.namelist() if name.endswith(".xlsx") and "/charts/embeddings/" in name]
        if not workbook_parts:
            raise ValueError("No embedded chart workbooks were found in the source PPTX.")
        missing = [part for part in workbook_parts if part not in sources]
        unexpected = [part for part in sources if part not in workbook_parts]
        if missing or unexpected:
            details = []
            if missing:
                details.append("missing source notes: " + ", ".join(missing))
            if unexpected:
                details.append("unknown workbook parts: " + ", ".join(unexpected))
            raise ValueError("; ".join(details))
        if not source.testzip() is None:
            raise ValueError("The source PPTX has a corrupted ZIP member.")

        destination_path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(prefix=".chart-fonts-", suffix=".pptx", dir=destination_path.parent)
        try:
            with os.fdopen(descriptor, "wb") as stream, zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as destination:
                for info in source.infolist():
                    payload = source.read(info.filename)
                    if info.filename in sources:
                        payload = patch_workbook(payload, font_family, sources[info.filename])
                    destination.writestr(info, payload)
            os.replace(temporary_name, destination_path)
        finally:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)
    return len(workbook_parts)


def main() -> None:
    """Patch the specified local presentation."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--font", required=True)
    parser.add_argument("--source-map", required=True, help="JSON object mapping embedded-workbook paths to source notes.")
    args = parser.parse_args()
    if not re.fullmatch(r"[ -~]{1,128}", args.font.strip()):
        raise ValueError("The workbook font must be a printable non-empty font-family name.")
    try:
        source_map = json.loads(args.source_map)
    except json.JSONDecodeError as exc:
        raise ValueError("--source-map must be a JSON object.") from exc
    if not isinstance(source_map, dict) or not all(isinstance(key, str) and isinstance(value, str) and value.strip() for key, value in source_map.items()):
        raise ValueError("--source-map must map each workbook path to a non-empty text source note.")
    count = patch_presentation(args.source, args.destination, args.font.strip(), source_map)
    print(f"Patched {count} embedded chart workbook(s): {args.destination}")


if __name__ == "__main__":
    main()
