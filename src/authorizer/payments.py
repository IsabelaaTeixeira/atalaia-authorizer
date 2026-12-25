"""Client for payments-api. That service owns the payments, so only it writes to their database."""

from urllib.parse import quote

import httpx

from authorizer.rules import Decision


class Conflict(Exception):
    """The payment already has a different decision."""


class Unavailable(Exception):
    """The decision was not saved. Trying again later may work."""


class PaymentsClient:
    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    def decide(self, payment_id: str, decision: Decision) -> None:
        path = f"/internal/v1/payments/{quote(payment_id, safe='')}/decision"
        try:
            response = self._http.put(path, json={"status": decision.status, "reason": decision.reason})
        except httpx.HTTPError as error:
            raise Unavailable(str(error)) from error
        if response.status_code == httpx.codes.CONFLICT:
            raise Conflict(response.text)
        if not response.is_success:
            raise Unavailable(f"payments-api answered {response.status_code}")
