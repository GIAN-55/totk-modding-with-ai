# GDB stub debugging de Eden — cliente persistente (VERIFICADO en sesiones RE)

Eden (nightly — NO 0.2.0 stable, ese build crashea TOTK al boot por el assert
fsp_srv SaveDataSpaceId::Temporary) expone un stub GDB remoto en TCP 6543.
Herramientas aquí: `daemon.py` (cliente persistente), `rsp.py` (clase RSP),
`scan.py` (escaneos). Scripts rescatados de la volátil C:/tmp/dbg — ESTA es su
casa permanente.

## Reglas duras (violarlas mata la sesión)

- **NUNCA desconectar el socket**: al cerrarse el cliente, el stub se detiene
  y el juego se congela. UNA conexión persistente por sesión.
- El proceso invitado se suspende al arrancar hasta que el debugger envía `c`.
- No halt/scan durante boot (regiones no mapeadas spamean y pueden romper el stub).
- Usar breakpoints software (Z0), no hardware (Z1).

## Uso

1. Activar "Enable GDB Stub" (puerto 6543) en ajustes de Eden y lanzar el juego.
2. `python daemon.py` en background — conecta, continúa el boot, queda attached.
3. Comandos por archivos: escribir una línea en `cmd.txt`, leer `res.txt`:
   `m <addr> <len>` leer memoria · `bp/rbp <addr>` breakpoints · `wp/rwp`
   watchpoints · `c` continuar · `stop` halt · `wait <s>` esperar stop ·
   `q qOffsets` → TextSeg = base del NSO en runtime.
4. `daemon.py` usa por defecto cmd.txt/res.txt en CWD — lanzarlo desde un dir
   de scratch del proyecto activo (ej. `projects/<mod>/dbg/`).

## Offsets

- NSO 1.2.1 .text: offsets de archivo = offsets pchtxt; guest = TextSeg+offset.
- Símbolos: `docs/reference/exking_symbols.csv` (137k símbolos, 1.2.1).
- Notas RE del glue: `projects/noultraglue/GLUE_RE_NOTES.md`.
- La relación `memoria ≈ 0x80019000 + file_offset` quedó parcialmente
  confirmada — VERIFICAR con qOffsets en cada sitio, no asumir.
