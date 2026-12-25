import urllib.error
import urllib.request

import pytest

from authorizer.health import Heartbeat, serve


def status(port: int, path: str) -> int:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=2) as response:
            return response.status
    except urllib.error.HTTPError as error:
        with error:
            return error.code


def test_probe_fails_when_the_worker_stops_beating():
    now = 100.0
    beat = Heartbeat(max_silence_seconds=60, clock=lambda: now)
    with serve(beat, port=0) as port:
        assert status(port, "/livez") == 200
        now = 161.0
        assert status(port, "/livez") == 503
        beat.beat()
        assert status(port, "/livez") == 200


@pytest.mark.parametrize("path", ["/", "/admin"])
def test_unknown_paths_are_not_found(path: str):
    with serve(Heartbeat(60), port=0) as port:
        assert status(port, path) == 404
