from collections.abc import Iterator

import pytest
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

from authorizer.queue import Message
from authorizer.rules import Rules
from authorizer.worker import Worker


@pytest.fixture(scope="module")
def reader() -> Iterator[InMemoryMetricReader]:
    reader = InMemoryMetricReader()
    provider = MeterProvider(metric_readers=[reader])
    metrics.set_meter_provider(provider)
    yield reader
    provider.shutdown()


def test_queue_time_can_measure_the_ten_second_goal(reader: InMemoryMetricReader):
    message = Message(receipt="r", body="not json", attributes={}, waited_seconds=0.7, attempt=1)

    class OneMessage:
        def receive(self) -> list[Message]:
            return [message]

        def delete(self, message: Message) -> None: ...

    Worker(OneMessage(), payments=None, rules=Rules(1)).run_once()  # type: ignore[arg-type]
    data = reader.get_metrics_data()
    assert data
    [point] = [
        point
        for resource in data.resource_metrics
        for scope in resource.scope_metrics
        for metric in scope.metrics
        if metric.name == "authorizer.queue.time"
        for point in metric.data.data_points
    ]
    # Ten seconds must be a bucket limit, and values under a second need buckets of their own.
    assert 10 in point.explicit_bounds
    assert len([limit for limit in point.explicit_bounds if limit <= 1]) >= 3
