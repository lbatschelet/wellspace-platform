#!/usr/bin/env bash
# Puts a backup into an empty, running platform. Refuses if there is anything in it already.
#   scripts/restore.sh backups/2027-06-01.tar
set -euo pipefail
source=$(realpath "${1:?Name the backup file}")
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

people=$(docker compose exec -T db psql -U wellspace -tAc "SELECT count(*) FROM accounts_user" wellspace)
if [ "$people" != 0 ]; then
  echo "This platform is in use: it has $people accounts. Restore only into an empty one." >&2
  exit 1
fi
tar -C "$work" -xf "$source"
docker compose stop server caretaker
docker compose exec -T db pg_restore -U wellspace --clean --if-exists --single-transaction -d wellspace < "$work/database.dump"
docker compose run --rm -T --no-deps server tar -C /data -xf - < "$work/files.tar"
# The backup may come from an older version.
docker compose run --rm -T --no-deps migrate
docker compose start server caretaker
echo "Restored."
