import json

import pytest

from authorizer.rules import Decision, InvalidMessage, Payment, Rules, parse

RULES = Rules(limit_cents=500_000)


def payment(**changes: object) -> Payment:
    values = {"payment_id": "p-1", "amount_cents": 1990, "payer_id": "payer-1", "merchant_id": "merchant-1"}
    return Payment(**(values | changes))  # type: ignore[arg-type]


def test_ordinary_payment_is_approved():
    assert RULES.decide(payment()) == Decision("approved")


@pytest.mark.parametrize(("amount", "expected"), [(500_000, "approved"), (500_001, "declined")])
def test_limit_is_inclusive(amount: int, expected: str):
    assert RULES.decide(payment(amount_cents=amount)).status == expected


def test_decline_over_the_limit_says_why():
    assert RULES.decide(payment(amount_cents=500_001)) == Decision("declined", "limit_exceeded")


def test_paying_yourself_is_declined():
    assert RULES.decide(payment(payer_id="same", merchant_id="same")) == Decision("declined", "self_payment")


def test_parse_reads_the_event_and_ignores_new_fields():
    body = json.dumps(
        {
            "payment_id": "p-1",
            "amount_cents": 1990,
            "currency": "BRL",
            "payer_id": "a",
            "merchant_id": "b",
            "new": 1,
        }
    )
    assert parse(body) == Payment("p-1", 1990, "a", "b")


@pytest.mark.parametrize(
    "body",
    [
        "not json",
        "[]",
        "{}",
        '{"payment_id":"p-1","amount_cents":"1990","payer_id":"a","merchant_id":"b"}',
        '{"payment_id":"p-1","amount_cents":true,"payer_id":"a","merchant_id":"b"}',
        '{"payment_id":"","amount_cents":1990,"payer_id":"a","merchant_id":"b"}',
    ],
)
def test_parse_refuses_malformed_messages(body: str):
    with pytest.raises(InvalidMessage):
        parse(body)
