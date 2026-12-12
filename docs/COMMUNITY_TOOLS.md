# TOTK community modding tools — catalog (2026-12-12)

What exists, where, activity status, and what it's useful for.

## Local installation status (verified 2025-12-12)

| Tool | Status | Note |
|---|---|---|
| exlaunch+devkitPro | **INSTALLED+VERIFIED** | tools/subsdk/ + `C:\msys64\opt\devkitpro`; clean boot smoke test in Eden |
| TOTK EventEditor 1.3.4 | INSTALLED, GUI launch verified | tools/eventeditor/ |
| PhysicsTool 2.3.0 | INSTALLED, GUI launch verified | tools/physicstool/ |
| MSBT Editor AeonSake | INSTALLED but **does not start** (Electron dies silently) | TKVSC covers MSBT meanwhile |
| MeshCodec | decoder VERIFIED, **no encoder exists upstream** | reading .mc yes, re-compressing no — open problem |
| Starlight | **BUILT 2025-12-12** — rootDir/Starlight.exe 7.1 MB, GUI verified | tools/starlight/ |
| GDB stub tooling | VERIFIED in previous RE sessions | tools/gdb/ (persistent daemon) |

## Code / exefs / injection

| Tool | What | Where | Activity | Use |
|---|---|---|---|---|
| **dt-12345/totk_syms** | 137k named symbols + Ghidra datatypes for 1.2.1 | github.com/dt-12345/totk_syms | "updated periodically" | FOUNDATION. Grep before any RE. CSV mirror in `docs/reference/exking_symbols.csv` |
| **exlaunch** (shadowninja108) | C/C++ injection framework, hooking engine | github | active-ish | **VERIFIED in Eden 2025-12-12**: hello-world compiled with devkitPro boots TOTK without exceptions. Toolchain in tools/subsdk/ — see its tutorial |
| ~~marshmallow~~ (odyssey-modding) | clang fork of exlaunch | github | frozen | **DISCARDED empirically 2025-12-12**: its subsdk9 crashes in rtldInit inside Eden (hundreds of unmapped errors). Classic exlaunch works — verified with clean boot |
| **ExBug** | In-game debugger mod: peeks actor registration/assembly, 1.2.1 only | gamebanana tools/23523 + github | v1, 4mo | PROOF of in-game agent pattern; reference for automation agents |
| **oxodx/totk-decomp** | matching decomp of 1.0.0, early | github | experimental | Future: reconstructed source reference |
| **EPD zeldamods wiki** | ModuleSystem engine docs (actor/ai/as/banc namespaces) | epd.zeldamods.org | maintained | Architecture reference |

## Map / overworld / placement

| Tool | What | Where | Activity | Use |
|---|---|---|---|---|
| **Starlight** | Map editor + terrain editing + collision gen + navmesh + AINB editor, standalone | github.com/MrMystery-Official/Starlight-Dev (GPL3, buildable) or Patreon binaries | v1.0.4 Oct 2024; "The New Starlight" post Feb 2026 — ACTIVE | THE overworld tool. Hash transformers solve actor-hash limits |
| **objmap-totk** | Interactive web map of every object in the game w/ coords, chest contents, regions, climate | zeldamods.github.io / github zeldamods/objmap-totk | maintained | Coordinate capture without playing manually |
| **MapEditor** (archived) | predecessor of Starlight | github | ARCHIVED — use Starlight | — |
| **PhysicsTool 2.3** | physics editing + now includes map editor w/ actor add/duplicate/transform, undo/redo | gamebanana tools/23430 | recently updated — very active | Physics params + alt map editing |

## Events / logic / text

| Tool | What | Where | Activity | Use |
|---|---|---|---|---|
| **TOTK EventEditor** (cargocult fork) | edit .bfevfl eventflow flowcharts (quests, dialogs, shrine logic, shops) | github cargocult-mods/TOTK-event-editor | v1.3.x, updated 3mo — ACTIVE | Event-logic mods live here (eventflow data, not code!) |
| **restite.org event viewer** | web view of ALL vanilla eventflows w/ message text | restite.org/eventviewer-totk | static reference | READ-only research — how vanilla events work |
| **MSBT Editor** | text/dialog editing | gamebanana tools/18381 | maintained | NPC dialog for custom NPCs |

## Assets / formats

| Tool | What | Where | Activity | Use |
|---|---|---|---|---|
| **MeshCodec** | .mc/.chunk → .bfres decompression (batch) | github dt-12345/MeshCodec | stable | READING models. NOTE: decompress only — valid .mc REcompression is an open community problem |
| **TKVSC** | VSCode extension: byml/aamp/msbt/xlnk/ptcl edit, sarc browse, bntx/txtg preview | tkvsc.dev | recently updated | The bridge backbone |
| **TKMM** | mod merger/manager | — | active | Deployment pipeline |
| **Totk.ZStd Tool** | zs compression w/ dictionaries | TotkMods/Research refs | stable | handled inside TKVSC/TKMM already |

## Reference data

| Resource | What | Use |
|---|---|---|
| TotkMods/Research (github) | file format research notes (.ainb, .asb, .bfevfl, etc.) | format specs |
| Data Spreadsheet xlsx (in docs/reference) | official-ish game data tables | ids, names, params |
| dt-12345/ainb | python lib for AINB AI-node files | scripted AI logic edits |

## Key workflow facts learned

- Custom NPC with dialog = documented pipeline: Banc placement → actor
  pack → AIScheduleParam EventEntry → EventSetting → .bfevfl flowchart.
  Tutorial exists (gamebanana tuts/19875). Pure data, no code.
- Actor hashes are a finite resource: placing physics/AI actors needs
  hash transformation (Starlight automates).
- Sky islands: Starlight can load MainField/MinusField grid sections and
  some sky regions (Eldin_SkyIsland01 etc.) — but many sky scenes fail
  to open in current versions.
- .mc recompression has no public solution — design mods around existing
  actors or byte-patches/hooks instead of new compressed meshes.
