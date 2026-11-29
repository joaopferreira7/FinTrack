#!/usr/bin/env sh
# Restaura um backup gerado pelo serviço `backup` no banco do compose.
#
# Uso: ./scripts/restore.sh backups/fintrack_20261129T030000Z.dump
#
# ATENÇÃO: substitui os dados atuais do banco. A app é parada durante a
# restauração para ninguém gravar no meio dela.
set -eu
cd "$(dirname "$0")/.."

ARQ="${1:?Informe o arquivo .dump (ex: backups/fintrack_...dump)}"
[ -f "$ARQ" ] || { echo "Arquivo não encontrado: $ARQ" >&2; exit 1; }
COMPOSE="docker compose ${ENV_FILE:+--env-file $ENV_FILE}"

printf 'Restaurar %s por cima do banco atual? [digite SIM] ' "$ARQ"
read -r resp
[ "$resp" = "SIM" ] || { echo "Cancelado."; exit 1; }

$COMPOSE stop app
$COMPOSE exec -T db pg_restore --clean --if-exists --no-owner -U fintrack -d fintrack < "$ARQ"
$COMPOSE start app
echo "Restaurado: $ARQ"
