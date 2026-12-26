#!/usr/bin/env bash
# Installs the newest tested version, and goes back to the one before if it does not come up.
#   scripts/update.sh
# The branch `tested` is moved by GitHub once every check of a version on `main` is green. The server only
# reads it. The database is never set back: a migration has to work with the version before it, and going
# back would lose the answers given since.
set -euo pipefail

ours() { docker compose config --images | grep '^wellspace-' | sort -u; }

# Every image is built once: several services share one, and building it twice at a time fails.
# $1 is the version that ran until now.
start() {
  docker compose up --detach --no-build --remove-orphans || return 1
  # A running proxy keeps the old Caddyfile, because git puts a new file in its place.
  if ! git diff --quiet "$1" HEAD -- Caddyfile && docker compose config --services | grep -qx proxy; then
    docker compose up --detach --no-build --no-deps --force-recreate proxy || return 1
  fi
  local end=$((SECONDS + 120))
  while [ $SECONDS -lt $end ]; do
    if well; then sleep 10 && well && return; fi
    sleep 2
  done
  return 1
}

well() {
  local expected running
  expected=$(docker compose config --services | grep -vx migrate | sort)
  running=$(docker compose ps --services --status running | grep -vx migrate | sort)
  [ "$expected" = "$running" ] && docker compose ps server | grep -q '(healthy)'
}

say() {
  mkdir -p state/public
  printf '%s\n' "$(git rev-parse HEAD)" > state/public/version
  echo "$1"
}

install() {
  git checkout --quiet --detach "$1" && docker compose build server worker-models && start "$2"
}

main() {
  cd "$(dirname "$0")/.."
  mkdir -p state backups
  exec 9> state/lock
  flock --nonblock 9 || { echo "Another update is running."; exit 0; }

  git fetch --quiet origin tested
  local new old image
  new=$(git rev-parse FETCH_HEAD) old=$(git rev-parse HEAD)
  if [ "$new" = "$old" ] || [ "$new" = "$(cat state/refused 2>/dev/null)" ]; then exit 0; fi

  echo "Updating from $old to $new"
  find backups -name 'before-*.tar' -mtime +7 -delete
  scripts/backup.sh "backups/before-${new:0:12}.tar"
  for image in $(ours); do docker tag "$image" "${image%%:*}:previous"; done
  if install "$new" "$old"; then
    docker image prune --force > /dev/null
    say "Updated to $new"
    exit 0
  fi

  echo "$new does not come up. Going back to $old." >&2
  docker compose logs --tail 40 server migrate caretaker >&2 || true
  echo "$new" > state/refused
  git checkout --quiet --force --detach "$old"
  for image in $(ours); do docker tag "${image%%:*}:previous" "$image"; done
  start "$new" || { echo "The version before does not come up either." >&2; exit 2; }
  say "Back on $old"
  exit 1
}

# In a function, because the update replaces this very file.
main "$@"
