# Wellspace platform

Wellspace lets researchers and students build geolocated surveys inside a 3D model or a piece of an
official 3D map, without writing code. It will run at wellspace.ch, and anyone may host it themselves.

This repository is the new platform. The studies running today live in
[lbatschelet/wellspace](https://github.com/lbatschelet/wellspace) and are not touched from here.

## Parts

| Folder | What it is |
| --- | --- |
| `server/` | The application: accounts, projects, places, surveys, answers, download (Python, Django) |
| `worker/` | Turns uploaded models and official map areas into finished places (Python) |
| `web/apps/survey` | What participants open on their phone (TypeScript, React) |
| `web/apps/studio` | Where project owners build and run surveys (TypeScript, React) |
| `web/packages/viewer` | The 3D view, used by both |
| `web/packages/design` | Colours, type and controls, used by both |
| `web/packages/questions` | One folder per question type: participant view and editor |
| `web/packages/words` | The language of the studio |
| `web/packages/api` | Generated from the server's description of itself; never edited by hand |
| `contracts/` | What the parts promise each other |
| `checks/` | Checks of the whole, running platform: speed, start, backup and restore |

## Start it on your computer

You need Docker.

    docker compose up --build

Create your account, which asks for a password, and open http://localhost:8080/studio:

    docker compose exec server python manage.py create_administrator you@example.org "Your name"

`make help` lists the commands for working on the code.

## Read next

- [CONTRIBUTING.md](CONTRIBUTING.md): the rules, and the checks that enforce them
- [contracts/promises.yaml](contracts/promises.yaml): every promise, each linked to its tests
- [docs/running.md](docs/running.md): how to run it on a server, with backups
- [docs/decisions](docs/decisions): why things are the way they are
