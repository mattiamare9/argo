#!/usr/bin/env bash
# Rimette in una cartella NUOVA i file di Riunioni (non tocca quelli in uso). Uso, da deploy/:
#   ./restore-riunioni.sh <env-file> <argo-….tar.gz.enc> <cartella-dei-backup> <cartella-nuova>
set -euo pipefail
ENV_FILE=${1:?env file}; BACKUP=${2:?backup}; DEST=${3:?cartella dei backup}; NUOVA=${4:?cartella nuova}
set -a
# shellcheck source=/dev/null
. "$ENV_FILE"
set +a
: "${ARGO_BACKUP_PASSPHRASE:?imposta ARGO_BACKUP_PASSPHRASE}"
mkdir "$NUOVA"   # si ferma se esiste già
apri() { openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -pass env:ARGO_BACKUP_PASSPHRASE -in "$1"; }
apri "$BACKUP" | tar -xzOf - ./riunioni.tar | tar -xf - -C "$NUOVA"
mkdir -p "$NUOVA/app/SAFETIA/RiunioniWeb/dati"
apri "$BACKUP" | tar -xzf - -C "$NUOVA/app/SAFETIA/RiunioniWeb/dati" --strip-components=3 ./app/riunioni_riunioni-data
# dal più vecchio: di un file salvato in più versioni deve restare l'ultima
find "$DEST/riunioni-media" -name '*.tar.enc' -printf '%T@ %p\n' | sort -n | cut -d' ' -f2- | while IFS= read -r f; do
  apri "$f" | tar -xf - -C "$NUOVA"
done
echo "Riunioni ripristinata in $NUOVA ($(find "$NUOVA" -type f | wc -l) file). Le voci sono .opus accanto al nome originale."
