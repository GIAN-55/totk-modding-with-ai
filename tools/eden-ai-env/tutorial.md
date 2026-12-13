# eden-ai-env: automated TOTK test environment

## What it is

A Python harness that launches TOTK in an isolated, portable Eden
emulator: boots the game, injects real Switch input over UDP, captures
visual evidence, reads/writes game memory through the GDB stub, and
navigates menus on its own. All without touching the user's real Eden
installation or interrupting their use of the PC.

## What it is for

Autonomous end-to-end mod testing: the AI prepares a scenario, plays the
game with emulated input, and verifies with memory reads and screenshots
whether the mod does what it should. This is the foundation of the whole
testing pipeline.

Key components (all in this folder):

- `rtroot.py`: runtime location resolution.
- `bench_boot.py`: boot measurement and runtime construction.
- `edenwin.py`: window control, focus enforcement, launch.
- `dsu_server.py`: cemuhook/DSU UDP server, full gamepad injection.
- `win32util.py`: screen capture via PrintWindow.
- `bootstrap.py`: reactive state machine, boot to gameplay to map.
- `gdb_probe.py` / `pos_probe.py`: memory read/write validation and
  Link's position oracle.
- `oracle.py`: memory oracle library — position, velocity, movement
  asserts, resident-actor enumeration with names (scene walk), player
  actor position cross-check, life in quarter-hearts, stamina via
  PlayerComponent, plus hybrid visual state detection
  (loading/map/pause/gameplay).
- `save_oracle.py`: GameData save oracle — parses progress.sav from disk
  (zero injection), 30k+ flags resolved to names (life, rupees, max
  stamina, quests, inventory) via docs/reference/gamedata_flags.csv.
- `oracle_discovery*.py`, `oracle_validation*.py`, `walk_probe*.py`:
  offset discovery and validation harnesses.
- `scenario.py` + `run_scenarios.py` + `scenarios/*.json`: the M3 test
  scenario system — JSON-defined sequences of input/wait/manipulation
  steps and cross-channel asserts, executed in a single boot.
- `lotuskit.py` + `lotuskit_probe.py`: integration of the community
  totk-lotuskit mod (AngelScript over websocket inside the game) as the
  scenario-preparation plane. Verification NEVER flows through it.
- `manipulate.py`: memory-write manipulation plane (teleport, stamina,
  life) — the fallback that needs no injected mods at all.
- `envsetup.py`: mandatory pre-launch environment patches (network,
  airplane mode, mod disabling) — Eden reverts config on every exit.

## Critical infrastructure facts (learned the hard way, M3)

