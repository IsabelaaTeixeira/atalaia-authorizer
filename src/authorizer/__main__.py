"""Entry point: python -m authorizer"""

import logging
import os
import signal
import sys
import threading

import boto3
import httpx
from botocore.config import Config

from authorizer import health, telemetry
from authorizer.loop import run_until
from authorizer.payments import PaymentsClient
from authorizer.queue import SqsQueue
from authorizer.rules import Rules
from authorizer.worker import Worker

QUEUE_WAIT_SECONDS = 10  # also the longest time an idle worker takes to stop
# Longer than a round with ten messages that all time out, plus the longest pause.
MAX_SILENCE_SECONDS = 120

logger = logging.getLogger("authorizer")


def main() -> int:
    version = os.environ.get("VERSION", "dev")
    flush = telemetry.setup(version)
    missing = [name for name in ("QUEUE_URL", "PAYMENTS_URL") if not os.environ.get(name)]
    if missing:
        logger.error("settings are missing", extra={"names": missing})
        return 1

    stop = threading.Event()
    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, lambda *_: stop.set())

    sqs = boto3.client("sqs", config=Config(connect_timeout=5, read_timeout=QUEUE_WAIT_SECONDS + 5))
    heartbeat = health.Heartbeat(MAX_SILENCE_SECONDS)
    port = int(os.environ.get("HEALTH_PORT", "8081"))
    with (
        httpx.Client(base_url=os.environ["PAYMENTS_URL"], timeout=5) as http,
        health.serve(heartbeat, port),
    ):
        worker = Worker(
            SqsQueue(sqs, os.environ["QUEUE_URL"], QUEUE_WAIT_SECONDS),
            PaymentsClient(http),
            Rules(limit_cents=int(os.environ.get("LIMIT_CENTS", "500000"))),
        )
        logger.info("started", extra={"version": version})
        run_until(stop, worker.run_once, heartbeat.beat)
    logger.info("stopped")
    flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
