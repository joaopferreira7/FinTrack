#!/usr/bin/env sh
# Roda dentro do serviço `backup` do docker-compose.yml.
# Um pg_dump por dia (formato custom, comprimido) em /backups, mantendo os
# últimos BACKUP_KEEP_DAYS dias. Restaurar: scripts/restore.sh.
set -eu

KEEP="${BACKUP_KEEP_DAYS:-7}"
INTERVALO="${BACKUP_INTERVAL_SECONDS:-86400}"

fazer_backup() {
  arquivo="/backups/fintrack_$(date -u +%Y%m%dT%H%M%SZ).dump"
  # Grava em .tmp e renomeia: um dump interrompido nunca parece válido.
  pg_dump --format=custom --no-owner --file="$arquivo.tmp" && mv "$arquivo.tmp" "$arquivo"
  echo "[backup] $(date -u +%FT%TZ) ok: $arquivo ($(du -h "$arquivo" | cut -f1))"
  find /backups -name 'fintrack_*.dump' -mtime +"$KEEP" -print -delete | sed 's/^/[backup] removido: /'
}

trap 'exit 0' TERM INT
while :; do
  fazer_backup || echo "[backup] $(date -u +%FT%TZ) FALHOU" >&2
  sleep "$INTERVALO" & wait $!
done
