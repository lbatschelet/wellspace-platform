# Working on Wellspace

The code has to stay understandable for one person with little time. These rules serve that. A machine
enforces every rule it can; the last column says which check does.

## Structure

| Rule                                                                                                                                                                                                                                | Checked by                                |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------- |
| The server is one application made of modules. A module may use only modules below it: `web` → `export` → `answers` → `surveys` → `places` → `wording` → `files` → `projects` → `accounts` → `reports` → `questiontypes` → `common` | import-linter                             |
| A module is used through its `contract.py` and nothing else, not even for types. That holds for its tables (`models.py`) above all. Only `common` is open to all, and `config` puts `web` together                                  | `tests/test_module_contracts.py`          |
| What a module offers to others stands in `contracts/modules.yaml`, with its promises                                                                                                                                                | `tests/test_module_contracts.py`          |
| `web` holds no business rules. It checks who is asking, calls a service and shapes the reply                                                                                                                                        | review                                    |
| A question type is one file in `server/src/wellspace/questiontypes/` and one folder in `web/packages/questions/`. Adding one changes no other module                                                                                | `tests/test_new_question_type.py`, eslint |
| The two web apps never import each other. Packages never import apps                                                                                                                                                                | eslint                                    |
| Texts that participants read stand in the database. `wording/start.json` only holds what a new platform begins with. The survey app itself knows just what it says when it cannot reach the server                                  | test                                      |
| The studio's English texts stand in the code as `t('…')`. German is in `words/`, beside the code, also for every problem the server reports                                                                                         | compiler, test                            |
| Every table with content of a project is locked in the database, see [decision 5](docs/decisions/0005-two-locks-between-projects.md)                                                                                                | test                                      |
| The web apps talk to the server only through `web/packages/api`, generated from `contracts/openapi.json`                                                                                                                            | test, CI                                  |
| The worker cannot reach answers or accounts                                                                                                                                                                                         | import-linter, test                       |

## Code

| Rule                                                                                       | Checked by                       |
| ------------------------------------------------------------------------------------------ | -------------------------------- |
| Python is fully typed; TypeScript is strict, without `any`                                 | mypy, tsc, eslint                |
| One style, applied automatically                                                           | ruff, prettier                   |
| Functions stay small: complexity at most 8, at most 90 lines. Files have at most 300 lines | ruff, eslint, `checks/limits.py` |
| A warning is switched off only with a reason behind it, and their number only falls        | `checks/limits.py`               |
| Names say what a thing is. A comment explains why, never what                              | review                           |
| No two files need each other, not even for types                                           | import-linter, madge             |
| No unused files, exports, types or packages in the web part                                | knip                             |
| No unused functions, classes or constants in Python. What only tests use counts as unused  | `checks/unused.py`               |
| No copied blocks of six lines or more within a part                                        | jscpd                            |
| No commented-out code, no "just in case" options                                           | review                           |
| A new dependency needs a reason in the pull request and a maintained project               | review                           |
| Its licence fits AGPL-3.0                                                                  | `checks/licences.py`             |

## Tests

| Rule                                                                                                                                      | Checked by                                                     |
| ----------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| Every promise in `contracts/promises.yaml` has a test that names it, or is listed there as open                                           | `tests/test_promises.py`                                       |
| Every promise has a deliberate break in `contracts/breaks.yaml`, and its tests notice it                                                  | `make breaks`, CI: all that a change can reach, before merging |
| Tests notice small faults that a program puts into changed lines. Harmless ones stand in `contracts/harmless.yaml` with the reason        | `make faults`, CI                                              |
| Tests come first: where code and tests change together, a changed test of each commit fails on the old code                               | `make pull-request`, CI                                        |
| Tests use a real PostgreSQL, not a stand-in                                                                                               | CI                                                             |
| Whole surveys, and one journey through the studio, also run in Safari's engine                                                            | `make journeys`, CI                                            |
| Tests run every line and branch. New files start complete. What old files lack stands in `checks/known.json`, and those numbers only fall | `checks/limits.py`                                             |
| Tests never use the internet: every connection to another computer is refused                                                             | pytest-socket, `web/tests/offline.ts`, the browser's settings  |

In Python a promise is named with `@pytest.mark.promise("A7")`, in TypeScript by putting `[A7]` in the
test's name.

## Speed

| Limit                                                                                                | Checked by       |
| ---------------------------------------------------------------------------------------------------- | ---------------- |
| Survey app: at most 0.4 MB of code, compressed, with the 3D view but without the place               | CI               |
| Saving an answer: at most 0.3 s for 95 of 100 answers, with 200 people at once                       | `make speed`, CI |
| A page of the studio or survey asks the database a fixed number of times, however much data there is | tests            |

## Changing data

- Published surveys, finished places and saved answers never change. The database refuses it too.
- A database change is a migration that works while the previous version still runs: add first, remove
  once no release uses it any more. `make pull-request` runs old tests on the changed database: those of `main`,
  of the newest release and of the newest full release. After a failed update, that version runs there again.

## Pull requests

- One topic per commit. A pull request goes onto `main` with all checks green, and may hold several commits.
  `make pull-request` checks the next four points.
- At most 400 changed lines per commit, without tests and generated files.
- Tests come first in each commit: at least one of the changed tests fails on the code before it.
- Rules, limits and contracts change in a commit of their own, never together with code. The pull request
  carries the notice "This changes the rules".
- The numbers in `checks/known.json` only fall. `make record` writes down what became better.
- Say what changes for a person using Wellspace, and how you tested it.
- A decision that is hard to reverse gets a short record in `docs/decisions/`.
