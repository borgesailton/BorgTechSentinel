# Guia de Setup do Homelab (Máquina Zerada — Xeon 4 GB RAM)

## 1. Preparação do Host Linux (Swap + Docker)

Configure **2 GB de swap** como margem de segurança (`vm.swappiness=10`):

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-swap.conf
sudo sysctl --system
```

## 2. Clonar o Repositório e Criar o `.env`

```bash
git clone https://github.com/borgesailton/BorgTechSentinel.git ~/sentinel
cd ~/sentinel/deploy/homelab
chmod +x postgres/init-dbs.sh

cat > .env <<EOF
IMAGE_TAG=latest
TZ=America/Sao_Paulo

POSTGRES_DB=sentinel
POSTGRES_USER=sentinel
POSTGRES_PASSWORD=$(openssl rand -hex 24)

ZABBIX_DB_NAME=zabbix
ZABBIX_DB_USER=zabbix
ZABBIX_DB_PASSWORD=$(openssl rand -hex 24)

CLOUDFLARE_TUNNEL_TOKEN=COLE_SEU_TOKEN_AQUI
EOF

nano .env   # substitua COLE_SEU_TOKEN_AQUI
chmod 600 .env
```

## 3. Autenticar no GHCR (se o pacote for privado) e Subir o Stack

Se a imagem `ghcr.io/borgesailton/borgtechsentinel-backend` estiver pública no GitHub Packages, o `docker login` é opcional. Se for privada, use um PAT com `read:packages`:

```bash
cd ~/sentinel/deploy/homelab
docker compose pull
docker compose up -d
```

## 4. Configurar Public Hostnames no Cloudflare Zero Trust

Em **Networks → Tunnels → Public Hostname**:

| Hostname sugerido | Service | Observação |
|---|---|---|
| `sentinel.seudominio.com` | `http://backend:8000` | API FastAPI do BorgTech Sentinel |
| `zabbix.seudominio.com` *(opcional)* | `http://zabbix-web:8080` | Interface Web + API JSON-RPC do Zabbix 8.0 LTS (login inicial: `Admin` / `zabbix`) |

> **Segurança:** proteja ambos os hostnames com uma política no **Cloudflare Access** enquanto o módulo `auth` ainda não foi implementado (você pode liberar apenas `/health` se quiser healthcheck externo).

## 5. Validação Ponta a Ponta (Fase 1)

```bash
# 1. Conferir saúde e consumo de RAM (< 2 GB total)
docker ps
docker stats --no-stream

# 2. Testar health e simulador de telemetria
docker exec sentinel-backend-1 python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/health').read().decode())"
docker exec sentinel-backend-1 python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/api/v1/sim/trace').read().decode())"

# 3. Ver traces, métricas e logs chegando no OpenTelemetry Collector
docker compose -f ~/sentinel/deploy/homelab/docker-compose.yml logs -f otel-collector

# 4. Teste de resiliência: derrubar collector e confirmar que backend segue respondendo sem vazar RAM
docker compose -f ~/sentinel/deploy/homelab/docker-compose.yml stop otel-collector
docker exec sentinel-backend-1 python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/api/v1/sim/trace').read().decode())"
docker compose -f ~/sentinel/deploy/homelab/docker-compose.yml start otel-collector
```

## 6. Atualização após `git push` na `main`

O GitHub Actions testa, valida os composes/OTel e publica a nova imagem no GHCR automaticamente. No Homelab:

```bash
cd ~/sentinel && git pull
cd deploy/homelab && docker compose pull backend && docker compose up -d backend
```
