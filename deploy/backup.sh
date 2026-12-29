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
RIUNIONI="$VOLUMES/riunioni_riunioni-data/_data"
for db in "$VOLUMES"/*/_data/*.db "$RIUNIONI"/app/SAFETIA/RiunioniWeb/dati/*.db; do
  [ -f "$db" ] || continue
  vol=${db#"$VOLUMES"/}; vol=${vol%%/*}
  mkdir -p "$WORK/app/$vol"
  python3 -c 'import sqlite3, sys; sqlite3.connect(sys.argv[1]).backup(sqlite3.connect(sys.argv[2]))' \
    "$db" "$WORK/app/$vol/$(basename "$db")"
done
cifra() { openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt -pass env:ARGO_BACKUP_PASSPHRASE -out "$1"; }
# Riunioni: verbali e documenti nel backup di ogni notte; audio, video e foto a parte (sotto)
AUDIO='mp3|m4a|wav|webm|ogg|oga|mpga|flac|aac|opus|mkv|mp4|mov|avi|wmv|m4v'; FOTO='jpg|jpeg|png|heic|heif|webp'
if [ -d "$RIUNIONI" ]; then
  mapfile -t FUORI < <(tr '|' '\n' <<< "$AUDIO|$FOTO|part|db|db-wal|db-shm" | sed 's/.*/--exclude=*.&/')
  tar -C "$RIUNIONI" --ignore-case "${FUORI[@]}" --exclude=./home --exclude=./app/SAFETIA/Riunioni/cache \
    -cf "$WORK/riunioni.tar" . || [ $? -eq 1 ]           # 1 = un file è cambiato durante la copia
fi
tar -C "$WORK" -czf - . | cifra "$OUT"
echo "Backup scritto: $OUT ($(du -h "$OUT" | cut -f1))"

# Audio, video e foto di Riunioni: ogni file si salva UNA volta sola in $DEST/riunioni-media, non ogni notte.
# Dei video resta la sola voce; la voce è compressa in Opus (circa 11 MB l'ora). Il nome è un'impronta, perché
# quello vero contiene il cliente. Ripristino di tutto: ./restore-riunioni.sh
[ -d "$RIUNIONI" ] || exit 0
MEDIA="$DEST/riunioni-media"; mkdir -p "$MEDIA"; chmod 700 "$MEDIA"
nuovi=0; errori=0
while IFS= read -r -d '' f; do
  rel=${f#"$RIUNIONI"/}
  fuori="$MEDIA/$(printf '%s' "$rel $(stat -c '%s %Y' "$f")" | sha256sum | cut -c1-32).tar.enc"
  [ -e "$fuori" ] && continue
  da=$RIUNIONI; cosa=$rel
  if grep -qiE "\.($AUDIO)$" <<< "$rel"; then
    da=$(mktemp -d -p "$WORK"); cosa="$rel.opus"; mkdir -p "$da/$(dirname "$cosa")"
    docker run --rm --network none --cpus 2 -v "$RIUNIONI:/data:ro" --entrypoint ffmpeg "${RIUNIONI_IMAGE:-riunioni-riunioni}" \
      -v error -nostdin -i "/data/$rel" -vn -ac 1 -c:a libopus -b:a 24k -f ogg pipe:1 < /dev/null > "$da/$cosa" \
      || { echo "AVVISO: audio non salvato (impronta $(basename "$fuori"))"; errori=$((errori + 1)); continue; }
  fi
  tar -C "$da" -cf - "./$cosa" | cifra "$fuori.tmp"; mv "$fuori.tmp" "$fuori"; nuovi=$((nuovi + 1))
done < <(find "$RIUNIONI" -regextype posix-extended \( -path "$RIUNIONI/home" -o -path "$RIUNIONI/app" \) -prune -o \
  -type f -mmin +60 -iregex ".*\.($AUDIO|$FOTO)" -print0)   # +60: non a metà caricamento
echo "Riunioni: $nuovi registrazioni e foto nuove, $errori non riuscite ($(du -sh "$MEDIA" | cut -f1) in tutto)"
