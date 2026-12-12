# eden-test — isolated portable runtime, boot benchmark, execution modes and input (M0+M0.5)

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
- The process may show an Eden window. Automated input is injected over UDP
  to the emulator (cemuhook), never through the user's mouse/keyboard or
  window focus; the user's PC stays usable throughout tests.
- The harness kills only the `eden.exe` it launched, using taskkill on its
  PID and verifying that the command-line path belongs to the runtime.

## M0.5: verified execution modes (logic/visual)

`probe_modes.py` launches the isolated runtime in several modes and records:
boot-to-endpoint, windows created (title/rect/visibility at 4 Hz), focus
stealing (real Windows foreground) and writes outside the runtime (safety
monitor over the real config). Measured 2026-12-12:

| Mode | Command | Result | Verdict |
|---|---|---|---|
| `qt-null-hidden` | `eden.exe --null-render` + harness SW_HIDE | boot 55.8 s, windows visible only ~7 initial seconds, focus never stolen | **chosen logic mode** |
| `qt-visual-managed` | `eden.exe` + `SetWindowPos` NOACTIVATE at 20,20 ~480x270 | boot 54.8 s, window on target 151/152 samples, 0 foreground changes | **chosen visual mode** |
| `qt-null` | `eden.exe --null-render` | boot 54.7 s but 2 visible windows | base of the above |
| `cli-null` | `eden-cli.exe --null-render` | guest crashes ~21.5 s after nvdrv (services the SDL frontend lacks) | NOT viable for TOTK |
| `qt-null-offscreen` | `eden.exe -platform offscreen --null-render` | hangs on a modal "eden" dialog before logging | NOT viable |

Durable notes:

- Windows foreground-lock + detached launching means Eden **never steals
  focus** in any mode, even visual. Verified with the user actively using
  the PC during tests.
- `eden-cli` reads `sdl2-config.ini`, NOT `qt-config.ini`. The probe seeds
  it as a copy of the prepared qt-config (same INI format); without seeding
  it dies at init with empty paths. Either way cli is not viable for TOTK.
- The ~60 extra Qt hwnds are hidden helper/IME windows, not real windows.
- Possible logic-mode improvement: WinEvent hook to hide windows in <100 ms
  instead of the 4 Hz sweep (initial ~7 s flash).

Usage:

```bash
python probe_modes.py --mode qt-null-hidden      # logic/headless-like
python probe_modes.py --mode qt-visual-managed   # visual with managed window
python probe_modes.py --mode MODE --timeout 100  # any table entry
```

Results in `results/mode_results.jsonl` + `results/logs/*-windows.json`
(gitignored).

## M0.5: end-to-end Switch input via DSU/cemuhook (VERIFIED)

Stock Eden ships a cemuhook UDP client (`udp_client.cpp`) accepting a
**full gamepad** — all 22 Switch buttons, both sticks, motion and touch —
even though the UI describes it as "motion and touch". This allows real
emulator-level input injection with no fork, no AutoHotkey and no window
focus:

- `dsu_server.py` — pure-stdlib Python DSU/cemuhook server. Streams PadData
  at 100 Hz with correct CRC (protocol verified against Eden's
  `udp_protocol.h`). API: `server.state.press/release/tap("a")`,
  `set_stick("l", x, y)`.
- `input_poc.py` — prepares the runtime, patches the ISOLATED config
  (`enable_udp_controller=true` + `player_0_*` mapped to
  `engine:cemuhookudp,guid:00000000-0000-0000-0000-00007f000001,port:26760,pad:0`),
  boots in visual mode and runs the control+inject experiment in one boot.

Verified 2026-12-12: after `save_open` + 42 s the title screen is
interactive; 18 s control phase with no input (static title) and then
**transition to the save-select menu 1.6 s after the first injected A tap**
(BMP evidence in `results/input-poc/`). The title becomes interactive
~88-90 s wall time from launch in this profile (endpoint ~46-52 s + ~40 s).

Learned traps:

- The loading spinner is almost entirely black: it fools pixel-stability
  detection. Do not use stability as a title oracle.
- Screen-region capture grabs whatever is on top: if the user covers the
  Eden window, evidence is corrupted. M1 must check occlusion (z-order) or
  capture per-window.
