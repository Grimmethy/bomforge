"""Tests for rebuild_server: the status page and the /events SSE stream.

Uses an in-process RebuildState only. No model, GPU, queue, or service is touched.
"""

import http.client
import json
import threading
import unittest

from rebuild_server import STATUS_HTML, serve
from rebuild_state import RebuildState

CONFIG = "cfg"
# Test-side socket bound so a missing event fails the test instead of hanging.
SOCKET_TIMEOUT = 5


class RebuildServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = RebuildState()
        self.server = serve(self.state, port=0, config=CONFIG)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=SOCKET_TIMEOUT)

    def _conn(self) -> http.client.HTTPConnection:
        return http.client.HTTPConnection("127.0.0.1", self.port, timeout=SOCKET_TIMEOUT)

    def _next_data(self, resp) -> dict:
        while True:
            line = resp.readline()
            if not line:
                self.fail("event stream closed before a data event arrived")
            if line.startswith(b"data: "):
                return json.loads(line[len(b"data: "):].decode("utf-8"))

    def test_page_contains_strip_and_eventsource(self) -> None:
        conn = self._conn()
        conn.request("GET", "/")
        resp = conn.getresponse()
        body = resp.read().decode("utf-8")
        self.assertEqual(resp.status, 200)
        self.assertTrue(resp.getheader("Content-Type", "").startswith("text/html"))
        self.assertIn("width: 375px", body)
        self.assertIn("EventSource('/events')", body)
        conn.close()

    def test_page_has_no_timers(self) -> None:
        self.assertNotIn("setInterval", STATUS_HTML)
        self.assertNotIn("setTimeout", STATUS_HTML)

    def test_events_sends_initial_state_then_change(self) -> None:
        conn = self._conn()
        conn.request("GET", "/events")
        resp = conn.getresponse()
        self.assertEqual(resp.status, 200)
        self.assertEqual(resp.getheader("Content-Type"), "text/event-stream")

        first = self._next_data(resp)
        self.assertIn("state", first)
        self.assertIn("dirty", first)
        self.assertIn("elapsed", first)
        self.assertEqual(first["state"], "idle")

        self.state.begin(CONFIG)
        second = self._next_data(resp)
        self.assertEqual(second["state"], "rebuilding")
        self.assertIsNotNone(second["elapsed"])
        conn.close()

    def test_unknown_path_is_404(self) -> None:
        conn = self._conn()
        conn.request("GET", "/nope")
        resp = conn.getresponse()
        resp.read()
        self.assertEqual(resp.status, 404)
        conn.close()


if __name__ == "__main__":
    unittest.main()
