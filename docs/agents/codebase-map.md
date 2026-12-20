# Codebase Map

Where each file of bomforge is, and what it is for. Written once by the wiki index from git's file list; add or correct
rows by hand. The last column of each table, Context, holds wiki links only.

## Section 1 — root folder

| File | What it is for | Context |
|---|---|---|
| `export_layout.py` | It defines functions for generating export directory paths, file names, print sheets, and validating export directories. | [[doc/index/bomforge-root]] |
| `export_runner.py` | It defines build_argv and run_export to launch cadforge.export as a child process with threaded line streaming. | [[doc/index/bomforge-root]] |
| `FORMAT.md` | The file describes a draft BOM format with options, BOM, layout, and watch key specifications. | [[doc/index/bomforge-root]] |
| `LICENSE` | It grants MIT license permissions for software copyrighted in 2026 by Grimmethy, including standard disclaimers and conditions. | [[doc/index/bomforge-root]] |
| `README.md` | A bill-of-materials tooling repo holding only a format document with no code yet. | [[doc/index/bomforge-root]] |

## Section 2 — `docs/`

| File | What it is for | Context |
|---|---|---|
| `docs/export-output-structure.md` | It describes the directory structure, rules, and implementation status of the cadforge export output. | [[doc/index/bomforge-docs]] |

## Section 3 — `tests/`

| File | What it is for | Context |
|---|---|---|
| `tests/test_export_layout.py` | Tests for export_layout covering directory paths, file names, sheet rendering, and export validation. | [[doc/index/bomforge-tests]] |
| `tests/test_export_runner.py` | Tests for build_argv and run_export using a fixture stub, verifying argument construction, subprocess execution, and output handling. | [[doc/index/bomforge-tests]] |

## Section 4 — `tests/fixtures/`

| File | What it is for | Context |
|---|---|---|
| `tests/fixtures/fake_cadforge_export.py` | A Python script that prints its argv as JSON, two progress lines, one warning to stderr, and exits with a code from an environment variable. | [[doc/index/bomforge-tests-fixtures]] |
