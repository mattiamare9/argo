#!/usr/bin/env bash
# Backup cifrato dei due database (iam_db e keycloak_db) e dei database SQLite delle app. Uso, da deploy/:
#   ./backup.sh <compose-file> <env-file> <cartella-destinazione>
# Il file prodotto va copiato FUORI dalla VPS (specifica §13.4).
set -euo pipefail
COMPOSE_FILE=${1:?compose file}; ENV_FILE=${2:?env file}; DEST=${3:?cartella}
set -a
# shellcheck source=/dev/null
. "$ENV_FILE"
set +a
: "${ARGO_BACKUP_PASSPHRASE:?imposta ARGO_BACKUP_PASSPHRASE}"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT="$DEST/argo-$STAMP.tar.gz.enc"
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
dc() { docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" "$@"; }

if dc ps --services | grep -qx keycloak-db; then        # produzione: due istanze
  dc exec -T postgres pg_dump -U "$POSTGRES_USER" -Fc iam_db > "$WORK/iam_db.dump"
  dc exec -T keycloak-db pg_dump -U keycloak -Fc keycloak_db > "$WORK/keycloak_db.dump"
else                                                     # sviluppo: istanza unica
  dc exec -T postgres pg_dump -U "$POSTGRES_USER" -Fc iam_db > "$WORK/iam_db.dump"
  dc exec -T postgres pg_dump -U "$POSTGRES_USER" -Fc keycloak_db > "$WORK/keycloak_db.dump"
fi
cp keycloak/argo-realm.json "$WORK/"
# I database SQLite delle app sulla VPS (movimentibanca, reminderpagamenti, …): uno per volume, presi con
# l'API di backup di SQLite, che dà una copia coerente anche mentre l'app scrive. Nuove app: incluse da sé.
# Ripristino: si estrae il backup, si ferma l'app e si rimette app/<volume>/<file>.db nel suo volume.
VOLUMES=${ARGO_APP_VOLUMES:-/var/lib/docker/volumes}
for db in "$VOLUMES"/*/_data/*.db; do
  [ -f "$db" ] || continue
  vol=$(basename "$(dirname "$(dirname "$db")")")
  mkdir -p "$WORK/app/$vol"
  python3 -c 'import sqlite3, sys; sqlite3.connect(sys.argv[1]).backup(sqlite3.connect(sys.argv[2]))' \
    "$db" "$WORK/app/$vol/$(basename "$db")"
done
tar -C "$WORK" -czf - . | openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt \
  -pass env:ARGO_BACKUP_PASSPHRASE -out "$OUT"
echo "Backup scritto: $OUT ($(du -h "$OUT" | cut -f1))"
