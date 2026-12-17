# cadforge export output structure

The export writes one directory per run:

```
<out>/print/<config>/<date>-<short-commit>/
    manifest.json
    print-sheet.md
    print-sheet.html
    <piece>.3mf
    <piece>.stl
    <piece>.step
    ... (three model files for every piece)
```

## Rules

- `<config>` and `<short-commit>` are supplied by the caller. They must be non-empty and must not contain `/`, `\`, NUL, or start with `.`.
- `<date>` is `YYYY-MM-DD`, taken once at export start.
- `<piece>` is the piece name, with the same segment rules as above.
- Pieces are oriented flat by cadforge. This is a cadforge requirement; this layer does not verify geometry.
- `manifest.json` lists `config`, `date`, `short_commit` and `pieces`. It is the source the print sheets and the validator read from.
- Both print-sheet files are generated from the manifest. Piece names are HTML-escaped in the HTML sheet.
- A directory is valid only when every expected file exists and is non-empty, and the on-disk manifest piece list matches the manifest.

## Implemented in

- `export_layout.py`: path and naming functions, sheet renderers, `validate_export_dir`.
- `tests/test_export_layout.py`: unit tests for the above.

## Not yet done

- Wiring the validator into `export_runner.py` (exit nonzero and move failed directories to `_failed/`).
- Zip download (FF-3), commit to master (FF-4), and the print log.
