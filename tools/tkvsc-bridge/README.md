# TKVSC Devin Bridge — VS Code extension

A VS Code extension that exposes the TKVSC API (TotK VS Code, by
BladesawStudios) as a local HTTP RPC server, plus a stdio MCP proxy so AI
agents (Devin CLI, or any MCP-capable agent) can read and write TOTK mod
project files through structured operations.

**Windows x64 only.** Requires VS Code with TKVSC installed and active.

## What it does

- `bridge.js` / `extension.js` — the extension: starts a localhost HTTP
  server (token-authenticated) exposing `tkvsc_*` operations: list/stat/
  read/read_raw/get/set/delete/write/write_raw/rename over schemes
  `sarc` (projects), `totk-dump` (game dump, read-only) and `totk-disk`.
  Archives (`.pack.zs` etc.) act as directories; TKVSC decodes
  byml/aamp/msbt/xlnk/bfres to YAML text.
- `mcp-stdio.js` — MCP server (stdio transport) that forwards tool calls
  to the HTTP bridge. This is what the AI agent runs.
- `rpc.js` — quick CLI helper for manual RPC calls.
- `keypath.js` — parser for keyPath expressions (`GoodsList[4].PriceOffset`).
- Automatic backups: write operations snapshot the file (or whole archive)
  into `<project>_backup/` before the first change — never overwritten.

## Setup

1. Install TKVSC in VS Code and open your TOTK mods workspace.
2. Copy this folder into your workspace (or load it as a dev extension).
3. Install deps: `npm install` inside this folder.
4. Reload VS Code. The extension activates on startup and writes
   `bridge-session.json` (port, token) next to itself.
5. Point your MCP client at `mcp-stdio.js`. Example config (Devin CLI,
   `.devin/mcp_config.json` at workspace root):

```json
{
  "mcpServers": {
    "tkvsc": {
      "command": "node",
      "args": ["./tools/tkvsc-bridge/mcp-stdio.js"]
    }
  }
}
```

6. `exefs_patch.js` (repo root) handles pchtxt/cheats/loose binaries,
   which the tkvsc schemes cannot reach, with the same backup policy.

## Safety model

- The HTTP server binds to 127.0.0.1 only, with a random per-session token.
- The game dump scheme is read-only.
- Every write goes through TKVSC's own encoders (never raw binary edits),
  so zstd compression, BYML headers and SARC repacking stay correct.

---

## Español

Extensión de VS Code que expone la API de TKVSC como servidor RPC HTTP
local, más un proxy MCP stdio para que agentes de IA (Devin CLI o cualquier
agente MCP) puedan leer y escribir archivos de proyectos de mods de TOTK
con operaciones estructuradas.

**Solo Windows x64.** Requiere VS Code con TKVSC instalado y activo.

- El servidor HTTP solo escucha en 127.0.0.1 con token aleatorio por sesión.
- Backups automáticos en `<project>_backup/` antes de la primera escritura.
- El dump del juego es read-only; las escrituras pasan por los encoders de
  TKVSC (zstd, BYML, SARC correctos).
- Configuración: `npm install` en esta carpeta, recargar VS Code, y apuntar
  el cliente MCP a `mcp-stdio.js` (ejemplo de config arriba).
