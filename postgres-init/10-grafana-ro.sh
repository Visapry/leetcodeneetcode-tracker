#!/bin/sh
set -e
psql -v ON_ERROR_STOP=1 -v pw="$GRAFANA_DB_PASSWORD" -v DBNAME="$POSTGRES_DB" --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
CREATE ROLE grafana_ro LOGIN PASSWORD :'pw';
GRANT CONNECT ON DATABASE :"DBNAME" TO grafana_ro;
GRANT USAGE ON SCHEMA public TO grafana_ro;
SQL
