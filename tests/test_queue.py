import os
import uuid
from collections.abc import Iterator

import boto3
import pytest

from authorizer.queue import SqsQueue


@pytest.fixture
def sqs() -> Iterator[tuple[object, str]]:
    endpoint = os.environ.get("TEST_SQS_ENDPOINT")
    if not endpoint:
        if os.environ.get("CI"):
            pytest.fail("TEST_SQS_ENDPOINT must be set in CI")
        pytest.skip("TEST_SQS_ENDPOINT is not set; run make test")
    client = boto3.client(
        "sqs",
        endpoint_url=endpoint,
        region_name="us-east-1",
        aws_access_key_id="x",
        aws_secret_access_key="x",
    )
    url = client.create_queue(QueueName=f"test-{uuid.uuid4()}")["QueueUrl"]
    yield client, url
    client.delete_queue(QueueUrl=url)
    client.close()


def test_message_is_received_with_its_attributes(sqs):
    client, url = sqs
    client.send_message(
        QueueUrl=url,
        MessageBody="hello",
        MessageAttributes={"traceparent": {"DataType": "String", "StringValue": "00-abc"}},
    )
    [message] = SqsQueue(client, url, wait_seconds=1).receive()
    assert message.body == "hello"
    assert message.attributes == {"traceparent": "00-abc"}
    assert message.attempt == 1
    assert 0 <= message.waited_seconds < 10


def test_deleted_message_does_not_come_back(sqs):
    client, url = sqs
    client.set_queue_attributes(QueueUrl=url, Attributes={"VisibilityTimeout": "0"})
    client.send_message(QueueUrl=url, MessageBody="hello")
    queue = SqsQueue(client, url, wait_seconds=0)
    [message] = queue.receive()
    [again] = queue.receive()  # not deleted yet, so it is delivered again
    assert (message.body, again.attempt) == ("hello", 2)
    queue.delete(again)
    assert queue.receive() == []


def test_empty_queue_returns_nothing(sqs):
    assert SqsQueue(*sqs, wait_seconds=0).receive() == []
