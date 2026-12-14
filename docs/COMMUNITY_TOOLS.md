# TOTK community modding tools: catalog

Purpose: choose the right existing tool before writing new code. For anything
installed in this repository, read `tools/<tool>/tutorial.md` first. This file
is a selection guide, not setup documentation.

Updated: 2026-12-14.

## Repository integration status

| Tool | Status for use | Important caveat |
|---|---|---|
| TKVSC + `tkvsc-aicli-bridge` | Primary structured editing path | Use for byml, aamp, msbt, xlnk, sarc/pack content and supported binary conversions |
| exlaunch + devkitPro (`tools/subsdk/`) | Verified toolchain | Use classic exlaunch, not marshmallow |
| Starlight | Built locally, GUI verified | Map/terrain/collision/AINB work; mostly interactive GUI |
| TOTK EventEditor | GUI launch verified | Output changes still require in-game validation |
| PhysicsTool | GUI launch verified | Output changes still require in-game validation |
| MeshCodec | Local decoder verified | Local copy decodes only. New upstream forks claim encoding; not locally validated |
| Eden test harness + GDB tooling | Core automation validated | Passing harness checks never proves a mod effect by itself |
| MSBT Editor AeonSake | Deprecated locally | The local Electron build does not start; use TKVSC for MSBT |
| McSharp | Deprecated local copy | Old local output was never validated and early tests hung Eden. Current upstream claims encode support and needs reevaluation |
| MeshCodec-old-broken | Deprecated locally | Superseded by the official MeshCodec decoder |

## Code, exefs and injection

| Tool | What it provides | Use |
|---|---|---|
| `dt-12345/totk_syms` | About 137k named symbols and Ghidra datatypes for TOTK 1.2.1 | First stop before reverse engineering. Local mirror: `docs/reference/exking_symbols.csv` |
| exlaunch | C/C++ injection and hooking framework | Base for subsdk code mods |
| ExBug | In-game actor-construction debugger mod for 1.2.1 | Candidate reference for actor inspection and runtime debugging; not locally validated |
| `oxodx/totk-decomp` | Early matching decompilation of 1.0.0 | Useful future reference, not a primary source for 1.2.1 offsets |
| EPD zeldamods wiki | Engine and module documentation | Architecture reference for actor, AI, AS and banc systems |

Do not use marshmallow for this environment. Its subsdk build crashed during
runtime initialization in Eden; classic exlaunch is the verified path.

## Map, overworld and placement

| Tool | What it provides | Use |
|---|---|---|
| Starlight | Map editing, terrain editing, collision generation, navmesh and AINB editing | Main overworld editing tool. Hash transformers help with actor-hash limits |
| objmap-totk | Interactive web map of objects, coordinates, chest contents, regions and climate | Coordinate research without manually exploring the game |
| PhysicsTool | Physics parameter editing plus map/actor placement features | Physics work and lighter interactive map edits |
| MapEditor | Older predecessor of Starlight | Archived; use Starlight instead |

## Events, logic and text

| Tool | What it provides | Use |
|---|---|---|
| TOTK EventEditor | `.bfevfl` eventflow flowchart editing | Quest, dialog, shrine, shop and event logic |
| restite.org event viewer | Web view of vanilla eventflows with message text | Read-only research on vanilla logic |
| MSBT Editor | Text/dialog editing upstream | Not used locally because the local build fails; prefer TKVSC |
| TKVSC | Structured editing and preview for many TOTK formats | Primary data-editing backend through the bridge |

## Assets and formats

| Tool | What it provides | Use |
|---|---|---|
| MeshCodec | `.mc`/`.chunk` to `.bfres` decompression | Reading compressed meshes. Local copy is decode-only |
| BladesawStudios MeshCodec fork | Claims `.mc` re-encoding in addition to decoding | Candidate for validation before any mesh-writing workflow |
| UltimateBomb/totk-meshcodec | Claims loadable `.bfres.mc` packing including FMSH | Candidate for validation before any mesh-writing workflow |
| TKVSC | byml/aamp/msbt/xlnk/ptcl editing, sarc browsing, texture previews | Main structured format pipeline |
| TKMM | Mod merger/manager | User profile and merged deployment management |
| Tkmm.CLI + TKVSC tkmm-cli addon | Mod install/package automation | Current upstream confirms install/package commands. Merge automation remains unverified |
| Totk.ZStd Tool | zstd compression with TOTK dictionaries | Usually handled inside TKVSC/TKMM; use directly only when a tutorial says so |

## Reference data

| Resource | Use |
|---|---|
| TotkMods/Research | File-format research notes for `.ainb`, `.asb`, `.bfevfl` and related formats |
| Data Spreadsheet in `docs/reference/` | Actor ids, names, parameters and game data cross-checks |
| `docs/reference/exking_symbols.csv` | Named symbols for 1.2.1; grep before any reverse engineering |
| `docs/reference/gamedata_flags.csv` | GameData flag names for save/state inspection |
| `dt-12345/ainb` | Python library for scripted AINB edits |

## Workflow facts

- Custom NPC with dialog is a data pipeline: banc placement -> actor pack ->
  AIScheduleParam EventEntry -> EventSetting -> `.bfevfl` flowchart. No new
  code is required for the basic version.
- Actor hashes are finite. Placing physics or AI actors may require hash
  transformation; Starlight automates part of this.
- Starlight can load many MainField/MinusField sections and some sky regions,
  but not every sky scene opens correctly.
- `.mc` recompression is no longer a blanket dead end: current upstream
  MeshCodec/McSharp projects and UltimateBomb/totk-meshcodec claim encoding
  support. None is locally validated here yet. Treat mesh writing as a
  reevaluation task, not as impossible and not as already available.
- TKMM automation is split by capability: use `Tkmm.CLI` or the official TKVSC
  tkmm-cli addon for packaging/install only after local smoke validation.
  Do not build automation around an assumed merge command.
- Eventflow logic is data, not code. Check `.bfevfl` and related tables before
  attempting exefs patches for quest or dialog behavior.
