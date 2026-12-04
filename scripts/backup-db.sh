#!/bin/sh
# Back up the deployed database to a folder on this machine. Needs Docker.
#
#   BACKUP_DATABASE_URL='postgresql://...' scripts/backup-db.sh
#
# The file holds email addresses and notes: keep it private. This repository is
# public, so the script refuses to write inside it.
set -eu
: "${BACKUP_DATABASE_URL:?set BACKUP_DATABASE_URL to the database address}"
repo=$(cd "$(dirname "$0")/.." && pwd)
dir=${BACKUP_DIR:-"$HOME/ledgerline-backups"}
mkdir -p "$dir"
dir=$(cd "$dir" && pwd)
case "$dir/" in "$repo"/*) echo "refusing to write backups inside the repository" >&2; exit 1 ;; esac
umask 077
file="$dir/ledgerline-$(date -u +%Y%m%dT%H%M%SZ).dump"
# The address goes through the environment, not the process list.
PGURL=$(printf '%s' "$BACKUP_DATABASE_URL" | sed 's#^postgresql+psycopg://#postgresql://#')
export PGURL
# Write beside the final name, so a failed run never leaves a file that looks
# like a backup.
trap 'rm -f "$file.part"' EXIT
docker run --rm -e PGURL postgres:16 sh -c 'pg_dump --format=custom --no-owner "$PGURL"' > "$file.part"
[ -s "$file.part" ] || { echo "the backup came out empty" >&2; exit 1; }
mv "$file.part" "$file"
echo "saved $file ($(wc -c < "$file") bytes)"
