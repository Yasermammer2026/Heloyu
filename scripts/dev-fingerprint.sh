#!/usr/bin/env bash
# Read-only fingerprint of the DEVELOPMENT stack's data (never the test stack), for before/after comparison
# around isolated test runs (AGENTS.md). Prints databases, tables with row counts, and Redis key counts.
# Celery's Redis databases (1, 2) change on their own while the worker runs; db0 is the app's.
set -euo pipefail
cd "$(dirname "$0")/.."
service() { docker ps -q --filter label=com.docker.compose.project=heloyu --filter "label=com.docker.compose.service=$1"; }
pg=$(service postgres)
redis=$(service redis)
user=$(grep -s '^POSTGRES_USER=' .env | cut -d= -f2-)
user=${user:-heloyu}
echo "# Dev-data fingerprint (read-only)"
if [[ -z $pg ]]; then echo "postgres: not running"; else
  for db in $(docker exec "$pg" psql -U "$user" -d postgres -Atc \
    "SELECT datname FROM pg_database WHERE datname NOT IN ('postgres','template0','template1') ORDER BY 1"); do
    echo "db $db"
    docker exec "$pg" psql -U "$user" -d "$db" -Atc "
      SELECT format('  %s.%s rows=%s', schemaname, relname, n_live_tup) FROM pg_stat_user_tables ORDER BY 1" \
      2>/dev/null || echo "  (no access)"
    # Exact counts for the tables that hold people's data (pg_stat estimates can lag).
    for table in users consent_records audit_events auth.users; do
      if docker exec "$pg" psql -U "$user" -d "$db" -Atc "SELECT to_regclass('$table') IS NOT NULL" 2>/dev/null |
        grep -q t; then
        echo "  exact $table=$(docker exec "$pg" psql -U "$user" -d "$db" -Atc "SELECT count(*) FROM $table")"
      fi
    done
  done
fi
if [[ -z $redis ]]; then echo "redis: not running"; else
  for n in 0 1 2; do echo "redis db$n keys: $(docker exec "$redis" redis-cli -n "$n" DBSIZE)"; done
fi
