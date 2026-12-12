# subsdk toolchain: exlaunch + devkitPro (VERIFIED in Eden 2025-12-12)

Builds subsdk plugins (C++ code injected into the game process) for
TOTK 1.2.1. **Status: full pipeline verified end-to-end** — the exlaunch
hello-world compiled here booted in Eden with 0 exceptions and wrote its
initialization log from inside the game.

## What is what

- **exlaunch** (`tools/subsdk/exlaunch/`): shadowninja108's hooking framework.
  Mod code lives in `source/program/main.cpp`. Produces `subsdk9` +
  `main.npdm`.
- **devkitPro/devkitA64** (`C:\msys64\opt\devkitpro\`): aarch64 gcc
  toolchain + libnx. Installed via msys2 pacman with the dkp repos
  (SigLevel=Never — no keyring; accepted risk, HTTPS from official server).
- **DO NOT USE marshmallow**: its subsdk9 output crashes in rtldInit inside
  Eden (hundreds of unmapped-memory errors, repeated exceptions). The same
  test with classic exlaunch passes clean. Confirmed empirically.

## Build (AI/automation use) — exactly like this

Everything inside the native msys2 shell. NOT from git-bash: exported env
vars do not cross git-bash→msys2-make, and `/opt/devkitpro` does not exist
outside msys2. Trap errors this avoids: "Please set DEVKITPRO",
"Cannot create temporary file in C:\Windows\: Permission denied".

```bash
/c/msys64/usr/bin/bash.exe -lc '
  export DEVKITPRO=/opt/devkitpro
  export PATH="/opt/devkitpro/devkitA64/bin:/opt/devkitpro/tools/bin:$PATH"
  cd "<absolute path to tools/subsdk/exlaunch>"
  make -j8 2>&1 | tail -5'
```

Success = `deploy/subsdk9` (~61 KB hello-world) + `deploy/main.npdm` (~1516 B).
"Failed to get program_id" npdm warnings are cosmetic.

TOTK config already applied in `config.mk`: PROGRAM_ID=0100F2C0115B6000,
LOAD_KIND=Module, NPDM_JSON=application.json (title_id corrected to TOTK),
CXX_FLAGS with `-Wno-error=non-c-typedef-for-linkage` (needed: modern gcc
turns that warning into an error with exlaunch's -Werror).

## Smoke test in Eden — exactly like this

**Shortcut: `python smoke_test.py <dir with subsdk9+main.npdm> [wait minutes]`**
automates everything below (deploy, boot, log analysis, kill, cleanup).
The manual steps remain as reference for what the script does:

1. Copy `deploy/subsdk9` and `deploy/main.npdm` to
   `<eden config>\load\0100F2C0115B6000\<test-name>\exefs\`
2. Launch Eden. **eden-cli DOES NOT WORK** (dies in Vulkan init in any
   non-interactive mode). Use the GUI with the game argument:
   ```python
   import subprocess
   subprocess.Popen([
     r'C:\path\to\Eden\eden.exe',
     '-g',
     r'C:\path\to\TOTK game file.xci'
   ], creationflags=0x8|0x200, close_fds=True)  # DETACHED+NEW_PG
   ```
   powershell Start-Process hangs/fails from git-bash; python Popen works.
   `(cmd &)` in bash kills the child when the shell exits.
3. Wait 60-90s. Read `<eden config>\log\eden_log.txt`:
   - SUCCESS: `[exlaunch|exlaunch] Inspecting memory layout` / module scan
     lines via OutputDebugString, 0 `ExceptionRaised`, 0 `Unmapped`.
   - FAILURE (marshmallow pattern): repeated rtldInit, hundreds of
     `HW.Memory Unmapped`, exceptions with pc in the subsdk range.
4. Kill: `taskkill /IM eden.exe /F`. Delete the test dir from `load/`.
   The game sits at title/menu — the log stops growing, that's normal.

Important: mods in `load/<tid>/` are ALL enabled unless listed in
[DisabledAddOns] of `eden/config/qt-config.ini` (per-game indexed section).
When testing, remove other test dirs and confirm what is enabled.

## Writing a new mod

1. Copy `tools/subsdk/exlaunch/` to `projects/<mod>/exlaunch` (or work
   in-place for experiments). Code goes in `source/program/main.cpp`.
2. Hooks: see the StubCopyright example in main.cpp — HOOK_DEFINE_TRAMPOLINE/
   REPLACE + InstallAtOffset(main+offset) for game functions, using offsets
   from the symbols CSV `docs/reference/exking_symbols.csv` (1.2.1).
3. Build + smoke test as above. Iteration: only subsdk9 changes; the npdm
   is reusable across mods (same title_id).

## Minimum verification after any toolchain change

Rebuild hello-world without touching main.cpp → smoke test → exlaunch present
in log without exceptions. If that passes, the toolchain is healthy and any
later crash is the mod code's fault, not the environment's.
