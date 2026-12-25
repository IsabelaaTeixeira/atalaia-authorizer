import json
from collections.abc import Sequence

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from authorizer.payments import Conflict, Unavailable
from authorizer.queue import Message
from authorizer.rules import Decision, Rules
from authorizer.worker import Worker

TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"


class FakeQueue:
    def __init__(self, *messages: Message) -> None:
        self.waiting = list(messages)
        self.deleted: list[str] = []

    def receive(self) -> Sequence[Message]:
        batch, self.waiting = self.waiting, []
        return batch

    def delete(self, message: Message) -> None:
        self.deleted.append(message.receipt)


class FakePayments:
    def __init__(self, failures: dict[str, Exception] | None = None) -> None:
        self.failures = failures or {}
        self.decisions: dict[str, Decision] = {}
        self.trace_ids: list[str] = []

    def decide(self, payment_id: str, decision: Decision) -> None:
        self.trace_ids.append(format(trace.get_current_span().get_span_context().trace_id, "032x"))
        if payment_id in self.failures:
            raise self.failures[payment_id]
        self.decisions[payment_id] = decision


def message(payment_id: str, **changes: object) -> Message:
    body = {"payment_id": payment_id, "amount_cents": 1990, "payer_id": "a", "merchant_id": "b"} | changes
    return Message(receipt=payment_id, body=json.dumps(body), attributes={}, waited_seconds=0.5, attempt=1)


def worker(queue: FakeQueue, payments: FakePayments) -> Worker:
    return Worker(queue, payments, Rules(limit_cents=500_000))


def test_decided_messages_leave_the_queue():
    queue, payments = FakeQueue(message("ok"), message("big", amount_cents=900_000)), FakePayments()
    worker(queue, payments).run_once()
    assert payments.decisions == {"ok": Decision("approved"), "big": Decision("declined", "limit_exceeded")}
    assert queue.deleted == ["ok", "big"]


def test_message_stays_when_the_decision_was_not_saved():
    queue, payments = FakeQueue(message("p-1")), FakePayments({"p-1": Unavailable("down")})
    worker(queue, payments).run_once()
    assert queue.deleted == []


def test_one_failure_does_not_stop_the_others():
    queue = FakeQueue(message("bad"), message("good"))
    worker(queue, FakePayments({"bad": Unavailable("down")})).run_once()
    assert queue.deleted == ["good"]


def test_conflicting_decision_is_not_retried():
    queue = FakeQueue(message("p-1"))
    worker(queue, FakePayments({"p-1": Conflict("other decision")})).run_once()
    assert queue.deleted == ["p-1"]


def test_malformed_message_stays_for_the_dead_letter_queue():
    broken = Message(receipt="x", body="not json", attributes={}, waited_seconds=0, attempt=1)
    queue, payments = FakeQueue(broken), FakePayments()
    worker(queue, payments).run_once()
    assert queue.deleted == []
    assert payments.decisions == {}


@pytest.fixture(scope="module")
def spans() -> InMemorySpanExporter:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    return exporter


def test_decision_continues_the_trace_of_the_request(spans: InMemorySpanExporter):
    traced = Message(
        receipt="p-1",
        body=message("p-1").body,
        attributes={"traceparent": f"00-{TRACE_ID}-00f067aa0ba902b7-01"},
        waited_seconds=0.5,
        attempt=1,
    )
    payments = FakePayments()
    worker(FakeQueue(traced), payments).run_once()
    assert payments.trace_ids == [TRACE_ID]
    assert [format(s.context.trace_id, "032x") for s in spans.get_finished_spans() if s.context] == [TRACE_ID]
