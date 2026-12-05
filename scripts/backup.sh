#!/bin/sh
# pg_dump of the running postgres container to ./backups/solves-<timestamp>.sql
set -e
cd "$(dirname "$0")/.."
. ./.env
mkdir -p backups
f="backups/solves-$(date +%Y%m%d-%H%M%S).sql"
docker compose exec -T postgres pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > "$f"
echo "wrote $f"
