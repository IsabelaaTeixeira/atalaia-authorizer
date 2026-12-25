"""Keeps the worker going until the process is asked to stop."""

import logging
from collections.abc import Callable
from typing import Protocol

logger = logging.getLogger(__name__)

MAX_PAUSE_SECONDS = 30


class Stop(Protocol):
    def is_set(self) -> bool: ...
    def wait(self, seconds: float, /) -> bool: ...


def run_until(stop: Stop, work: Callable[[], None], beat: Callable[[], None]) -> None:
    pause = 1
    while not stop.is_set():
        beat()
        try:
            work()
        except Exception:  # any failure here is a dependency problem, and the messages are still in the queue
            logger.exception("round failed", extra={"retry_in_seconds": pause})
            stop.wait(pause)
            pause = min(pause * 2, MAX_PAUSE_SECONDS)
        else:
            pause = 1
