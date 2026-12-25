"""Liveness probe. A worker has no requests to answer, so it proves it is alive by beating."""

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


class Heartbeat:
    def __init__(self, max_silence_seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._max_silence = max_silence_seconds
        self._clock = clock
        self._last = clock()

    def beat(self) -> None:
        self._last = self._clock()

    @property
    def alive(self) -> bool:
        return self._clock() - self._last <= self._max_silence


@contextmanager
def serve(heartbeat: Heartbeat, port: int) -> Iterator[int]:
    """Answer GET /livez in the background and yield the port in use."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path != "/livez":
                self.send_response(404)
            else:
                self.send_response(200 if heartbeat.alive else 503)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, format: str, *args: Any) -> None:
            pass  # probes run every few seconds and would hide the useful logs

    server = ThreadingHTTPServer(("", port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
