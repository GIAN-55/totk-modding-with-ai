# eden-ai-env: isolated TOTK test harness

## Status

Experimental core infrastructure under repair. This harness can boot an
isolated Eden runtime, inject input, capture the window, read memory through
the GDB stub and execute JSON scenarios. It is not yet a trustworthy mod
validation system.

Do not use boot success, screenshots or brightness alone as proof that a
mod works.

## Active entrypoint

Use only `edenctl.py` when Eden work is explicitly required:

```bash
python tools/eden-ai-env/edenctl.py doctor
python tools/eden-ai-env/edenctl.py list
python tools/eden-ai-env/edenctl.py run tests/harness/scenarios/smoke_movement.json
python tools/eden-ai-env/edenctl.py status <run_id>
python tools/eden-ai-env/edenctl.py stop <run_id>
python tools/eden-ai-env/edenctl.py clean
```

`edenctl` stores run state under `tests/results/edenctl/<run_id>/`, which is
ignored ephemeral evidence. Inspect `manifest.json`, `state.json`, logs and
scenario result files before interpreting a verdict.

## Internal modules

These files are libraries or implementation details, not separate active
entrypoints:

- `bench_boot.py`: runtime preparation helpers used by `edenctl`;
- `bootstrap.py`: boot sequence and capture-analysis implementation used
  by `edenctl` and the visual oracle;
- `edenwin.py`, `win32util.py`: process/window control and capture;
- `dsu_server.py`, `input_config.py`: UDP gamepad input;
- `gdbutil.py`, `oracle.py`, `save_oracle.py`: memory and save primitives;
- `scenario.py`: declarative scenario interpreter;
- `envsetup.py`, `rtroot.py`: runtime configuration and location logic.

Do not run these directly unless you are repairing the harness itself.

## Deferred advanced modules

`hotpatch.py`, `lotuskit.py`, `lkcli.py` and `manipulate.py` are advanced
runtime-manipulation pieces. They are not part of the minimum active flow
and must not be used as proof that user-facing mod tooling works.

## Archived legacy entrypoints

The old `pipeline.py`, `run_scenarios.py`, `validate_input.py`,
`gdb_selftest.py` and `validate_hotpatch.py` entrypoints were removed from
the active surface. Do not restore or imitate them. New validation belongs
in reusable `tests/` cases or in the repaired `edenctl` path.

## Installation and local setup

Install a recent Eden nightly separately and run it once normally so its
configuration exists. Keys, firmware and the game image must come from your
own console and are never redistributed by this repository.

Then configure the isolated test runtime from the repository root:

```bash
python tools/eden-ai-env/setup_eden_ai_env.py   --eden-exe "C:/path/to/Eden/eden.exe"   --game "C:/path/to/TOTK.nsp"   --eden-home "%APPDATA%/eden"
```

The script validates the paths, creates the portable runtime skeleton,
copies `eden.exe` and runtime DLLs, and writes the ignored machine-local
`local.json`. The default runtime is `%LOCALAPPDATA%/eden-ai-env/runtime`;
override it with `--runtime` or `EDEN_TEST_RUNTIME`. Use `--print-only` to
validate without writing.

The first real run clones required state from the configured Eden home into
the isolated runtime. The source profile is treated as read-only. Never use
the user's real Eden profile or real save data as mutable test state.

## Evidence rules

- `passed` means only what the scenario actually measured.
- Memory evidence is useful only for known addresses/state.
- Visual evidence is insufficient alone for mod verdicts.
- Save evidence is blocked until deterministic isolated save creation is
  validated.
- File deployment evidence is not in-game effect evidence.
