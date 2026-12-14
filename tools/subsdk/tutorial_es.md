# subsdk: mods de inyección de código C++ (exlaunch + devkitPro)

## Qué es

La toolchain para construir plugins subsdk: código C++ inyectado en el
proceso del juego en ejecución. Dos piezas: el framework de hooking
**exlaunch** (vive en `tools/subsdk/exlaunch/`) y la toolchain aarch64 gcc
**devkitPro/devkitA64** (a nivel de sistema, no en este repo).

## Para qué sirve

Mods que necesitan cambiar el CÓDIGO del juego en vez de sus DATOS:
hookear funciones, parchar lógica en runtime, leer estado vivo desde
dentro del proceso. Cuando un mod no se puede expresar como ediciones de
data del romfs (la mayoría de los mods complejos), este es el camino.
Estado: pipeline completo verificado end-to-end; el hello-world de
exlaunch compilado aquí arrancó en Eden con cero excepciones y logueó
desde dentro del juego.

## Obtención e instalación

1. **devkitPro devkitA64 + libnx**: instalar vía msys2 pacman con los
   repos dkp (`SigLevel=Never`, sin keyring; riesgo aceptado, HTTPS del
   servidor oficial). Queda en `C:\msys64\opt\devkitpro`.
   Upstream: devkitpro.org.
2. **exlaunch**: ya viene vendorado en `tools/subsdk/exlaunch/`.
   Upstream: github.com/shadowninja108/exlaunch.
3. **NO usar marshmallow** (el fork clang): su subsdk9 crashea en
   rtldInit dentro de Eden (cientos de errores de memoria no mapeada).
   exlaunch clásico pasa limpio; confirmado empíricamente.

## Setup (por máquina)

La configuración de TOTK ya está aplicada en `config.mk`:
PROGRAM_ID=0100F2C0115B6000, LOAD_KIND=Module, NPDM_JSON=application.json,
más `-Wno-error=non-c-typedef-for-linkage` en CXX_FLAGS (gcc moderno
convierte ese warning en error bajo el -Werror de exlaunch). Nada que
rehacer en una máquina nueva más allá de instalar devkitPro; verificar
con un build como el de abajo.

## Uso, para la IA

Build, exactamente así. Todo dentro del shell nativo de msys2, NO
git-bash: las variables de entorno exportadas no cruzan de git-bash al
make de msys2, y `/opt/devkitpro` no existe fuera de msys2:

```bash
/c/msys64/usr/bin/bash.exe -lc '
  export DEVKITPRO=/opt/devkitpro
  export PATH="/opt/devkitpro/devkitA64/bin:/opt/devkitpro/tools/bin:$PATH"
  cd "<ruta absoluta a tools/subsdk/exlaunch>"
  make -j8 2>&1 | tail -5'
```

Éxito = `deploy/subsdk9` (~61 KB hello-world) + `deploy/main.npdm`.
Los warnings "Failed to get program_id" de npdm son cosméticos.

El código del mod vive en `source/program/main.cpp`; la documentación de
exlaunch cubre los macros de hook (HOOK_DEFINE_TRAMPOLINE etc.).

Smoke test en Eden: con el `.venv` del repositorio activo, ejecutar
`python smoke_test.py <dir con subsdk9+main.npdm> --eden-exe <eden.exe>
--game <imagen-del-juego> --load-dir <load-dir-aislado> --log-file <log-aislado>`.
Las variables equivalentes son `EDEN_EXE`, `TOTK_GAME`, `EDEN_TEST_LOAD_DIR`
y `EDEN_TEST_LOG`. El script automatiza deploy, boot, análisis de log,
cierre del proceso y borrado únicamente de su propia carpeta de test. Usar
un runtime de pruebas aislado, nunca el perfil real `%APPDATA%/eden` del
usuario. Los pasos manuales como referencia de lo que hace el script:

1. Copiar `deploy/subsdk9` y `deploy/main.npdm` a
   `<eden config>\load\0100F2C0115B6000\<nombre-test>\exefs\`.
2. Lanzar la GUI de Eden con el argumento del juego (`eden-cli` NO
   funciona; Start-Process de powershell se cuelga desde git-bash; usar
   Popen de python con creation flags detached).
3. Esperar 60-90 s, leer `<eden config>\log\eden_log.txt`:
   - éxito: líneas `[exlaunch|exlaunch] Inspecting memory layout` y cero
     `ExceptionRaised`;
   - fallo (el patrón marshmallow): rtldInit repetido, cientos de
     `HW.Memory Unmapped`.
4. Detener el proceso de prueba por PID y borrar únicamente la carpeta de test creada por el script.

## Uso, para el humano

Nada que operar: compilar y desplegar es trabajo de la IA. Si quieres
escribir o revisar la lógica C++ en sí, el archivo a mirar es
`tools/subsdk/exlaunch/source/program/main.cpp`; con C++ básico alcanza
para hooks simples.

## Créditos

- **exlaunch** por **shadowninja108** (y contribuidores): el framework de
  hooking sobre el que todo esto se construye.
- **devkitPro/devkitA64/libnx**: la organización devkitPro.
- exlaunch tiene licencia MIT; revisar los repos upstream para detalles.
