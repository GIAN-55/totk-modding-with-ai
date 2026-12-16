# tkvsc-aicli-bridge: AI access to TOTK mod files

## What it is

A VS Code extension (our own code) that exposes the TKVSC extension API
as a localhost HTTP RPC server, plus a stdio MCP proxy. Through it, an AI
agent reads and writes TOTK mod project files with structured operations
instead of fragile binary edits.

## What it is for

TOTK game data lives inside compressed archives (`.pack.zs`) in binary
formats (byml, aamp, msbt, bfres). Hand-editing those bytes corrupts
files. TKVSC knows how to decode, edit and re-encode them correctly; this
bridge makes that capability available to the AI:

- Browse archives as if they were directories.
- Read/write any supported file as YAML text.
- Semantic single-value edits via keyPath (`GoodsList[4].PriceOffset`).
- Automatic backups before the first write to any file.
- `exefs_patch.js` covers what the schemes cannot reach: pchtxt patches,
  cheats, loose exefs binaries.

## Obtaining and installing

The bridge itself is in this repository, there is nothing to download.
Its dependencies:

1. **VS Code**, any recent version, code.visualstudio.com.
2. **TKVSC** (TotK VS Code), installed from the VS Code marketplace or
   tkvsc.dev. TKVSC must be active in the window where the bridge runs.
3. **Node.js** LTS, nodejs.org.
4. Run `npm ci` inside `tools/tkvsc-aicli-bridge/`, or run
   `python SETUP/setup_repo_env.py` from the repository root.

## Setup (per machine, the AI can do this)

1. The user must have TKVSC configured: a mod projects folder and the
   game dump paths set in VS Code settings (`TKVSC.romfsPath` etc.).
   If this is missing, ask the user; do not guess paths.
2. Load the bridge as a development extension. Copying the folder into
   the workspace is NOT enough. Either press F5 with the workspace's
   `Run TKVSC Bridge` launch configuration, or:

   ```bat
   code --new-window --extensionDevelopmentPath="<abs-path>\tools\tkvsc-aicli-bridge" "<workspace-root>"
   ```

3. Use the Extension Development Host window that opens. When the TKVSC
   API is ready, the extension writes `bridge-session.json` (port, token)
   next to itself. That file is the health signal: if it exists and the
   port answers, the bridge is up.
4. Point the MCP client at `mcp-stdio.js`. This repo already carries
   `.devin/mcp_config.json` configured for Devin CLI; other MCP clients
   need the equivalent entry (`node tools/tkvsc-aicli-bridge/mcp-stdio.js`).

## Use, for the AI

All file access goes through the `tkvsc_*` MCP tools. Never copy, move or
edit mod files with shell commands.

Schemes:

- `sarc` (default): user mod projects, read/write.
- `totk-dump`: the game dump, READ-ONLY. This is the reference for how
  vanilla does things; consult it before changing anything.
- `totk-disk`: loose project files on disk.

Paths use `/`; archives are path segments:
`.../romfs/Pack/Actor/X.pack.zs/Component/ShopParam/Y.bgyml`

Operations:

- `tkvsc_list` / `tkvsc_stat`: browse.
- `tkvsc_read`: structured read, decoded to YAML. If output starts with
  `<Binary Data:`, use `tkvsc_read_raw` instead.
- `tkvsc_get` / `tkvsc_set` / `tkvsc_delete` with `keyPath`: prefer these
  over full-file writes for single-value changes.
- `tkvsc_write` / `tkvsc_write_raw` / `tkvsc_rename`: full writes/renames.
- `tkvsc_backup_info` / `tkvsc_refresh_backup`: backup state; refresh
  seals the current state as last-known-good, only after the user
  confirms the build does not crash in-game.
- `tkvsc_import_projects`: register mod project folders as TKVSC project
  roots. Scans the repo `projects/` tree for payload dirs (containing
  `romfs/`, `exefs/`, `cheats/`, `subsdk/` or a `.tkproj`) and imports
  them through TKVSC's own pipeline. The payload root is normally
  `projects/<name>/<name>/`, while the outer project directory holds notes
  and research state. Idempotent; call it after creating a new mod project so
  its files become readable/writable under the `sarc` scheme with
  backups and canonical sync.
- `tkvsc_remove_project` (`path`): unregister a project root from
  TKVSC's "Your Projects" list. Does NOT delete files; use it to clean
  up stale registrations, never to remove content.

Exefs files (pchtxt, cheats, subsdk binaries) are NOT reachable through
the schemes. Use `exefs_patch.js` from the repo root:

```
node tools/tkvsc-aicli-bridge/exefs_patch.js write <file> <contentFile>
node tools/tkvsc-aicli-bridge/exefs_patch.js writeStr <file> "<content>"
node tools/tkvsc-aicli-bridge/exefs_patch.js status <file>
```

After every write: re-read the value, check types against sibling fields,
verify referenced actors exist. A value the game does not expect crashes
at runtime even if the YAML is valid.

## Use, for the human

Almost nothing to operate: keep the Extension Development Host window
open while working with the AI. If the AI says the bridge is down,
relaunch it with F5 from the main workspace window. Backups appear
automatically in `<project>_backup/` folders; you do not need to manage
them, but they are the way back if a change breaks a mod.

## Credits

- **TKVSC** (TotK VS Code) by **BladesawStudios** (tkvsc.dev): the editor
  that does all format decoding/encoding. This bridge is a client of
  their API and does nothing without it.
- Bridge extension, MCP proxy and exefs helper: developed within this
  project.
