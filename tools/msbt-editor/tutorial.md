# MSBT Editor (AeonSake) — diálogos/texto — NO ARRANCA en esta máquina (2025-12)

Exe: `app/current/MSBT Editor.exe` (lanzador velopack en `app/MSBT Editor.exe`).
Estado: **el proceso muere silenciosamente al arrancar** (Electron, rc=0 sin
ventana ni error; el updater velopack sí corre y relanza el exe pero éste muere).
No diagnosticado — posible problema de Electron/GPU en este entorno.

## Alternativa que SÍ funciona: TKVSC

**TKVSC ya lee/escribe MSBT** (el bridge lo decodifica a YAML). Para los mods
de texto/diálogo el canal principal es el bridge `tkvsc_read`/`tkvsc_write`
sobre los `.msbt` dentro de los `.pack.zs` — verificado en uso real. El editor
GUI es nice-to-have para edición humana cómoda, no un requisito.

## Si se retoma el diagnóstico

Probar: `--no-sandbox`, `--disable-gpu`, variables `ELECTRON_ENABLE_LOGGING=1`,
o la versión instalable en vez de la portable. Upstream:
msbt-editor.aeonsake.com (GitLab, activo).
