#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
mkdir -p "$BACKUP_DIR"

docker compose exec -T db pg_dump -U "${DB_USER:-ambagiorgis_user}" "${DB_NAME:-ambagiorgis_water}" | gzip > "$BACKUP_DIR/ambagiorgis_water_${TIMESTAMP}.sql.gz"
echo "Backup saved to $BACKUP_DIR/ambagiorgis_water_${TIMESTAMP}.sql.gz"
