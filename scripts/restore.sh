#!/usr/bin/env bash
# Puts a backup into an empty, running platform. Refuses if there is anything in it already.
#   scripts/restore.sh backups/2027-06-01
set -euo pipefail
source=$(realpath "${1:?Name the backup}")
cd "$(dirname "$0")/.."
[ -e "$source/database.dump" ] || { echo "$source is not a backup." >&2; exit 1; }

people=$(docker compose exec -T db psql -U wellspace -tAc "SELECT count(*) FROM accounts_user" wellspace)
if [ "$people" != 0 ]; then
  echo "This platform is in use: it has $people accounts. Restore only into an empty one." >&2
  exit 1
fi
docker compose stop server caretaker
docker compose exec -T db pg_restore -U wellspace --clean --if-exists --single-transaction -d wellspace < "$source/database.dump"
# Backups from before there were photos have no folder for them.
# Folder by folder: the one around them belongs to the program and cannot be changed.
(cd "$source/files" && tar -cf - -- *) | docker compose run --rm -T --no-deps server tar -C /data -xf -
# The backup may come from an older version.
docker compose run --rm -T --no-deps migrate
# What people deleted later must not come back. The backups beside this one know it. An owner may have brought
# a project back again, so only the newest list counts there. What was taken back or removed stays away.
mapfile -t lists < <(find "$(dirname "$source")" -mindepth 2 -maxdepth 2 -name gone.list ! -path '*.part/*' \
  -printf '%T@ %p\n' | sort -n | cut -d ' ' -f 2-)
if [ "${#lists[@]}" -gt 0 ]; then
  gone=$(sed -n -E '/^(submission|file) /p' "${lists[@]}" | sort -u; sed -n '/^project /p' "${lists[-1]}")
  # Docker sometimes does not pass on that an empty list has ended, and the server would wait for ever.
  if [ -n "$gone" ]; then
    docker compose run --rm -T --no-deps caretaker python manage.py gone --delete-again <<< "$gone"
  fi
fi
docker compose start server caretaker
echo "Restored."
