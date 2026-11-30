from dataclasses import dataclass
import logging

from fastapi import FastAPI
from opentelemetry import _logs, metrics, trace
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from app.core.config import Settings

logger = logging.getLogger(__name__)


@dataclass
class TelemetryState:
    enabled: bool = False
    tracer_provider: TracerProvider | None = None
    meter_provider: MeterProvider | None = None
    logger_provider: LoggerProvider | None = None
    log_handler: LoggingHandler | None = None


def setup_telemetry(app: FastAPI, settings: Settings) -> TelemetryState:
    if not settings.otel_enabled:
        logger.info("OpenTelemetry desabilitado via SENTINEL_OTEL_ENABLED=false")
        return TelemetryState(enabled=False)

    base_endpoint = settings.otel_exporter_otlp_endpoint.rstrip("/")
    resource = Resource.create(
        {
            "service.name": settings.app_name,
            "service.version": settings.app_version,
            "deployment.environment.name": settings.environment,
        }
    )

    # Traces (fila limitada para não crescer RAM se o collector cair)
    tracer_provider = TracerProvider(resource=resource)
    span_exporter = OTLPSpanExporter(
        endpoint=f"{base_endpoint}/v1/traces",
        timeout=settings.otel_export_timeout_seconds,
    )
    tracer_provider.add_span_processor(
        BatchSpanProcessor(
            span_exporter,
            max_queue_size=settings.otel_max_queue_size,
            max_export_batch_size=settings.otel_max_export_batch_size,
            schedule_delay_millis=settings.otel_schedule_delay_millis,
            export_timeout_millis=settings.otel_export_timeout_seconds * 1000,
        )
    )
    trace.set_tracer_provider(tracer_provider)

    # Metrics
    metric_exporter = OTLPMetricExporter(
        endpoint=f"{base_endpoint}/v1/metrics",
        timeout=settings.otel_export_timeout_seconds,
    )
    metric_reader = PeriodicExportingMetricReader(
        metric_exporter,
        export_interval_millis=settings.otel_metric_export_interval_millis,
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)

    # Logs estruturados correlacionados com trace_id/span_id
    logger_provider = LoggerProvider(resource=resource)
    log_exporter = OTLPLogExporter(
        endpoint=f"{base_endpoint}/v1/logs",
        timeout=settings.otel_export_timeout_seconds,
    )
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(
            log_exporter,
            max_queue_size=settings.otel_max_queue_size,
            max_export_batch_size=settings.otel_max_export_batch_size,
            schedule_delay_millis=settings.otel_schedule_delay_millis,
            export_timeout_millis=settings.otel_export_timeout_seconds * 1000,
        )
    )
    _logs.set_logger_provider(logger_provider)

    log_handler = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(log_handler)

    LoggingInstrumentor().instrument(set_logging_format=False)
    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=tracer_provider,
        meter_provider=meter_provider,
        excluded_urls="health",
    )

    logger.info("OpenTelemetry inicializado enviando OTLP/HTTP para %s", base_endpoint)
    return TelemetryState(
        enabled=True,
        tracer_provider=tracer_provider,
        meter_provider=meter_provider,
        logger_provider=logger_provider,
        log_handler=log_handler,
    )


def shutdown_telemetry(state: TelemetryState) -> None:
    if not state.enabled:
        return
    if state.log_handler is not None:
        logging.getLogger().removeHandler(state.log_handler)
    if state.logger_provider is not None:
        state.logger_provider.shutdown()
    if state.meter_provider is not None:
        state.meter_provider.shutdown()
    if state.tracer_provider is not None:
        state.tracer_provider.shutdown()
