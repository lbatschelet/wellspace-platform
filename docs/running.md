# Running Wellspace on a server

You need one rented server with Docker, about 4 processors, 8 GB of memory and 80 GB of disk, and a domain
name that points to it. The memory is for the 3D imports: each may use up to 3 GB, and two can run at once.

## First start

1. Get the code, and create a file named `.env` beside `compose.yaml`:

       COMPOSE_FILE=compose.yaml:compose.production.yaml
       WELLSPACE_DOMAIN=wellspace.example.org
       WELLSPACE_SECRET_KEY=<output of: openssl rand -hex 32>
       WELLSPACE_DB_PASSWORD=<output of: openssl rand -hex 32>

   Keep a copy of this file in a password manager. Nobody else needs it, and it never goes into the repository.

2. Start everything: `docker compose up --build --detach`
3. Create the first account. It asks for a password:

       docker compose exec server python manage.py create_administrator you@example.org "Your name"

4. Open `https://<domain>/studio`. From here on, people are invited in the studio.

## Update

    scripts/backup.sh backups/before-update.tar
    git pull
    docker compose up --build --detach

Database changes run by themselves before the new version starts.

## Backups

`scripts/backup.sh <file>` copies accounts, surveys, answers and places into one file while everything keeps
running. Let the server do it every night, and copy the file to **another** place: a backup on the same server
is lost together with it. The file contains the answers, so it needs the same care as the answers themselves.

People may withdraw their answers. Delete backups after 30 days, so that withdrawn answers disappear there too.

`scripts/restore.sh <file>` puts a backup into a new, empty platform. After a restore, answers withdrawn since
that backup are back: look at the time of the backup, and delete them again if you know of any.

Both scripts are tested with every change: `checks/whole_platform.py` loses everything and brings it back.

## When something is wrong

| What | Where to look |
| --- | --- |
| Is everything running? | `docker compose ps` |
| What did the application say? | `docker compose logs server --tail 100` |
| An import is stuck | `docker compose logs worker-models worker-areas caretaker --tail 100` |
| Does a map source still deliver? | `docker compose run --rm worker-areas --check-source swisstopo` |
