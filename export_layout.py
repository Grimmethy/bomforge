"""Output structure for the cadforge export: print/<config>/<date>-<short-commit>/.

Pure layout, naming, print-sheet rendering and validation. Standard library only.
See docs/export-output-structure.md for the spec.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Dict, List, Mapping

OUTPUT_BASE = "print"
GEOMETRY_FORMATS = ("3mf", "stl", "step")
PRINT_SHEET_STEM = "print-sheet"
MANIFEST_NAME = "manifest.json"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def check_segment(value: str, what: str) -> str:
    """Reject a path segment that is empty, has a separator or NUL, or starts with '.'."""
    if not isinstance(value, str) or value == "":
        raise ValueError(f"{what} must be a non-empty string")
    if "/" in value or "\\" in value or "\x00" in value:
        raise ValueError(f"{what} must not contain a path separator or NUL: {value!r}")
    if value.startswith("."):
        raise ValueError(f"{what} must not start with '.': {value!r}")
    return value


def export_dir_name(date: str, short_commit: str) -> str:
    """Return '<date>-<short-commit>' after validating both parts."""
    if not isinstance(date, str) or not _DATE_RE.match(date):
        raise ValueError(f"date must be YYYY-MM-DD: {date!r}")
    check_segment(short_commit, "short_commit")
    return f"{date}-{short_commit}"


def export_dir_for(out_dir, config: str, date: str, short_commit: str) -> Path:
    """Return <out_dir>/print/<config>/<date>-<short-commit>."""
    check_segment(config, "config")
    return Path(out_dir) / OUTPUT_BASE / config / export_dir_name(date, short_commit)


def piece_file_name(piece: str, fmt: str) -> str:
    """Return '<piece>.<fmt>' for one of the geometry formats."""
    check_segment(piece, "piece")
    if fmt not in GEOMETRY_FORMATS:
        raise ValueError(f"format must be one of {GEOMETRY_FORMATS}: {fmt!r}")
    return f"{piece}.{fmt}"


def print_sheet_file_names() -> Dict[str, str]:
    """Return the markdown and HTML print-sheet file names."""
    return {"md": f"{PRINT_SHEET_STEM}.md", "html": f"{PRINT_SHEET_STEM}.html"}


def expected_files(manifest: Mapping) -> List[str]:
    """Return every file name an export directory must contain for this manifest."""
    names = [MANIFEST_NAME]
    for piece in manifest["pieces"]:
        names.extend(piece_file_name(piece, fmt) for fmt in GEOMETRY_FORMATS)
    names.extend(print_sheet_file_names().values())
    return names


def render_print_sheet_markdown(manifest: Mapping) -> str:
    """Render the print sheet as markdown (deterministic, no model calls)."""
    lines = [
        "# Print sheet",
        "",
        f"- Config: {manifest['config']}",
        f"- Date: {manifest['date']}",
        f"- Commit: {manifest['short_commit']}",
        "",
        "| Piece | 3MF | STL | STEP |",
        "|---|---|---|---|",
    ]
    for piece in manifest["pieces"]:
        cell = str(piece).replace("|", "\\|")
        files = [piece_file_name(piece, fmt).replace("|", "\\|") for fmt in GEOMETRY_FORMATS]
        lines.append(f"| {cell} | {files[0]} | {files[1]} | {files[2]} |")
    return "\n".join(lines) + "\n"


def render_print_sheet_html(manifest: Mapping) -> str:
    """Render the print sheet as HTML; every piece name and field is escaped."""
    esc = html.escape
    rows = []
    for piece in manifest["pieces"]:
        files = [esc(piece_file_name(piece, fmt)) for fmt in GEOMETRY_FORMATS]
        rows.append(
            f"<tr><td>{esc(str(piece))}</td><td>{files[0]}</td>"
            f"<td>{files[1]}</td><td>{files[2]}</td></tr>"
        )
    return (
        "<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\">"
        "<title>Print sheet</title></head><body>\n"
        "<h1>Print sheet</h1>\n"
        f"<p>Config: {esc(str(manifest['config']))}</p>\n"
        f"<p>Date: {esc(str(manifest['date']))}</p>\n"
        f"<p>Commit: {esc(str(manifest['short_commit']))}</p>\n"
        "<table><thead><tr><th>Piece</th><th>3MF</th><th>STL</th><th>STEP</th></tr></thead>\n"
        "<tbody>" + "".join(rows) + "</tbody></table>\n"
        "</body></html>\n"
    )


def validate_export_dir(export_dir, manifest: Mapping) -> List[str]:
    """Return a list of problems; an empty list means the directory is valid."""
    problems: List[str] = []
    d = Path(export_dir)
    try:
        expected_name = export_dir_name(manifest["date"], manifest["short_commit"])
        check_segment(manifest["config"], "config")
    except (KeyError, ValueError) as exc:
        return [f"invalid manifest: {exc}"]
    if d.name != expected_name:
        problems.append(f"directory name {d.name!r} != {expected_name!r}")
    if d.parent.name != manifest["config"]:
        problems.append(f"config directory {d.parent.name!r} != {manifest['config']!r}")
    if d.parent.parent.name != OUTPUT_BASE:
        problems.append(f"base directory {d.parent.parent.name!r} != {OUTPUT_BASE!r}")
    if not d.is_dir():
        return problems + [f"export directory missing: {d}"]

    for name in expected_files(manifest):
        path = d / name
        if not path.is_file():
            problems.append(f"missing file: {name}")
        elif path.stat().st_size == 0:
            problems.append(f"empty file: {name}")

    manifest_path = d / MANIFEST_NAME
    if manifest_path.is_file():
        try:
            on_disk = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            problems.append(f"unreadable {MANIFEST_NAME}: {exc}")
        else:
            if on_disk.get("pieces") != list(manifest["pieces"]):
                problems.append(f"{MANIFEST_NAME} piece list does not match manifest")
    return problems
