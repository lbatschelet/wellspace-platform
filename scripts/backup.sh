#!/usr/bin/env bash
# Copies everything that cannot be made again into a folder: accounts, surveys, answers, photos and places.
#   scripts/backup.sh backups/2027-06-01
# Every such folder is whole. Files that the newest backup beside it already has are not copied again: both
# folders then name the same file on the disk (a hard link), and it is gone once the last of them is deleted.
# Uses the same COMPOSE_FILE and COMPOSE_PROJECT_NAME as docker compose.
set -euo pipefail
target=$(realpath -m "${1:?Name the folder to write}")
cd "$(dirname "$0")/.."

if [ -e "$target" ] && [ ! -e "$target/database.dump" ]; then
  echo "$target is not a backup. Nothing was replaced." >&2
  exit 1
fi
part="$target.part"
finish() {
  local result=$?
  rm -rf "$part"
  [ "$result" = 0 ] || echo "The backup failed. Nothing was saved to $target." >&2
}
trap finish EXIT
# Only what is handed on reads anything. `timeout` could not end a command that waits for a terminal.
exec < /dev/null
# Rather no backup than one that waits for ever and keeps every later one from starting.
docker() { timeout --kill-after=10 "${WELLSPACE_BACKUP_LIMIT:-1h}" docker "$@"; }
rm -rf "$part"
# For its owner only, and so is the folder around it if there is none yet.
(umask 077 && mkdir -p "$part")
mkdir -p "$part/files/originals" "$part/files/places" "$part/files/files"

# Size and time as well as the name, so that a changed file would be copied again.
list() {
  docker compose exec -T -w /data server find originals places files -type f -printf '%s %T@ %p\n' | LC_ALL=C sort
}

# The database first: a file that somebody adds meanwhile is then one too many, not one too few.
docker compose exec -T db pg_dump -U wellspace --format=custom wellspace > "$part/database.dump"
list > "$part/first.list"

before=$(find "$(dirname "$target")" -mindepth 2 -maxdepth 2 -name files.list ! -path '*.part/*' \
  -printf '%T@ %h\n' | sort -n | tail -n 1 | cut -d ' ' -f 2-)
mkdir "$part/none" && touch "$part/none/files.list"
if [ -n "$before" ]; then
  LC_ALL=C comm -12 "$before/files.list" "$part/first.list" | cut -d ' ' -f 3- \
    | (cd "$before/files" && xargs -r -d '\n' cp --archive --link --parents --target-directory "$part/files")
fi
LC_ALL=C comm -13 "${before:-$part/none}/files.list" "$part/first.list" | cut -d ' ' -f 3- > "$part/new.list"
# Docker sometimes does not pass on that the list has ended, most of all if it is empty. So `head` counts.
if [ -s "$part/new.list" ]; then
  docker compose exec -T -w /data server \
    sh -c 'head -n "$0" | tar --ignore-failed-read -cf - -T -' "$(wc -l < "$part/new.list")" \
    < "$part/new.list" | tar -C "$part/files" -xpf -
fi

# What people deleted. An older backup that is restored one day does not know it: see restore.sh.
docker compose exec -T caretaker python manage.py gone > "$part/gone.list"

# What was deleted meanwhile may be missing, and nothing else.
list | LC_ALL=C comm -12 "$part/first.list" - > "$part/files.list"
missing=$(cut -d ' ' -f 3- "$part/files.list" | (cd "$part/files" && xargs -r -d '\n' ls -d 2>&1 > /dev/null) || true)
if [ -n "$missing" ]; then
  printf 'The backup is not whole:\n%s\n' "$missing" >&2
  exit 1
fi

rm -rf "$part/none" "$part/first.list" "$part/new.list" "$target"
mv "$part" "$target"
echo "Saved $(du -sh "$target" | cut -f1) to $target"
