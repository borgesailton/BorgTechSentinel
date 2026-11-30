import os

# Garante que o import de app.main durante pytest não suba threads de exportação OTLP
os.environ.setdefault("SENTINEL_OTEL_ENABLED", "false")
