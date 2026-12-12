# eden-ai-env: operational manual (AI)

Harness to launch TOTK in an isolated portable Eden, measure boot, inject
emulator input and capture visual evidence, without touching the user's
real installation or interrupting their use of the PC.

**The history of how each thing was discovered does NOT belong here**, it
lives in `docs/AI_MODDING_NOTES.md` (full branch). This file is only what
to do, how, and in which situation.

## Safety rules (read first, always)

1. **Never launch an `eden.exe` that has no portable `user/` next to it.**
   Without that folder, Eden writes to `%APPDATA%/eden`, the user's real
   installation. The harness aborts on its own
   (`rtroot.require_portable_user`), but if you write new code, enforce the
   same rule.
2. Input is injected over UDP to the emulator (cemuhook). Never use the
   user's mouse/keyboard/window focus.
3. Kill only the process you launched, by PID, verifying the path.
4. `runtime/`, `results/`, `local.json` are gitignored: they may contain
   personal paths and saves. Never version them or copy them off the machine.
5. Eden's real config (`%APPDATA%/eden`) is READ-ONLY for this harness: it
   is copied as a seed, never written.

## Setup (once per machine)

`tools/eden-ai-env/local.json` (create if missing):

```json
{
  "eden_exe": "C:/path/to/Eden/eden.exe",
  "game": "C:/path/to/game.xci",
  "eden_home": "C:/Users/<user>/AppData/Roaming/eden"
}
```

