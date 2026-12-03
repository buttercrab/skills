# Exit codes

Every command-line program in the repository exits with one of three codes: `install.sh`, each resource library's `scripts/catalog.py`, and `tools/validation/hermetic_run.sh`, `state_manifest.py` and `ambient_baseline.py`. The checkers kept inside the dated records under `docs/evaluations` and `docs/research` are records, not programs this table covers.

| Code | Outcome | Meaning |
| ---: | --- | --- |
| 0 | `passed` | The program ran, and everything it checked passed or everything it was asked to do succeeded. |
| 1 | `failed` | The program checked its input and found it failing or invalid, or the action it was asked to do was refused or failed. |
| 2 | `incomplete` | The program could not check: a usage error, a missing dependency, or input that is unreadable or unavailable. |

Each program's errors carry one of these outcomes, and its `main` exits with it. `tests/exit_codes.py` reads this table, and each program's tests assert outcomes by these names.

`hermetic_run.sh` reads the command it runs through this table and records the outcome name as the receipt's verdict, except that a run which changed watched state records `unsafe` and exits 1. A command exit code outside the table records `failed`.