- The mapping's `button:` values are Eden's PadButton enum masks (A=8192,
  B=16384, X=4096, Y=32768, Plus=8, Minus=1, L=1024, R=2048, ZL=256,
  ZR=512, LStick=2, RStick=4, Home=262144), not bit indices.
- Native TAS is ruled out: playback requires a UI action (`StartStop`) and
  scripts are static per-frame. Not viable as a headless bootstrap.
- The eden-control/eden-mcp fork is unnecessary for input.

## Next steps (beyond M0/M0.5)

- M1: full emulator-level bootstrap with `dsu_server.py` + transient screen
  oracle (pixel diffs/regions in visual mode) until memory is available;
  reactive `wait_state`/`assert` flow. Target sequence:
  title→A→save menu→A→loading→player control→Minus→confirmed map.
  In parallel, the subsdk agent for real memory/oracle; once active, logic
  mode (null-render) becomes the default for tests without visual evidence.
- M2: memory-state oracle; enables real endpoints such as "title screen
  visible", "save loaded", "Link controllable", "map/Purah Pad open" or
  actor assertions instead of log proxies. It should also measure in-game
  loading transitions (fast travel, shrine enter/exit) before optimizing
  those loads by intuition.
- M3/M4: test scenarios and hot reload. Those cases should define an
  explicit test save/state with `--refresh-state` and restore it with
  `--reset-state`.

Related performance knowledge: hardware-specific manual presets are kept in
private project documentation on the private branch. They are not part of the
benchmark runtime and are never applied automatically to the real Eden
installation.


## M0.6: non-intrusive hardening (2026-12-12)

After the user reported constant foreground windows, validation and the
harness were corrected. New modules:

- `rtroot.py` — runtime root resolution. **The runtime no longer lives in
  this repo**: the path was so deep that internal nand files exceeded
  MAX_PATH (measured: saves at 257 chars) and eden crashed at boot with
  `0xC0000409` before even opening its log. Canonical location:
  `%LOCALAPPDATA%/eden-test/runtime` (override: `$EDEN_TEST_RUNTIME` or
  `local.json runtime_root`). `require_portable_user()` aborts if `user/`
  is missing — without portable mode eden writes to `%APPDATA%/eden` (the
  user's real install; real incident measured with a temporary exe).
- `edenwin.py` — monitors, target position on the monitor where VS Code
  runs, launching with `SW_SHOWMINNOACTIVE` + `BELOW_NORMAL` priority, and
  `WindowEnforcer`: continuous (25 ms) position/visibility enforcement.
  Validated rules: position BEFORE restoring (otherwise flash on primary);
  do NOT fight the size — Qt imposes a minimum height (~318 px) and resize
  enforcement never converges (measured ~3900 endless corrections);
  position-only + one-shot resize converges in ~2-4 corrections. Only the
  window titled `Eden Nightly` stays visible; splash and auxiliary windows
  are hidden.
- `win32util.capture_window_printwindow(hwnd)` — **the correct capture**:
  `PrintWindow(PW_RENDERFULLCONTENT)` returns the game framebuffer even when
  the window is fully occluded by other apps (visually validated). Does NOT
  work minimized (clips to a 158x26 title strip). Screen BitBlt is
  discarded (it captures whatever occludes the window).

Final end-to-end validation (real boot, 25 ms sampling):
`save_open` ~50 s, 0 focus steals, UDP error spam 0, correct pre/post-A
PrintWindow captures. Honest residual: ~3.5 s of window presence on the
primary monitor during startup, once per session (Qt ignores initial
position and Windows places it on primary before enforcement repositions
it).

Isolated runtime config corrections:
`[Audio] audio_muted=true, volume=0, muteWhenInBackground=true` and
`Screenshots\enable_screenshot_save_as=false` (with true — the factory
default — the capture hotkey opens a modal QFileDialog that pauses the
game). Eden's controller hotkeys do not fire with DSU input (tested
capture/fullscreen/combos) — irrelevant now: PrintWindow replaces them.

DSU bug fixed in `dsu_server.py`: the blocking 50 ms recv rate-limited
streaming to ~18 pkt/s (a 90 ms tap emitted 1-2 packets); now ~64 pkt/s
real, enough for reliable taps. `build_version`/`build_portinfo` now attach
their payload (previously missing — eden logged an error every 3 s).
