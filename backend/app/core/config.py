from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SENTINEL_", env_file=".env", extra="ignore")

    app_name: str = "sentinel-backend"
    app_version: str = "0.2.0"
    environment: str = "homelab"

    database_url: str = ""

    otel_enabled: bool = True
    otel_exporter_otlp_endpoint: str = "http://otel-collector:4318"
    otel_export_timeout_seconds: int = 5
    otel_max_queue_size: int = 512
    otel_max_export_batch_size: int = 128
    otel_schedule_delay_millis: int = 5000
    otel_metric_export_interval_millis: int = 15000


@lru_cache
def get_settings() -> Settings:
    return Settings()
