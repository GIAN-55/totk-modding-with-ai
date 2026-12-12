# tools/ — herramientas de modding instaladas (Proyecto 1)

Cada subdirectorio tiene su `tutorial.md` con uso humano, uso IA,
verificación y limitaciones. Leer antes de usar.

| Dir | Herramienta | Estado 2025-12-12 |
|---|---|---|
| `subsdk/` | exlaunch + devkitPro — toolchain de mods C++ | **VERIFICADO end-to-end en Eden** |
| `starlight/` | editor de mapas/terreno/colisiones | compilando desde source (ver su tutorial) |
| `eventeditor/` | TOTK EventEditor — eventflows .bfevfl | GUI verificada |
| `physicstool/` | PhysicsTool — físicas + mapas | GUI verificada |
| `msbt-editor/` | MSBT Editor — diálogos | NO arranca aquí; usar TKVSC |
| `MeshCodec/` | decode .bfres.mc | decode verificado; NO existe encoder en el mundo |
| `McSharp/` | experimento .mc en C# | NO USAR — solo referencia |
| `gdb/` | cliente GDB stub de Eden + nso_text 1.2.1 | verificado en sesiones RE |
| `ghidra_12.2_PUBLIC/` | RE del NSO | ocasional — preferir CSV de símbolos |

Referencias sin instalación: `docs/reference/exking_symbols.csv` (137k
símbolos 1.2.1), objmap-totk (web), restite.org (eventflows, web),
EPD zeldamods wiki (engine, web).

Toolchain externo: devkitPro vive en `C:\msys64\opt\devkitpro` (no aquí por
tamaño); MSVC 14.51 + Windows SDK para builds nativos Windows.
