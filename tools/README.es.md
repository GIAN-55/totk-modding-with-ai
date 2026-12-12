# tools/ — herramientas de modding instaladas (Proyecto 1)

Cada subdirectorio tiene su tutorial: `tutorial.md` (español) y
`tutorial.en.md` (inglés) — uso humano, uso IA, verificación y limitaciones.
Leer antes de usar.

| Dir | Herramienta | Estado 2026-12-12 |
|---|---|---|
| `tkvsc-bridge/` | extensión puente de VS Code + helper exefs (código propio) | activa |
| `subsdk/` | exlaunch + devkitPro — toolchain de mods C++ | **VERIFICADO end-to-end en Eden** |
| `starlight/` | editor de mapas/terreno/colisiones | **COMPILADO desde source GPL** — rootDir/Starlight.exe |
| `eventeditor/` | TOTK EventEditor — eventflows .bfevfl | GUI verificada |
| `physicstool/` | PhysicsTool — físicas + mapas | GUI verificada |
| `msbt-editor/` | MSBT Editor — diálogos | NO arranca aquí; usar TKVSC |
| `MeshCodec/` | decode .bfres.mc | decode verificado; NO existe encoder en el mundo |
| `McSharp/` | experimento .mc en C# | NO USAR — solo referencia |
| `gdb/` | cliente GDB stub de Eden + nso_text 1.2.1 | verificado en sesiones RE |
| `eden-test/` | runtime portable aislado: benchmark, modos de ejecución, input DSU | M0+M0.5 completados — modos logic/visual e input end-to-end verificados |
| `ghidra_12.2_PUBLIC/` | RE del NSO | ocasional — preferir CSV de símbolos |

Referencias sin instalación: `docs/reference/exking_symbols.csv` (137k
símbolos 1.2.1), objmap-totk (web), restite.org (eventflows, web),
EPD zeldamods wiki (engine, web).

Toolchain externo: devkitPro vive en `C:\msys64\opt\devkitpro` (no aquí por
tamaño); MSVC 14.51 + Windows SDK portable para builds nativos Windows.

## Nota sobre binarios y descargas

Los binarios grandes de terceros NO están en control de versiones porque son
re-descargables. Cada tutorial indica la fuente upstream en su sección de
obtención. Lo que sí está versionado: scripts propios, shims, configs,
parches y documentación.

## Dirección de automatización de Eden (Proyecto 2)

`eden-test/` aísla el runtime y además ya entrega la base verificada de
M0.5: modo logic (`--null-render` + ventanas ocultas), modo visual (ventana
pequeña gestionada, cero robo de foco) e input Switch completo inyectado
con un servidor DSU/cemuhook en Python puro — sin fork, sin AutoHotkey y
sin foco de ventana. Lo siguiente es M1: secuencias bootstrap reactivas
(title→save→gameplay) y el agente subsdk in-game para memoria/oráculo.
