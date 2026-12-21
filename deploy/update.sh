#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  . ./.env
  set +a
fi

COMPOSE_FILE="${COMPOSE_FILE:-deploy/compose.yml}"

echo "[1/4] Pulling latest code..."
git pull --ff-only

echo "[2/4] Building images..."
docker compose -f "$COMPOSE_FILE" build

echo "[3/4] Starting containers (data volumes preserved)..."
docker compose -f "$COMPOSE_FILE" up -d

echo "[4/4] Checking /healthz..."
for i in $(seq 1 15); do
  if docker compose -f "$COMPOSE_FILE" exec -T app python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)" >/dev/null 2>&1; then
    echo "Update succeeded: /healthz OK."
    exit 0
  fi
  sleep 2
done

echo "ERROR: /healthz check failed after update. No data was deleted; inspect 'docker compose -f $COMPOSE_FILE logs app'." >&2
exit 1
