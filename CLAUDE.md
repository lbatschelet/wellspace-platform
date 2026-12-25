# Wellspace platform

Read and follow [CONTRIBUTING.md](CONTRIBUTING.md) before changing code.

- The live studies run from `lbatschelet/wellspace`. Never change that repository for work on this one.
- `contracts/`, root configuration and the API are shared. If your task is limited to a folder, stay in it.
- Every change to behaviour comes with a test. Tests that prove a promise carry its ID.
- Never weaken a check, skip a test or add an ignore to get to green.
- Map data comes only from swisstopo, cities or cantons.
- Checks: `make check`.
