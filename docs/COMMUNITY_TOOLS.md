# TOTK community modding tools: catalog

Purpose: choose an existing tool before writing new code. This file is a
selection guide, not proof that a workflow is validated. Presence in the
repository does not mean a capability is active or safe.

Current status is being consolidated in the cleanup phase. Until then, use
the most conservative interpretation of every capability claim.

## Active core candidates

| Tool area | Intended use | Current caution |
|---|---|---|
| TKVSC + `tkvsc-aicli-bridge` | structured project-file and game-dump access | primary path for supported formats, but needs a smaller safe tool surface |
| TKMM mirror + patched CLI | mod package, install and merge workflows | mirror exists, but BYML merge/package semantics still need explicit validation |
| Eden automation primitives | controlled boot, input, memory, capture and scenarios | primitives exist, but are not yet a trustworthy mod verdict system |
| `tests/run.py` | declarative repository validation | good base runner, suites still being cleaned |

## Advanced or deferred local tools

| Tool | Intended future use | Current status |
|---|---|---|
| exlaunch + subsdk | exefs code mods and hooks | deferred, not part of the minimum romfs flow |
| Ghidra + symbol data | reverse engineering and planner research | deferred, advanced only |
| Starlight | map, terrain and placement editing | optional GUI-heavy tool, not core automation |
| TOTK EventEditor | eventflow editing | optional GUI-heavy tool, output requires validation |
| PhysicsTool | physics and placement editing | optional GUI-heavy tool, output requires validation |
| MeshCodec | compressed mesh decoding | narrow utility, writing claims unvalidated locally |
| lotuskit, hotpatch, GDB helpers | controlled runtime research | advanced internal capabilities, not normal mod-dev flow |

## Reference resources

- `docs/game-data/exking_symbols.csv`: community symbol names for TOTK
  1.2.1. Consult before reverse engineering.
- `docs/game-data/Data Spreadsheet - TOTK v1.4.0.xlsx`: broad game data
  reference. Cross-check version differences against the 1.2.1 dump.
- `docs/game-data/gamedata_flags.csv`: GameData flag names.
- `docs/game-data/totk121_cheats.txt`: internal system-test reference only,
  never proof that user-facing mod tooling works.
- TotkMods/Research and EPD zeldamods wiki: useful engine and format
  references, not local validation evidence.
- objmap-totk and restite.org: useful read-only research aids.

## Deprecated or rejected local paths

- old local MSBT editor copies: do not use, prefer TKVSC for MSBT;
- old McSharp copy: do not use;
- old broken MeshCodec copy: do not use;
- legacy Eden `pipeline.py` and one-off validation entrypoints: archived, do not use.

## Selection rules

1. Prefer structured TKVSC operations over manual binary manipulation.
2. Prefer a reusable repository tool over a one-off script.
3. Treat upstream feature claims as unverified until locally tested.
4. Do not route a normal mod-dev task through Ghidra, subsdk or GUI tools
   unless the task truly requires that advanced path.
5. A tool being useful for research does not make it suitable as validation
   evidence.