The runtime lives in `%LOCALAPPDATA%/eden-ai-env/runtime`, **outside the repo
on purpose**: deep paths exceed MAX_PATH and eden crashes at boot
(`0xC0000409`). `rtroot.runtime_root()` resolves it (override:
`$EDEN_TEST_RUNTIME` or `local.json` → `runtime_root`). The first
`bench_boot.py` run builds it: copies the exe, creates the portable `user/`,
clones nand/sdmc (includes the user's saves) and seeds the config.

## Situation → what to use

| You need | Use |
|---|---|
| Measure boot / compare configs | `bench_boot.py --profile X --runs N` |
| Switch input (buttons, sticks) | `dsu_server.py` + patched udp config |
| Game screenshot | `win32util.capture_window_printwindow(hwnd)` - ALWAYS |
| Window/focus/monitor control | `edenwin.py` (launch + `WindowEnforcer`) |
| Test without visual evidence | `--null-render` + hide enforcement (logic mode) |
| Test with visual evidence | real Vulkan + small window on the VS Code monitor (visual mode) |
| Quick diagnostic boot | `--endpoint audio1` (NOT a full boot) |

## Workflow 1: measure boot

```powershell
python tools/eden-ai-env/bench_boot.py --profile baseline --runs 2 --timeout 150
python tools/eden-ai-env/bench_boot.py --profile optimized --keep-cache --runs 2
python tools/eden-ai-env/bench_boot.py --summarize
```

Options that matter:

- `--endpoint save_open` (default): first `OpenSaveDataFileSystem`, a
  consistent boot proxy, NOT title screen nor player control.
- `--reset-state`: restores nand/sdmc from the template (clean state).
- `--refresh-state`: re-clones real nand/sdmc into the template. Only when
  the user confirms they want to update the test save.
- `--keep-cache`: keeps shader cache across runs (real steady state).
- `--clean-load`: empty `load/`, control/diagnostics only, does not
  represent the user's boot.
- Serious comparisons: interleave profiles and use cooldowns, thermals
  drift several seconds on a laptop.

## Workflow 2: emulator input (DSU/cemuhook)

Stock Eden accepts a full gamepad over cemuhook UDP (all 22 buttons, sticks,
motion, touch) even though its UI says "motion and touch". No fork, no
AutoHotkey, no window focus needed.

```python
from dsu_server import DSUServer
server = DSUServer(port=26760)   # streams PadData ~64-100 real pkt/s
server.state.tap("a")            # 90 ms tap (reliable at this rate)
server.state.press("minus"); ... ; server.state.release("minus")
server.state.set_stick("l", x, y)
```

Config requirements in the isolated runtime (see `input_poc.py` for the full
patch): `enable_udp_controller=true` and `player_0_*` with
`engine:cemuhookudp,guid:00000000-0000-0000-0000-00007f000001,port:26760,pad:0`.

`button:` mapping masks (PadButton enum values, NOT bit indices):
A=8192, B=16384, X=4096, Y=32768, Plus=8, Minus=1, L=1024, R=2048,
ZL=256, ZR=512, LStick=2, RStick=4, Home=262144.

Input reaches the game while the user types in other apps, it is direct
UDP, focus-independent. Measured timings: `save_open` ~50 s after launch;
interactive title ~40 s after `save_open` (in the user's modded profile).

## Workflow 3: visual evidence capture

```python
import win32util
win32util.capture_window_printwindow(hwnd, "output.bmp")
```

**`PrintWindow(PW_RENDERFULLCONTENT)` is the only correct method**: it
captures the game framebuffer even when the window is fully occluded by
other apps. Limitations:

- Does NOT work with the window minimized (captures a 158x26 strip) -
  visual mode = restored-small window, never minimized.
- Captures the whole window including Qt chrome (menus). The game area is
  inside it.
- Screen BitBlt is DISCARDED: it captures whatever occludes the window.

## Workflow 4: windows, focus and monitor (edenwin.py)

```python
import edenwin
mon = edenwin.find_vscode_monitor()          # monitor where VS Code runs
target = edenwin.target_rect_on_monitor(mon) # bottom-right corner
proc = edenwin.launch_eden(...)              # SW_SHOWMINNOACTIVE + BELOW_NORMAL
enf = edenwin.WindowEnforcer(pid, mode="visual", target=target)
enf.start()  # 25 ms enforcement thread; enf.stop() when done
```

Validated rules, violating them reintroduces intrusion:

1. Position BEFORE restoring the window (otherwise, flash on primary).
2. Do NOT fight the size: Qt imposes a minimum height (~318 px) and resize
   never converges. Continuous position-only + one-shot resize.
3. Only the window titled `Eden Nightly` stays visible; splash/auxiliary
   windows are hidden.
4. `SW_SHOWMINNOACTIVE` at launch prevents initial activation; launch must
   be detached.
5. Known residual: ~3.5 s of presence on the primary monitor at startup,
   once per session, Qt ignores initial positioning. Do not try to "fix"
   it by fighting harder; the correct path would be an isolated Windows
   desktop (not implemented).

## Isolated runtime config (required values)

```ini
[Audio]
volume\default=false
volume=0
audio_muted\default=false
audio_muted=true
muteWhenInBackground\default=false
muteWhenInBackground=true
```

And in the UI section: `Screenshots\enable_screenshot_save_as=false`, with
the factory default (true), Eden's capture hotkey opens a modal dialog that
PAUSES the game. Re-patch before each launch: if eden exits cleanly it may
rewrite the config.

Eden INI syntax that matters:

- `setting\default=true` means "ignore the stored value", a real override
  requires `setting\default=false`.
- Per-game overrides additionally need `\use_global=false`.
- Resolution: `Res1_2X` = 0.5x, `Res1X` = 1x. 0.5x is deliberate for
  autonomous tests (less GPU), not for playing.

## Operational traps (quick reference)

- `-c` does NOT apply to the Qt frontend, isolation is portable `user/`,
  not a flag.
- `eden-cli` does NOT work for TOTK: the guest crashes ~21 s after nvdrv
  (the SDL frontend lacks services the game requires). It also reads
  `sdl2-config.ini`, not `qt-config.ini`.
- Qt `-platform offscreen` hangs on a modal dialog before the log.
- `flush_line=false` prevents reliable live log tailing, re-parse the
  final log after killing eden before reporting.
- The loading spinner is almost all black, do NOT use "pixel stability"
  as a title oracle.
- `log_filter` at Debug doubles boot time, use `*:Info` in tests.
- Eden's controller hotkeys do NOT fire with DSU input, use PrintWindow,
  not the emulator's Capture button.
- Copying nand/sdmc on every run distorts (antivirus/NTFS re-scan
  350+ MB), state persists by default.
- Native TAS discarded: playback requires a UI action and scripts are
  static per-frame.

## Privacy

Raw logs and `results/` contain user paths, gitignored, never version.
Extracts in documentation: always sanitize paths.

---

## Reactive bootstrap (M1) — bootstrap.py

Full verified sequence: boot -> title -> save menu -> confirmation ->
gameplay -> map. State machine with a transient screen oracle (region
brightness + inter-frame motion over PrintWindow captures) until the memory
oracle exists.

Usage: `python bootstrap.py` (requires local.json with `game`; output in
results/bootstrap_HHMMSS/ with transition BMPs + report.json).

### Hard rules of the screen oracle

- NEVER detect states by pixels before the `OpenSaveDataFileSystem` log
  milestone (~50 s): boot splashes mimic the title brightness distribution.
  The structural gate is mandatory: look for the title only 25 s after
  save_open.
- Title: full 35-60, center < 50, bot_right > 50, confirmed 2 s later.
- Save menu: center > 55 (bright panels). Transition in ~1.3 s after A.
- Slot + A does NOT load: it opens a "Are you sure?" dialog with "Load"
  preselected. Confirm with a second A ~2 s later.
- TOTK loading = STATIC sepia map (full ~53, motion ~0.001-0.005). It is
  not a dark screen: do not use low brightness as a loading signal.
- Gameplay = inter-frame motion > 0.1 sustained for 2 frames (4 s). The
  world in gameplay moves at 0.57-0.65; menus/loading at < 0.006.
- Map (Minus) = motion COLLAPSE to < 0.02 with brightness in the sepia
  range 30-80. A positive diff against gameplay proves nothing (the world
  already differs on its own).

### Handoff (base of modes 3-4)

`WindowEnforcer.yield_control()` hands the window to the user (enforcement
stops touching it; focus is still logged). `resume_control()` takes it back.
When the user has control, do not stream DSU input (neutral state) so it
does not fight their keyboard/controller.

