"""Tests for export_layout. Temp directories only; cadforge is never run."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import export_layout as el

MANIFEST = {
    "config": "cfg-a",
    "date": "2026-12-16",
    "short_commit": "abc1234",
    "pieces": ["bracket", "lid"],
}


def write_valid_export(base: Path, manifest=MANIFEST) -> Path:
    d = el.export_dir_for(base, manifest["config"], manifest["date"], manifest["short_commit"])
    d.mkdir(parents=True)
    (d / el.MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    for piece in manifest["pieces"]:
        for fmt in el.GEOMETRY_FORMATS:
            (d / el.piece_file_name(piece, fmt)).write_bytes(b"x")
    for name in el.print_sheet_file_names().values():
        (d / name).write_text("sheet", encoding="utf-8")
    return d


class LayoutTests(unittest.TestCase):
    def test_export_dir_follows_spec(self):
        d = el.export_dir_for("/out", "cfg-a", "2026-12-16", "abc1234")
        self.assertEqual(d, Path("/out/print/cfg-a/2026-12-16-abc1234"))

    def test_bad_segments_rejected(self):
        for bad in ["", "a/b", "a\\b", "a\x00b", ".hidden", ".."]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    el.export_dir_for("/out", bad, "2026-12-16", "abc1234")
                with self.assertRaises(ValueError):
                    el.export_dir_for("/out", "cfg-a", "2026-12-16", bad)

    def test_bad_date_rejected(self):
        for bad in ["2026-1-6", "20261216", "2026-12-16T00", ""]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    el.export_dir_for("/out", "cfg-a", bad, "abc1234")

    def test_piece_file_names(self):
        self.assertEqual(el.piece_file_name("lid", "3mf"), "lid.3mf")
        self.assertEqual(el.piece_file_name("lid", "step"), "lid.step")
        with self.assertRaises(ValueError):
            el.piece_file_name("lid", "obj")
        with self.assertRaises(ValueError):
            el.piece_file_name("../lid", "stl")

    def test_expected_files_cover_tree(self):
        names = el.expected_files(MANIFEST)
        self.assertIn("manifest.json", names)
        self.assertIn("print-sheet.md", names)
        self.assertIn("print-sheet.html", names)
        self.assertIn("bracket.3mf", names)
        self.assertIn("lid.step", names)
        self.assertEqual(len(names), 1 + 2 * 3 + 2)


class SheetTests(unittest.TestCase):
    def test_markdown_lists_every_piece(self):
        md = el.render_print_sheet_markdown(MANIFEST)
        self.assertIn("| bracket | bracket.3mf | bracket.stl | bracket.step |", md)
        self.assertIn("| lid | lid.3mf | lid.stl | lid.step |", md)

    def test_html_escapes_piece_names(self):
        m = dict(MANIFEST, pieces=["<x>"])
        page = el.render_print_sheet_html(m)
        self.assertIn("&lt;x&gt;", page)
        self.assertNotIn("<x>", page)

    def test_renderers_are_deterministic(self):
        self.assertEqual(
            el.render_print_sheet_html(MANIFEST), el.render_print_sheet_html(MANIFEST)
        )
        self.assertEqual(
            el.render_print_sheet_markdown(MANIFEST), el.render_print_sheet_markdown(MANIFEST)
        )


class ValidateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_valid_directory_has_no_problems(self):
        d = write_valid_export(Path(self.tmp))
        self.assertEqual(el.validate_export_dir(d, MANIFEST), [])

    def test_missing_html_sheet_reported(self):
        d = write_valid_export(Path(self.tmp))
        (d / "print-sheet.html").unlink()
        problems = el.validate_export_dir(d, MANIFEST)
        self.assertEqual(problems, ["missing file: print-sheet.html"])

    def test_missing_step_reported(self):
        d = write_valid_export(Path(self.tmp))
        (d / "lid.step").unlink()
        self.assertIn("missing file: lid.step", el.validate_export_dir(d, MANIFEST))

    def test_empty_sheet_reported(self):
        d = write_valid_export(Path(self.tmp))
        (d / "print-sheet.md").write_text("", encoding="utf-8")
        self.assertIn("empty file: print-sheet.md", el.validate_export_dir(d, MANIFEST))

    def test_wrong_directory_name_reported(self):
        d = write_valid_export(Path(self.tmp))
        renamed = d.parent / "2026-01-01-zzz"
        d.rename(renamed)
        problems = el.validate_export_dir(renamed, MANIFEST)
        self.assertTrue(any("directory name" in p for p in problems))

    def test_manifest_mismatch_reported(self):
        d = write_valid_export(Path(self.tmp))
        other = dict(MANIFEST, pieces=["bracket"])
        (d / el.MANIFEST_NAME).write_text(json.dumps(other), encoding="utf-8")
        problems = el.validate_export_dir(d, MANIFEST)
        self.assertIn("manifest.json piece list does not match manifest", problems)

    def test_missing_directory_reported(self):
        d = Path(self.tmp) / "print" / "cfg-a" / "2026-12-16-abc1234"
        self.assertTrue(any("missing" in p for p in el.validate_export_dir(d, MANIFEST)))


if __name__ == "__main__":
    unittest.main()
