# Mod editing via TKVSC bridge: agent rules

Use the `tkvsc_*` MCP tools for all mod file access. Requires VS Code
running with the `tkvsc-devin-bridge` extension and TKVSC active.

## Repository layout

- Root, top-level docs/config only; keep it free of temporary files,
  fixes and loose helpers. The bridge extension and the exefs editing
  helper live in `tools/tkvsc-aicli-bridge/` (extension.js, bridge.js,
  mcp-stdio.js, rpc.js, keypath.js, exefs_patch.js, package files) -
  operational only; do not add project work or notes there.
- `docs/`, COMMUNITY_TOOLS.md (catalog of community tools).
  `docs/reference/`, game reference data (official data spreadsheet,
  `exking_symbols.csv` = 137k community symbol names for TOTK 1.2.1 -
  ALWAYS grep this before doing blind RE).
- `tools/`, reusable tooling: tkvsc-aicli-bridge/ (the VS Code bridge
  extension itself), subsdk/ (exlaunch C++ mod toolchain), starlight/,
  eventeditor/, physicstool/, msbt-editor/ (deprecated, do not use),
  ghidra_12.2_PUBLIC,
  McSharp/MeshCodec (.mc codecs, read-only reality, see their
  tutorials), gdb/ (Eden GDB stub client: daemon.py, rsp.py, scan.py,
  nso_text_121.bin, canonical copies; see tools/gdb/tutorial.md),
  eden-ai-env/ (isolated portable Eden runtime + boot benchmark harness).
  Each tool dir has `tutorial.md` (English, default) and
  `tutorial_es.md` (Spanish): what it is, install, setup, AI use, human
  use, credits. tools/README.md also lists deprecated tools: never use them.

## Version control (git)

This repository is the curated public branch (`main`) of the author's
two-branch model: their private working branch holds internal design
documents and mod projects, and content reaches here only by selective,
sanitized porting. That curation discipline is the upstream author's
workflow, **not yours**.

If you cloned or forked this repo: it is yours now. Work directly in
`main` (or your own branches), commit freely, restructure as you like -
no porting discipline applies. Only the universal rules remain:

- Respect the spirit of `.gitignore`, re-downloadable third-party
  binaries, regenerable build trees and session noise don't belong in
  version control.
- Never commit game-derived data (romfs dumps, nso_text*.bin, extracted
  game code), copyright makes it non-redistributable, public or
  private repo alike.

## Language and environments

- English is the primary language for code, comments, documentation and
  tests. Spanish companions are translations, not primary sources.
- Requires Python 3.10+ and Node.js/npm. Run
  `python tools/setup_repo_env.py` to create `.venv` and install pinned
  Python dependencies; use that environment for later Python tools.
- Run `npm ci` in `tools/tkvsc-aicli-bridge/` to install JavaScript
  dependencies from the committed lockfile. Do not rely on global packages.
- No tracked file may contain machine-specific absolute paths. Use
  repository-relative paths or environment variables.

## Primary rule: verify against the game, not the project

Every change must work **in-game**, not just parse correctly:

- Before changing a value, check how the field is used in vanilla. Read the
  reference file from the game dump (`scheme: "totk-dump"`, romfs path =
  `TKVSC.romfsPath` in VS Code settings).
- ActorNames, `Work/Actor/...` refs, field names and enum values must match
  game data exactly. Verify in the dump or the official Data Spreadsheet
  (`*.xlsx` in this folder; read with the `xlsx` npm package).
- A value the game doesn't expect crashes or misbehaves at runtime even if
  the YAML is valid. When unsure, take time to read reference files first.

## Tools

- `tkvsc_list` / `tkvsc_stat`, browse dirs; archives (`.pack.zs` etc.) act
  as directories; virtual files appear as path segments.
- `tkvsc_read`, structured read; host decodes byml/aamp/msbt/xlnk/bfres
  to YAML text. If output starts with `<Binary Data:`, use `tkvsc_read_raw`.
- `tkvsc_get` / `tkvsc_set` / `tkvsc_delete` + `keyPath` (e.g.
  `GoodsList[4].PriceOffset`), semantic ops; prefer over full `tkvsc_write`
  for single-value changes.
- `tkvsc_write` / `tkvsc_write_raw` / `tkvsc_rename`, full writes / renames.
- Schemes: `sarc` (default, projects, r/w), `totk-dump` (game dump,
  read-only), `totk-disk` (loose project files).

