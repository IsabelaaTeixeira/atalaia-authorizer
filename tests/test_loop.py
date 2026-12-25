import threading

from authorizer.loop import run_until


class Clockwork:
    """Stops after a number of rounds and remembers how long each pause was."""

    def __init__(self, rounds: int) -> None:
        self.rounds = rounds
        self.pauses: list[float] = []

    def is_set(self) -> bool:
        self.rounds -= 1
        return self.rounds < 0

    def wait(self, seconds: float) -> bool:
        self.pauses.append(seconds)
        return False


def test_work_repeats_and_beats_each_round():
    work, beats = [], []
    run_until(Clockwork(3), lambda: work.append(1), lambda: beats.append(1))
    assert (len(work), len(beats)) == (3, 3)


def test_failures_do_not_stop_the_loop_and_wait_longer_each_time():
    stop, beats = Clockwork(7), []

    def fail() -> None:
        raise ConnectionError("queue is down")

    run_until(stop, fail, lambda: beats.append(1))
    assert stop.pauses == [1, 2, 4, 8, 16, 30, 30]
    assert len(beats) == 7  # restarting would not bring the queue back


def test_success_resets_the_wait():
    stop, results = Clockwork(3), iter([ConnectionError(), None, ConnectionError()])

    def work() -> None:
        if error := next(results):
            raise error

    run_until(stop, work, lambda: None)
    assert stop.pauses == [1, 1]


def test_loop_does_not_start_after_stop():
    stop = threading.Event()
    stop.set()
    run_until(stop, lambda: (_ for _ in ()).throw(AssertionError("must not run")), lambda: None)
