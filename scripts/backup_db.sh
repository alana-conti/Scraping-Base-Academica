#!/usr/bin/env bash
# Backup do SQLite de produção (cron diário). Gera $BACKUP_DIR/academic_data-AAAAMMDD-HHMMSS.db.gz
# e mantém os últimos $KEEP. Backups manuais com outro prefixo (ex.: academic_data-pre-*) não são rotacionados.
set -euo pipefail

CONTAINER="${CONTAINER:-scraping-backend}"
DB_PATH="${DB_PATH:-/app/academic_data.db}"
BACKUP_DIR="${BACKUP_DIR:-$HOME/repos/backups}"
KEEP="${KEEP:-14}"

ts="$(date +%Y%m%d-%H%M%S)"
tmp="/tmp/academic_data-$ts.db"
local_db="$BACKUP_DIR/academic_data-$ts.db"

mkdir -p "$BACKUP_DIR"
trap 'docker exec "$CONTAINER" rm -f "$tmp" >/dev/null 2>&1 || true; rm -f "$local_db"' EXIT

# Backup pela API do SQLite dentro do container: só o .db é montado, o WAL fica na camada do container.
docker exec "$CONTAINER" python -c '
import sqlite3, sys
src = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
dst = sqlite3.connect(sys.argv[2])
src.backup(dst)
check = dst.execute("pragma quick_check").fetchone()[0]
dst.close(); src.close()
sys.exit(0 if check == "ok" else f"quick_check falhou: {check}")
' "$DB_PATH" "$tmp"

docker cp "$CONTAINER:$tmp" "$local_db"
gzip "$local_db"

ls -1r "$BACKUP_DIR"/academic_data-[0-9]*.db.gz | tail -n +"$((KEEP + 1))" | xargs -r rm -f --

echo "$(date '+%F %T') backup ok: $local_db.gz ($(du -h "$local_db.gz" | cut -f1))"
