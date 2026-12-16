import logging
import os
import time
from collections.abc import Callable

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.admin import router as admin_router
from app.api.chat import router as chat_router
from app.observability import (
    StructuredJsonFormatter,
    log_request_end,
    log_request_start,
    metrics_response,
)

load_dotenv()

# the log will go into terminal.
logger = logging.getLogger("ai_hr_assistant")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredJsonFormatter())
    logger.addHandler(handler)

# the log will go into terminal and file.
# logger = logging.getLogger("ai_hr_assistant")
# logger.setLevel(logging.INFO)

# if not logger.handlers:
#     os.makedirs("logs", exist_ok=True)

#     file_handler = logging.FileHandler("logs/ai_hr_assistant.log")
#     file_handler.setFormatter(StructuredJsonFormatter())
#     logger.addHandler(file_handler)

#     stream_handler = logging.StreamHandler()
#     stream_handler.setFormatter(StructuredJsonFormatter())
#     logger.addHandler(stream_handler)


class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable):
        request_id = request.headers.get("X-Request-Id")
        request_id = log_request_start(request.method, request.url.path, request_id)
        start = time.perf_counter()

        try:
            response = await call_next(request)
            duration = time.perf_counter() - start
            log_request_end(
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_seconds=duration,
                request_id=request_id,
            )
            response.headers["X-Request-Id"] = request_id
            return response
        except Exception:
            duration = time.perf_counter() - start
            log_request_end(
                method=request.method,
                path=request.url.path,
                status_code=500,
                duration_seconds=duration,
                request_id=request_id,
            )
            raise


app = FastAPI(
    title="AI HR Assistant",
    description="AI-powered HR policy assistant",
    version="0.1.0",
)


def _cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "")
    if raw.strip():
        origins = []
        for part in raw.split(","):
            origin = part.strip().rstrip("/")
            if origin:
                origins.append(origin)
        if origins:
            return origins
    return [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


CORS_ORIGINS = _cors_origins()
logger.info("CORS allowed origins: %s", CORS_ORIGINS)

app.add_middleware(ObservabilityMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(admin_router)

# """
# Your app -> exposes /metrics
# -> Prometheus scrapes it
# -> Grafana reads from Prometheus
# -> Grafana displays dashboards
# """


@app.get("/metrics")
def metrics():
    return metrics_response()


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "AI HR Assistant",
    }
