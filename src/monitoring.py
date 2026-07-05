"""Instrumentación Prometheus para la API."""

from collections.abc import Awaitable, Callable
import re
from time import perf_counter

from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

HTTP_REQUESTS_TOTAL = Counter(
    "api_http_requests_total",
    "Total HTTP requests handled by the API.",
    labelnames=("method", "path", "status_code"),
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "api_http_request_duration_seconds",
    "Latency of HTTP requests handled by the API.",
    labelnames=("method", "path"),
)

HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "api_http_requests_in_progress",
    "HTTP requests currently being handled by the API.",
    labelnames=("method", "path"),
)

HTTP_REQUEST_EXCEPTIONS_TOTAL = Counter(
    "api_http_request_exceptions_total",
    "Unhandled exceptions raised while processing API requests.",
    labelnames=("method", "path", "exception_type"),
)

PROCESS_IO_READ_BYTES = Gauge(
    "api_process_io_read_bytes",
    "Bytes read by the API process according to /proc/self/io.",
)

PROCESS_IO_WRITE_BYTES = Gauge(
    "api_process_io_write_bytes",
    "Bytes written by the API process according to /proc/self/io.",
)

API_CONSUMER_REQUESTS_TOTAL = Counter(
    "api_consumer_requests_total",
    "Total REST API requests grouped by external consumer system.",
    labelnames=("client_system", "method", "path"),
)

FORECAST_REQUESTS_TOTAL = Counter(
    "api_forecast_requests_total",
    "Total forecast requests handled by the API.",
    labelnames=("client_system", "status_code"),
)

FORECAST_REQUEST_DURATION_SECONDS = Histogram(
    "api_forecast_request_duration_seconds",
    "Latency of forecast generation requests.",
    labelnames=("client_system",),
)

EXCLUDED_PATHS = {"/metrics"}
API_REST_PREFIX = "/api/v1/"
FORECAST_PATH = "/api/v1/forecast"


def _normalize_consumer_label(raw_value: str | None) -> str:
    if raw_value is None:
        return "unknown"

    normalized = re.sub(r"[^a-zA-Z0-9_:-]", "_", raw_value.strip().lower())
    normalized = normalized.strip("_")
    return normalized[:40] or "unknown"


def _refresh_process_io_metrics() -> None:
    try:
        with open("/proc/self/io", encoding="utf-8") as io_file:
            values: dict[str, float] = {}
            for line in io_file:
                key, value = line.split(":", maxsplit=1)
                values[key.strip()] = float(value.strip())
    except (FileNotFoundError, OSError, ValueError):
        return

    if "read_bytes" in values:
        PROCESS_IO_READ_BYTES.set(values["read_bytes"])
    if "write_bytes" in values:
        PROCESS_IO_WRITE_BYTES.set(values["write_bytes"])


def setup_metrics(app: FastAPI) -> None:
    """Registra el endpoint `/metrics` y la middleware de Prometheus."""
    if getattr(app.state, "metrics_configured", False):
        return

    app.state.metrics_configured = True

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        _refresh_process_io_metrics()
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.middleware("http")
    async def prometheus_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        path = request.url.path
        if path in EXCLUDED_PATHS:
            return await call_next(request)

        method = request.method
        client_system = _normalize_consumer_label(
            request.headers.get("X-Client-System")
        )
        HTTP_REQUESTS_IN_PROGRESS.labels(method=method, path=path).inc()
        start_time = perf_counter()

        try:
            response = await call_next(request)
        except Exception as exc:
            elapsed = perf_counter() - start_time
            if path.startswith(API_REST_PREFIX):
                API_CONSUMER_REQUESTS_TOTAL.labels(
                    client_system=client_system,
                    method=method,
                    path=path,
                ).inc()
            if path == FORECAST_PATH:
                FORECAST_REQUESTS_TOTAL.labels(
                    client_system=client_system,
                    status_code="500",
                ).inc()
                FORECAST_REQUEST_DURATION_SECONDS.labels(
                    client_system=client_system
                ).observe(elapsed)
            HTTP_REQUEST_EXCEPTIONS_TOTAL.labels(
                method=method,
                path=path,
                exception_type=type(exc).__name__,
            ).inc()
            HTTP_REQUESTS_TOTAL.labels(
                method=method,
                path=path,
                status_code="500",
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=method,
                path=path,
            ).observe(elapsed)
            raise
        else:
            elapsed = perf_counter() - start_time
            if path.startswith(API_REST_PREFIX):
                API_CONSUMER_REQUESTS_TOTAL.labels(
                    client_system=client_system,
                    method=method,
                    path=path,
                ).inc()
            if path == FORECAST_PATH:
                FORECAST_REQUESTS_TOTAL.labels(
                    client_system=client_system,
                    status_code=str(response.status_code),
                ).inc()
                FORECAST_REQUEST_DURATION_SECONDS.labels(
                    client_system=client_system
                ).observe(elapsed)
            HTTP_REQUESTS_TOTAL.labels(
                method=method,
                path=path,
                status_code=str(response.status_code),
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=method,
                path=path,
            ).observe(elapsed)
            return response
        finally:
            HTTP_REQUESTS_IN_PROGRESS.labels(method=method, path=path).dec()
