"""Tests for rebuild_watch.start_watch (skipped when watchdog is missing)."""

from __future__ import annotations

import os
import tempfile
import threading
import unittest

try:
    import watchdog  # noqa: F401
    import rebuild_watch
    HAVE_WATCHDOG = True
except ImportError:
    HAVE_WATCHDOG = False

WAIT = 5.0


@unittest.skipUnless(HAVE_WATCHDOG, "watchdog is not installed")
class RebuildWatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = os.path.realpath(self._tmp.name)
        self.observer = None

    def tearDown(self) -> None:
        if self.observer is not None:
            self.observer.stop()
            self.observer.join()

    def _p(self, name: str) -> str:
        return os.path.join(self.root, name)

    def _write(self, name: str, text: str = "x") -> None:
        with open(self._p(name), "w") as f:
            f.write(text)

    def test_matching_write_calls_callback(self):
        got = []
        ev = threading.Event()

        def cb(config, path):
            got.append((config, path))
            ev.set()

        self.observer = rebuild_watch.start_watch("cfg", [self._p("*.src")], cb)
        self._write("a.src")
        self.assertTrue(ev.wait(WAIT))
        self.assertEqual(got[0], ("cfg", self._p("a.src")))

    def test_atomic_rename_save_fires(self):
        self._write("x.src", "old")
        paths = []
        ev = threading.Event()

        def cb(config, path):
            paths.append(path)
            ev.set()

        self.observer = rebuild_watch.start_watch("cfg", [self._p("*.src")], cb)
        self._write("x.tmp", "new")
        os.replace(self._p("x.tmp"), self._p("x.src"))
        self.assertTrue(ev.wait(WAIT))
        self.assertIn(self._p("x.src"), paths)
        self.assertNotIn(self._p("x.tmp"), paths)

    def test_non_matching_file_ignored(self):
        got = []
        done = threading.Event()

        def cb(config, path):
            got.append(path)
            if path == self._p("b.src"):
                done.set()

        self.observer = rebuild_watch.start_watch("cfg", [self._p("*.src")], cb)
        self._write("a.txt")
        self._write("b.src")
        self.assertTrue(done.wait(WAIT))
        self.assertNotIn(self._p("a.txt"), got)

    def test_missing_parent_raises_value_error(self):
        with self.assertRaises(ValueError):
            rebuild_watch.start_watch(
                "cfg", [os.path.join(self.root, "nope", "*.src")], lambda c, p: None
            )

    def test_raising_callback_does_not_stop_watcher(self):
        done = threading.Event()

        def cb(config, path):
            if path == self._p("second.src"):
                done.set()
            raise RuntimeError("boom")

        self.observer = rebuild_watch.start_watch("cfg", [self._p("*.src")], cb)
        with self.assertLogs("rebuild_watch", level="ERROR"):
            self._write("first.src")
            self._write("second.src")
            self.assertTrue(done.wait(WAIT))


class StaticSourceTests(unittest.TestCase):
    def test_no_polling_constructs(self):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rebuild_watch.py")
        with open(path) as f:
            src = f.read()
        for bad in ("PollingObserver", "sleep(", "Timer", "while True"):
            self.assertNotIn(bad, src)


if __name__ == "__main__":
    unittest.main()
