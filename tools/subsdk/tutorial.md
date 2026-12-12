# Toolchain subsdk: exlaunch + devkitPro (VERIFICADO en Eden 2025-12-12)

Compila plugins subsdk (código C++ inyectado en el proceso del juego) para
TOTK 1.2.1. **Estado: pipeline completo verificado end-to-end** — el hello-world
de exlaunch compilado aquí booteó en Eden con 0 excepciones y escribió su log
de inicialización dentro del juego.

## Qué es qué

- **exlaunch** (`tools/subsdk/exlaunch/`): framework de hooks de shadowninja108.
  El código del mod vive en `source/program/main.cpp`. Produce `subsdk9` +
  `main.npdm`.
- **devkitPro/devkitA64** (`C:\msys64\opt\devkitpro\`): toolchain gcc aarch64 +
  libnx. Instalado vía pacman de msys2 con los repos dkp (SigLevel=Never —
  sin keyring; riesgo aceptado, paquetes por HTTPS del servidor oficial).
- **NO USAR marshmallow**: el subsdk9 que produce crashea en rtldInit dentro de
  Eden (cientos de unmapped-memory errors, excepciones repetidas). El mismo
  test con exlaunch clásico pasa limpio. Confirmado empíricamente.

## Build (uso IA/automatización) — exactamente así

Todo dentro del shell nativo de msys2. NO desde git-bash: las variables de
entorno exportadas no cruzan git-bash→msys2-make, y `/opt/devkitpro` no existe
fuera de msys2. Errores trampa que esto evita: "Please set DEVKITPRO",
"Cannot create temporary file in C:\Windows\: Permission denied".

```bash
/c/msys64/usr/bin/bash.exe -lc '
  export DEVKITPRO=/opt/devkitpro
  export PATH="/opt/devkitpro/devkitA64/bin:/opt/devkitpro/tools/bin:$PATH"
  cd "/c/Users/giang/Desktop/PERSONAL/JUEGOS/ZELDA TOTK/mods/Todos los mods/COMISSIONS or SELF MADE/tkvsc-devin-bridge/tools/subsdk/exlaunch"
  make -j8 2>&1 | tail -5'
```

Éxito = `deploy/subsdk9` (~61 KB hello-world) + `deploy/main.npdm` (~1516 B).
Warnings "Failed to get program_id" del npdm son cosméticos.

Config TOTK ya aplicada en `config.mk`: PROGRAM_ID=0100F2C0115B6000,
LOAD_KIND=Module, NPDM_JSON=application.json (con title_id TOTK corregido),
CXX_FLAGS con `-Wno-error=non-c-typedef-for-linkage` (necesario: gcc moderno
convierte ese warning en error con el -Werror de exlaunch).

## Smoke test en Eden — exactamente así

**Atajo: uso: python smoke_test.py <dir con subsdk9+main.npdm> [min espera]** automatiza todo lo
de abajo (deploy, boot, análisis, kill, limpieza). Lo manual queda como
referencia de qué hace el script:

1. Copiar `deploy/subsdk9` y `deploy/main.npdm` a
   `C:\Users\giang\AppData\Roaming\eden\load\0100F2C0115B6000\<nombre-test>\exefs\`
2. Lanzar Eden. **eden-cli NO FUNCIONA** (muere en init de Vulkan en cualquier
   modo no interactivo). Usar la GUI con argumento de juego:
   ```python
   import subprocess
   subprocess.Popen([
     r'C:\Users\giang\Desktop\PERSONAL\JUEGOS\ZELDA TOTK\Eden\eden.exe',
     '-g',
     r'C:\Users\giang\Desktop\PERSONAL\JUEGOS\ZELDA TOTK\TOTK [0100F2C0115B6000][v0].xci'
   ], creationflags=0x8|0x200, close_fds=True)  # DETACHED+NEW_PG
   ```
   powershell Start-Process cuelga/falla desde git-bash; python Popen sí va.
   `(cmd &)` en bash mata al hijo al salir el shell.
3. Esperar 60-90s. Leer `C:\Users\giang\AppData\Roaming\eden\log\eden_log.txt`:
   - ÉXITO: líneas `[exlaunch|exlaunch] Inspecting memory layout` / module scan
     vía OutputDebugString, 0 `ExceptionRaised`, 0 `Unmapped`.
   - FALLO (patrón marshmallow): rtldInit repetido, cientos de
     `HW.Memory Unmapped`, excepciones con pc en el rango del subsdk.
4. Matar: `taskkill /IM eden.exe /F`. Borrar el dir de test de `load/`.
   El juego queda en título/menú — el log deja de crecer, es normal.

Importante: los mods en `load/<tid>/` se activan TODOS salvo que estén en
[DisabledAddOns] de `eden/config/qt-config.ini` (sección indexada por juego).
Al testear, retirar otros dirs de test y confirmar qué está habilitado.
Estado actual: TKMM existe en load/ pero está disabled en la config.

## Escribir un mod nuevo

1. Copiar `tools/subsdk/exlaunch/` a `projects/<mod>/exlaunch` (o trabajar
   in-place si es experimento). El código va en `source/program/main.cpp`.
2. Hooks: ver el ejemplo StubCopyright en main.cpp — HOOK_DEFINE_TRAMPOLINE/
   REPLACE + InstallAtOffset(main+offset) para funciones del juego, usando
   offsets del CSV de símbolos `docs/reference/exking_symbols.csv` (1.2.1).
3. Build + smoke test como arriba. Iteración: solo cambia subsdk9, el npdm es
   reutilizable entre mods (mismo title_id).

## Verificación mínima tras cualquier cambio de toolchain

Rebuild hello-world sin tocar main.cpp → smoke test → exlaunch presente en
log sin excepciones. Si eso pasa, el toolchain está sano y cualquier crash
posterior es del código del mod, no del entorno.
