"""In-process rebuild state tracker.

Tracks per-config state (idle, rebuilding, failed, watch-down) plus a dirty
flag and a since-timestamp. Exposes :meth:`request`, :meth:`begin`,
:meth:`finish`, :meth:`mark_watch_down`, :meth:`mark_watch_up`,
:meth:`snapshot`, and :meth:`wait_until`. Uses only stdlib and has no timers,
delays, or periodic-loop patterns.
"""

from __future__ import annotations

import threading
import time
from typing import Any, Callable, Dict, Optional


# Allowed state values.
IDLE = "idle"
REBUILDING = "rebuilding"
FAILED = "failed"
WATCH_DOWN = "watch-down"

# on_line(stream_name, line) where stream_name is "stdout" or "stderr".
Predicate = Callable[[], bool]


class RebuildState:
    """Per-config rebuild state tracker.

    A "config" is any hashable identifier (typically a string). Each config
    has its own state, dirty flag, and since-timestamp.
    """

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._records: Dict[str, Dict[str, Any]] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def request(self, config: str) -> bool:
        """Decide whether to start a rebuild run for ``config``.

        If the config is currently ``rebuilding``, sets ``dirty=True`` and
        returns ``False`` (caller should defer). Otherwise returns ``True``
        (caller should call :meth:`begin` immediately).

        On ``watch-down`` the default is ``False`` (watch is down, do not
        rebuild yet); the caller decides the final policy.
        """
        with self._cond:
            record = self._ensure(config)
            if record["state"] == REBUILDING:
                record["dirty"] = True
                return False
            if record["state"] == WATCH_DOWN:
                return False
            return True

    def begin(self, config: str) -> None:
        """Start a rebuild run for ``config``.

        Allowed from ``idle`` or ``failed``. Raises ``ValueError`` for any
        other state (including ``watch-down``).
        """
        with self._cond:
            record = self._ensure(config)
            if record["state"] not in (IDLE, FAILED):
                raise ValueError(
                    f"Cannot begin rebuild: config '{config}' is '{record['state']}'"
                )
            record["state"] = REBUILDING
            record["dirty"] = False
            record["since"] = time.monotonic()
            self._cond.notify_all()

    def finish(self, config: str, ok: bool) -> None:
        """Finish the rebuild run for ``config``.

        Allowed only from ``rebuilding``. If ``ok`` is ``True`` the config
        moves to ``idle``; otherwise to ``failed``. The ``since`` timestamp
        is updated. The ``dirty`` flag is preserved so the caller can
        re-request if needed.
        """
        with self._cond:
            record = self._ensure(config)
            if record["state"] != REBUILDING:
                raise ValueError(
                    f"Cannot finish rebuild: config '{config}' is '{record['state']}'"
                )
            record["state"] = IDLE if ok else FAILED
            record["since"] = time.monotonic()
            self._cond.notify_all()

    def mark_watch_down(self, config: str) -> None:
        """Mark ``config`` as watch-down (watcher cannot observe files)."""
        with self._cond:
            record = self._ensure(config)
            record["state"] = WATCH_DOWN
            record["dirty"] = False
            record["since"] = time.monotonic()
            self._cond.notify_all()

    def mark_watch_up(self, config: str) -> None:
        """Clear the watch-down flag for ``config`` and return to idle."""
        with self._cond:
            record = self._ensure(config)
            record["state"] = IDLE
            record["since"] = time.monotonic()
            self._cond.notify_all()

    def snapshot(self, config: Optional[str] = None) -> Dict[str, Any]:
        """Return a copy of the current state.

        If ``config`` is given, returns a copy of that config's record.
        If ``config`` is ``None``, returns a copy of the entire mapping.
        """
        with self._cond:
            if config is not None:
                record = self._records.get(config)
                if record is None:
                    return {"state": IDLE, "dirty": False, "since": None}
                return dict(record)
            return {k: dict(v) for k, v in self._records.items()}

    def wait_until(self, predicate: Predicate) -> None:
        """Block until ``predicate()`` returns ``True``.

        Uses :meth:`threading.Condition.wait_for` with no expiry. Wakes on
        every state change.
        """
        with self._cond:
            self._cond.wait_for(predicate)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _ensure(self, config: str) -> Dict[str, Any]:
        if config not in self._records:
            self._records[config] = {
                "state": IDLE,
                "dirty": False,
                "since": None,
            }
        return self._records[config]
