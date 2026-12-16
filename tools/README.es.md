# tools/: herramientas de modding y testing

Este índice clasifica la superficie de herramientas. Que algo esté en
`tools/` no significa que su workflow esté validado. Lee el manual de la
herramienta antes de usarla y prefiere el camino activo más pequeño.

## Núcleo activo o en reparación

| Directorio | Propósito | Estado |
|---|---|---|
| `tkvsc-aicli-bridge/` | bridge RPC/MCP de TKVSC para acceso estructurado a proyectos y dump | camino central activo |
| `tkmm-ai-env/` | mirror aislado de TKMM y wrapper del CLI parcheado | soporte central, semántica de merge en validación |
| `eden-ai-env/` | primitivas del harness Eden aislado mediante `edenctl` | núcleo experimental, aún no es sistema confiable de veredictos |


Las utilidades de soporte viven intencionalmente fuera de `tools/`: `SETUP/`
para bootstrap del repositorio, `projects/utils/` para utilidades de
proyecto/preflight y `docs/knowledge-base/scripts/` para packaging de
knowledge. No son herramientas de modding y no forman parte de este inventario.

## Avanzadas o diferidas

| Directorio | Propósito | Estado |
|---|---|---|
| `gdb/` | cliente standalone del stub GDB, daemon y helpers de memoria | RE/debugging avanzado |
| `saveforge/` | concepto de inspección offline y fixtures de saves | diferido hasta rediseñar aislamiento |
| `subsdk/` | toolchain exlaunch C++ para inyección de código | diferido, no pertenece al flujo mínimo romfs |
| `ghidra/` | framework de reverse engineering y scripts | RE avanzado diferido |
| `starlight/` | scripts/docs de build del editor de mapas, terreno y colisión | workflow opcional pesado de GUI |
| `eventeditor/` | instalación/docs del editor de eventflows | workflow opcional pesado de GUI |
| `physicstool/` | instalación/docs del editor de física/mapas | workflow opcional pesado de GUI |
| `MeshCodec/` | documentación del decoder de meshes | utilidad estrecha, binario local machine-local |

## Deprecated o rechazadas

No uses copias locales viejas de MSBT Editor ni McSharp. No uses el
`pipeline.py` legacy de Eden ni las entradas antiguas de validación one-off.
La escritura de meshes está sin validar hasta evaluar explícitamente un
encoder actual.

## Policy de binarios y artefactos locales

Ejecutables compilados, outputs de build, datos binarios derivados del juego,
estado runtime, caches, resultados de tests e instalaciones pesadas de
terceros no se versionan y deben vivir fuera del repositorio. El root local
por defecto es `%LOCALAPPDATA%/totk-modding-ai/`; `TOTK_MODDING_LOCAL` lo
sobreescribe. El contenido versionado de herramientas debe ser scripts,
patches, plantillas de configuración, fuentes y documentación.

## Reglas de uso

1. Prefiere operaciones estructuradas de TKVSC para datos soportados.
2. Usa TKMM solo mediante el wrapper del repositorio mientras el merge se
   valida.
3. Usa Eden solo mediante `edenctl` y solo cuando sea necesario.
4. Herramientas avanzadas de RE o manipulación no prueban que el pipeline
   normal de mods funcione.
5. Si una herramienta es opcional o diferida, no la metas en el camino
   mínimo de mod-dev.
