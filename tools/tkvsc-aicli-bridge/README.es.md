# TKVSC Devin Bridge: extensión de VS Code

Variante en español de `README.md`. La fuente técnica principal y autoritativa
es la versión inglesa.

Extensión de VS Code que expone la API de TKVSC como servidor RPC HTTP local,
más un proxy MCP stdio para que agentes de IA puedan leer y escribir archivos
de proyectos de mods de TOTK mediante operaciones estructuradas.

**Solo Windows x64.** Requiere VS Code con TKVSC instalado y activo.

## Seguridad y backups

- El servidor HTTP solo escucha en `127.0.0.1`, con token aleatorio por sesión.
- Hay backups automáticos en `<project>_backup/` antes de la primera escritura.
- El dump del juego es read-only.
- Las escrituras pasan por los encoders de TKVSC, por lo que zstd, BYML y SARC
  quedan correctamente reconstruidos.

## Configuración resumida

1. Instalar TKVSC en VS Code y abrir el workspace de mods de TOTK.
2. Instalar dependencias con `npm ci` dentro de esta carpeta, o ejecutar
   `python tools/setup_repo_env.py` desde la raíz del repositorio.
3. Arrancar la carpeta como extensión de desarrollo. Copiarla al workspace no
   basta: VS Code no carga carpetas sueltas de extensiones al recargar.

   ```bat
   code --new-window --extensionDevelopmentPath="<ruta-absoluta-a>\tools\tkvsc-aicli-bridge" "<raiz-del-workspace>"
   ```

   El bridge vive en la ventana Extension Development Host que se abre. Cuando
   la API de TKVSC está lista, escribe `bridge-session.json` con puerto y token.
4. Apuntar el cliente MCP a `mcp-stdio.js`.
5. Usar `exefs_patch.js` para pchtxt, cheats y binarios sueltos que no cubren
   los esquemas TKVSC.
