.PHONY: install run test lint dev-up dev-down homelab-up homelab-update

install:
	cd backend && python -m venv .venv && .venv/bin/pip install -e ".[dev]"

run:
	cd backend && SENTINEL_OTEL_ENABLED=false .venv/bin/uvicorn app.main:app --reload --port 8000

test:
	cd backend && .venv/bin/pytest -q

lint:
	cd backend && .venv/bin/ruff check .

dev-up:
	docker compose -f docker-compose.dev.yml up --build -d

dev-down:
	docker compose -f docker-compose.dev.yml down

homelab-up:
	cd deploy/homelab && docker compose up -d

homelab-update:
	cd deploy/homelab && docker compose pull backend && docker compose up -d backend
