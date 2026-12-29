# Distroless collector image has no shell or HTTP client. Copy a static wget
# so Compose can probe the Prometheus exporter port.
FROM busybox:musl AS wget
FROM otel/opentelemetry-collector-contrib:0.122.1
COPY --from=wget /bin/wget /wget
