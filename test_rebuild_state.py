"""Tests for rebuild_state.RebuildState."""

from __future__ import annotations

import threading
import time
import unittest

import rebuild_state


class RebuildStateTests(unittest.TestCase):
    """Unit tests for the RebuildState state machine."""

    def setUp(self) -> None:
        self.state = rebuild_state.RebuildState()

    # -- request() / begin() / finish() happy path -------------------------

    def test_request_on_idle_returns_true(self):
        self.assertTrue(self.state.request("cfg-a"))

    def test_request_during_rebuilding_sets_dirty_and_returns_false(self):
        self.state.request("cfg-a")
        self.state.begin("cfg-a")
        # cfg-a is rebuilding; a second request should defer.
        self.assertFalse(self.state.request("cfg-a"))
        snap = self.state.snapshot("cfg-a")
        self.assertTrue(snap["dirty"])
        self.assertEqual(snap["state"], rebuild_state.REBUILDING)

    def test_begin_records_since_timestamp(self):
        self.state.request("cfg-a")
        before = time.monotonic()
        self.state.begin("cfg-a")
        after = time.monotonic()
        snap = self.state.snapshot("cfg-a")
        self.assertEqual(snap["state"], rebuild_state.REBUILDING)
        self.assertIsNotNone(snap["since"])
        self.assertGreaterEqual(snap["since"], before)
        self.assertLessEqual(snap["since"], after)

    def test_finish_ok_moves_to_idle(self):
        self.state.request("cfg-a")
        self.state.begin("cfg-a")
        self.state.finish("cfg-a", ok=True)
        snap = self.state.snapshot("cfg-a")
        self.assertEqual(snap["state"], rebuild_state.IDLE)

    def test_finish_fail_moves_to_failed(self):
        self.state.request("cfg-a")
        self.state.begin("cfg-a")
        self.state.finish("cfg-a", ok=False)
        snap = self.state.snapshot("cfg-a")
        self.assertEqual(snap["state"], rebuild_state.FAILED)

    def test_dirty_flag_preserved_across_finish(self):
        self.state.request("cfg-a")
        self.state.begin("cfg-a")
        self.state.request("cfg-a")  # sets dirty=True
        self.state.finish("cfg-a", ok=False)
        snap = self.state.snapshot("cfg-a")
        self.assertTrue(snap["dirty"])
        self.assertEqual(snap["state"], rebuild_state.FAILED)

    # -- Invalid transitions ------------------------------------------------

    def test_begin_from_rebuilding_raises_value_error(self):
        self.state.request("cfg-a")
        self.state.begin("cfg-a")
        with self.assertRaises(ValueError):
            self.state.begin("cfg-a")

    def test_finish_from_idle_raises_value_error(self):
        with self.assertRaises(ValueError):
            self.state.finish("cfg-a", ok=True)

    # -- watch-down / watch-up ---------------------------------------------

    def test_mark_watch_down_sets_state(self):
        self.state.mark_watch_down("cfg-a")
        snap = self.state.snapshot("cfg-a")
        self.assertEqual(snap["state"], rebuild_state.WATCH_DOWN)

    def test_mark_watch_up_clears_state(self):
        self.state.mark_watch_down("cfg-a")
        self.state.mark_watch_up("cfg-a")
        snap = self.state.snapshot("cfg-a")
        self.assertEqual(snap["state"], rebuild_state.IDLE)

    def test_request_on_watch_down_returns_false(self):
        self.state.mark_watch_down("cfg-a")
        self.assertFalse(self.state.request("cfg-a"))

    # -- snapshot() returns a copy ------------------------------------------

    def test_snapshot_returns_copy(self):
        self.state.request("cfg-a")
        self.state.begin("cfg-a")
        snap = self.state.snapshot("cfg-a")
        snap["dirty"] = True  # mutate the copy
        real = self.state.snapshot("cfg-a")
        self.assertFalse(real["dirty"])

    def test_snapshot_all_returns_independent_copies(self):
        self.state.request("cfg-a")
        self.state.request("cfg-b")
        snap = self.state.snapshot()
        snap["cfg-a"]["dirty"] = True
        real = self.state.snapshot()
        self.assertFalse(real["cfg-a"]["dirty"])

    def test_snapshot_unknown_config_returns_default(self):
        snap = self.state.snapshot("nope")
        self.assertEqual(snap["state"], rebuild_state.IDLE)
        self.assertFalse(snap["dirty"])
        self.assertIsNone(snap["since"])

    # -- wait_until() wakes on state change --------------------------------

    def test_wait_until_wakes_after_finish(self):
        self.state.request("cfg-a")
        self.state.begin("cfg-a")

        results = []

        def waiter() -> None:
            self.state.wait_until(lambda: self.state.snapshot("cfg-a")["state"] == rebuild_state.IDLE)
            results.append("woken")

        t = threading.Thread(target=waiter)
        t.start()
        time.sleep(0.05)  # let waiter block
        self.state.finish("cfg-a", ok=True)
        t.join(timeout=2.0)
        self.assertEqual(results, ["woken"])

    def test_wait_until_with_no_predicate_also_wakes(self):
        results = []

        def waiter() -> None:
            self.state.wait_until(lambda: True)
            results.append("woken")

        t = threading.Thread(target=waiter)
        t.start()
        t.join(timeout=2.0)
        self.assertEqual(results, ["woken"])

    # -- Per-config independence -------------------------------------------

    def test_configs_are_independent(self):
        self.state.request("cfg-a")
        self.state.begin("cfg-a")
        self.state.request("cfg-b")
        self.state.begin("cfg-b")
        snap = self.state.snapshot()
        self.assertEqual(snap["cfg-a"]["state"], rebuild_state.REBUILDING)
        self.assertEqual(snap["cfg-b"]["state"], rebuild_state.REBUILDING)


class MutationCheckTests(unittest.TestCase):
    """Tests that confirm notify_all() and dirty flag are exercised.

    These tests verify the *behaviour* of the state machine (wake-on-change,
    dirty flag set on request during rebuilding) rather than the source code
    directly, which is the right way to catch regressions like removing
    notify_all() or the dirty assignment in request().
    """

    def test_wait_until_wakes_on_finish_without_timeout(self):
        """If notify_all() is removed from finish(), this test hangs."""
        state = rebuild_state.RebuildState()
        state.request("cfg-a")
        state.begin("cfg-a")

        results = []

        def waiter() -> None:
            state.wait_until(lambda: state.snapshot("cfg-a")["state"] == rebuild_state.IDLE)
            results.append("woken")

        t = threading.Thread(target=waiter)
        t.start()
        time.sleep(0.05)
        state.finish("cfg-a", ok=True)
        t.join(timeout=2.0)
        self.assertEqual(results, ["woken"], "wait_until did not wake after finish -- notify_all() may be missing")

    def test_request_during_rebuilding_sets_dirty(self):
        """If the dirty assignment in request() is removed, this test fails."""
        state = rebuild_state.RebuildState()
        state.request("cfg-a")
        state.begin("cfg-a")
        state.request("cfg-a")
        snap = state.snapshot("cfg-a")
        self.assertTrue(snap["dirty"], "dirty flag was not set when request() arrived during rebuilding")


if __name__ == "__main__":
    unittest.main()
