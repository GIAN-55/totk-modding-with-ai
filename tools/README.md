# tools/: installed modding tools

Each subdirectory has its own manual: `tutorial.md` (Spanish) and
`tutorial.en.md` (English), written for the AI agent driving them. Read
before use.

| Dir | What it is |
|---|---|
| `tkvsc-aicli-bridge/` | VS Code extension bridging the TKVSC API to a local RPC server + MCP proxy, so the AI can read/write game files safely |
| `subsdk/` | exlaunch + devkitPro: C++ code-injection mod toolchain |
| `starlight/` | map/terrain/collision editor (built from GPL source) |
| `eventeditor/` | TOTK EventEditor (.bfevfl eventflows) |
| `physicstool/` | PhysicsTool (physics + maps) |
| `msbt-editor/` | MSBT Editor (dialogue). Does not start here; use TKVSC instead |
| `MeshCodec/` | .bfres.mc decoding. Note: no public encoder exists anywhere |
| `McSharp/` | C# .mc experiment. Reference only, do not use |
| `gdb/` | Eden GDB stub client for live game debugging |
| `eden-ai-env/` | isolated portable Eden runtime: boot benchmark, non-intrusive automation, Switch input injection, screen capture |
| `ghidra_12.2_PUBLIC/` | reverse engineering of the game binary |

Useful references without installation: `docs/reference/exking_symbols.csv`
(137k community-named symbols for TOTK 1.2.1), objmap-totk (web),
restite.org (eventflows, web), EPD zeldamods wiki (engine, web).

## Note on binaries and downloads

Large third-party binaries are NOT in version control (they are
re-downloadable). Each tutorial explains where to obtain them and how.
What is in version control: our own scripts, shims, configs, patches and
documentation.
