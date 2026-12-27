#!/usr/bin/env bash
# Installs the release that WELLSPACE_UPDATES in .env asks for, and goes back to the version before if it does
# not come up.
#   scripts/update.sh
# Only releases on the branch `tested` count: GitHub moves it to a version on `main` once all its checks are
# green. They must be on `main` too, which nobody can change without these checks. The version that runs is the one in state/public/version, not the one checked out: an update may have
# been interrupted.
# The database is never set back, because that would lose the answers given since.
set -euo pipefail

VERSION=state/public/version
REFUSED=state/refused

# Without the lock: a build that outlives a killed update would hold it, and block every update after.
docker() { command docker "$@" 9>&-; }

names() { docker compose config --images | grep '^wellspace-' | sed 's/:.*//' | sort -u; }

confirm() {
  mkdir -p "$(dirname "$VERSION")"
  git rev-parse "$1" > "$VERSION"
}

# The tag of the release that this server should run. Nothing if there is none yet.
wanted() {
  local follows repository releases
  follows=$(sed -n 's/^WELLSPACE_UPDATES=//p' .env | tail -n 1)
  repository=$(git config remote.origin.url | sed -E 's#^.*github\.com[:/]##; s#\.git$##')
  releases=$(curl --fail --silent --show-error --max-time 60 \
    "https://api.github.com/repos/$repository/releases?per_page=100") || return 1
  python3 -I scripts/choose_release.py "$follows" <<< "$releases"
}

on() { git merge-base --is-ancestor "$new" "origin/$1"; }

# Keeps the images of the version that runs. Those kept before an interrupted update stay as they are.
keep() {
  local name
  for name in $(names); do
    docker image inspect "$name:$1" > /dev/null 2>&1 || docker tag "$name" "$name:$1"
  done
}

# Images of others, before anything stops: without them, nothing is replaced.
fetch() {
  local name
  for name in $(docker compose config --images | grep -v '^wellspace-' | sort -u); do
    docker image inspect "$name" > /dev/null 2>&1 || docker pull --quiet "$name" > /dev/null || return 1
  done
}

# Starts the images that are there. $1 is the version from before, to see what changed.
start() {
  docker compose up --detach --no-build --remove-orphans || return 1
  # Not `grep -q`: it stops listening early, docker then ends with an error, and `pipefail` makes that a no.
  # A running proxy keeps the old Caddyfile, because git puts a new file in its place.
  if ! git diff --quiet "$1" HEAD -- Caddyfile && docker compose config --services | grep -x proxy > /dev/null; then
    docker compose up --detach --no-build --no-deps --force-recreate proxy || return 1
  fi
  local end=$((SECONDS + ${WELLSPACE_PATIENCE_S:-120}))
  while [ "$SECONDS" -lt "$end" ]; do
    if well; then sleep 10 && well && return; fi
    sleep 2
  done
  return 1
}

well() {
  local expected running
  expected=$(docker compose config --services | grep -vx migrate | sort)
  running=$(docker compose ps --services --status running | grep -vx migrate | sort)
  [ "$expected" = "$running" ] && docker compose ps server | grep '(healthy)' > /dev/null
}

go_back() {
  local name
  git checkout --quiet --detach "$1"
  for name in $(names); do docker tag "$name:$1" "$name"; done
  start "$2" || { echo "The version before does not come up either." >&2; exit 2; }
  echo "Back on $1"
  exit 1
}

main() {
  cd "$(dirname "$0")/.."
  mkdir -p state
  # Already shut before the first backup is in it.
  mkdir -p -m 700 backups
  exec 9> state/lock
  flock --nonblock 9 || { echo "Another update is running."; exit 0; }
  [ -s "$VERSION" ] || confirm HEAD

  local tag new old name
  tag=$(wanted)
  if [ -z "$tag" ]; then exit 0; fi
  # Without a plus before the tag: git then refuses one that was moved to another version later.
  git fetch --quiet origin "+refs/heads/main:refs/remotes/origin/main" \
    "+refs/heads/tested:refs/remotes/origin/tested" "refs/tags/$tag:refs/tags/$tag"
  new=$(git rev-parse "$tag^{commit}") old=$(cat "$VERSION")
  if ! on tested || ! on main; then
    echo "$tag has not passed all checks on main. Nothing was installed." >&2
    exit 1
  fi
  if git merge-base --is-ancestor "$new" "$old" || [ "$new" = "$(cat "$REFUSED" 2> /dev/null)" ]; then exit 0; fi

  echo "Updating from $old to $tag ($new)"
  find backups -maxdepth 1 -name 'before-*' -mtime +7 -exec rm -rf {} +
  scripts/backup.sh "backups/before-${new:0:12}"
  keep "$old"
  # Every image is built once: several services share one, and building it twice at a time fails.
  if ! { git checkout --quiet --detach "$new" && docker compose build server worker-models && fetch; }; then
    echo "$tag could not be built. The next update tries again." >&2
    go_back "$old" "$new"
  fi
  if ! start "$old"; then
    echo "$tag does not come up." >&2
    docker compose logs --tail 40 server migrate caretaker >&2 || true
    echo "$new" > "$REFUSED"
    go_back "$old" "$new"
  fi
  confirm "$new"
  for name in $(names); do docker rmi "$name:$old" > /dev/null; done
  docker image prune --force > /dev/null
  echo "Updated to $tag"
}

# In a function, because the update replaces this very file.
main "$@"
exit
