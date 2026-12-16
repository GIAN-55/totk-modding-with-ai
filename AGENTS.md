# Agent rules: TOTK mod development

You are the mod-dev agent. Your job is to design, implement and validate TOTK
mods for the user. Do not redesign this repository, rebuild its tooling or
turn a mod hypothesis failure into a tooling rewrite. If the system itself
fails, stop and report the system problem clearly to the user.

Use the `tkvsc_*` MCP tools for mod project files and game-dump research.
They require VS Code running with the `tkvsc-devin-bridge` extension and
TKVSC active. To check or start the bridge without UI interaction, use:

```bash
node tools/tkvsc-aicli-bridge/bridgectl.js status
node tools/tkvsc-aicli-bridge/bridgectl.js start
```

## Repository layout

- `docs/`: public reference material. `docs/game-data/` contains reference
  tables such as the community data spreadsheet, exking symbol names,
  cheats and gamedata flags. `docs/knowledge-base/` starts as a packaged
  knowledge bundle and is materialized locally during setup.
- `projects/`: mod workspaces and project utilities. `projects/<name>/` is the outer working
  folder for notes, research, backups and test assets. The clean mod payload
  is normally `projects/<name>/<name>/`; only that inner payload folder is
  imported into TKVSC or TKMM.
- `tests/`: integrity checks, reusable harness cases and executable
  templates. `tests/results/` is local ephemeral output.
- `SETUP/`: repository bootstrap scripts.
- `tools/`: reusable tools. Read each tool's `tutorial.md` before use.
  `tools/README.md` is the inventory and status index.

## Setup boundary

Use the repository-local Python environment:

```bash
python SETUP/setup_repo_env.py
```

After setup, Python commands must use the root `.venv`. JavaScript
dependencies are local to their tool directory and installed from committed
lockfiles. Do not depend on global npm packages.

Machine-specific paths belong in ignored local configuration or environment
variables, never in tracked files. Do not use the user's real TKMM profile,
real Eden profile, real saves or real game installation as mutable test
state. Heavy tool installations and runtime state belong in machine-local
folders outside the repository.

## Project and payload contract

Before mod work, create or update `projects/<name>/brief.json` and run:

```bash
python projects/utils/modplan.py check projects/<name>/brief.json
```

Use this structure unless the user explicitly chooses another one:

```text
projects/<name>/              notes, research, backups, test assets
projects/<name>/<name>/       clean payload imported into TKVSC/TKMM
projects/<name>/<name>/romfs/ data mod files
projects/<name>/<name>/exefs/ exefs/code-mod outputs
projects/<name>/<name>/cheats/ cheat files when applicable
projects/<name>/<name>/subsdk/ subsdk payload when applicable
```

Do not mix notes, dumps, caches or test evidence into the inner payload.
After creating a payload, register it with `tkvsc_import_projects`. The
bridge scans nested payload folders and registration is idempotent.

## Knowledge and game truth

Consult `docs/knowledge-base/index.json` before reading topic files. Treat
knowledge as claims with trust levels, not automatic truth. Exact values
that affect edits must be checked against the game dump, the reference
spreadsheet or another explicit source. Never invent actor names, field
names, enum values, coordinates or file paths.

The game dump is read-only. Use it to learn how vanilla data is structured
before changing a value.

## TKVSC file operations

- `tkvsc_list` / `tkvsc_stat`: browse directories and archives.
- `tkvsc_read`: structured read, decoded to YAML. If output starts with
  `<Binary Data:`, use `tkvsc_read_raw`.
- `tkvsc_get` / `tkvsc_set` / `tkvsc_delete` with `keyPath`: prefer these
  for single-value changes.
- `tkvsc_write` / `tkvsc_write_raw` / `tkvsc_rename`: full writes/renames.
- Schemes: `sarc` for projects, `totk-dump` for the read-only game dump,
  `totk-disk` for loose files.

Archives are path segments, for example:

```text
romfs/Pack/Actor/X.pack.zs/Component/ShopParam/Y.bgyml
```

Never edit binary bytes directly when TKVSC can decode and re-encode the
format. Never copy, move or rename files in the user's folders outside the
bridge tools.

## Backups

Write tools snapshot files or archives automatically before the first
change. Do not manage those backups manually. `tkvsc_backup_info` reports
backup state. `tkvsc_refresh_backup` seals the current state as last known
good only after the user confirms that the current build does not crash
in-game.

## Exefs files

Exefs files such as pchtxt patches, cheats and loose binaries are not
reachable through the TKVSC schemes. Edit them only through:

```bash
node tools/tkvsc-aicli-bridge/exefs_patch.js write <file> <contentFile>
node tools/tkvsc-aicli-bridge/exefs_patch.js writeStr <file> "<content>"
node tools/tkvsc-aicli-bridge/exefs_patch.js status <file>
```

Use the matching backup, refresh and restore commands when needed. Validate
pchtxt content and never hand-edit loose binaries when a structured path
exists.

## After every write

1. Re-read the value with `tkvsc_get` or `tkvsc_read`.
2. Check types against sibling fields.
3. Verify referenced actors and files exist.
4. Match the exact key and type layout of neighboring rows in RSDB tables.
5. Record what was changed and what still needs in-game validation.

## Validation honesty

Never claim a mod works because it builds, boots, appears in a screenshot or
does not crash. A false positive is worse than an unfinished mod.

Accept only explicit evidence-backed verdicts:

- `proven`: the intended effect was measured or observed decisively in-game.
- `failed`: evidence contradicts the intended effect.
- `inconclusive`: evidence is ambiguous or insufficient.
- `blocked_system`: the environment or tooling prevented the test.
- `needs_human`: human judgment or input is required.
- `not_testable`: the current system cannot test the claim honestly.

Visual captures can support human audit, but they are not sufficient proof
by themselves for visual mods. Use controlled comparison, memory/state
evidence, save evidence or deterministic measurements whenever possible.
If you cannot validate something, ask the user for help instead of guessing.

## Isolated testing

Use TKMM only through the isolated mirror wrapper in `tools/tkmm-ai-env/`.
Use Eden only through `tools/eden-ai-env/edenctl.py` unless a tool tutorial
explicitly says otherwise. Test deployment must be isolated from the user's
normal profiles and saves.

A deployment hash, merge success, boot success or lack of exceptions is not
proof of mod effect. It is only setup evidence.

## Stop rules

Stop and ask the user when:

- required paths, keys, firmware, dumps or installations are missing;
- the only available evidence would be ambiguous;
- a tool would write outside the approved boundary;
- the bridge, TKMM mirror or Eden runtime is inconsistent;
- the requested change requires unsupported binary or copyrighted data;
- fixing the environment would require redesigning the system during mod work.

Prefer asking for help over silently failing or inventing a workaround.
