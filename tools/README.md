# tools/: modding and testing tools

Each active tool directory has an operational manual: `tutorial.md` in English and
`tutorial_es.md` in Spanish. Read the manual before using the tool. These
manuals are written for the AI mod-dev agent and are also readable by humans.
The mod-dev agent uses the tools; it does not redesign or reimplement them.

## Active tools

| Directory | Purpose | Status |
|---|---|---|
| `tkvsc-aicli-bridge/` | VS Code bridge exposing TKVSC through RPC/MCP for safe structured mod file access; includes the exefs editing helper | active, core |
| `eden-ai-env/` | isolated portable Eden test environment: boot, input injection, capture, memory oracle, scenarios, hotpatch, pipeline | active, core; harness validated, full mod pipeline still being hardened |
| `tkmm-ai-env/` | isolated mirror of the user's TKMM installation/profile for compatibility testing against the real loadout | active support environment |
| `gdb/` | Eden GDB stub client and protocol utilities | active |
| `subsdk/` | exlaunch/devkitPro C++ code-injection toolchain | validated in Eden |
| `starlight/` | map, terrain and collision editor built locally from source | built and usable |
| `eventeditor/` | TOTK EventEditor for `.bfevfl` eventflows | GUI verified |
| `physicstool/` | PhysicsTool for physics and map data | GUI verified |
| `MeshCodec/` | decoder for `.bfres.mc` mesh compression | local copy validated for decode only; upstream encoder claims require revalidation |
| `ghidra_12.2_PUBLIC/` | reverse engineering framework for the game binary | occasional; grep `docs/reference/exking_symbols.csv` first |

## Deprecated or rejected tools

Do not use these. They remain documented so future agents do not repeat the
same evaluation work. In the public `main` branch their directories are
intentionally absent; these rows are warnings/references only. In `full`, a
small tombstone may remain for environment archaeology.

| Directory or tool | Reason |
|---|---|
| `msbt-editor/` | Electron executable dies silently in this environment. Replacement: MSBT access through TKVSC and `tkvsc-aicli-bridge` |
| `McSharp/` | old local output was never validated in-game. New upstream versions claim encoding, but they are unvalidated locally. Tombstone only |
| `MeshCodec-old-broken/` | old broken experiment, superseded by official MeshCodec decoder. Removed |
| marshmallow | clang fork of exlaunch; its subsdk crashes in `rtldInit` inside Eden. Use classic exlaunch instead |

## References without local installation

- `docs/reference/exking_symbols.csv`: community symbol names for TOTK 1.2.1.
- objmap-totk, restite.org and the EPD zeldamods wiki: web references.

External dependencies documented in tutorials:

- devkitPro, normally under `C:\msys64\opt\devkitpro`.
- MSVC plus the portable Windows SDK used by the Starlight build.
- Python packages required by each Python-based tool.

## Binary policy

Large third-party binaries, game-derived data, local runtimes and test output
are not versioned. Tutorials explain how to obtain or regenerate them. What is
versioned: scripts, shims, configs, patches and documentation.

## Language and output policy

Tool manuals exist in English and Spanish. English is the primary public
language. Programs and machine-readable logs should use English so both human
users and agents can consume them consistently.
