from collections.abc import Iterator

from fastapi.testclient import TestClient
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
import pytest

from app.core.config import Settings
from app.main import create_app


@pytest.fixture(scope="module")
def memory_span_exporter() -> InMemorySpanExporter:
    exporter = InMemorySpanExporter()
    provider = trace.get_tracer_provider()
    if not isinstance(provider, TracerProvider):
        provider = TracerProvider()
        trace.set_tracer_provider(provider)
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return exporter


@pytest.fixture(autouse=True)
def _clear_spans(memory_span_exporter: InMemorySpanExporter) -> Iterator[None]:
    memory_span_exporter.clear()
    yield
    memory_span_exporter.clear()


def test_sim_trace_emits_nested_spans(memory_span_exporter: InMemorySpanExporter):
    app = create_app(Settings(otel_enabled=False))

    with TestClient(app) as client:
        r = client.get("/api/v1/sim/trace?steps=3&delay_ms=0")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert len(body["stages"]) == 3
        assert body["trace_id"] != "0" * 32

    span_names = {s.name for s in memory_span_exporter.get_finished_spans()}
    assert "sim.pipeline" in span_names
    assert "sim.db_query" in span_names
    assert "sim.zabbix_fetch" in span_names
    assert "sim.ai_analyze" in span_names


def test_sim_error_records_exception_in_span(memory_span_exporter: InMemorySpanExporter):
    app = create_app(Settings(otel_enabled=False))

    with TestClient(app) as client:
        r = client.get("/api/v1/sim/error")
        assert r.status_code == 500
        assert "trace_id" in r.json()["detail"]

    spans = [
        s
        for s in memory_span_exporter.get_finished_spans()
        if s.name == "sim.failing_upstream"
    ]
    assert len(spans) == 1
    assert any(event.name == "exception" for event in spans[0].events)


def test_sim_burst(memory_span_exporter: InMemorySpanExporter):
    app = create_app(Settings(otel_enabled=False))

    with TestClient(app) as client:
        r = client.post("/api/v1/sim/burst?count=8&error_ratio=0.5")
        assert r.status_code == 200
        body = r.json()
        assert body["total"] == 8
        assert body["ok"] + body["errors"] == 8

    item_spans = [
        s
        for s in memory_span_exporter.get_finished_spans()
        if s.name == "sim.burst.item"
    ]
    assert len(item_spans) == 8
