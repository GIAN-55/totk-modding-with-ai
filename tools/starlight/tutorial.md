# Starlight: map, terrain and collision editor

## Status

Optional advanced GUI workflow. Starlight is not part of the minimum active
mod-dev path and is not required for ordinary romfs data mods.

The repository carries only build scripts, shim sources and documentation.
The GPL source checkout, portable SDK, dependencies, compiled editor and
build outputs are machine-local and live outside the repository.

Default local home on Windows:

```text
%LOCALAPPDATA%/totk-modding-ai/starlight
```

Override it with `STARLIGHT_HOME` before building.

## What it is for

Spatial map editing, terrain/collision work, navmesh and visual placement.
Prefer scripted TKVSC data edits for simple actor or parameter changes. Use
Starlight only when visual spatial editing is the point.

## Build

From the repository root or `tools/starlight` directory, run:

```bat
tools\starlight\build-starlight.bat
```

The script expects this layout under `STARLIGHT_HOME`:

```text
src/               Starlight source checkout and build tree
winsdk-portable/   portable SDK materialized with xwin
bin/               generated rc.exe and mt.exe shims
```

It uses a short virtual drive, default `S:`, because MSVC cannot handle the
deep Windows paths. Override with `STARLIGHT_DRIVE` if `S:` is unavailable.
The `rc.exe` and `mt.exe` shims are compiled outputs and are bootstrapped
from the tracked C sources in `tools/starlight/bin/` when missing.

MSVC and msys2 remain machine prerequisites. Configurable environment
variables are `MSVC`, `MSYS2_BIN`, `WINDRES`, `STARLIGHT_HOME` and
`STARLIGHT_DRIVE`. The build is not currently verified from a clean clone.

## Use rules

- Do not treat a successful build or editor launch as validation of a mod.
- Verify every map/collision result in game.
- Do not move heavy Starlight content back into the repository.
- Do not use Starlight as part of the minimum automated mod-dev pipeline.

## Credits

Starlight by MrMystery-Official and contributors, GPL3. Official binaries
are distributed through the author's Patreon; the GPL source makes a local
build possible. Build shims and Windows toolchain workarounds were developed
within this project.
