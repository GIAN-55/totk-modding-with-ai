# Ghidra 12.2 — análisis RE del NSO (uso ocasional, ya no crítico)

Usado en la investigación de NoUltraGlue. El proyecto analizado vive en
projects/noultraglue/ghidra*. Hoy el RE manual está mayormente sustituido por
el CSV de símbolos de la comunidad (docs/reference/exking_symbols.csv — 137k
símbolos 1.2.1) — greppar el CSV antes de abrir Ghidra.

## Cuándo sigue siendo necesario

- Ver el CÓDIGO descompilado de una función concreta (el CSV da nombres e
  offsets, no la lógica). Ej: entender qué hace UltraHandVoxelRenderer::draw
  antes de decidir el patch.
- Verificar el contexto de instrucciones alrededor de un offset de patch.

## Uso humano

`ghidraRun.bat` — el proyecto noultraglue ya tiene el NSO de 1.2.1 cargado
y analizado (el análisis completo toma ~1h, no repetir). Los scripts de
importación de símbolos viven en projects/noultraglue/.

## Uso IA

Headless: `support/analyzeHeadless` con scripts — ver proyectos previos.
Para consultas rápidas preferir: CSV de símbolos + nso_text_121.bin (dump
crudo de .text en tools/gdb/) leído con un desensamblador capstone en python
— mucho más rápido que levantar Ghidra para una sola función.
