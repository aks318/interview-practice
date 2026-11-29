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

app = FastAPI()


async def fetch_orders_from_db(location_id: int):
    with tracer.start_as_current_span("db.fetch_orders") as span:
        span.set_attribute("location_id", location_id)
        await asyncio.sleep(0.1)
        return [{"id": i, "item": f"item-{i % 50}", "customer": f"cust-{i % 24000}"}
                for i in range(30_000)]


async def call_llm_for_summary(orders):
    with tracer.start_as_current_span("llm.summary") as span:
        span.set_attribute("order_count", len(orders))
        await asyncio.sleep(0.8)
        return f"{len(orders)} orders today, mostly bread and aloo tikki"

def find_repeat_customers(orders):
    seen, repeats = set(), []          # list → set
    for o in orders:
        if o["customer"] in seen:      # set lookup: O(1), uses a hash
            repeats.append(o["customer"])
        seen.add(o["customer"])        # append → add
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