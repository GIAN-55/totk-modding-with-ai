# eden-ai-env: isolated TOTK test environment

## What it is

`eden-ai-env` is a Python harness around a portable, isolated copy of the Eden emulator. It can boot TOTK, inject Switch input over UDP, capture the game window, read and write memory through the GDB stub, manipulate the game through controlled channels, run JSON test scenarios and collect evidence.

It exists so a mod can be tested in-game without touching the user's normal Eden installation, keyboard, mouse or real mod profile.

## What it is for

Use it to answer questions that file inspection cannot answer:

- Does the game boot with this mod?
- Does the mod merge correctly with the user's real TKMM loadout?
- Does the player reach gameplay?
- Did an input, teleport, stamina change or actor manipulation really happen?
- Does a byte patch apply and revert in the running game?
- Does the exact visual problem disappear in a close-up, unmasked capture?

The harness is a testing tool, not proof by itself. A correct file write or an ambiguous screenshot is not validation. Final claims require decisive in-game evidence.

## Current components

| File | Role |
|---|---|
| `rtroot.py` | resolves the runtime outside the repository |
| `envsetup.py` | applies mandatory pre-launch config patches |
| `bench_boot.py` | builds/refreshes the runtime and measures boot |
| `edenwin.py` | launches Eden and controls window/focus behavior |
| `win32util.py` | window enumeration and PrintWindow capture |
| `dsu_server.py` | local DSU/cemuhook UDP gamepad server |
| `input_config.py` | reusable isolated-config input mapping |
| `bootstrap.py` | reactive boot sequence from title to gameplay/map |
| `gdbutil.py` | persistent GDB stub client utilities |
| `oracle.py` | memory, actor and visual oracle library |
| `save_oracle.py` | save-file oracle for `progress.sav` |
| `manipulate.py` | memory-write manipulation helpers |
| `lotuskit.py` | lotuskit install/client integration |
| `lkcli.py` | small command-line lotuskit script client |
| `hotpatch.py` | apply/revert/verify byte patches in the running game |
| `scenario.py` | scenario step/assert interpreter |
| `run_scenarios.py` | boots once and runs scenario JSON files |
| `pipeline.py` | experimental one-boot mod test pipeline |
| `validate_input.py` | controlled input validation selftest |
| `gdb_selftest.py` | GDB stub read/write selftest |
| `validate_hotpatch.py` | hotpatch plumbing validation selftest |
| `scenarios/` | reusable smoke and cross-validation scenarios |

The final unified command interface is still being designed. Until then use these scripts directly instead of editing their implementation.

## Setup

Requirements:

1. Eden nightly build. Do not use Eden 0.2.0 stable for TOTK: that build crashes at boot on a save-system assert.
2. Python 3.10+ bootstrapped with `python tools/setup_repo_env.py` from the repository root. Activate the root `.venv` before running any Python command below.
3. A working user-side Eden install with the user's own keys, firmware, saves and game files. This repository does not provide game content.

Create `tools/eden-ai-env/local.json` locally. It is gitignored:

```json
{
  "eden_exe": "C:/path/to/Eden/eden.exe",
  "game": "C:/path/to/game.xci",
  "eden_home": "C:/Users/<user>/AppData/Roaming/eden"
}
```

The generated runtime intentionally lives outside the repository, normally under `%LOCALAPPDATA%/eden-ai-env/runtime`, because deep repository paths can exceed `MAX_PATH` and make Eden fail at boot. `rtroot.py` resolves it; `EDEN_TEST_RUNTIME` or `runtime_root` in `local.json` can override it.

Build or refresh the runtime with a boot benchmark:

```bash
cd tools/eden-ai-env
python bench_boot.py --profile optimized --runs 1 --keep-cache
```

`runtime/`, `results/` and `local.json` are local state and must never be committed.

## Isolation rules

These are hard rules:

1. Never launch an `eden.exe` that does not have a portable `user/` directory next to it.
2. Never write to the user's real `%APPDATA%/eden` config, nand, sdmc, load directory, saves or caches.
3. Inject input only through the local DSU server. Never use the user's mouse, keyboard or window focus.
4. Kill only the Eden process launched by the harness, by PID and path.
5. Apply config patches immediately before launch. Eden rewrites config on clean exit.
6. Do not treat manipulation and verification as the same channel. If lotuskit changes stamina, verify through GDB or save data, not through lotuskit itself.

## Mod loading truth

The canonical isolated mod deployment root is:

```text
<runtime>/load/0100F2C0115B6000/<mod-name>/
```

The current pipeline may additionally stage isolated backup copies under the portable `user/load` tree or portable `sdmc/atmosphere/contents` when a mod requires that layout. Those are still inside the test runtime. Historical conclusions about exactly which load paths Eden scans were inconsistent, so do not rely on assumptions: inspect the effective runtime state and the boot log, and never use the roaming user profile as a test target.

The user's real TKMM output is represented either by the isolated runtime state or by a controlled deployment produced through `tools/tkmm-ai-env/`. Use the TKMM mirror when compatibility with the real loadout matters.

