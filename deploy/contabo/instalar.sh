#!/usr/bin/env bash
# Instala Docker, clona o painel PUNX e sobe com Caddy no VPS Contabo (Ubuntu).
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Rode como root: sudo bash instalar.sh"
  exit 1
fi

REPO_URL="${REPO_URL:-https://github.com/santosdepaulak-ux/punx-fabrica-caneleiras.git}"
DESTINO="${DESTINO:-/opt/punx}"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y ca-certificates curl git openssl ufw

if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
fi

ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable || true

mkdir -p "$(dirname "$DESTINO")"
if [[ ! -d "$DESTINO/.git" ]]; then
  git clone "$REPO_URL" "$DESTINO"
else
  git -C "$DESTINO" fetch --all --prune
  git -C "$DESTINO" pull --ff-only
fi

cd "$DESTINO"
if [[ ! -f .env ]]; then
  cp .env.example .env
  SEGREDO="$(openssl rand -hex 32)"
  sed -i "s|^FABRICA_SECRET=.*|FABRICA_SECRET=${SEGREDO}|" .env
  # Sem domínio o painel abre em HTTP. Cookie Secure impediria o login.
  sed -i "s|^FABRICA_HTTPS=.*|FABRICA_HTTPS=0|" .env
  sed -i "s|^DOMINIO=.*|DOMINIO=:80|" .env
  echo "Criei .env com FABRICA_SECRET aleatório. Edite DOMINIO e PUBLIC_BASE_URL se tiver domínio."
fi

docker compose -f deploy/contabo/docker-compose.yml --env-file .env up -d --build

echo
echo "Painel no ar."
echo "  Sem domínio: http://IP-DO-SERVIDOR"
echo "  Com domínio: https://seu-dominio"
echo "  Dados: volume Docker punx_punx_dados (confira com: docker volume ls)"
echo "  Logs: docker compose -f deploy/contabo/docker-compose.yml --env-file .env logs -f"
