"""Event-driven file watcher that emits rebuild requests.

Watches the parent directory of each supplied glob (so atomic-rename saves,
which replace the target file, are seen) and calls ``callback(config, path)``
for every event whose path matches one of the globs. The globs are passed in
by the caller; nothing is read from a file here. The trigger is the
filesystem event delivered by watchdog's native ``Observer``.
"""

from __future__ import annotations

import fnmatch
import logging
import os
from typing import Any, Callable, Dict, Iterable

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

log = logging.getLogger(__name__)

_GLOB_CHARS = "*?["


def _has_glob(text: str) -> bool:
    return any(c in text for c in _GLOB_CHARS)


def _watch_target(pattern: str):
    """Return ``(directory, recursive)`` to watch for an absolute glob."""
    parts = pattern.split(os.sep)
    for i, part in enumerate(parts):
        if _has_glob(part):
            directory = os.sep.join(parts[:i]) or os.sep
            # A glob in a directory component (or ``**``) can match deeper.
            recursive = i < len(parts) - 1 or "**" in part
            return directory, recursive
    # No glob characters: the pattern is a literal file path.
    return os.path.dirname(pattern) or os.sep, False


class _Handler(FileSystemEventHandler):
    def __init__(self, config: Any, patterns, callback: Callable[[Any, str], None]):
        super().__init__()
        self._config = config
        self._patterns = patterns
        self._callback = callback

    def _matches(self, path: str) -> bool:
        return any(fnmatch.fnmatchcase(path, p) for p in self._patterns)

    def _handle(self, event, path) -> None:
        if event.is_directory or not path:
            return
        path = os.path.abspath(os.fsdecode(path))
        if not self._matches(path):
            return
        try:
            self._callback(self._config, path)
        except Exception:
            log.exception("rebuild callback failed for %s", path)

    def on_created(self, event) -> None:
        self._handle(event, event.src_path)

    def on_modified(self, event) -> None:
        self._handle(event, event.src_path)

    def on_deleted(self, event) -> None:
        self._handle(event, event.src_path)

    def on_moved(self, event) -> None:
        # Atomic-rename saves land here: the saved file is the destination.
        self._handle(event, event.dest_path)


def start_watch(config: Any, globs: Iterable[str], callback: Callable[[Any, str], None]):
    """Start watching and return the running ``Observer``.

    ``callback(config, path)`` is called for each event on a path matching one
    of ``globs``. The caller owns ``stop()`` and ``join()`` on the returned
    observer. Raises ``ValueError`` if a glob's parent directory does not exist.
    """
    patterns = [os.path.abspath(g) for g in globs]
    targets: Dict[str, bool] = {}
    for pattern in patterns:
        directory, recursive = _watch_target(pattern)
        if not os.path.isdir(directory):
            raise ValueError(
                "parent directory %r of glob %r does not exist" % (directory, pattern)
            )
        targets[directory] = targets.get(directory, False) or recursive

    handler = _Handler(config, patterns, callback)
    observer = Observer()
    for directory, recursive in targets.items():
        observer.schedule(handler, directory, recursive=recursive)
    observer.start()
    return observer
