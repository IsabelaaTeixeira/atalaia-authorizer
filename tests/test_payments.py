import json

import httpx
import pytest

from authorizer.payments import Conflict, PaymentsClient, Unavailable
from authorizer.rules import Decision


def client(handler) -> PaymentsClient:
    return PaymentsClient(httpx.Client(base_url="http://payments", transport=httpx.MockTransport(handler)))


def test_decision_is_sent_to_the_internal_route():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path, json.loads(request.content)))
        return httpx.Response(200)

    client(handler).decide("p-1", Decision("declined", "limit_exceeded"))
    assert seen == [
        ("PUT", "/internal/v1/payments/p-1/decision", {"status": "declined", "reason": "limit_exceeded"})
    ]


def test_conflict_is_told_apart_from_other_failures():
    with pytest.raises(Conflict):
        client(lambda _: httpx.Response(409)).decide("p-1", Decision("approved"))


@pytest.mark.parametrize("code", [404, 500, 503])
def test_other_statuses_mean_try_again(code: int):
    with pytest.raises(Unavailable):
        client(lambda _: httpx.Response(code)).decide("p-1", Decision("approved"))


def test_network_failure_means_try_again():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(Unavailable):
        client(handler).decide("p-1", Decision("approved"))


def test_payment_id_cannot_escape_the_path():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.raw_path)
        return httpx.Response(200)

    client(handler).decide("../../admin?x=1", Decision("approved"))
    assert seen == [b"/internal/v1/payments/..%2F..%2Fadmin%3Fx%3D1/decision"]
