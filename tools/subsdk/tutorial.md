# subsdk: C++ code-injection mods (exlaunch + devkitPro)

## What it is

The toolchain for building subsdk plugins: C++ code injected into the
running game process. Two pieces: the **exlaunch** hooking framework
(lives in `tools/subsdk/exlaunch/`) and the **devkitPro/devkitA64**
aarch64 gcc toolchain (system-wide, not in this repo).

## What it is for

Mods that need to change game CODE rather than game DATA: hooking
functions, patching logic at runtime, reading live state from inside the
process. Whenever a mod cannot be expressed as romfs data edits (the
majority of complex mods), this is the way. Status: the full pipeline is
verified end-to-end; the exlaunch hello-world compiled here booted in
Eden with zero exceptions and logged from inside the game.

## Obtaining and installing

1. **devkitPro devkitA64 + libnx**: install through msys2 pacman with the
   dkp repositories (`SigLevel=Never`, no keyring; accepted risk, HTTPS
   from the official server). Lands in `C:\msys64\opt\devkitpro`.
   Upstream: devkitpro.org.
2. **exlaunch**: already vendored in `tools/subsdk/exlaunch/`. Upstream:
   github.com/shadowninja108/exlaunch.
3. **Do NOT use marshmallow** (the clang fork): its subsdk9 output crashes
   in rtldInit inside Eden (hundreds of unmapped-memory errors). Classic
   exlaunch passes clean; confirmed empirically.

## Setup (per machine)

TOTK configuration is already applied in `config.mk`:
PROGRAM_ID=0100F2C0115B6000, LOAD_KIND=Module, NPDM_JSON=application.json,
plus `-Wno-error=non-c-typedef-for-linkage` in CXX_FLAGS (modern gcc
turns that warning into an error under exlaunch's -Werror). Nothing to
redo on a fresh machine beyond installing devkitPro; verify with one
build below.

## Use, for the AI

Build, exactly like this. Everything inside the native msys2 shell, NOT
git-bash: exported env vars do not cross git-bash into msys2-make, and
`/opt/devkitpro` does not exist outside msys2:

```bash
/c/msys64/usr/bin/bash.exe -lc '
  export DEVKITPRO=/opt/devkitpro
  export PATH="/opt/devkitpro/devkitA64/bin:/opt/devkitpro/tools/bin:$PATH"
  cd "<absolute path to tools/subsdk/exlaunch>"
  make -j8 2>&1 | tail -5'
```

Success = `deploy/subsdk9` (~61 KB hello-world) + `deploy/main.npdm`.
"Failed to get program_id" npdm warnings are cosmetic.

Mod code lives in `source/program/main.cpp`; the exlaunch documentation
covers the hook macros (HOOK_DEFINE_TRAMPOLINE etc.).

Smoke test in Eden: with the repository `.venv` active, run
`python smoke_test.py <dir with subsdk9+main.npdm> --eden-exe <eden.exe>
--game <game-image> --load-dir <isolated-load-dir> --log-file <isolated-log>`.
The equivalent environment variables are `EDEN_EXE`, `TOTK_GAME`,
`EDEN_TEST_LOAD_DIR` and `EDEN_TEST_LOG`. The script automates deploy,
boot, log analysis, process cleanup and removal of only its own test folder.
Use an isolated test runtime, never the user's production `%APPDATA%/eden`
profile. The manual reference for what it does:

1. Copy `deploy/subsdk9` and `deploy/main.npdm` into
   `<eden config>\load\0100F2C0115B6000\<test-name>\exefs\`.
2. Launch the Eden GUI with the game argument (`eden-cli` does NOT work;
   powershell Start-Process hangs from git-bash; use python Popen with
   detached creation flags).
3. Wait 60-90 s, read `<eden config>\log\eden_log.txt`:
   - success: `[exlaunch|exlaunch] Inspecting memory layout` lines and
     zero `ExceptionRaised`;
   - failure (the marshmallow pattern): repeated rtldInit, hundreds of
     `HW.Memory Unmapped`.
4. Stop the test process by PID and delete only the test dir created by the script.

## Use, for the human

Nothing to operate: building and deploying is the AI's job. If you want
to write or review the C++ logic itself, the file to look at is
`tools/subsdk/exlaunch/source/program/main.cpp`; basic C++ knowledge
suffices for simple hooks.

## Credits

- **exlaunch** by **shadowninja108** (and contributors): the hooking
  framework everything here is built on.
- **devkitPro/devkitA64/libnx**: the devkitPro organization.
- exlaunch is MIT-licensed; check upstream repos for details.
