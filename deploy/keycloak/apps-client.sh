#!/usr/bin/env bash
# Crea (una volta) i client Keycloak delle app interne e stampa il segreto del portinaio.
#  - "argo-apps": il portinaio delle webapp (oauth2-proxy), con segreto;
#  - "argo-desktop": i programmi .exe, pubblico (un exe non sa tenere un segreto) con PKCE e
#    ritorno su 127.0.0.1 a porta libera (RFC 8252).
#  - "argo-mobile": le app Android (Capacitor), pubblico con PKCE, ritorno sullo schema dell'app.
# Ripetibile: se esistono già, stampa solo il segreto.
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

add_groups_claim() {
  if ! kc get "clients/$1/protocol-mappers/models" -r argo --fields name --format csv --noquotes \
    | tr -d '\r' | grep -qx groups; then
    kc create "clients/$1/protocol-mappers/models" -r argo \
      -s name=groups -s protocol=openid-connect -s protocolMapper=oidc-group-membership-mapper \
      -s 'config."claim.name"=groups' -s 'config."full.path"=false' \
      -s 'config."id.token.claim"=true' -s 'config."access.token.claim"=true' \
      -s 'config."userinfo.token.claim"=true' >/dev/null
    echo "claim groups aggiunto" >&2
  fi
}
add_groups_claim "$id"

# Ruoli di Argo (iam-admin, iam-owner) solo nella risposta userinfo: il portale delle app mostra
# la scheda di Argo a chi lo gestisce. Non nel token, che finisce nel cookie del portinaio.
if ! kc get "clients/$id/protocol-mappers/models" -r argo --fields name --format csv --noquotes \
  | tr -d '\r' | grep -qx roles; then
  kc create "clients/$id/protocol-mappers/models" -r argo \
    -s name=roles -s protocol=openid-connect -s protocolMapper=oidc-usermodel-realm-role-mapper \
    -s 'config."claim.name"=roles' -s 'config.multivalued=true' -s 'config."jsonType.label"=String' \
    -s 'config."id.token.claim"=false' -s 'config."access.token.claim"=false' \
    -s 'config."userinfo.token.claim"=true' >/dev/null
  echo "claim roles (solo userinfo) aggiunto" >&2
fi

desktop=$(kc get clients -r argo -q clientId=argo-desktop --fields id --format csv --noquotes | tr -d '\r')
if [ -z "$desktop" ]; then
  desktop=$(kc create clients -r argo -i \
    -s clientId=argo-desktop -s name="Programmi interni (.exe)" -s enabled=true \
    -s publicClient=true -s standardFlowEnabled=true -s directAccessGrantsEnabled=false \
    -s 'redirectUris=["http://127.0.0.1/*"]' \
    -s 'attributes."pkce.code.challenge.method"=S256' | tr -d '\r')
  echo "client argo-desktop creato" >&2
fi
add_groups_claim "$desktop"

# App Android (Capacitor): pubblica con PKCE, ritorno sullo schema dell'app; il WebView
# dell'app ha origine https://localhost e chiama il token endpoint da lì (CORS).
mobile=$(kc get clients -r argo -q clientId=argo-mobile --fields id --format csv --noquotes | tr -d '\r')
if [ -z "$mobile" ]; then
  mobile=$(kc create clients -r argo -i \
    -s clientId=argo-mobile -s name="App Android interne" -s enabled=true \
    -s publicClient=true -s standardFlowEnabled=true -s directAccessGrantsEnabled=false \
    -s 'webOrigins=["https://localhost"]' \
    -s 'attributes."pkce.code.challenge.method"=S256' | tr -d '\r')
  echo "client argo-mobile creato" >&2
fi
# Una voce per app Android: schema del pacchetto, percorso /argo.
kc update "clients/$mobile" -r argo \
  -s 'redirectUris=["it.safetia.sopralluogo:/argo","it.safetia.bloccoappunti:/argo"]'
add_groups_claim "$mobile"

echo "APPS_CLIENT_SECRET=$(kc get "clients/$id/client-secret" -r argo --fields value --format csv --noquotes | tr -d '\r')"
