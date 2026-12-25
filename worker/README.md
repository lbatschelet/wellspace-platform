# 3D worker

Turns an uploaded model or an area of an official map into a finished place.
It follows contracts C, D and E in `contracts/promises.yaml` and the schemas beside it.

    uv run wellspace-worker ../data/jobs                  # does what is waiting, and keeps looking
    uv run wellspace-worker ../data/jobs --once           # stops when nothing is waiting
    uv run wellspace-worker --check-source swisstopo      # compares a map source with known points

## From a job to a place

| Step | File |
| --- | --- |
| Look after the shared folder; every job ends with a `result.json` | `jobs.py` |
| Do one job in a process of its own, with limits for memory and time | `one_job.py` |
| Own model: read the GLB, put it at its real position | `model.py`, `glb_read.py`, `fit.py` |
| Map area: load, cut, and convert to Swiss coordinates | `area/` |
| Reduce, split into pieces, write | `simplify.py`, `place_write.py`, `glb_write.py` |

Everything in between is a `Scene` (`scene.py`): triangles in metres, x east, y north, z up.

## Good to know

- **Accuracy.** Reducing may move a surface by at most 2 cm, and rounding by less than 1 cm. The coarse view
  that comes first is less exact.
- **Size.** Above 10 MB the result carries a warning, above 30 MB the job is refused.
- **Uploads.** The process that opens an upload cannot open connections. In production its container should
  have no network at all.
- **Adding a map source:** `src/wellspace_worker/sources/ADDING_A_SOURCE.md`.
