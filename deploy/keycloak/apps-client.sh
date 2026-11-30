#!/usr/bin/env bash
# Crea (una volta) il client Keycloak "argo-apps" usato dal portinaio delle app interne
# (oauth2-proxy) e stampa il suo segreto. Ripetibile: se esiste già, stampa solo il segreto.
#   cd /root/argo/deploy && ./keycloak/apps-client.sh compose.prod.yaml .env.prod
# Il token porta il claim "groups" (gruppi app-<slug> assegnati da Argo, senza percorso).
set -euo pipefail

compose_file=${1:?uso: apps-client.sh <compose.yaml> <file .env>}
env_file=${2:?uso: apps-client.sh <compose.yaml> <file .env>}
domain=${ARGO_DOMAIN:-$(grep -E '^ARGO_DOMAIN=' "$env_file" | cut -d= -f2-)}
: "${domain:?ARGO_DOMAIN mancante}"

dc() { docker compose -f "$compose_file" --env-file "$env_file" exec -T keycloak "$@"; }
kc() { dc /opt/keycloak/bin/kcadm.sh "$@"; }

# Credenziali dell'admin di Keycloak dalle variabili del container: non passano dalla shell.
# shellcheck disable=SC2016
dc sh -c '/opt/keycloak/bin/kcadm.sh config credentials --server http://localhost:8080 \
  --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD"' \
  >/dev/null

id=$(kc get clients -r argo -q clientId=argo-apps --fields id --format csv --noquotes | tr -d '\r')
if [ -z "$id" ]; then
  id=$(kc create clients -r argo -i \
    -s clientId=argo-apps -s name="App interne (portinaio)" -s enabled=true \
    -s publicClient=false -s standardFlowEnabled=true -s directAccessGrantsEnabled=false \
    -s "redirectUris=[\"https://$domain/oauth2/callback\"]" \
    -s 'attributes."pkce.code.challenge.method"=S256' | tr -d '\r')
  echo "client argo-apps creato" >&2
fi

if ! kc get "clients/$id/protocol-mappers/models" -r argo --fields name --format csv --noquotes \
  | tr -d '\r' | grep -qx groups; then
  kc create "clients/$id/protocol-mappers/models" -r argo \
    -s name=groups -s protocol=openid-connect -s protocolMapper=oidc-group-membership-mapper \
    -s 'config."claim.name"=groups' -s 'config."full.path"=false' \
    -s 'config."id.token.claim"=true' -s 'config."access.token.claim"=true' \
    -s 'config."userinfo.token.claim"=true' >/dev/null
  echo "claim groups aggiunto" >&2
fi

echo "APPS_CLIENT_SECRET=$(kc get "clients/$id/client-secret" -r argo --fields value --format csv --noquotes | tr -d '\r')"
