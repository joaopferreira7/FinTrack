#!/usr/bin/env sh
# Emite o primeiro certificado Let's Encrypt para o FinTrack.
#
# O nginx não sobe sem certificado, e o Let's Encrypt não emite sem o nginx
# no ar para responder o desafio HTTP. O script quebra esse ciclo:
#   1. cria um certificado autoassinado provisório;
#   2. sobe a stack com HTTPS;
#   3. troca o provisório pelo certificado real e recarrega o nginx.
#
# Uso:  ./scripts/https-init.sh               (produção: DOMAIN e LETSENCRYPT_EMAIL no .env)
#       ./scripts/https-init.sh --self-signed (teste local: para no passo 2)
#       ./scripts/https-init.sh --staging     (CA de teste do Let's Encrypt, sem limite de emissão)
set -eu

cd "$(dirname "$0")/.."

ENV_FILE="${ENV_FILE:-.env}"
case "$ENV_FILE" in /*) ;; *) ENV_FILE="./$ENV_FILE" ;; esac
[ -f "$ENV_FILE" ] && set -a && . "$ENV_FILE" && set +a

: "${DOMAIN:?Defina DOMAIN no .env}"
MODO="${1:-}"
COMPOSE="docker compose --env-file $ENV_FILE -f docker-compose.yml -f docker-compose.https.yml"
LIVE="/etc/letsencrypt/live/$DOMAIN"

echo "==> Certificado provisório para $DOMAIN"
$COMPOSE run --rm --no-deps --entrypoint sh certbot -c "
  mkdir -p $LIVE &&
  openssl req -x509 -nodes -newkey rsa:2048 -days 1 \
    -keyout $LIVE/privkey.pem -out $LIVE/fullchain.pem -subj /CN=$DOMAIN"

echo "==> Subindo a stack"
$COMPOSE up -d --build --wait

if [ "$MODO" = "--self-signed" ]; then
  echo "==> Pronto (autoassinado): https://$DOMAIN"
  exit 0
fi

: "${LETSENCRYPT_EMAIL:?Defina LETSENCRYPT_EMAIL no .env}"
STAGING=""
[ "$MODO" = "--staging" ] && STAGING="--staging"

echo "==> Trocando pelo certificado do Let's Encrypt"
$COMPOSE run --rm --no-deps --entrypoint sh certbot -c "rm -rf $LIVE /etc/letsencrypt/archive/$DOMAIN /etc/letsencrypt/renewal/$DOMAIN.conf"
$COMPOSE run --rm --no-deps certbot certonly --webroot -w /var/www/certbot \
  -d "$DOMAIN" --email "$LETSENCRYPT_EMAIL" --agree-tos --no-eff-email $STAGING

$COMPOSE exec nginx nginx -s reload
echo "==> HTTPS ativo: https://$DOMAIN"
