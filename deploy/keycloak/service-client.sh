#!/usr/bin/env bash
# Crea (una volta) l'identità di un servizio sulla VPS che usa il ponte di Argo senza un utente collegato
# (es. presenze-svc: SMS e controlli pianificati). Client confidenziale con solo client_credentials;
# il suo utente di servizio entra nel gruppo app-<slug>, così il ponte lo tratta come un utente
# di quell'app (stesse chiavi, stesso registro). Il worker non lo tocca: non è un dipendente.
# Il segreto va in <file .env del servizio> come <VARIABILE>=..., mai sullo schermo.
#   cd /root/argo/deploy && ./keycloak/service-client.sh compose.prod.yaml .env.prod \
#     svc-presenze statolavoratori /root/presenze/deploy/.env PRESENZE_KC_SECRET
# Ripetibile: client, gruppo e segreto già presenti restano come sono.
set -euo pipefail

compose_file=${1:?uso: service-client.sh <compose.yaml> <.env> <client> <app> <file .env servizio> <variabile>}
env_file=${2:?}
client=${3:?}
app=${4:?}
out=${5:?}
var=${6:?}

dc() { docker compose -f "$compose_file" --env-file "$env_file" exec -T keycloak "$@"; }
kc() { dc /opt/keycloak/bin/kcadm.sh "$@"; }

# shellcheck disable=SC2016
dc sh -c '/opt/keycloak/bin/kcadm.sh config credentials --server http://localhost:8080 \
  --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD"' \
  >/dev/null

id=$(kc get clients -r argo -q "clientId=$client" --fields id --format csv --noquotes | tr -d '\r')
if [ -z "$id" ]; then
  id=$(kc create clients -r argo -i \
    -s "clientId=$client" -s "name=Servizio $client (ponte di Argo)" -s enabled=true \
    -s publicClient=false -s serviceAccountsEnabled=true \
    -s standardFlowEnabled=false -s directAccessGrantsEnabled=false | tr -d '\r')
  echo "client $client creato" >&2
fi

if ! kc get "clients/$id/protocol-mappers/models" -r argo --fields name --format csv --noquotes \
  | tr -d '\r' | grep -qx groups; then
  kc create "clients/$id/protocol-mappers/models" -r argo \
    -s name=groups -s protocol=openid-connect -s protocolMapper=oidc-group-membership-mapper \
    -s 'config."claim.name"=groups' -s 'config."full.path"=false' \
    -s 'config."id.token.claim"=false' -s 'config."access.token.claim"=true' \
    -s 'config."userinfo.token.claim"=true' >/dev/null
  echo "claim groups aggiunto" >&2
fi

user=$(kc get "clients/$id/service-account-user" -r argo --fields id --format csv --noquotes | tr -d '\r')
group=$(kc get groups -r argo -q "search=app-$app" -q exact=true --fields id --format csv --noquotes \
  | tr -d '\r' | head -1)
: "${group:?gruppo app-$app non trovato}"
kc update "users/$user/groups/$group" -r argo -s realm=argo -s "userId=$user" -s "groupId=$group" -n
echo "utente di servizio di $client nel gruppo app-$app" >&2

if ! grep -q "^$var=" "$out" 2>/dev/null; then
  secret=$(kc get "clients/$id/client-secret" -r argo --fields value --format csv --noquotes | tr -d '\r')
  (umask 077 && printf '%s=%s\n' "$var" "$secret" >> "$out")
  echo "segreto scritto in $out ($var)" >&2
fi
