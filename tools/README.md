# tools/: installed modding tools

Each tool directory has its own operational manual: `tutorial.md`
(English) and `tutorial_es.md` (Spanish), written for the AI agent that
operates them and readable by humans. Read before use.

## Active tools

| Dir | What it is |
|---|---|
| `tkvsc-aicli-bridge/` | VS Code extension bridging the TKVSC API to RPC + MCP so the AI can read/write mod files safely; includes `exefs_patch.js` |
| `eden-ai-env/` | isolated portable Eden runtime: autonomous boot, input injection, screen capture, memory oracle |
| `gdb/` | Eden GDB stub client for live game debugging |
| `subsdk/` | exlaunch + devkitPro: C++ code-injection mod toolchain |
| `starlight/` | map/terrain/collision editor, locally built from GPL source |
| `eventeditor/` | TOTK EventEditor: .bfevfl eventflows |
| `physicstool/` | PhysicsTool: physics + maps |
| `MeshCodec/` | .bfres.mc decoding. Read-only: no public encoder exists anywhere |
| `ghidra_12.2_PUBLIC/` | reverse engineering of the game binary |

## Deprecated / not compatible in this environment

These tools were evaluated and do not work here. They were removed from
this branch; this list exists so the AI knows not to look for them, not
to recommend them, and what replaces them.

| Tool | Why deprecated | Replacement |
|---|---|---|
| MSBT Editor (AeonSake) | the executable dies silently at startup in this environment | TKVSC reads/writes MSBT through the bridge |
| McSharp | output never validated in-game; the .mc format has no working public encoder anyway | MeshCodec for reading; writing .mc is impossible anywhere, design mods around it |
| marshmallow (exlaunch fork) | its subsdk9 output crashes in rtldInit inside Eden | classic exlaunch (in `subsdk/`) |
| MapEditor | archived upstream | Starlight |

## Note on binaries and downloads

Large third-party binaries are NOT in version control (they are
re-downloadable). Each tutorial explains where to obtain them and how to
set them up on a fresh machine. What is in version control: our own
scripts, shims, configs, patches and documentation.
