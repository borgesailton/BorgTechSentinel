# BorgTech Sentinel

Plataforma SaaS centralizadora de Observabilidade, Monitoramento de Infraestrutura, APM e AIOps (Single Pane of Glass).

## Arquitetura (All-in-One Homelab — Xeon 4 GB RAM)

Tudo roda containerizado no **Homelab Linux + Docker**, em rede interna isolada (`sentinel_net`), sem portas expostas no roteador:

- **PostgreSQL 17 Alpine (tunado, 512 MB):** instância única com dois bancos isolados (`sentinel` e `zabbix`) criados via `init-dbs.sh`.
- **Sentinel Backend (FastAPI + OTel SDK, 256 MB):** API modular já instrumentada com traces, métricas e logs via **OTLP/HTTP** (`BatchSpanProcessor` com fila limitada) + módulo simulador (`/api/v1/sim/*`).
- **OpenTelemetry Collector Contrib `0.166.0` (256 MB):** recebe OTLP (gRPC `4317` / HTTP `4318`) com `memory_limiter`, `batch` e `debug` exporter.
- **Zabbix 8.0 LTS (Server 512 MB + Web Nginx 256 MB + Agent2 64 MB):** coleta de infraestrutura tunada para baixo consumo de memória.
- **Cloudflare Tunnel (`cloudflared`, 128 MB):** acesso externo seguro (Zero Trust) para `backend:8000` e `zabbix-web:8080`.

## Estrutura do Repositório

| Pasta / Arquivo | Conteúdo |
|---|---|
| `backend/` | API FastAPI + OTel SDK (`auth`, `ingestao`, `integracao_zabbix`, `ai_agent`, `simulador`) |
| `deploy/homelab/` | Compose de produção do Homelab, `.env.example`, `init-dbs.sh` e `otel-collector-config.yaml` |
| `docker-compose.dev.yml` | Stack enxuto de desenvolvimento (Postgres + OTel Collector + Backend local) |
| `docs/homelab-setup.md` | Guia passo a passo para subir o Homelab zerado do zero |
| `.github/workflows/` | Lint, testes, validação de Compose/OTel e build da imagem no GHCR |

## Rotas Disponíveis (Fase 1)

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/health` | Healthcheck do backend (`status`, `version`, `env`, `otel_enabled`) |
| `GET` | `/api/v1/hello` | Verificação básica da API |
| `GET` | `/api/v1/sim/trace?steps=3&delay_ms=25` | Gera spans aninhados (`db_query`, `zabbix_fetch`, `ai_analyze`), métricas e logs |
| `GET` | `/api/v1/sim/error` | Simula exceção registrada no span e incrementa contador de erros |
| `POST` | `/api/v1/sim/burst?count=10&error_ratio=0.2` | Gera rajada controlada (máx. 50) de telemetria mista |

## Subir no Homelab

Veja o guia completo em [docs/homelab-setup.md](docs/homelab-setup.md).
