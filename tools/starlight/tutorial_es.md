# Starlight: editor de mapas, terreno y colisión

## Estado

Workflow avanzado opcional de GUI. Starlight no forma parte del camino mínimo
activo de mod-dev y no hace falta para mods romfs normales de datos.

El repositorio solo contiene scripts de build, fuentes de shims y
documentación. El checkout de fuente GPL, SDK portable, dependencias, editor
compilado y outputs de build son machine-local y viven fuera del repositorio.

Home local por defecto en Windows:

```text
%LOCALAPPDATA%/totk-modding-ai/starlight
```

Se puede sobreescribir con `STARLIGHT_HOME` antes de compilar.

## Para qué sirve

Edición espacial de mapas, terreno/colisión, navmesh y colocación visual.
Prefiere ediciones de datos scripteadas con TKVSC para cambios simples de
actores o parámetros. Usa Starlight solo cuando la edición visual espacial
sea el objetivo.

## Build

Desde la raíz del repositorio o `tools/starlight`, ejecuta:

```bat
tools\starlight\build-starlight.bat
```

El script espera este layout bajo `STARLIGHT_HOME`:

```text
src/               checkout fuente y árbol de build de Starlight
winsdk-portable/   SDK portable materializado con xwin
bin/               shims generados rc.exe y mt.exe
```

Usa un drive virtual corto, por defecto `S:`, porque MSVC no soporta las
rutas Windows profundas. Se puede cambiar con `STARLIGHT_DRIVE` si `S:` no
está disponible. Los shims `rc.exe` y `mt.exe` son outputs compilados y se
bootstrappean desde las fuentes C versionadas en `tools/starlight/bin/`
cuando faltan.

MSVC y msys2 siguen siendo prerrequisitos de máquina. Las variables
configurables son `MSVC`, `MSYS2_BIN`, `WINDRES`, `STARLIGHT_HOME` y
`STARLIGHT_DRIVE`. El build no está verificado actualmente desde un clon
limpio.

## Reglas de uso

- No trates un build exitoso o el lanzamiento del editor como validación de
  un mod.
- Verifica cada resultado de mapa/colisión dentro del juego.
- No devuelvas contenido pesado de Starlight al repositorio.
- No uses Starlight como parte del pipeline mínimo automatizado de mod-dev.

## Créditos

Starlight por MrMystery-Official y contribuidores, GPL3. Los binarios
oficiales se distribuyen mediante el Patreon del autor; la fuente GPL hace
posible un build local. Los shims de build y workarounds de toolchain Windows
se desarrollaron dentro de este proyecto.
