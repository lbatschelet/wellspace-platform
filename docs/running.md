# Running Wellspace on a server

You need one rented server with Docker, about 4 processors, 8 GB of memory and 80 GB of disk, and a domain
name that points to it. The memory is for the 3D imports: each may use up to 3 GB, and two can run at once.
For trying things out, 2 processors and 4 GB are enough if imports take turns: add `WELLSPACE_TAKE_TURNS=1` to `.env`.

## First start

1. Get the code, and create a file named `.env` beside `compose.yaml`:

       COMPOSE_FILE=compose.yaml:compose.production.yaml
       WELLSPACE_DOMAIN=wellspace.example.org
       WELLSPACE_SECRET_KEY=<output of: openssl rand -hex 32>
       WELLSPACE_DB_PASSWORD=<output of: openssl rand -hex 32>

   Keep a copy of this file in a password manager. Nobody else needs it, and it never goes into the repository.

2. Start everything: `docker compose up --build --detach`. Then write down which version runs, for the updates:

       mkdir -p state/public && git rev-parse HEAD > state/public/version

3. Create the first account. It asks for a password:

       docker compose exec server python manage.py create_administrator you@example.org "Your name"

4. Open `https://<domain>/studio`. From here on, people are invited in the studio.

## Update

    scripts/update.sh

It installs the newest version on `main` whose checks are all green: GitHub marks it with the branch `tested`.
Before that it makes a backup in `backups/`. If the new version does not come up, the one before runs again,
and the broken one is not tried a second time. After a failed download or an interruption, the next update
tries again.

Database changes run by themselves and stay, because going back there would lose the answers given since. So
the version before may fail too, if the new one changed the database. Then a backup is the way back.

`https://<domain>/version` says which version runs.

### A test server can update itself

Not for a running study: there, choose the moment yourself. With the code in `/opt/wellspace`:

    cp deploy/wellspace-update.* /etc/systemd/system/
    systemctl enable --now wellspace-update.timer

A private repository needs a key that can only read: make one on the server with `ssh-keygen`, and add its
public half on GitHub under Settings, Deploy keys, without write access. What happened is in
`journalctl -u wellspace-update`.

### A test server can keep the examples up to date

Not beside a real study. Invite an account in the studio that nobody else uses and that may create projects, and
name it in `.env`, for example `WELLSPACE_EXAMPLES_BY=examples@example.org`. After every start, it creates the
surveys in `examples/` if they are missing, and publishes them again if they changed. It deletes nothing.
A survey that somebody else changed in the studio stays as it is from then on.

### A door for looking after a test server

Never beside a real study. With a key, somebody can then read the state and the logs, start an update, and work in
the studio for an hour at a time with one account, all over HTTPS. There is no other command, and no way to read
the settings or passwords. `deploy/door.py` lists what is possible.

1. Invite an account in the studio for it, without administrator rights.
2. Make a key, and keep only its hash on the server. The key goes straight to where it is used, for example into
   the network secrets of a cloud environment, as `Authorization: Bearer <key>` for this server's address only:

       openssl rand -hex 32

       {"key_sha256": "<output of: printf %s "$KEY" | sha256sum>", "account": "helper@example.org"}

   The second part is the file `/etc/wellspace/door.json`, readable by root only.
3. Add `:compose.door.yaml` to `COMPOSE_FILE` in `.env`, then start it:

       cp deploy/wellspace-door.service /etc/systemd/system/
       systemctl enable --now wellspace-door && docker compose up --detach

Every use is in `journalctl -u wellspace-door`. To take the key back, delete `/etc/wellspace/door.json`.

## Backups

`scripts/backup.sh backups/<date>` copies accounts, surveys, answers, photos, recordings and places into a folder while everything
keeps running. Every folder is a whole backup. Still, a file that the backup before already has takes no space
again: both folders name the same file on the disk. The folders contain the answers, so they need the same care
as the answers themselves.

Let the server do it every night at 03:15. With the code in `/opt/wellspace`:

    cp deploy/wellspace-backup.* /etc/systemd/system/
    systemctl enable --now wellspace-backup.timer

It keeps each copy for 30 days, so that withdrawn answers disappear there too. What happened is in
`journalctl -u wellspace-backup`. Copy the folders to **another** place as well, since a backup on the same
server is lost together with it. `--hard-links` keeps files single there too:

    rsync --archive --hard-links --delete backups/ <other computer>:wellspace-backups/

A backup that fails says so and ends with an error, also if it does not get on for an hour. It leaves nothing
behind that looks like a backup. Look now and then whether the newest folder is from last night.

Photos and recordings that arrived in the last moments are missing in it: they are never copied before they were cleaned.

People may withdraw their answers. Delete backups you made or copied yourself after 30 days as well. Deleting
one folder never harms the others.

`scripts/restore.sh backups/<date>` puts a backup into a new, empty platform. Answers and projects
that people deleted after that backup are deleted again, if a newer backup lies beside it: every backup has a
list of what was deleted, `gone.list`, with random numbers only. So copy the whole folder `backups/` to the new
server, not just the backup you want. What was deleted after the newest backup is back. A backup that is a single `.tar` file is older, and needs the scripts of the version that made it.

Both scripts are tested with every change: `checks/whole_platform.py` loses everything and brings it back.

## When something is wrong

| What | Where to look |
| --- | --- |
| Is everything running? | `docker compose ps` |
| What did the application say? | `docker compose logs server --tail 100` |
| An import is stuck | `docker compose logs worker-models worker-areas caretaker --tail 100` |
| Photos or recordings stay “being prepared” | `docker compose logs files caretaker --tail 100` |
| Does a map source still deliver? | `docker compose run --rm worker-areas --check-source swisstopo` |
