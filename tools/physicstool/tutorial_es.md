# PhysicsTool: parámetros de físicas y edición de mapas

## Qué es

Un editor GUI de data de físicas de TOTK que además incluye edición de
mapas (MainField, shrines). Mantenido activamente. Ejecutable en una máquina preparada:
`%LOCALAPPDATA%/totk-modding-ai/physicstool/app/PhysicsTool-2.3.0-win-x64/PhysicsTool.exe`.

## Para qué sirve

- Parámetros de tela/físicas de actores (mods de físicas).
- Colocar y mover actores en escenas visualmente, alternativa o
  complemento de Starlight.
- Generación/edición de colisión en algunos flujos.

## Obtención e instalación

Release `2.3.0 win-x64` de github.com/KB0MB/PhysicsTool. Descomprimir en
`%LOCALAPPDATA%/totk-modding-ai/physicstool/app/`. Sin instalador, sin admin. Hay tutoriales de usuario en gamebanana.

## Setup (por máquina)

En la primera corrida la herramienta pide la ubicación del dumpeo romfs;
apuntarla al dumpeo del juego del usuario. Nada más.

## Uso, para la IA

Solo GUI para edición fina. La división efectiva:

- La IA pre-procesa archivos de escena `.banc`/`.byml` con TKVSC (son
  data; la colocación de coordenadas en batch es mejor scripteada que
  arrastrada a mano).
- PhysicsTool es para verificación visual y trabajo manual fino del
  humano, no para las ediciones batch de la IA.
- Verificación: recargar la escena en Eden (fast travel o título+save) y
  confirmar que el actor aparece y se comporta.

## Uso, para el humano

GUI estándar. Cargar los archivos de físicas de mapa o actor, editar,
guardar. El repo upstream y gamebanana tienen tutoriales si quieres
profundidad; en sesiones típicas la IA prepara todo y tú solo ajustas
visualmente.

## Créditos

- **PhysicsTool** por **KB0MB** (github.com/KB0MB/PhysicsTool), mantenido
  activamente.
