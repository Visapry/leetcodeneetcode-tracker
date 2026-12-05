#!/bin/sh
# pg_dump of the running postgres container to ./backups/solves-<timestamp>.sql
# Pass --data-only to dump rows without the schema: that file can be loaded into a database the API has already
# created the table in (a full dump fails there with "relation already exists").
set -e
cd "$(dirname "$0")/.."
. ./.env
mkdir -p backups
f="backups/solves-$(date +%Y%m%d-%H%M%S).sql"
docker compose exec -T postgres pg_dump ${1:+"$1"} -U "$POSTGRES_USER" "$POSTGRES_DB" > "$f"
echo "wrote $f"
