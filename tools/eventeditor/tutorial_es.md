# TOTK EventEditor: edición de eventflows (.bfevfl)

## Qué es

Un editor visual de eventflows de TOTK: la lógica de eventos, cinemáticas,
recuerdos y quests, que en este juego es DATA editable, no código.
Ejecutable en una máquina preparada:
`%LOCALAPPDATA%/totk-modding-ai/eventeditor/app/TOTK Event Editor/TOTK Event Editor.exe`.

## Para qué sirve

- Triggers de recuerdos/geoglifos y similares: son eventflows, candidatos
  a modding puro de romfs sin tocar exefs.
- Lógica custom de NPCs/quests: flujo de diálogo, ramificación de eventos.
- Entender cómo funciona un evento vanilla antes de modificarlo (el
  visor web restite.org también sirve para eso).

## Obtención e instalación

Descargar el bundle de release de
github.com/cargocult-mods/totk-event-editor (fork activo; el upstream
original está enlazado en docs/COMMUNITY_TOOLS.md). Descomprimir en
`%LOCALAPPDATA%/totk-modding-ai/eventeditor/app/`. Sin instalador, sin admin.

## Setup (por máquina)

Nada más allá de descomprimir. La primera corrida no necesita
configuración especial. Tener el dumpeo romfs del juego a mano como
material de referencia; el editor no lo requiere pero trabajar sin
referencia vanilla es ir a ciegas.

## Uso, para la IA

- Sin CLI documentado; la edición fina de grafos es GUI/manual.
- Lo que la IA sí puede hacer headless: leer el formato (tipo BYML; TKVSC
  potencialmente lo decodifica), preparar archivos, hacer ediciones
  estructuradas simples vía TKVSC si el formato está soportado, y dejar
  el trabajo fino de grafo al humano.
- El bundle incluye el código fuente python de la herramienta, que maneja
  zstd de TOTK nativamente (`totk_zs.py`); reusable para scripting
  headless del formato bfevfl sin la GUI.
- Verificación: reabrir el archivo en el editor tras editar, luego cargar
  la escena en Eden y disparar el evento.

## Uso, para el humano

GUI estándar: abrir el `.bfevfl` (descomprimir el `.zs` primero si el
build que tienes no lo hace), editar el grafo de nodos, guardar. Los
eventflows viven en el romfs bajo `Event/`. El auto-layout de grafos aún
es limitado upstream; espera algo de arreglo manual de nodos.

## Créditos

- **TOTK Event Editor**, autores originales y fork de mantenimiento activo
  por **cargocult-mods** (github.com/cargocult-mods/totk-event-editor).
- restite.org por el visor online de eventflows usado como referencia.
