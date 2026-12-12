# eden-test — isolated portable runtime and boot benchmark (M0)

`bench_boot.py` launches TOTK in a portable Eden installation built inside
this repository. It is used to measure configuration changes and, later,
to run automated modding-environment tests without touching the user's real
Eden installation.

M0 status: working harness; baseline/optimized measured with a consistent
log endpoint. The measurement is comparative, not a universal performance
promise: it depends on hardware, the mod merge, thermals, antivirus and
system load.

## What it does exactly

- Copies `eden.exe` to `tools/eden-test/runtime/` (gitignored).
- Enables Eden portable mode by creating `runtime/user/` next to the exe.
- Copies keys and initial caches from `%APPDATA%/eden` into the runtime.
- Clones `nand/` and `sdmc/` once into `runtime/state-template/`, then into
  the isolated runtime. This includes the installed update and test saves,
  but stays out of git and is never written back to the real profile.
- Copies `qt-config.ini` and the per-game override `0100F2C0115B6000.ini`.
- Rewrites the portable copy's `nand`, `sdmc` and `tas` paths so they point
  inside the repository.
- Keeps `load/` pointing at the real TKMM merge to measure the user's real
  boot. That directory is treated as read-only input; it is not re-merged
  or modified.
- Keeps `dump/` pointing at the real dump, also as read-only input.
- Launches Eden with `-g <game>`, waits for a log milestone and terminates
  the process in a controlled way.
- Saves raw logs and a JSONL result file under `tools/eden-test/results/`
  (gitignored; may contain personal paths).

The real Eden installation, real config, real nand/sdmc and TKMM profiles
are not edited by this harness.

## Requirements

- Windows, Python 3.10+ on PATH.
- A working Qt Eden (`eden.exe`; not `eden-cli.exe`, which died during
  Vulkan initialization on this machine).
- A real Eden installation capable of booting the game manually.
- `tools/eden-test/local.json` (gitignored):

```json
{
  "eden_exe": "C:/path/to/Eden/eden.exe",
  "game": "C:/path/to/game.xci",
  "eden_home": "C:/Users/<you>/AppData/Roaming/eden"
}
```

You can also pass `--eden-exe`, `--game` and `--eden-home` on the CLI.

## Usage

From the repository root:

```powershell
# Baseline with the user's current effective config
python tools/eden-test/bench_boot.py --profile baseline --runs 2 --timeout 150

# Optimized test profile
python tools/eden-test/bench_boot.py --profile optimized --runs 2 --timeout 150

# Steady-state: keep the runtime-generated cache between runs
python tools/eden-test/bench_boot.py --profile optimized --keep-cache --runs 2

# Aggregate all saved results
python tools/eden-test/bench_boot.py --summarize
```

Useful options:

- `--endpoint save_open` (default): first `OpenSaveDataFileSystem` in the log.
- `--endpoint audio1`: early diagnostic; not a complete boot.
- `--reset-state`: restore runtime nand/sdmc from the cloned template.
- `--refresh-state`: clone real nand/sdmc into the template again and reset
  the runtime. Use only when intentionally updating the test save/state.
- `--keep-cache`: do not reseed cache/shader on every run; useful for
  measuring realistic steady state after several boots.
- `--clean-load`: use an empty `load/` instead of the real TKMM merge.
  Diagnostic/control only; it does not represent the user's boot.
- `--disable-driver-pipeline-cache`: experiment; it did not improve boot in
  M0 and is not part of the final profile.
- `--gpu-unswizzle`: experiment for moving BCn decode/unswizzle to the GPU;
  not adopted in M0.
- `--settle N`: seconds to keep the process alive after the endpoint before
  closing it (default 2).

## M0 `optimized` profile

The baseline copies the current effective config. In this environment it
already had `use_asynchronous_shaders=true` via the TOTK override, caches
enabled, extended memory layout and `resolution_setup=Res1X` (1x). The
measured improvement therefore cannot be attributed simply to “enabling
async shaders”: it was already enabled.

The optimized profile keeps caches enabled and mainly changes:

| Setting | effective baseline | M0 optimized |
|---|---:|---:|
| `Renderer.resolution_setup` | `Res1X` | `Res1_2X` (0.5x) |
| `Renderer.use_asynchronous_shaders` | true | true |
| `Renderer.use_disk_shader_cache` | true | true |
| `Renderer.use_vulkan_driver_pipeline_cache` | true | true |
| `Renderer.debug` | true | false |
| `Debugging.use_debug_asserts` | true | false |
| `Debugging.gpu_log_vulkan_calls` | true | false |
| `Debugging.gpu_log_memory_tracking` | true | false |
| `Renderer.post_shader_enabled` | true | false |
| `Miscellaneous.log_filter` | `*.*` | `*:Info` |

In addition, both profiles disable the updater check inside the benchmark
runtime. This is not a gameplay optimization; it prevents an updater window
from blocking or contaminating measurement.

The 0.5x resolution is deliberate for autonomous tests: lower GPU load and
boot time, while visual quality does not matter. It was not applied to the
user's real config.

## M0 boot result

Endpoint: first `OpenSaveDataFileSystem`. It is a consistent proxy for
“boot reached save access” in the user's modded setup, not an exact title
screen or controllable-game detector.

Final controlled series (persistent isolated state, warm cache, interleaved
profiles, initial 150 s cooldown and 60 s between runs):

