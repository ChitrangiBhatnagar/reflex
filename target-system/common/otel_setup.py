"""OpenTelemetry bootstrap for target services."""

from __future__ import annotations

import os


def setup_otel(service_name: str) -> None:
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
    if not endpoint:
        return

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        return

    # Collector endpoint is host:port without scheme for gRPC exporter in some versions;
    # accept both http://host:4317 and host:4317.
    insecure = endpoint.startswith("http://")
    otlp_endpoint = endpoint.replace("http://", "").replace("https://", "")

    resource = Resource.create(
        {
            "service.name": os.getenv("OTEL_SERVICE_NAME", service_name),
            "service.namespace": "reflex-target",
        }
    )
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter(endpoint=otlp_endpoint, insecure=True)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

    HTTPXClientInstrumentor().instrument()

    # FastAPIInstrumentor is applied from each service after app creation.
    setup_otel.fastapi_instrumentor = FastAPIInstrumentor  # type: ignore[attr-defined]


def instrument_app(app) -> None:  # noqa: ANN001
    instrumentor = getattr(setup_otel, "fastapi_instrumentor", None)
    if instrumentor is not None:
        instrumentor.instrument_app(app)
