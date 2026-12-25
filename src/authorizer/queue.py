"""Reads payment events from SQS."""

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Message:
    receipt: str
    body: str
    attributes: Mapping[str, str]
    waited_seconds: float
    attempt: int


class SqsQueue:
    def __init__(self, client: Any, url: str, wait_seconds: int = 20) -> None:
        self._client = client
        self._url = url
        self._wait_seconds = wait_seconds

    def receive(self) -> Sequence[Message]:
        """Wait for messages. A long wait costs one request instead of many empty ones."""
        response = self._client.receive_message(
            QueueUrl=self._url,
            MaxNumberOfMessages=10,
            WaitTimeSeconds=self._wait_seconds,
            MessageAttributeNames=["All"],
            MessageSystemAttributeNames=["SentTimestamp", "ApproximateReceiveCount"],
        )
        return [_message(raw) for raw in response.get("Messages", [])]

    def delete(self, message: Message) -> None:
        self._client.delete_message(QueueUrl=self._url, ReceiptHandle=message.receipt)


def _message(raw: dict[str, Any]) -> Message:
    system = raw["Attributes"]
    return Message(
        receipt=raw["ReceiptHandle"],
        body=raw["Body"],
        attributes={
            k: v["StringValue"] for k, v in raw.get("MessageAttributes", {}).items() if "StringValue" in v
        },
        # The sender and this machine may have slightly different clocks.
        waited_seconds=max(0.0, time.time() - int(system["SentTimestamp"]) / 1000),
        attempt=int(system["ApproximateReceiveCount"]),
    )
