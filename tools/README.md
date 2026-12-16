# tools/: modding and testing tools

This index classifies the tool surface. Presence in `tools/` does not mean a
workflow is validated. Read the tool manual before use and prefer the smallest
active path.

## Core active or under repair

| Directory | Purpose | Status |
|---|---|---|
| `tkvsc-aicli-bridge/` | TKVSC RPC/MCP bridge for structured project and dump access | core active path |
| `tkmm-ai-env/` | isolated TKMM mirror and patched CLI wrapper | core support, merge semantics under validation |
| `eden-ai-env/` | isolated Eden harness primitives through `edenctl` | experimental core, not a trustworthy verdict system yet |


Support utilities intentionally live outside `tools/`: `SETUP/` for repository
bootstrap, `projects/utils/` for project/preflight utilities, and
`docs/knowledge-base/scripts/` for knowledge packaging. They are not modding
tools and are not part of this inventory.

## Advanced or deferred

| Directory | Purpose | Status |
|---|---|---|
| `gdb/` | standalone GDB stub client, daemon and memory scanning helpers | advanced RE/debugging |
| `saveforge/` | offline save inspection/fixture generation concept | deferred until isolation is redesigned |
| `subsdk/` | exlaunch C++ code-injection toolchain | deferred, not minimum romfs flow |
| `ghidra/` | reverse-engineering framework and scripts | deferred advanced RE |
| `starlight/` | map, terrain and collision editor build scripts/docs | optional GUI-heavy workflow |
| `eventeditor/` | eventflow editor installation/docs | optional GUI-heavy workflow |
| `physicstool/` | physics/map editor installation/docs | optional GUI-heavy workflow |
| `MeshCodec/` | mesh decoder documentation | narrow utility, local binary is machine-local |

## Deprecated or rejected

Do not use old local copies of MSBT Editor or McSharp. Do not use the archived
Eden `pipeline.py` or old one-off validation entrypoints. Mesh writing is
unvalidated until a current encoder is explicitly evaluated.

## Binary and local-artifact policy

Compiled executables, generated build outputs, game-derived binary data,
runtime state, caches, test results and large third-party installations are
not versioned and should live outside the repository. The default local
artifact root is `%LOCALAPPDATA%/totk-modding-ai/`; `TOTK_MODDING_LOCAL`
overrides it. Versioned tool content should be scripts, patches,
configuration templates, source files and documentation.

## Tool-use rules

1. Prefer structured TKVSC operations for supported game data.
2. Use TKMM only through the repository wrapper while merge behavior is
   being validated.
3. Use Eden only through `edenctl` and only when Eden work is required.
4. Advanced RE or manipulation tools are not evidence that the normal
   user-facing mod pipeline works.
5. If a tool is optional or deferred, do not make it part of the minimum
   mod-dev path.
