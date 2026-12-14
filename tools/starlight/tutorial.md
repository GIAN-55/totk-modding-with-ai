# Starlight: map, terrain and collision editor

## What it is

A standalone editor for TOTK overworld content: maps, terrain, collision
generation, navmesh and AINB editing. GPL3-licensed; the official binaries
are paywalled on Patreon, so this repository carries a local build from
the GPL source. `src/rootDir/Starlight.exe` is the built editor.

## What it is for

Placing and editing actors in the overworld, editing terrain and
collision, the heavy visual work of map mods. Alternative/complement to
PhysicsTool (which also does maps). Not everything needs it: simple actor
placements can be scripted through TKVSC data edits; use Starlight when
visual, spatial editing is the point.

## Obtaining and installing

Two paths:

1. **Use the prebuilt copy**: if `src/rootDir/Starlight.exe` exists on this
   machine, nothing to do. (The binary is machine-local, not in git.)
2. **Rebuild from source** (needed on a fresh machine): source in `src/`,
   originally from github.com/MrMystery-Official/Starlight-Dev (GPL3).
   Run `build-starlight.bat` after the toolchain below is in place.

## Setup (per machine, the AI can do this)

The toolchain is deliberately admin-free. Pieces:

1. **MSVC** from Visual Studio Community (any recent version already
   present on a dev machine).
2. **Portable Windows SDK** in `winsdk-portable/`, materialized with xwin
   (no admin; the normal SDK installer hangs on an invisible UAC prompt).
   xwin must run with `--include-debug-libs`: cmake's try-compile uses
   the debug CRT even for Release builds. xwin's final symlink error
   (privilege 1314) is cosmetic.
3. **rc.exe shim** (`bin/rc.exe`, source `bin/rcshim.c`): translates
   rc-style flags to msys2 windres, because xwin ships no SDK bin tools
   and msys2's llvm-rc is broken on some machines. The shim must output
   real .res format (`-O res`), not coff, and it transcodes the UTF-16
   rc script that link.exe generates. Do not "fix" the forward slashes
   in its source to backslashes.
4. **mt.exe shim** (`bin/mt.exe`, source `bin/mtshim.c`): no-op manifest
   copier; llvm-mt is equally broken and manifest embedding is cosmetic
   here.
5. **ninja** from msys2 ucrt64.
6. **Virtual drive S:** `subst S: "<abs path to tools\starlight>"` before
   every build (per-user, lost on reboot). Required because the real path
   exceeds MAX_PATH and cl.exe fails with cryptic C1083 errors on deep
   .obj paths. Do NOT use a junction: cmake canonicalizes it away.
7. cmake `-D` arguments must use forward slashes always (`S:/bin/rc.exe`);
   backslash sequences corrupt cmake strings.
8. Dependencies in `src/libs/` auto-clone during cmake. If a clone fails
   on checkout, the Windows longpaths trap: enter the repo and
   `git -c core.longpaths=true restore --source=HEAD :/`.
9. imgui-node-editor is pinned in the build files because upstream
   removed API Starlight uses; do not unpin.

Configurable paths: `build-env.bat` accepts `MSVC` (the full VC toolchain
path, for example `...\VC\Tools\MSVC\<version>`) and `MSYS2_BIN` as
environment variables, the rc shim accepts `WINDRES` for the windres
executable, and `build-starlight.bat` accepts `STARLIGHT_DRIVE` for the
virtual drive letter. Their built-in values are reference paths from the
machine where this toolchain was first set up, not portable assumptions:
override them per machine before building. Installing the compiler, the
SDK and the dependencies remains a documented manual prerequisite as
described above; it is neither automated nor a verified clean-clone
build. The native editor shims in `bin/` are prebuilt and do not need
to be rebuilt.

Verification: `src/rootDir/Starlight.exe` builds (~7 MB) and its window opens
and stays stable.

## Use, for the AI

GUI-only tool, no documented CLI. The workflow that works:

- Prepare data edits with TKVSC scripting where possible (`.banc` scene
  files are data; batch coordinate placement is better scripted than
  hand-dragged).
- Reserve Starlight for spatial/visual editing and for what only it does
  (terrain, collision generation, navmesh, hash transformers for new
  actor names).
- Verification is always in-game: reload the scene in Eden (fast travel
  or title+save) and confirm the actors appear and behave.

## Use, for the human

Normal desktop application: open the map files (it will ask for the romfs
dump location), edit visually, save. If the AI prepared a scene for you,
you only do the fine spatial adjustments. Rebuilds after reboots need the
S: drive recreated (the AI or `build-starlight.bat` will tell you).

## Credits

- **Starlight** by **MrMystery-Official** and contributors
  (github.com/MrMystery-Official/Starlight-Dev), GPL3. Official binaries
  are distributed through the author's Patreon; the GPL license is what
  makes this local build possible.
- Build shims and toolchain workarounds: developed within this project.
