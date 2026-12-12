# Starlight — map/terrain/collision editor (local build without admin)

GPL3 source in `src/`. Official binaries are paywalled on Patreon; local
compilation is the agreed free path. **Custom toolchain set up 2025-12-12** —
requires neither admin rights nor a system-installed Windows SDK.

## STATUS: BUILT AND VERIFIED (2025-12-12)

`rootDir/Starlight.exe` (7.1 MB) built from GPL source — GUI smoke test
passed: the "Starlight" window opens and stays stable (150 MB in memory).
Next to it: `astcenc-native-shared.dll` (runtime) + `Assets/` + `WorkingDir/`.

Future incremental rebuild: edit source and run `build-starlight.bat`
(recreate the S: drive first if the PC was rebooted:
`subst S: "<path to tools\starlight>"`).

## Toolchain pieces (already installed, do not repeat)

1. **MSVC 14.51** — from Visual Studio 18 Community (already present).
2. **Portable Windows SDK** — `winsdk-portable/` (materialized with xwin,
   no admin; the normal SDK install hangs on an invisible UAC prompt).
   Correct kernel32.lib/windows.h. xwin's final symlink error
   (privilege 1314) is cosmetic — the real paths are complete.
   NOTE: regenerated with `xwin --include-debug-libs` because cmake's
   try-compile uses the debug CRT (ucrtd.lib) even for Release builds.
3. **rc.exe shim** — `bin/rc.exe` (+ source `bin/rcshim.c`): translates
   rc-style `/fo` flags to msys2 windres (ucrt64), because xwin doesn't
   include the SDK bin tools and msys2's llvm-rc is broken on this machine
   (0xc0000135). windres produces .res files fully accepted by link.exe.
   WARNING: the source uses forward slashes because bash heredocs eat
   backslashes — do not "fix" them to backslashes.
   Two critical details learned the hard way:
   - It MUST output real .res format (`-O res`), not `-O coff`: cvtres.exe
     rejects coff objects as "corrupt" (CVT1107) in the manifest step.
   - link.exe invokes rc with a UTF-16-without-BOM rc script
     (`1 24 "C:\...\lnk{...}.tmp"`): the shim detects it (null odd bytes)
     and transcodes to UTF-8 before calling windres, which only accepts
     ASCII/UTF-8 input.
4. **mt.exe shim** — `bin/mt.exe` (+ source `bin/mtshim.c`): no-op copying
   the manifest input to output. msys2's llvm-mt is also broken here
   (0xc0000135). Manifest embedding is cosmetic for our use.
5. **ninja** — `C:\msys64\ucrt64\bin\ninja.exe`.
6. Starlight dependencies in `src/libs/` — auto-cloned by cmake;
   Windows longpaths TRAP: if a clone fails checkout, enter the repo and
   `git -c core.longpaths=true restore --source=HEAD :/`.

## Solved traps (do not repeat — already applied)

1. **MAX_PATH**: cl.exe fails with `C1083: cannot open compiler generated
   file ''` because the real bridge path exceeds 260 chars in bullet3 .obj
   paths. Solution: virtual drive `subst S: "<...>\tools\starlight"`
   (no admin, per-user, lost on reboot — recreate before building).
   build-starlight.bat requires it. Do NOT use a junction (mklink /J):
   cmake canonicalizes it to the real path and it doesn't help.
2. **cmake and backslashes**: `-DCMAKE_RC_COMPILER=S:\bin\rc.exe` breaks
   cmake (`\r` = carriage-return escape in cmake strings). ALWAYS forward
   slashes in -D args: `S:/bin/rc.exe`.
3. **imgui-node-editor**: the CMakeLists clones the live `develop` branch —
   the `ed::Config` API changed (Oct 2026, commit 596c6eb removed
   `SettingsFile`/`SaveSettings` which Starlight uses). Pin applied:
   `git checkout 596c6eb~1` (=5a442ff) in `src/libs/imgui-node-editor`.
   cmake does not re-clone if the dir exists — the pin persists.
4. **GIT_STATIC**: libgit2 builds static but consumers assumed dllimport
   (unresolved `__imp_git_*`). Already added
   `add_compile_definitions(GIT_STATIC)` in the root CMakeLists.txt.
5. **ucrtd.lib**: cmake's try-compile uses the debug CRT; the portable SDK
   was re-generated with `xwin --include-debug-libs`. If the SDK is
   regenerated without that flag, configure fails on ucrtd.lib again.
6. **batch files**: cmd.exe requires CRLF for `^` continuations — bash
   heredocs write LF and silently break .bat files ("invalid filename").
   Write .bat files with python newline='\r\n' or as single lines.

## Build

```bat
tools\starlight\build-starlight.bat
```

Internally: `build-env.bat` composes PATH/INCLUDE/LIB (MSVC + portable SDK)
and configures with `-G Ninja -DCMAKE_RC_COMPILER=<shim>`. The Visual Studio
generator is NOT used: cmake can't find the portable SDK through the
registry — Ninja + environment variables works.

## Human use (100% GUI — accepted decision)

- Executable: `rootDir/Starlight.exe` — do NOT move it out of rootDir
  (it needs Assets/ and astcenc-native-shared.dll next to it).
- First run: point at the romfs dump
  (`<eden>\dump\0100F2C0115B6000`) and restart.
- Batch coordinate placement does NOT need Starlight — direct .banc
  scripting via TKVSC is more reliable for that.

## Verification

`src/rootDir/Starlight.exe` exists, starts, and loads terrain of a map.

## Obtaining the source

GitHub: the Starlight repo is GPL3 — clone into `src/`. There are no free
binary releases; local compilation is the only free path.