1. **Portable Eden does NOT scan `user/load` for mods.** Mods load only
   from `%APPDATA%/eden/load/<titleid>/` (the user's global profile) or
   from the portable `user/sdmc/atmosphere/contents/<titleid>/` (the
   portable sdmc IS active). Consequence: every test boot runs with the
   user's TKMM merged mods applied unless they are disabled by config.
2. **Mods can be disabled without touching files**: `[DisabledAddOns]`
   in qt-config.ini, entry `1\disabled\size=1` + `1\disabled\d=TKMM`.
   Must be re-applied before every launch (Eden rewrites config on exit).
3. **lotuskit and TKMM collide**: with both active the game hangs in
   rtld before the first frame (single thread, PC below main base).
   Disable TKMM for lotuskit sessions.
4. **`airplane_mode=true` kills the emulated network entirely**
   (bsd.cpp refuses connection-based sockets) and
   `network_interface=Tailscale` is unusable (L3 tunnel). Both must be
   patched pre-launch for lotuskit's websocket.
5. With those fixed, the ws server starts with the L R ZL ZR + - combo
   (or `sys::wsListen()` in `sdcard:/totk_lotuskit/autorun.as`), the
   guest socket binds on the host directly, and AngelScript executes:
   spawn actors, teleport with `Player.setPosRot` (direct pos writes do
   NOT stick — physics re-imposes them), `PlayerUtil::setStamina`, etc.
6. lotuskit logs its init into the Eden log via svcOutputDebugString —
   grep `OutputDebugString` for `[lotuskit` when troubleshooting.

## Obtaining and installing

1. **Eden emulator, nightly build** (NOT 0.2.0 stable: that build crashes
   TOTK at boot on a save-system assert). Official releases at
   eden-emu.dev. Any recent nightly works; the portable runtime copies
   the executable, so updating Eden later means reseeding the runtime.
2. **Python 3.11+** with `pywin32` and `Pillow` (`pip install pywin32 pillow`).
3. The user's own game files, keys and firmware, already working in their
   normal Eden installation. This harness copies that configuration as a
   seed; it does not provide nor manage game content.

## Setup (per machine, the AI does this)

`tools/eden-ai-env/local.json` (create if missing):

```json
{
  "eden_exe": "C:/path/to/Eden/eden.exe",
  "game": "C:/path/to/game.xci",
  "eden_home": "C:/Users/<user>/AppData/Roaming/eden"
}
```

The runtime lives in `%LOCALAPPDATA%/eden-ai-env/runtime`, outside the
repo on purpose: deep paths exceed MAX_PATH and Eden crashes at boot.
`rtroot.runtime_root()` resolves it (override: `$EDEN_TEST_RUNTIME` or
`runtime_root` in local.json). The first `bench_boot.py` run builds the
runtime automatically: copies the exe, creates the portable `user/`
folder, clones nand/sdmc (including the user's saves) and seeds the
config. Verify with one boot benchmark run; if the log endpoint fires,
the environment is operational.

## Use, for the AI

Safety rules first:

1. Never launch an `eden.exe` that has no portable `user/` next to it;
   without it, Eden writes to the user's real installation.
2. Input is injected over UDP only. Never use the user's mouse, keyboard
   or window focus.
3. Kill only the process you launched, by PID, verifying its path.
4. `runtime/`, `results/`, `local.json` are gitignored: personal paths
   and saves. Never version them.
5. The real Eden config is READ-ONLY for this harness: copied as seed,
   never written.

Situation table:

| You need | Use |
|---|---|
| Measure boot / compare configs | `bench_boot.py --profile X --runs N` |
| Switch input (buttons, sticks) | `dsu_server.py` + patched udp config |
| Game screenshot | `win32util.capture_window_printwindow(hwnd)` |
| Window/focus/monitor control | `edenwin.py` launch + `WindowEnforcer` |
| Boot to gameplay autonomously | `bootstrap.py` (reactive state machine) |
| Read/write game memory | `gdb_probe.py` machinery + re-continue guard |
| Locate Link's position | `pos_probe.py` (reference implementation) |

Hard-won operational facts (violating them wastes hours):

- Eden INI syntax: `setting\default=true` means "ignore the stored
  value". A real override requires `setting\default=false`. Per-game
  overrides additionally need `\use_global=false`, and per-game config
  (`user/config/custom/<titleid>.ini`) overrides the global one; patch
  both when needed.
- Eden rewrites `qt-config.ini` on clean exit with in-memory values:
  config patches must be applied immediately before each launch.
- GDB stub lives in the `[Debugging]` section, port 6543. With the stub
  on, the guest suspends MULTIPLE times during boot: a single continue
  is not enough. Run a re-continue guardian thread resending `c` every
  ~1.5 s until gameplay. Never disconnect the GDB socket: the stub stops
  and the game freezes. Disable the stub again when done.
- Input sticks: neutral is 127, not 0. `set_stick` accepts
  `l`/`lstick`/`left` for the left stick; a mismatch sends input to the
  right stick (camera), which looks like movement but does not move Link.
- Validating that input worked requires two independent channels: visual
  diff of captures AND memory diff. Camera motion confuses the visual
  channel alone.
- The spawn intro moves the camera with input locked: wait for settle
  (~12 s after gameplay detection) before injecting locomotion.
- `PrintWindow(PW_RENDERFULLCONTENT)` is the only correct capture method;
  it does NOT work minimized. Visual mode = small restored window.
- `eden-cli` does not work for TOTK. `-c` does not isolate; isolation is
  the portable `user/` folder.
- Audio must be muted in the runtime config, and
  `Screenshots\enable_screenshot_save_as=false`, otherwise the capture
  hotkey opens a modal dialog that pauses the game.

## Use, for the human

You do not operate this harness; the AI does. Your part while it works:

- Do NOT move, resize, minimize or close the Eden window it opened.
- Do NOT close VS Code or the terminal running the test.
- You can keep using other applications normally; input injection does
  not steal your keyboard or mouse.
- If a test window bothers you, tell the AI; it can reposition it.

## Credits

- **Eden emulator** by the Eden team (eden-emu.dev), a yuzu-lineage
  Switch emulator. The harness uses stock Eden, no fork.
- cemuhook/DSU protocol by **rajkosto** (cemuhook): the UDP gamepad
  standard Eden implements.
- Harness code: developed within this project.
