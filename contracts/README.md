# Contracts

| File                                        | Between                                                                                                   |
| ------------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| `promises.yaml`                             | Everyone. The list of promises, each with an ID that tests name                                           |
| `modules.yaml`                              | Modules of the same part: what each offers, and its promises                                              |
| `breaks.yaml`                               | Ways to break each promise on purpose. `make breaks` makes them in a copy and expects the tests to notice |
| `harmless.yaml`                             | Faults that `make faults` thinks up and nobody could ever notice, each with the reason                    |
| `openapi.json`                              | Server and web apps. Written by `make api`, never by hand                                                 |
| `place.schema.json`                         | Worker, server and 3D view: what a finished place looks like                                              |
| `job.schema.json`, `job-result.schema.json` | Server and worker                                                                                         |

## How a job travels

1. The server writes `jobs/<id>/job.json` and, for an own model, the upload to `jobs/<id>/input/`.
2. The worker writes its files to `jobs/<id>/output/` and, last of all, `jobs/<id>/result.json`.
3. The server checks the result and the files, and only then makes the place available.

The shared folder is the only thing both can reach. The worker has no database and no password.
Writing `result.json` last, under a temporary name and then renamed, means a result is never half there.
