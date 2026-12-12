# TOTK EventEditor v1.3.4 — eventflows .bfevfl (VERIFICADO arranque GUI)

Editor visual de eventflows: la lógica de eventos/cinemáticas/recuerdos/quests
del juego son DATOS editables, no código. Exe:
`app/TOTK Event Editor/TOTK Event Editor.exe` — arranca y se mantiene vivo
(smoke test 2025-12). Fork activo de cargocult-mods.

## Para qué sirve en nuestros mods

- Geoglifos/recuerdos: los triggers de memorias son eventflows — candidato a
  romfs puro sin tocar exefs.
- NPCs/quests custom: diálogo + lógica de evento.
- restite.org permite visualizar eventflows online para entenderlos antes de
  editar.

## Uso humano

GUI estándar: abrir el `.bfevfl` (o `.bfevfl.zs` — descomprimir antes si el
tool no lo hace), editar grafo de nodos, guardar. Los eventflows viven en el
romfs bajo `Event/`. requiere dump del romfs para referencia.

## Uso IA/automatización

- Sin CLI documentado — la edición es GUI/manual. La IA puede: leer el formato
  (es BYML-like, TKVSC potencialmente lo decodifica), preparar el archivo,
  y dejar la edición fina de grafos al humano; o automatizar ediciones simples
  vía TKVSC si el formato es soportado.
- Verificación: reabrir el archivo en el editor tras editar + cargar la escena
  en Eden y disparar el evento.

Nota IA: el bundle incluye el código python fuente en 
(maneja zstd de TOTK nativamente — totk_zs.py) — potencialmente reutilizable
para scripting headless del formato bfevfl sin pasar por la GUI.

## Limitaciones

- Auto Layout de grafos en desarrollo.
- No edita MSBT (diálogos) — para eso MSBT Editor o TKVSC.
