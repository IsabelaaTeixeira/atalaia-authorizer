"""Authorization rules. They depend only on the payment, so the same input always gives the same answer."""

import json
from dataclasses import dataclass
from typing import Any, Literal


class InvalidMessage(Exception):
    """The message can never be processed, however many times it is retried."""


@dataclass(frozen=True)
class Payment:
    payment_id: str
    amount_cents: int
    payer_id: str
    merchant_id: str


@dataclass(frozen=True)
class Decision:
    status: Literal["approved", "declined"]
    reason: str = ""


@dataclass(frozen=True)
class Rules:
    limit_cents: int

    def decide(self, payment: Payment) -> Decision:
        if payment.payer_id == payment.merchant_id:
            return Decision("declined", "self_payment")
        if payment.amount_cents > self.limit_cents:
            return Decision("declined", "limit_exceeded")
        return Decision("approved")


def parse(body: str) -> Payment:
    """Read the event. Unknown fields are ignored, so the producer can add new ones first."""
    try:
        event = json.loads(body)
    except ValueError as error:
        raise InvalidMessage("body is not JSON") from error
    if not isinstance(event, dict):
        raise InvalidMessage("body is not a JSON object")

    amount = event.get("amount_cents")
    if type(amount) is not int:  # bool is a subclass of int, so isinstance is not enough
        raise InvalidMessage("amount_cents must be an integer")
    return Payment(_text(event, "payment_id"), amount, _text(event, "payer_id"), _text(event, "merchant_id"))


def _text(event: dict[str, Any], field: str) -> str:
    value = event.get(field)
    if not isinstance(value, str) or not value:
        raise InvalidMessage(f"{field} must be a non-empty string")
    return value
