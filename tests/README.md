# tests/

Automated integrity checks and executable validation templates.

## Commands

```bash
python tests/doctor.py
python tests/run.py --list
python tests/run.py --suite unit
python tests/run.py --suite system
python tests/run.py --suite harness
```

`doctor` is read-only and checks required setup. `unit` covers local logic.
`system` checks integrations when the required local services exist.
`harness` contains Eden scenarios and can launch emulator processes; run it
only when the isolated Eden setup is configured.

Missing optional services should produce `inconclusive`, not silent success.
Inspect `tests/results/<run-id>/` for stdout, stderr and evidence artifacts.

Run output is bounded automatically: the runner keeps only the 10 most
recent run directories and deletes older ones after each run. Use
`--keep-results N` to change the limit, for example when debugging a
failure that needs more history.

## Layout

- `system/`: repository and tool integration checks.
- `harness/`: reusable Eden scenarios and oracle helpers.
- `unit/`: fast logic and policy tests.
- `fixtures/`: small reusable input fixtures.
- `templates/`: copyable input templates for new checks or mod briefs.
- `results/`: ignored local output, automatically pruned to the newest runs.

## Writing new cases

Copy `templates/case.template.json` into the appropriate `cases/` directory
and edit the command, timeout and expected output. Use `{VENV_PYTHON}` for
repository Python and `{RUN_DIR}` for run-local artifacts. Do not write test
output outside `tests/results/`.
