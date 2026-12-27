"""Takes messages from the queue, decides and reports the decision."""

import logging
from collections.abc import Sequence
from typing import Protocol

from opentelemetry import metrics, propagate, trace
from opentelemetry.trace import SpanKind, StatusCode

from authorizer.payments import Conflict, Unavailable
from authorizer.queue import Message
from authorizer.rules import Decision, InvalidMessage, Rules, parse

logger = logging.getLogger(__name__)

# The default limits suit milliseconds. In seconds, almost everything would fall in the first one.
QUEUE_TIME_BUCKETS = (0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 300, 900)


class Queue(Protocol):
    def receive(self) -> Sequence[Message]: ...
    def delete(self, message: Message) -> None: ...


class Payments(Protocol):
    def decide(self, payment_id: str, decision: Decision) -> None: ...


class Worker:
    def __init__(self, queue: Queue, payments: Payments, rules: Rules) -> None:
        self._queue = queue
        self._payments = payments
        self._rules = rules
        self._tracer = trace.get_tracer("authorizer")
        meter = metrics.get_meter("authorizer")
        self._processed = meter.create_counter(
            "authorizer.messages", description="Messages processed, by outcome"
        )
        self._queue_time = meter.create_histogram(
            "authorizer.queue.time",
            unit="s",
            description="Time a message waited before its first attempt",
            explicit_bucket_boundaries_advisory=QUEUE_TIME_BUCKETS,
        )

    def run_once(self) -> None:
        for message in self._queue.receive():
            self._process(message)

    def _process(self, message: Message) -> None:
        if message.attempt == 1:
            self._queue_time.record(message.waited_seconds)
        parent = propagate.extract(message.attributes)
        with self._tracer.start_as_current_span(
            "process payments", context=parent, kind=SpanKind.CONSUMER, record_exception=False
        ) as span:
            outcome, done = self._handle(message)
            span.set_attribute("authorizer.outcome", outcome)
            if not done:
                span.set_status(StatusCode.ERROR, outcome)
            self._processed.add(1, {"outcome": outcome})
            if done:
                self._queue.delete(message)

    def _handle(self, message: Message) -> tuple[str, bool]:
        """Return the outcome and whether the message is finished.

        An unfinished message is left in the queue. It comes back after the visibility
        timeout and, after too many attempts, SQS moves it to the dead-letter queue.
        """
        try:
            payment = parse(message.body)
        except InvalidMessage as error:
            logger.error("message is malformed", extra={"error": str(error), "attempt": message.attempt})
            return "malformed", False

        decision = self._rules.decide(payment)
        details = {"payment_id": payment.payment_id, "status": decision.status, "reason": decision.reason}
        try:
            self._payments.decide(payment.payment_id, decision)
        except Conflict:
            logger.error("payment already has another decision", extra=details)
            return "conflict", True
        except Unavailable as error:
            logger.warning(
                "decision not saved, will retry",
                extra=details | {"error": str(error), "attempt": message.attempt},
            )
            return "retry", False
        logger.info("payment authorized", extra=details)
        return decision.status, True
