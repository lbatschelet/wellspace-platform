# Running Wellspace on a server

You need one rented server with Docker, git and Python, about 4 processors, 8 GB of memory and 80 GB of disk, and a domain
name that points to it. The memory is for the 3D imports: each may use up to 3 GB, and two can run at once.
For trying things out, 2 processors and 4 GB are enough if imports take turns: add `WELLSPACE_TAKE_TURNS=1` to `.env`.

## First start

1. Get the code of the [newest release](https://github.com/lbatschelet/wellspace-platform/releases) with
   `git clone` and `git checkout <version>`, and create a file named `.env` beside `compose.yaml`:

       COMPOSE_FILE=compose.yaml:compose.production.yaml
       WELLSPACE_DOMAIN=wellspace.example.org
       WELLSPACE_SECRET_KEY=<output of: openssl rand -hex 32>
       WELLSPACE_DB_PASSWORD=<output of: openssl rand -hex 32>
       WELLSPACE_UPDATES=<which releases to install, see below>

   Only its owner may read it: `chmod 600 .env`.
   Keep a copy of this file in a password manager. Nobody else needs it, and it never goes into the repository.

2. Start everything: `docker compose up --build --detach`. Then write down which version runs, for the updates:

       mkdir -p state/public && git rev-parse HEAD > state/public/version

3. Create the first account. It prints a link that works once and for one day:

       docker compose exec server python manage.py create_administrator you@example.org "Your name"

4. Open the link on your own device and create a passkey. From here on, people are invited in the studio.
   Then choose your name at the top and add a second passkey on another device.

## Who gets in

People sign in with a passkey: their device or password manager keeps it and asks for a face, a finger or a code.
There are no passwords. [Why](decisions/0006-passkeys-only.md).

- **Somebody lost their passkey:** an administrator opens “See all accounts” in the studio and makes a new link.
  Whoever has it gets into the account, so be sure who asks. Once it is used, the passkeys from before are gone and the
  account is signed out everywhere else.
- **Nobody can sign in any more:** the command of step 3 prints a new link for an account that exists, too.
- **Somebody should not get in any more:** “Switch off” in the same list. It works at once.
- **The domain changes:** passkeys belong to the domain, so all of them stop working. Everybody needs a new link then.

## Updates

A server installs only releases that are published on GitHub. Merging alone changes no server. `WELLSPACE_UPDATES`
in `.env` says which releases it takes:

| Value                 | The server installs                   | Meant for                             |
| --------------------- | ------------------------------------- | ------------------------------------- |
| `pre-releases`        | every new release, also a pre-release | the test server                       |
| `releases`            | every new full release                | servers without a running study       |
| `v0.4.0` (an example) | this version, and then no other       | **every server with a running study** |

So before a study starts, set the version that you tried out. Nothing you publish reaches its participants then.
To move on, for example because of a security problem, put the new version there at a quiet hour: the platform is
away for a moment while it starts again. Going back to an older version is not possible.

Every server looks for its release every five minutes. With the code in `/opt/wellspace`:

    cp deploy/wellspace-update.* /etc/systemd/system/
    systemctl enable --now wellspace-update.timer

`scripts/update.sh` does the same right away. What happened is in `journalctl -u wellspace-update`, and
`https://<domain>/version` says which version runs.

Before an update it makes a backup in `backups/`. If the new version does not come up, the one before runs again,
and the broken one is not tried a second time. After a failed download or an interruption, the next update
tries again.

Database changes run by themselves and stay, because going back there would lose the answers given since. So
the version before may fail too, if the new one changed the database. Then a backup is the way back.
Whether the version before works with the changed database is checked for the newest release and the newest full one.
So a server that is behind more than one full release is best brought up one full release at a time.

### Publishing a version

This works in the browser of a phone too.

1. Open [a new pre-release](https://github.com/lbatschelet/wellspace-platform/releases/new?target=tested&prerelease=1).
   The link chooses `tested`, the newest version on `main` whose checks are all green. Enter the next number as a
   new tag, such as `v0.4.0`, let GitHub write the notes, and publish. The test server installs it.
2. Try it there.
3. Open the same release again, choose “Edit”, take away “Set as a pre-release” and save. It is now a full release:
   the very same version that you tried.

Numbers start with `0.` until the first real study. The middle one rises with new features, the last one with
corrections only. A server refuses a version that did not pass all checks, and a tag that was moved to another version.

The database, the web server and what our own programs are built on are named by exact version in `compose.yaml`,
`compose.production.yaml` and `Dockerfile`. Once a month Dependabot proposes newer ones as a pull request. So they
reach a server only with a release, after they were tried. If one of them has a known security hole, do not wait for
the end of the month.

### A test server can keep the examples up to date

Not beside a real study. Invite an account in the studio that nobody else uses and that may create projects, and
name it in `.env`, for example `WELLSPACE_EXAMPLES_BY=examples@example.org`. After every start, it creates the
surveys in `examples/` if they are missing, and publishes them again if they changed. It deletes nothing.
A survey that somebody else changed in the studio stays as it is from then on.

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

| What                                       | Where to look                                                         |
| ------------------------------------------ | --------------------------------------------------------------------- |
| Is everything running?                     | `docker compose ps`                                                   |
| What did the application say?              | `docker compose logs server --tail 100`                               |
| An import is stuck                         | `docker compose logs worker-models worker-areas caretaker --tail 100` |
| Photos or recordings stay “being prepared” | `docker compose logs files caretaker --tail 100`                      |
| Does a map source still deliver?           | `docker compose run --rm worker-areas --check-source swisstopo`       |
