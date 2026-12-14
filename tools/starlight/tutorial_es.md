# Starlight: editor de mapas, terreno y colisión

## Qué es

Un editor standalone de contenido de overworld de TOTK: mapas, terreno,
generación de colisión, navmesh y edición AINB. Licencia GPL3; los
binarios oficiales están detrás de Patreon, así que este repositorio
lleva un build local desde la fuente GPL. `src/rootDir/Starlight.exe` es el
editor compilado.

## Para qué sirve

Colocar y editar actores en el overworld, editar terreno y colisión, el
trabajo visual pesado de los mods de mapa. Alternativa/complemento de
PhysicsTool (que también hace mapas). No todo lo necesita: colocaciones
simples de actores se pueden scriptear vía ediciones de data con TKVSC;
usar Starlight cuando la edición visual y espacial es el punto.

## Obtención e instalación

Dos caminos:

1. **Usar la copia ya compilada**: si `src/rootDir/Starlight.exe` existe en
   esta máquina, no hay nada que hacer. (El binario es local a la
   máquina, no está en git.)
2. **Recompilar desde la fuente** (necesario en una máquina nueva):
   fuente en `src/`, originalmente de
   github.com/MrMystery-Official/Starlight-Dev (GPL3). Ejecutar
   `build-starlight.bat` una vez que la toolchain de abajo está en pie.

## Setup (por máquina, la IA puede hacerlo)

La toolchain es deliberadamente libre de admin. Piezas:

1. **MSVC** de Visual Studio Community (cualquier versión reciente ya
   presente en una máquina de desarrollo).
2. **Windows SDK portable** en `winsdk-portable/`, materializado con xwin
   (sin admin; el instalador normal del SDK se cuelga en un prompt UAC
   invisible). xwin debe correr con `--include-debug-libs`: el
   try-compile de cmake usa el CRT de debug incluso en builds Release.
   El error final de symlinks de xwin (privilegio 1314) es cosmético.
3. **Shim de rc.exe** (`bin/rc.exe`, fuente `bin/rcshim.c`): traduce
   flags estilo rc a windres de msys2, porque xwin no trae las
   herramientas bin del SDK y llvm-rc de msys2 está roto en algunas
   máquinas. El shim debe producir formato .res real (`-O res`), no
   coff, y transcodifica el script rc UTF-16 que genera link.exe. No
   "corregir" las barras forward de su fuente a backslashes.
4. **Shim de mt.exe** (`bin/mt.exe`, fuente `bin/mtshim.c`): copia no-op
   del manifiesto; llvm-mt está igualmente roto y el embedding del
   manifiesto es cosmético aquí.
5. **ninja** del ucrt64 de msys2.
6. **Drive virtual S:** `subst S: "<ruta abs a tools\starlight>"` antes
   de cada build (por usuario, se pierde al reiniciar). Requerido porque
   la ruta real excede MAX_PATH y cl.exe falla con errores C1083
   crípticos en paths profundos de .obj. NO usar junction: cmake lo
   canonicaliza y no sirve.
7. Los argumentos `-D` de cmake deben usar siempre barras forward
   (`S:/bin/rc.exe`); las secuencias backslash corrompen strings de cmake.
8. Las dependencias en `src/libs/` se auto-clonan durante cmake. Si un
   clon falla en checkout, es la trampa de longpaths de Windows: entrar
   al repo y `git -c core.longpaths=true restore --source=HEAD :/`.
9. imgui-node-editor está pineado en los archivos de build porque upstream
   quitó API que Starlight usa; no despinear.

Rutas configurables: `build-env.bat` acepta `MSVC` (la ruta completa de
la toolchain VC, por ejemplo `...\VC\Tools\MSVC\<versión>`) y `MSYS2_BIN`
como variables de entorno, el shim de rc acepta `WINDRES` para el
ejecutable de windres, y `build-starlight.bat` acepta `STARLIGHT_DRIVE`
para la letra del drive virtual. Sus valores por defecto son rutas de
referencia de la máquina donde se montó esta toolchain, no asunciones
portables: sobreescríbelas por máquina antes de compilar. Instalar el
compilador, el SDK y las dependencias sigue siendo un prerrequisito
manual documentado arriba; no está automatizado ni es un build verificado
desde un clon limpio. Los shims nativos en `bin/` ya están compilados y
no necesitan recompilarse.

Verificación: `src/rootDir/Starlight.exe` compila (~7 MB) y su ventana abre
y se mantiene estable.

## Uso, para la IA

Herramienta solo-GUI, sin CLI documentado. El flujo que funciona:

- Preparar ediciones de data con scripting TKVSC donde se pueda (los
  archivos de escena `.banc` son data; la colocación de coordenadas en
  batch es mejor scripteada que arrastrada a mano).
- Reservar Starlight para edición espacial/visual y para lo que solo él
  hace (terreno, generación de colisión, navmesh, hash transformers para
  nombres de actores nuevos).
- La verificación es siempre en el juego: recargar la escena en Eden
  (fast travel o título+save) y confirmar que los actores aparecen y se
  comportan.

## Uso, para el humano

Aplicación de escritorio normal: abrir los archivos de mapa (pedirá la
ubicación del dumpeo romfs), editar visualmente, guardar. Si la IA
preparó una escena, tú solo haces los ajustes espaciales finos. Los
rebuilds tras reinicios necesitan recrear el drive S: (la IA o
`build-starlight.bat` te lo indicarán).

## Créditos

- **Starlight** por **MrMystery-Official** y contribuidores
  (github.com/MrMystery-Official/Starlight-Dev), GPL3. Los binarios
  oficiales se distribuyen vía el Patreon del autor; la licencia GPL es
  lo que hace posible este build local.
- Shims de build y workarounds de toolchain: desarrollados dentro de
  este proyecto.
