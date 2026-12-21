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
BACKUP_DIR="${CK_BACKUP_DIR:-$ROOT_DIR/backups}"
BACKUP_KEEP="${CK_BACKUP_KEEP:-7}"
PG_USER="${POSTGRES_USER:-ck15}"
PG_DB="${POSTGRES_DB:-ck15}"
STAMP="$(date -u +%Y%m%d_%H%M%S)"

mkdir -p "$BACKUP_DIR"

DB_ARCHIVE="$BACKUP_DIR/db_${STAMP}.sql.gz"
UPLOADS_ARCHIVE="$BACKUP_DIR/uploads_${STAMP}.tar.gz"

echo "Backing up PostgreSQL ($PG_DB) -> $DB_ARCHIVE"
docker compose -f "$COMPOSE_FILE" exec -T db pg_dump -U "$PG_USER" -d "$PG_DB" | gzip > "$DB_ARCHIVE"

echo "Backing up uploads -> $UPLOADS_ARCHIVE"
docker compose -f "$COMPOSE_FILE" exec -T app tar -czf - -C /app/data uploads > "$UPLOADS_ARCHIVE"

rotate_backups() {
  local pattern="$1"
  local keep="$2"
  local count=0
  while IFS= read -r file; do
    count=$((count + 1))
    if [ "$count" -gt "$keep" ]; then
      rm -f "$file"
    fi
  done < <(ls -1t $pattern 2>/dev/null || true)
}

rotate_backups "$BACKUP_DIR/db_*.sql.gz" "$BACKUP_KEEP"
rotate_backups "$BACKUP_DIR/uploads_*.tar.gz" "$BACKUP_KEEP"

echo "Backup complete (kept latest $BACKUP_KEEP)."