| Profile | n | mean `save_open` | min | max | mean `layeredfs` |
|---|---:|---:|---:|---:|---:|
| baseline `Res1X` | 2 | 49.42 s | 48.44 s | 50.40 s | 40.15 s |
| optimized `Res1_2X` | 2 | 48.49 s | 47.99 s | 48.99 s | 39.26 s |

**Measured delta: -0.93 s (-1.9%).** This is a small improvement and should
be treated as preliminary with n=2, not as a large boot speedup. Earlier
exploratory runs suggested 3-4 s, but mixed methodology, cache and state
changes; the interleaved series is the valid M0 reference.

Prudent interpretation:

- The boot difference is small compared with total modded boot cost. The
  dominant time is game+mod loading/initialization, not render resolution.
- Absolute values varied by several seconds with thermals/system load; a
  serious series must interleave baseline/optimized and use the median or
  mean of multiple repetitions.
- `fast` (`use_speed_limit=false`, multiplier 200) was only a one-run test
  and was not adopted: it can distort timings and did not provide a robust
  enough improvement.
- Disabling `use_vulkan_driver_pipeline_cache` did not reduce the endpoint
  in the A/B test; it remains enabled.
- `--gpu-unswizzle` remains experimental: one run did not crash but also
  showed no benefit on the test iGPU; it is not part of the final profile.

## Parsed milestones

The JSONL stores emulator timestamps for:

- `boot_game`: first `Booting game`.
- `pipeline_resources`: Vulkan pipeline cache/layout creation.
- `layeredfs`: first applied `LayeredFS` content type.
- `nvdrv_init`: `nvdrv` starts initializing.
- `audio1`/`audio2`: cubeb stream openings (diagnostic only).
- `save_open`: first `OpenSaveDataFileSystem`.

It also counts `ExceptionRaised` and `Unmapped*`. Valid M0 runs had zero
exceptions and zero unmapped errors.

## Resolved traps / durable knowledge

1. **`-c` is unreliable for the Qt frontend.** SDL/CLI does consume a config
   path, but the Qt frontend constructs its normal config. Use the portable
   `user/` directory next to `eden.exe` for isolation.
2. **`\default=true` means “ignore the stored value”.** If a Qt line remains
   `setting\default=true`, Eden uses the internal default even when
   `setting=...` exists. For a real override: `setting\default=false`.
3. **Per-game overrides also need `\use_global=false`.**
4. **Resolution enum:** in this Eden `Res1_2X` = 0.5x and `Res1X` = 1x. An
   initial `Res1_4X` (0.25x) attempt was discarded as a valid run.
5. **`flush_line=false` makes live tail unreliable.** The harness always
   reparses the final log after killing Eden before reporting PASS/FAIL.
6. **Updater check is benchmark noise.** It can keep the process alive
   without a game or steal time; it is disabled only inside the isolated
   runtime.
7. **`save_open` is not universal.** Without the real merge/mod stack, the
   game can remain in loading/title or wait for input without producing
   that milestone. `--clean-load` is diagnostic, not a baseline.
8. **Copying nand every run distorts results.** Fresh 350+ MB copies are
   rescanned by antivirus/NTFS and add disk heat. The isolated state
   therefore persists by default; `--reset-state` is opt-in.
9. **Thermals matter.** Repeated boots on a laptop drift by several seconds.
   Serious comparisons must interleave profiles and use cooldowns.
10. **Do not confuse ReShade presence with activity.** ReShade files exist
    next to the real installation, but the harness neither tests nor assumes
    they are active.

## Safety and privacy

- `runtime/`, `runtime_staging/`, `results/` and `local.json` are gitignored.
- `runtime/state-template/` contains local copies of nand/sdmc, including
  saves. Do not upload or copy it off-machine.
- Raw logs contain user paths; do not version them. Sanitize paths before
  using excerpts in documentation.
- The process may show an Eden window, but it does not inject input or use
  the user's mouse/keyboard.
- The harness kills only the `eden.exe` it launched, using taskkill on its
  PID and verifying that the command-line path belongs to the runtime.

## Next steps (beyond M0)

- M0.5: no-focus/headless execution experiments before implementing automated
  input. The isolated runtime should test `eden-cli --null-render`, Qt
  `-platform offscreen`/`minimal` plus the null renderer and, when applicable,
  the SDL dummy video driver. The goal is to separate a renderer-less `logic`
  mode (memory/logs, lightweight) from a real-renderer `visual` mode used for
  evidence. For visual mode, Python/Win32 window control will also be
  evaluated: small size, target monitor, minimize/no-activate. AutoHotkey is
  explicitly out of scope.
- M1: emulator-level bootstrap plus a subsdk/exlaunch in-game agent. The
  bootstrap must cover title→save→gameplay with virtual Switch buttons and
  reactive waits; the subsdk agent provides memory/oracle/scenario control.
  Engine-level input injection remains an optional complement, not an initial
  requirement.
- M2: memory-state oracle; this will allow real endpoints such as “title
  screen visible”, “save loaded”, “Link controllable”, “map/Purah Pad open”
  or actor assertions instead of log proxies. It should also measure in-game
  loading transitions (fast travel, shrine enter/exit) before optimizing
  those loads by intuition.
- M3/M4: test scenarios and hot reload. Those cases should define an explicit
  test save/state with `--refresh-state` and restore it with `--reset-state`.

Related performance knowledge: hardware-specific manual presets are kept in
private project documentation on the private branch. They are not part of the
benchmark runtime and are never applied automatically to the real Eden
installation.
