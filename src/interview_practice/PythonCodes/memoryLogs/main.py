import asyncio
import time

from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter    # JAEGER
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,                                                               # JAEGER
    ConsoleSpanExporter,
    SimpleSpanProcessor,
)

import cProfile
import functools
import io
import pstats

from fastapi import FastAPI, Request
from prometheus_client import Counter, Histogram, make_asgi_app

import logging

from opentelemetry._logs import set_logger_provider
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor

PROFILING = {"enabled": False}          # off by default, so normal requests pay nothing


def profile_if_enabled(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if not PROFILING["enabled"]:
            return func(*args, **kwargs)                       # normal path: no profiling
        profiler = cProfile.Profile()
        result = profiler.runcall(func, *args, **kwargs)       # run the function under cProfile
        buf = io.StringIO()
        pstats.Stats(profiler, stream=buf).strip_dirs().sort_stats("tottime").print_stats(5)
        print(f"\n===== cProfile: {func.__name__} =====\n{buf.getvalue()}")
        return result
    return wrapper


# ---------- OpenTelemetry setup ----------
def short_format(span):
    ms = (span.end_time - span.start_time) / 1_000_000
    return f"[span] {span.name:<40} {ms:7.1f} ms\n"

provider = TracerProvider(resource=Resource.create({"service.name": "orders-api"}))
provider.add_span_processor(                                   # 1) print to the terminal
    SimpleSpanProcessor(ConsoleSpanExporter(formatter=short_format))
)
provider.add_span_processor(                                   # 2) send to Jaeger         # JAEGER
    BatchSpanProcessor(OTLPSpanExporter(endpoint="http://localhost:4318/v1/traces"))      # JAEGER
)                                                                                         # JAEGER
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("orders-api")
# -----------------------------------------

# ---------- Prometheus setup ----------

REQUESTS = Counter(
    "http_requests_total",                       # metric name
    "Total HTTP requests",                       # description
    ["method", "route", "status"],               # labels
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency",
    ["method", "route"],
    buckets=[0.05, 0.1, 0.25, 0.5, 1, 2, 5],     # time buckets, in seconds
)

# -----------------------------------------

# ---------------- Loki Setup -----------------------

resource = Resource.create({"service.name": "orders-api"})        # NEW: defined once
provider = TracerProvider(resource=resource)                       # was: Resource.create(...) inline

# ---------- Logging: terminal + Loki ----------
class TraceIdFilter(logging.Filter):
    """Adds the current trace_id to every log record (for the terminal format)."""
    def filter(self, record):
        ctx = trace.get_current_span().get_span_context()
        record.trace_id = format(ctx.trace_id, "032x") if ctx.is_valid else "-"
        return True


# 1) Terminal handler: so you still see logs while developing
console = logging.StreamHandler()
console.addFilter(TraceIdFilter())
console.setFormatter(logging.Formatter("%(asctime)s %(levelname)s trace_id=%(trace_id)s %(message)s"))

# 2) Loki handler: OpenTelemetry sends log records to Loki over OTLP
logger_provider = LoggerProvider(resource=resource)
logger_provider.add_log_record_processor(
    BatchLogRecordProcessor(OTLPLogExporter(endpoint="http://localhost:3100/otlp/v1/logs"))
)
set_logger_provider(logger_provider)
loki = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)

log = logging.getLogger("orders-api")
log.setLevel(logging.INFO)
log.addHandler(console)
log.addHandler(loki)

# -----------------------------------------


app = FastAPI()

app.mount("/metrics", make_asgi_app())           # Prometheus will read this page

@app.middleware("http")
async def prometheus_middleware(request: Request, call_next):
    if request.url.path.startswith("/metrics"):     # skip Prometheus reading the metrics page
        return await call_next(request)
    start = time.perf_counter()
    response = await call_next(request)
    route = request.scope.get("route")
    path = route.path if route else "unmatched"     # 404s like /favicon.ico stay "unmatched"
    REQUESTS.labels(request.method, path, response.status_code).inc()
    LATENCY.labels(request.method, path).observe(time.perf_counter() - start)
    return response

async def fetch_orders_from_db(location_id: int):
    with tracer.start_as_current_span("db.fetch_orders") as span:
        span.set_attribute("location_id", location_id)
        log.info("fetching orders for location_id=%s", location_id)        # NEW
        await asyncio.sleep(0.1)
        orders = [{"id": i, "item": f"item-{i % 50}", "customer": f"cust-{i % 24000}"}
                  for i in range(30_000)]
        log.info("fetched %d orders", len(orders))                         # NEW
        return orders


async def call_llm_for_summary(orders):
    with tracer.start_as_current_span("llm.summary") as span:
        span.set_attribute("order_count", len(orders))
        log.info("calling LLM with %d orders", len(orders))                # NEW
        await asyncio.sleep(0.8)
        return f"{len(orders)} orders today, mostly bread and aloo tikki"

def find_repeat_customers(orders):
    seen, repeats = [], []             # list again (slow on purpose)
    for o in orders:
        if o["customer"] in seen:
            repeats.append(o["customer"])
        seen.append(o["customer"])
    return repeats

@profile_if_enabled
def calculate_stats(orders):
    with tracer.start_as_current_span("calculate_stats"):
        total = sum(len(o["item"]) for o in orders)
        repeats = find_repeat_customers(orders)
        return {"count": len(orders), "total_chars": total, "repeat_customers": len(repeats)}


@app.get("/locations/{location_id}/summary")
async def location_summary(location_id: int):
    start = time.perf_counter()
    orders = await fetch_orders_from_db(location_id)
    stats = calculate_stats(orders)
    summary = await call_llm_for_summary(orders)
    elapsed = (time.perf_counter() - start) * 1000
    return {"location": location_id, "stats": stats, "summary": summary, "took_ms": round(elapsed)}


@app.get("/debug/profiling/on")
async def profiling_on():
    PROFILING["enabled"] = True
    return {"profiling": True}


@app.get("/debug/profiling/off")
async def profiling_off():
    PROFILING["enabled"] = False
    return {"profiling": False}


FastAPIInstrumentor.instrument_app(app, exclude_spans=["receive", "send"])