#!/usr/bin/env bash
# Terapkan schema → migrations → seeds secara berurutan ke Postgres Docker LOKAL.
# Pemakaian: database/apply_local.sh [nama_db]   (default: nusantaraexport_ai)
# Jangan dipakai untuk Supabase/produksi.
set -euo pipefail
DB="${1:-nusantaraexport_ai}"
CONTAINER="${PG_CONTAINER:-nusantaraexport_db}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
fail=0
for f in "$ROOT"/schema/*.sql "$ROOT"/migrations/*.sql "$ROOT"/seeds/*.sql; do
  [ -e "$f" ] || continue
  if out=$(docker exec -i "$CONTAINER" psql -U nusantaraexport -d "$DB" -v ON_ERROR_STOP=1 -q < "$f" 2>&1); then
    echo "OK    ${f#$ROOT/}"
  else
    echo "FAIL  ${f#$ROOT/}"; echo "$out" | grep -E "ERROR" | head -3; fail=1
  fi
done
exit $fail