## Common operations

### Measure or verify boot

```bash
python bench_boot.py --profile optimized --runs 1 --keep-cache
python bench_boot.py --summarize
```

Use `--clean-load` for controlled diagnostics without the merged TKMM load. Use `--reset-state` or `--refresh-state` only when you intentionally need a clean state rebuild.

### Boot to gameplay autonomously

```bash
python bootstrap.py --skip-map
```

Evidence goes to a timestamped directory under `results/`.

### Validate input injection

Run one control and one injection pass:

```bash
python validate_input.py --control
python validate_input.py --inject
```

The inject pass must produce a clear transition while the control pass does not. If both change or neither changes, the result is inconclusive.

### Run scenarios

```bash
python run_scenarios.py scenarios/smoke_movement.json scenarios/ui_states.json
python run_scenarios.py --lotuskit scenarios/lotuskit_crossval.json scenarios/teleport_crossval.json
```

A scenario JSON is a sequence of declarative steps: taps, holds, sticks, waits, captures, memory assertions, visual assertions, save assertions and optional lotuskit execution. Read `scenario.py` before writing new steps.

### Validate GDB memory access

```bash
python gdb_selftest.py
```

The selftest connects to the stub, continues boot, reads memory at the NSO base and performs a no-op write.

### Validate hotpatch plumbing

```bash
python validate_hotpatch.py
```

This validates byte apply/revert/verify plumbing. It is not by itself proof that a gameplay cheat has the intended design effect.

### Run the experimental mod pipeline

```bash
python pipeline.py path/to/pipeline_spec.json
```

The pipeline deploys a mod into the isolated runtime, boots, runs scenarios, optionally applies hotpatch experiments and writes `results.json` plus `report.md`. The orchestrator exists, but do not claim end-to-end mod success unless the evidence for the specific mod is decisive.

## Memory and GDB rules

- Eden's GDB stub listens on port 6543 when enabled.
- The guest can suspend multiple times during boot. Use the re-continue guard implemented by the oracle/harness.
- Never casually disconnect a GDB client socket. In affected Eden builds the stub can stop and freeze the game. Prefer one persistent connection for a session.
- Do not scan memory during early boot.
- Disable the stub when the memory session is done.
- Community cheat offsets for TOTK are memory offsets relative to the NSO text base in the cases validated here. Verify bytes before interpreting results.

## Input rules

- DSU stick neutral is 128, not 0.
- Stick values are 0-255. `lstick` moves Link; `rstick` moves the camera. Camera motion can fake visual evidence of movement.
- Validate locomotion with two independent channels, normally visual capture plus memory position.
- After reaching gameplay from a spawn intro, wait for input unlock/settle before measuring movement.
- A zombie Python process can keep UDP port 26760 open. The DSU guard in `dsu_server.py` is mandatory; do not bypass it.

## Capture and window rules

- `PrintWindow(PW_RENDERFULLCONTENT)` is the correct capture path.
- It does not work while the game window is minimized.
- Visual mode means a small restored window, normally out of the user's way.
- Do not move, resize, minimize or close the harness window during a test.
- Highlight glow, motion blur, distance and occlusion can invalidate visual evidence. Use close-up captures of the exact feature being validated.

## lotuskit rules

lotuskit is a manipulation and preparation plane, not an independent truth oracle. It can execute AngelScript inside the game through websocket after being installed into the isolated runtime.

Important constraints:

- lotuskit and TKMM collide at boot when both are active. Disable TKMM for lotuskit sessions or do not use lotuskit in TKMM compatibility runs.
- Network-blocking settings such as airplane mode break the websocket. `envsetup.py` must patch the isolated network config before launch.
- Never copy lotuskit into the user's roaming Eden installation.
- If lotuskit changes game state, verify the effect through memory, save or visual evidence from a separate channel.

## Hotpatch rules

`hotpatch.py` supports byte patch apply/revert/verify in the running game. Cheat offsets must be verified against original bytes before interpretation. A byte write changing in memory proves plumbing, not gameplay behavior. Functional proof requires a scenario that exercises the affected code path.

## Evidence standards

Report status honestly as proven, probable, untested or failed.

Minimum standards:

- Visual claims require close-up, correctly framed captures in equivalent conditions.
- Vanilla/patched comparisons must use the same scene, camera conditions and state as closely as possible.
- Do not upgrade ambiguous evidence to confirmed because a test finished.
- If the mod is meant to work with the user's real mod list, validate against the merged loadout represented by `tkmm-ai-env` or an equivalent isolated deployment.

## Use, for the human

While the AI is running tests:

- Do not move, resize, minimize or close the test Eden window.
- Do not close the terminal running the test.
- You can use other applications normally. Input injection does not steal your keyboard or mouse.
- If the window placement is annoying, tell the AI so it can reposition it.

## Credits

- Eden emulator by the Eden team: https://eden-emu.dev
- cemuhook/DSU protocol by rajkosto
- totk-lotuskit by its upstream authors
- harness code developed within this repository
