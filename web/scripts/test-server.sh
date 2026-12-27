#!/usr/bin/env bash
# Starts the whole application with an empty database and the example survey, for tests/journeys.
set -euo pipefail
cd "$(dirname "$0")/../../server"

export WELLSPACE_DEBUG=1 WELLSPACE_PUBLIC_URL=http://localhost:4200 WELLSPACE_DB_NAME=wellspace_journeys
WELLSPACE_DATA=$(mktemp -d)
export WELLSPACE_DATA
export PGHOST=${WELLSPACE_DB_HOST:-localhost} PGUSER=wellspace PGPASSWORD=wellspace

psql -q postgres -c "DROP DATABASE IF EXISTS $WELLSPACE_DB_NAME" -c "CREATE DATABASE $WELLSPACE_DB_NAME"
uv run manage.py migrate -v0
# Its last line lets the first person in. tests/journeys/first-passkey.spec.ts uses it.
mkdir -p ../web/tests/journeys/test-results
uv run manage.py demo | tail -n 1 >../web/tests/journeys/test-results/link
exec uv run gunicorn wellspace.config.wsgi --bind 127.0.0.1:4200
