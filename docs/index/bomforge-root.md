# bomforge: root folder

<!-- wiki-index:start -->
Back to the [[doc/index/bomforge|repo map]].

## export

- `export_layout.py` -- It defines functions for generating export directory paths, file names, print sheets, and validating export directories.
- `export_runner.py` -- It defines build_argv and run_export to launch cadforge.export as a child process with threaded line streaming.

## rebuild

- `rebuild_server.py` -- Serves an HTML status page and an SSE event stream for a rebuild state.
- `rebuild_state.py` -- It defines a RebuildState class tracking per-config idle, rebuilding, failed, and watch-down states with a dirty flag and timestamp.
- `rebuild_watch.py` -- A Python module implementing an event-driven file watcher using watchdog that emits rebuild requests.

## test

- `test_rebuild_server.py` -- Tests the status page content and the SSE event stream behavior.
- `test_rebuild_state.py` -- A Python test file containing unit tests for the RebuildState state machine class.
- `test_rebuild_watch.py` -- Unit tests verifying the file watcher's callback invocation, glob matching, error handling, and absence of polling constructs.

## other

- `FORMAT.md` -- The file describes a draft BOM format with options, BOM, layout, and watch key specifications.
- `LICENSE` -- It grants MIT license permissions for software copyrighted in 2026 by Grimmethy, including standard disclaimers and conditions.
- `README.md` -- A README describing a bomforge tool with a project scanner that lists repos containing bom files.
- `requirements.txt` -- a note that only says "watchdog"
<!-- wiki-index:end -->
