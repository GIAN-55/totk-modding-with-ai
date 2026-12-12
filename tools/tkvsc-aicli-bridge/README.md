# TKVSC Devin Bridge: VS Code extension

A VS Code extension that exposes the TKVSC API (TotK VS Code, by
BladesawStudios) as a local HTTP RPC server, plus a stdio MCP proxy so AI
agents (Devin CLI, or any MCP-capable agent) can read and write TOTK mod
project files through structured operations.

**Windows x64 only.** Requires VS Code with TKVSC installed and active.

## What it does

- `bridge.js` / `extension.js`, the extension: starts a localhost HTTP
  server (token-authenticated) exposing `tkvsc_*` operations: list/stat/
  read/read_raw/get/set/delete/write/write_raw/rename over schemes
  `sarc` (projects), `totk-dump` (game dump, read-only) and `totk-disk`.
  Archives (`.pack.zs` etc.) act as directories; TKVSC decodes
  byml/aamp/msbt/xlnk/bfres to YAML text.
- `mcp-stdio.js`, MCP server (stdio transport) that forwards tool calls
  to the HTTP bridge. This is what the AI agent runs.
- `rpc.js`, quick CLI helper for manual RPC calls.
- `keypath.js`, parser for keyPath expressions (`GoodsList[4].PriceOffset`).
- Automatic backups: write operations snapshot the file (or whole archive)
  into `<project>_backup/` before the first change, never overwritten.

## Setup

1. Install TKVSC in VS Code and open your TOTK mods workspace.
2. Install deps: `npm install` inside this folder.
3. Load this folder as a development extension. Merely copying it into the
   workspace is not enough: VS Code does not auto-load loose extension folders.
   If the workspace has a `Run TKVSC Bridge` launch configuration, F5 does
   this. From a shell, the equivalent is:

   ```bat
   code --new-window --extensionDevelopmentPath="<absolute-path-to>\tools\tkvsc-aicli-bridge" "<workspace-root>"
   ```

   Use the Extension Development Host window that opens; that is where the
   bridge runs. When the TKVSC API is ready, the extension writes
   `bridge-session.json` (port, token) next to itself.
4. Point your MCP client at `mcp-stdio.js`. Example config (Devin CLI,
   `.devin/mcp_config.json` at workspace root):

```json
{
  "mcpServers": {
    "tkvsc": {
      "command": "node",
      "args": ["./tools/tkvsc-aicli-bridge/mcp-stdio.js"]
    }
  }
}
```

5. `exefs_patch.js` (in this folder) handles pchtxt/cheats/loose binaries,
   which the tkvsc schemes cannot reach, with the same backup policy. From
   the repository root, invoke it as `node tools/tkvsc-aicli-bridge/exefs_patch.js …`.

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
- Configuración: `npm install` en esta carpeta y arrancar la carpeta como
  extensión de desarrollo. Copiarla al workspace no basta: VS Code no carga
  carpetas sueltas de extensiones al recargar. Equivalente por shell:

  ```bat
  code --new-window --extensionDevelopmentPath="<ruta-absoluta-a>\tools\tkvsc-aicli-bridge" "<raiz-del-workspace>"
  ```

  El bridge vive en la ventana Extension Development Host que se abre; cuando
  la API de TKVSC está lista escribe `bridge-session.json`. Después se apunta
  el cliente MCP a `mcp-stdio.js` (ejemplo de config arriba).