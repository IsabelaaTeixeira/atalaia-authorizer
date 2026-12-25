import io
import json
import logging

from opentelemetry import trace
from opentelemetry.trace import NonRecordingSpan, SpanContext, TraceFlags

from authorizer.telemetry import JsonFormatter


def log_line(level: int = logging.INFO, **extra: object) -> dict[str, object]:
    out = io.StringIO()
    handler = logging.StreamHandler(out)
    handler.setFormatter(JsonFormatter())
    logger = logging.Logger("test")
    logger.addHandler(handler)
    logger.log(level, "hello", extra=extra)
    return json.loads(out.getvalue())


def test_log_has_the_same_fields_as_the_other_service():
    line = log_line(logging.WARNING, payment_id="p-1")
    assert line["level"] == "WARN"
    assert (line["msg"], line["service"], line["payment_id"]) == ("hello", "authorizer", "p-1")
    assert "time" in line
    assert "trace_id" not in line


def test_log_carries_the_trace():
    context = SpanContext(trace_id=0xABC, span_id=0xDEF, is_remote=False, trace_flags=TraceFlags(1))
    with trace.use_span(NonRecordingSpan(context)):
        line = log_line()
    assert (line["trace_id"], line["span_id"]) == (format(0xABC, "032x"), format(0xDEF, "016x"))


def test_log_includes_the_exception():
    out = io.StringIO()
    handler = logging.StreamHandler(out)
    handler.setFormatter(JsonFormatter())
    logger = logging.Logger("test")
    logger.addHandler(handler)
    try:
        raise ValueError("boom")
    except ValueError:
        logger.exception("failed")
    assert "ValueError: boom" in json.loads(out.getvalue())["error"]
