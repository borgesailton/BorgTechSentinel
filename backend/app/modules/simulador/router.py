import logging
import random
import time

from fastapi import APIRouter, HTTPException, Query
from opentelemetry import metrics, trace
from opentelemetry.trace import Status, StatusCode

router = APIRouter(prefix="/sim", tags=["simulador"])
logger = logging.getLogger("sentinel.simulador")

_STAGE_NAMES = ("sim.db_query", "sim.zabbix_fetch", "sim.ai_analyze")


def _get_tracer() -> trace.Tracer:
    return trace.get_tracer("sentinel.simulador")


def _get_instruments() -> tuple[metrics.Counter, metrics.Counter, metrics.Histogram]:
    meter = metrics.get_meter("sentinel.simulador")
    req_counter = meter.create_counter(
        name="sentinel.sim.requests_total",
        unit="1",
        description="Total de chamadas às rotas simuladoras",
    )
    err_counter = meter.create_counter(
        name="sentinel.sim.errors_total",
        unit="1",
        description="Total de erros simulados",
    )
    latency_hist = meter.create_histogram(
        name="sentinel.sim.latency_ms",
        unit="ms",
        description="Latência simulada por requisição",
    )
    return req_counter, err_counter, latency_hist


def _current_trace_id() -> str:
    ctx = trace.get_current_span().get_span_context()
    if ctx.trace_id == 0:
        return "0" * 32
    return format(ctx.trace_id, "032x")


@router.get("/trace")
def simulate_trace(
    steps: int = Query(default=3, ge=1, le=5),
    delay_ms: int = Query(default=25, ge=0, le=500),
) -> dict[str, object]:
    tracer = _get_tracer()
    req_counter, _, latency_hist = _get_instruments()
    start = time.perf_counter()

    with tracer.start_as_current_span("sim.pipeline") as root_span:
        root_span.set_attribute("sim.steps", steps)
        root_span.set_attribute("sim.target_delay_ms", delay_ms)

        executed_stages: list[str] = []
        for idx in range(steps):
            stage = _STAGE_NAMES[idx % len(_STAGE_NAMES)]
            with tracer.start_as_current_span(stage) as child:
                jitter = random.uniform(0.6, 1.3)
                sleep_ms = delay_ms * jitter
                if sleep_ms > 0:
                    time.sleep(sleep_ms / 1000.0)
                child.set_attribute("sim.stage_index", idx)
                child.set_attribute("sim.duration_ms", round(sleep_ms, 2))
                executed_stages.append(stage)

        total_ms = round((time.perf_counter() - start) * 1000.0, 2)
        req_counter.add(1, {"endpoint": "trace", "status": "ok"})
        latency_hist.record(total_ms, {"endpoint": "trace"})
        trace_id = _current_trace_id()

        logger.info(
            "Trace simulado concluído em %.2fms (%d etapas)",
            total_ms,
            steps,
            extra={"sim.stages": ",".join(executed_stages), "sim.duration_ms": total_ms},
        )
        return {
            "status": "ok",
            "trace_id": trace_id,
            "stages": executed_stages,
            "duration_ms": total_ms,
        }


@router.get("/error")
def simulate_error() -> None:
    tracer = _get_tracer()
    req_counter, err_counter, _ = _get_instruments()

    with tracer.start_as_current_span("sim.failing_upstream") as span:
        span.set_attribute("upstream.service", "zabbix-api-mock")
        exc = RuntimeError("Timeout simulado ao consultar upstream de observabilidade")
        span.record_exception(exc)
        span.set_status(Status(StatusCode.ERROR, str(exc)))

        req_counter.add(1, {"endpoint": "error", "status": "error"})
        err_counter.add(1, {"upstream": "zabbix-api-mock"})
        trace_id = _current_trace_id()

        logger.error("Falha simulada registrada no span (trace_id=%s): %s", trace_id, exc)
        raise HTTPException(
            status_code=500,
            detail={"error": str(exc), "trace_id": trace_id},
        )


@router.post("/burst")
def simulate_burst(
    count: int = Query(default=10, ge=1, le=50),
    error_ratio: float = Query(default=0.2, ge=0.0, le=1.0),
) -> dict[str, object]:
    tracer = _get_tracer()
    req_counter, err_counter, latency_hist = _get_instruments()

    ok_count = 0
    err_count = 0

    with tracer.start_as_current_span("sim.burst") as burst_span:
        burst_span.set_attribute("sim.burst.count", count)
        burst_span.set_attribute("sim.burst.error_ratio", error_ratio)

        for idx in range(count):
            is_error = random.random() < error_ratio
            with tracer.start_as_current_span("sim.burst.item") as item_span:
                item_span.set_attribute("sim.item_index", idx)
                fake_ms = round(random.uniform(5.0, 95.0), 2)
                latency_hist.record(fake_ms, {"endpoint": "burst"})
                if is_error:
                    err = RuntimeError(f"Erro simulado no item {idx}")
                    item_span.record_exception(err)
                    item_span.set_status(Status(StatusCode.ERROR, str(err)))
                    err_counter.add(1, {"upstream": "burst-mock"})
                    req_counter.add(1, {"endpoint": "burst", "status": "error"})
                    err_count += 1
                else:
                    req_counter.add(1, {"endpoint": "burst", "status": "ok"})
                    ok_count += 1

        trace_id = _current_trace_id()
        logger.info(
            "Burst simulado concluído: total=%d ok=%d errors=%d",
            count,
            ok_count,
            err_count,
        )
        return {
            "status": "ok",
            "trace_id": trace_id,
            "total": count,
            "ok": ok_count,
            "errors": err_count,
        }
