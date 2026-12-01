#!/usr/bin/env bash
# Login con una sola passkey: nella prima pagina si entra con "Accedi con Passkey" (o scegliendola
# dalla casella email); il passo passkey dopo l'email serve solo a chi non l'ha già usata.
# Senza questo, chi entra dalla prima pagina conferma la passkey (PIN/impronta) due volte.
# Ripetibile; serve sui realm già creati (l'import di argo-realm.json vale solo la prima volta).
#   cd /root/argo/deploy && ./keycloak/passkey-flow.sh compose.prod.yaml .env.prod
set -euo pipefail

compose_file=${1:?uso: passkey-flow.sh <compose.yaml> <file .env>}
env_file=${2:?uso: passkey-flow.sh <compose.yaml> <file .env>}
dc() { docker compose -f "$compose_file" --env-file "$env_file" exec -T keycloak "$@"; }
kc() { dc /opt/keycloak/bin/kcadm.sh "$@"; }

# shellcheck disable=SC2016
dc sh -c '/opt/keycloak/bin/kcadm.sh config credentials --server http://localhost:8080 \
  --realm master --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD"' \
  >/dev/null

parent="argo%20passkey"
sub="argo passkey se non usata"
executions() { kc get "authentication/flows/$1/executions" -r argo; }
field() { python3 -c "import json,sys; d=json.load(sys.stdin); print(next((e['$2'] for e in d if $1), ''))"; }

kc update realms/argo -s webAuthnPolicyPasswordlessPasskeysEnabled=true

if [ -z "$(executions "$parent" | field "e.get('displayName') == '$sub'" id)" ]; then
  kc create "authentication/flows/$parent/executions/flow" -r argo \
    -s "alias=$sub" -s type=basic-flow -s provider=registration-page-form \
    -s 'description=Passkey dopo l email, solo se non già usata nella prima pagina' >/dev/null
  sub_id=$(executions "$parent" | field "e.get('displayName') == '$sub'" id)
  kc update "authentication/flows/$parent/executions" -r argo \
    -b "{\"id\":\"$sub_id\",\"requirement\":\"CONDITIONAL\"}"

  sub_path=$(python3 -c "import urllib.parse; print(urllib.parse.quote('$sub'))")
  kc create "authentication/flows/$sub_path/executions/execution" -r argo -s provider=conditional-credential >/dev/null
  kc create "authentication/flows/$sub_path/executions/execution" -r argo \
    -s provider=webauthn-authenticator-passwordless >/dev/null
  for provider in conditional-credential webauthn-authenticator-passwordless; do
    id=$(executions "$sub_path" | field "e.get('providerId') == '$provider'" id)
    kc update "authentication/flows/$sub_path/executions" -r argo -b "{\"id\":\"$id\",\"requirement\":\"REQUIRED\"}"
  done
  cond=$(executions "$sub_path" | field "e.get('providerId') == 'conditional-credential'" id)
  kc create "authentication/executions/$cond/config" -r argo -s alias=passkey-non-usata \
    -s 'config.credentials=webauthn-passwordless' -s 'config.included=false' >/dev/null

  # Il vecchio passo passkey obbligatorio, ora dentro il sotto-flusso.
  old=$(executions "$parent" | field "e.get('providerId') == 'webauthn-authenticator-passwordless' and e.get('level') == 0" id)
  [ -n "$old" ] && kc delete "authentication/executions/$old" -r argo
  echo "flusso passkey aggiornato" >&2
fi
# Ordine: prima l'email (o la passkey dalla prima pagina), poi il sotto-flusso; dentro, prima
# la condizione. Priorità esplicite: quelle predefinite delle esecuzioni nuove sono tutte 0.
priority() {
  local body
  body=$(executions "$1" | python3 -c "
import json,sys
e = next(e for e in json.load(sys.stdin) if $2)
e['priority'] = $3
print(json.dumps(e))")
  kc update "authentication/flows/$1/executions" -r argo -b "$body"
}
sub_path=$(python3 -c "import urllib.parse; print(urllib.parse.quote('$sub'))")
priority "$parent" "e.get('providerId') == 'auth-username-form'" 10
priority "$parent" "e.get('displayName') == '$sub'" 20
priority "$sub_path" "e.get('providerId') == 'conditional-credential'" 10
priority "$sub_path" "e.get('providerId') == 'webauthn-authenticator-passwordless'" 20
executions "$parent" | python3 -c "
import json,sys
for e in json.load(sys.stdin): print('  ' * e['level'] + e['displayName'], '-', e['requirement'])"
