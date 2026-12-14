# Ghidra: ingeniería inversa del binario del juego

## Qué es

La suite de ingeniería inversa open-source de la NSA, usada aquí para
análisis profundo ocasional del ejecutable principal de TOTK (NSO). La
instalación vive en esta carpeta en las máquinas donde está configurada;
los binarios no están en git.

## Para qué sirve

Uso ocasional solamente. La mayor parte del RE manual está reemplazado por
el CSV de símbolos comunitario (`docs/reference/exking_symbols.csv`, 137k
símbolos nombrados para 1.2.1); grepear el CSV antes de abrir Ghidra.
Ghidra aún se necesita para:

- Leer el CÓDIGO decompilado de una función específica (el CSV da nombres
  y offsets, no lógica).
- Verificar el contexto de instrucciones alrededor de un offset de parche.

## Obtención e instalación

Release 12.2 de ghidra-sre.org o github.com/NationalSecurityAgency/ghidra.
Descomprimir aquí. Requiere Java 17+ (21 según la versión).

## Setup (por máquina)

Nada más allá del unzip y Java. Los proyectos de análisis del NSO son por
mod y viven en `projects/<nombre>/`, no aquí.

## Uso, para la IA

- Análisis headless: `support/analyzeHeadless` con scripts. El análisis
  completo del NSO tarda alrededor de una hora.
- Los scripts reusables viven en `scripts/`:
  - `ListProgs.java`: smoke test headless.
  - `DumpMem.java <out.txt>`: inventario de bloques de memoria.
  - `DecompileList.java <out.txt> <addr...>`: decompila funciones por dirección.
  - `DumpVtable.java <out.txt> <addr...>`: inspecciona slots de vtables.
  Las rutas de salida son argumentos explícitos; no uses scripts con rutas
  hardcodeadas de una máquina concreta.
- Para preguntas rápidas, preferir el camino rápido: CSV de símbolos +
  `nso_text_121.bin` (dump crudo del .text, ver el tutorial de gdb) leído
  con un desensamblador capstone en python. Mucho más rápido que arrancar
  Ghidra por una función.
- Las direcciones vivas vienen del stub GDB (`qOffsets`), nunca de
  suposiciones estáticas.

## Uso, para el humano

`ghidraRun.bat` para la GUI. Importar el NSO y correr el análisis completo
cuando una tarea realmente necesite decompilación. Expectativa realista:
es herramienta de especialista; la IA te dirá cuándo una tarea realmente
la necesita.

## Créditos

- **Ghidra** por la **National Security Agency** (NSA), Apache 2.0,
  ghidra-sre.org.