Paths use `/` or `\`; archives are path segments:
`.../romfs/Pack/Actor/X.pack.zs/Component/ShopParam/Y.bgyml`

## Never

- Edit binary bytes directly when TKVSC can convert (it handles zstd `.zs`,
  BYML headers, SARC repacking, hand-editing corrupts files).
- Copy/move/rename files in the user's folders outside the bridge tools.
- Write to the game dump (read-only).

## Backups

Automatic. Write tools snapshot the file (or whole archive) to
`<project>_backup/` before the first change; never overwritten. Response
field `backup` reports what happened. Do not manage backups manually.
`tkvsc_backup_info` reports backup status for a path;
`tkvsc_refresh_backup` overwrites the snapshot with the current state.

Restore-point policy: before starting a new round of changes on a file,
call `tkvsc_refresh_backup` to seal the current state as "last known
good", but **only when the user has confirmed the previous version does
not crash the game**. Missing features or minor bugs are acceptable for
a restore point; crashes are not. The user keeps the original unmodded
project elsewhere, so preserving the original state is not required.

## Exefs files (pchtxt / cheats / loose binaries)

Exefs files in mod projects are **not** reachable through the tkvsc_*
schemes. Edit them ONLY via `tools/tkvsc-aicli-bridge/exefs_patch.js`, which
mirrors the bridge backup policy, never write them directly. From the
repo root:

```
node tools/tkvsc-aicli-bridge/exefs_patch.js write    <file> <contentFile>   # auto-backup + write
node tools/tkvsc-aicli-bridge/exefs_patch.js writeStr <file> "<content>"     # inline content
node tools/tkvsc-aicli-bridge/exefs_patch.js backup   <file>                 # snapshot only
node tools/tkvsc-aicli-bridge/exefs_patch.js refresh  <file>                 # re-snapshot (seal LKG)
node tools/tkvsc-aicli-bridge/exefs_patch.js restore  <file>                 # restore snapshot
node tools/tkvsc-aicli-bridge/exefs_patch.js status   <file>                 # backup state
```

- Snapshot lands in `<project>_backup/<relpath>` on first write only.
- `.pchtxt` writes are validated (offset + whole-word hex values).
- Same restore-point policy: `refresh` only after the user confirms the
  build does not crash in-game.
- When a fix is found, write the candidate `.pchtxt` through
  `tools/tkvsc-aicli-bridge/exefs_patch.js write` so the user can merge/test directly.

## After every write

1. Re-read via `tkvsc_get`/`tkvsc_read`, confirms host re-encoded cleanly.
2. Check value types against sibling fields (string vs int vs float -
   wrong types parse fine but break the game).
3. Verify referenced actors/files exist (`tkvsc_list`/`tkvsc_stat`).
4. Match the exact key/type layout of neighbouring rows in RSDB tables.

## Eden automated tests

Use `tools/eden-ai-env/bench_boot.py` / the portable runtime in
`tools/eden-ai-env/runtime/` for automated Eden experiments. Do not edit the
real `%APPDATA%/eden` config, nand, sdmc or caches from an agent session.
The harness clones nand/sdmc into ignored runtime state and leaves the
user's normal Eden installation untouched. See `tools/eden-ai-env/tutorial.md`.

## Eden GDB stub debugging (live NSO debugging)

Eden (nightly, NOT 0.2.0 stable, that build has the fsp_srv
SaveDataSpaceId::Temporary assert that crashes TOTK at boot) exposes a
GDB remote stub on TCP port 6543. Use it to set breakpoints/watchpoints
on the running game.

### Hard rules (learned the hard way: violating kills the session)

- **NEVER disconnect.** In recent builds, when the GDB client socket
  closes, the stub server STOPS entirely and the game freezes. One
  persistent TCP connection for the whole session, no connect/
  disconnect cycles.
- The guest process suspends at launch until the debugger sends
  `c` (continue). If the game looks stuck at boot, send continue.
- Do not halt/scan memory during boot (unmapped regions spam errors
  and can break the stub).
- Only meaningful traffic while halted; the game resumes with `c`.

### Tooling

- `tools/gdb/daemon.py`, persistent client. Connects when port opens,
  sends continue at boot, stays attached forever. Run it in background
  (`python daemon.py`).
- Commands via files: write one line to `cmd.txt (in the daemon CWD)`, read
  results appended to `res.txt (same dir)`.
  - `m <addr_hex> <len_hex>`, read memory (response hex)
  - `bp <addr>` / `rbp <addr>`, set/remove code breakpoint
  - `wp <addr> <size>` / `rwp`, set/remove write watchpoint
  - `c` (continue; `stop`) halt; `wait <secs>`, block for stop reply
  - `q <packet>`, raw query (e.g. `q qOffsets` → `TextSeg=...` = NSO base)
- `tools/gdb/rsp.py`, reusable RSP client class (only for one-shot
  uses where a persistent connection isn't needed; prefer the daemon).
- NSO file: `tools/gdb/nso_text_121.bin` (TOTK 1.2.1 main .text, offsets
  match pchtxt cheat offsets, game-derived, not redistributable: produce
  it locally from your own dump). Guest address = `TextSeg + file_offset`.

### Typical session

1. User enables "Enable GDB Stub" (port 6543) in Eden settings and
   launches the game.
2. Start `daemon.py`, it connects, continues the boot, stays attached.
3. User plays to the scenario. When ready: `q qOffsets` → TextSeg,
   `bp <TextSeg+off>` on the target code, `c`, user performs the action,
   `wait` for the stop reply, `m` to inspect state.