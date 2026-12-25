#!/usr/bin/env bash
# Copies everything that cannot be made again into one file: accounts, surveys, answers and places.
#   scripts/backup.sh backups/2027-06-01.tar
# Uses the same COMPOSE_FILE and COMPOSE_PROJECT_NAME as docker compose.
set -euo pipefail
target=$(realpath "${1:?Name the file to write}")
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

docker compose exec -T db pg_dump -U wellspace --format=custom wellspace > "$work/database.dump"
docker compose exec -T server tar -C /data -cf - originals places > "$work/files.tar"
tar -C "$work" -cf "$target.part" database.dump files.tar
mv "$target.part" "$target"
chmod 600 "$target"
echo "Saved $(du -h "$target" | cut -f1) to $target"
