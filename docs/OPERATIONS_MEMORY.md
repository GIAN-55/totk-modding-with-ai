# Operations memory

Frequent operations and their current practical notes. This file is public
operational memory, not a development diary. Update it when a command or
procedure is verified in the public environment.

## Repository setup

```bash
python SETUP/setup_repo_env.py
python tests/doctor.py
```

Creates `.venv`, installs locked dependencies and materializes the public
knowledge bundle on first use. Doctor is read-only and separates required
setup from optional local tools.

## TKVSC bridge

```bash
node tools/tkvsc-aicli-bridge/bridgectl.js status
node tools/tkvsc-aicli-bridge/bridgectl.js start
```

Use the bridge for structured project and dump access. If it is not running,
start it only when bridge work is needed. Do not copy or binary-edit game
files manually when TKVSC can decode them.

## Knowledge base

```bash
python docs/knowledge-base/scripts/knowledge_bootstrap.py docs/knowledge-base/knowledge_bundle.public.zip
```

Materializes the public knowledge bundle into the ignored loose tree. Start
from `docs/knowledge-base/index.json`. Bulk spreadsheet rows are in
`docs/game-data/` or local exports, not inside the public zip.

## TKMM mirror

```bash
python tools/tkmm-ai-env/setup_tkmm_ai_env.py --source "C:/path/to/TKMM" --verify
python tools/tkmm-ai-env/tkmmcli.py mods profiles
```

The mirror is machine-local and disposable. Never merge experimental mods in
the user's real TKMM profile. Treat merge behavior as evidence only when the
output exists and has been inspected.

## Eden test runtime

```bash
python tools/eden-ai-env/setup_eden_ai_env.py --eden-exe "C:/path/to/Eden/eden.exe" --game "C:/path/to/TOTK.nsp" --eden-home "%APPDATA%/eden"
python tools/eden-ai-env/edenctl.py doctor
```

The runtime is isolated and machine-local. The configured Eden home is a
read-only source for initial state. Boot success is not mod-effect evidence.

## Validation rule

Record exact commands, inputs and evidence. If a procedure is ambiguous,
write that it is ambiguous instead of upgrading it to a success memory.
