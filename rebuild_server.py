"""Status page and Server-Sent Events endpoint for one rebuild config.

Serves one HTML page at ``/`` and an event stream at ``/events``. Each
stream handler waits on :class:`rebuild_state.RebuildState` through
``wait_until`` and sends the current state when it changes. It does not poll.

Read-only over the state: this module only calls ``snapshot`` and
``wait_until``.
"""

from __future__ import annotations

import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional, Tuple

from rebuild_state import RebuildState


STATUS_HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Rebuild status</title>
</head>
<body>
<div id="status" style="width: 375px">waiting for status...</div>
<script>
const strip = document.getElementById('status');
const es = new EventSource('/events');
es.onmessage = function (e) {
  const d = JSON.parse(e.data);
  let t = '--:--';
  if (d.elapsed !== null) {
    const s = Math.floor(d.elapsed);
    t = String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
  }
  strip.textContent = d.state + ' | ' + d.config + ' | ' + t + (d.dirty ? ' | queued' : '');
};
</script>
</body>
</html>
"""


def _change_key(snap: Dict[str, Any]) -> Tuple[Any, Any, Any]:
    return (snap["state"], snap["dirty"], snap["since"])


class _StatusServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: Tuple[str, int], state: RebuildState, config: str) -> None:
        self.state = state
        self.config = config
        super().__init__(address, _StatusHandler)


class _StatusHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 (stdlib naming)
        if self.path == "/":
            self._send_page()
        elif self.path == "/events":
            self._stream()
        else:
            self.send_error(404)

    def _send_page(self) -> None:
        body = STATUS_HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_event(self, snap: Dict[str, Any]) -> None:
        since = snap["since"]
        elapsed: Optional[float] = None if since is None else round(time.monotonic() - since, 1)
        payload = {
            "state": snap["state"],
            "dirty": snap["dirty"],
            "config": self.server.config,
            "elapsed": elapsed,
        }
        self.wfile.write(f"data: {json.dumps(payload)}\n\n".encode("utf-8"))
        self.wfile.flush()

    def _stream(self) -> None:
        state = self.server.state
        cfg = self.server.config
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        snap = state.snapshot(cfg)
        last = _change_key(snap)
        try:
            self._send_event(snap)
            alive = True
            while alive:
                state.wait_until(lambda: _change_key(state.snapshot(cfg)) != last)
                snap = state.snapshot(cfg)
                last = _change_key(snap)
                self._send_event(snap)
        except (BrokenPipeError, ConnectionResetError):
            return


def serve(state: RebuildState, port: int, config: str, host: str = "127.0.0.1") -> ThreadingHTTPServer:
    """Construct the status server for ``config`` and return it.

    The caller starts it, e.g. ``threading.Thread(target=s.serve_forever, daemon=True).start()``.
    A bind failure raises to the caller. ``port=0`` asks the OS for a free port.
    """
    return _StatusServer((host, port), state, config)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Demo status server.")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    # Demo only: this is a fresh RebuildState, not the watcher's live instance,
    # so the page always shows idle.
    demo_server = serve(RebuildState(), args.port, args.config)
    demo_server.serve_forever()
