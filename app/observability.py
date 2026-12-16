import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

try:
    from prometheus_client import (
        CONTENT_TYPE_LATEST,
        Counter,
        Histogram,
        generate_latest,
    )
except ImportError:  # pragma: no cover

    class _DummyMetric:
        def __init__(self, *args, **kwargs):
            self._labels = kwargs

        def labels(self, *args, **kwargs):
            return self

        def inc(self, *args, **kwargs):
            return None

        def observe(self, *args, **kwargs):
            return None

    def generate_latest():
        return b""

    CONTENT_TYPE_LATEST = "text/plain; version=0.7.0; charset=utf-8"

    def Counter(*args, **kwargs):
        return _DummyMetric(*args, **kwargs)

    def Histogram(*args, **kwargs):
        return _DummyMetric(*args, **kwargs)


logger = logging.getLogger("ai_hr_assistant")
_request_id: ContextVar[str] = ContextVar("request_id", default="")

HTTP_REQUESTS = Counter(
    "http_requests_total",
    "Total number of HTTP requests handled by the API",
    labelnames=("method", "route", "status_code"),
)
HTTP_REQUEST_LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    labelnames=("method", "route", "status_code"),
)
LLM_REQUESTS = Counter(
    "llm_requests_total",
    "Total number of LLM requests",
    labelnames=("model", "status"),
)
LLM_INPUT_SIZE = Histogram(
    "llm_input_chars",
    "Size of the prompt sent to the LLM in characters",
    labelnames=("model",),
)
LLM_OUTPUT_SIZE = Histogram(
    "llm_output_chars",
    "Size of the LLM response in characters",
    labelnames=("model",),
)
LLM_LATENCY = Histogram(
    "llm_latency_seconds",
    "LLM request latency in seconds",
    labelnames=("model",),
)
RAG_QUERIES = Counter(
    "rag_queries_total",
    "Total number of RAG queries processed",
)
RAG_RESULT_COUNT = Histogram(
    "rag_result_count",
    "Number of retrieved document chunks for a RAG query",
)
RAG_LATENCY = Histogram(
    "rag_latency_seconds",
    "RAG pipeline latency in seconds",
)
RAG_ERRORS = Counter(
    "rag_errors_total",
    "Total number of RAG processing errors",
)


class StructuredJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "request_id": get_request_id(),
        }

        if record.__dict__.get("extra_fields"):
            payload.update(record.extra_fields)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


def set_request_id(request_id: str | None = None) -> str:
    request_id = request_id or str(uuid4())
    _request_id.set(request_id)
    return request_id


def get_request_id() -> str:
    return _request_id.get()


def bind_request_id(request_id: str | None = None) -> str:
    return set_request_id(request_id)


def log_request_start(method: str, path: str, request_id: str | None = None) -> str:
    request_id = bind_request_id(request_id)
    logger.info(
        "HTTP request started",
        extra={
            "extra_fields": {
                "event": "http_request_start",
                "method": method,
                "path": path,
                "request_id": request_id,
            }
        },
    )
    return request_id


def log_request_end(
    method: str,
    path: str,
    status_code: int,
    duration_seconds: float,
    request_id: str | None = None,
) -> None:
    request_id = request_id or get_request_id()
    HTTP_REQUESTS.labels(
        method=method,
        route=path,
        status_code=str(status_code),
    ).inc()
    HTTP_REQUEST_LATENCY.labels(
        method=method,
        route=path,
        status_code=str(status_code),
    ).observe(duration_seconds)

    logger.info(
        "HTTP request completed",
        extra={
            "extra_fields": {
                "event": "http_request_end",
                "method": method,
                "path": path,
                "status_code": status_code,
                "duration_seconds": round(duration_seconds, 6),
                "request_id": request_id,
            }
        },
    )


def record_llm_call(
    model: str, prompt: str, output: str | None, duration_seconds: float
) -> None:
    input_size = len(prompt or "")
    output_size = len(output or "")

    LLM_REQUESTS.labels(model=model, status="success").inc()
    LLM_INPUT_SIZE.labels(model=model).observe(input_size)
    LLM_OUTPUT_SIZE.labels(model=model).observe(output_size)
    LLM_LATENCY.labels(model=model).observe(duration_seconds)

    logger.info(
        "LLM call completed",
        extra={
            "extra_fields": {
                "event": "llm_call",
                "model": model,
                "input_chars": input_size,
                "output_chars": output_size,
                "duration_seconds": round(duration_seconds, 6),
                "request_id": get_request_id(),
                "prompt_preview": (prompt or "")[:200],
                "output_preview": (output or "")[:200],
            }
        },
    )


def record_llm_error(model: str, error: Exception, duration_seconds: float) -> None:
    LLM_REQUESTS.labels(model=model, status="error").inc()
    LLM_LATENCY.labels(model=model).observe(duration_seconds)
    logger.exception(
        "LLM call failed",
        extra={
            "extra_fields": {
                "event": "llm_error",
                "model": model,
                "error_type": type(error).__name__,
                "error_message": str(error),
                "duration_seconds": round(duration_seconds, 6),
                "request_id": get_request_id(),
            }
        },
    )


def record_rag_query(
    question: str, results_count: int, duration_seconds: float
) -> None:
    RAG_QUERIES.inc()
    RAG_RESULT_COUNT.observe(results_count)
    RAG_LATENCY.observe(duration_seconds)

    logger.info(
        "RAG query completed",
        extra={
            "extra_fields": {
                "event": "rag_query",
                "question_length": len(question),
                "results_count": results_count,
                "duration_seconds": round(duration_seconds, 6),
                "request_id": get_request_id(),
                "question_preview": question[:200],
            }
        },
    )


def record_rag_error(question: str, error: Exception, duration_seconds: float) -> None:
    RAG_ERRORS.inc()
    RAG_LATENCY.observe(duration_seconds)
    logger.exception(
        "RAG query failed",
        extra={
            "extra_fields": {
                "event": "rag_error",
                "question_length": len(question),
                "error_type": type(error).__name__,
                "error_message": str(error),
                "duration_seconds": round(duration_seconds, 6),
                "request_id": get_request_id(),
            }
        },
    )


def metrics_response() -> Any:
    from fastapi.responses import Response

    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
