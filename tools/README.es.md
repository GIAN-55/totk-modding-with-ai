# tools/: herramientas de modding instaladas

Cada subdirectorio tiene su propio manual: `tutorial.md` (español) y
`tutorial.en.md` (inglés), escritos para el agente de IA que las opera.
Leer antes de usar.

| Dir | Qué es |
|---|---|
| `tkvsc-aicli-bridge/` | extensión de VS Code que conecta la API de TKVSC con un servidor RPC local + proxy MCP, para que la IA lea/escriba archivos del juego de forma segura |
| `subsdk/` | exlaunch + devkitPro: toolchain de mods C++ de inyección de código |
| `starlight/` | editor de mapas/terreno/colisión (compilado desde source GPL) |
| `eventeditor/` | TOTK EventEditor (eventflows .bfevfl) |
| `physicstool/` | PhysicsTool (físicas + mapas) |
| `msbt-editor/` | MSBT Editor (diálogos). No arranca aquí; usar TKVSC en su lugar |
| `MeshCodec/` | decodificación .bfres.mc. Nota: no existe encoder público en ninguna parte |
| `McSharp/` | experimento .mc en C#. Solo referencia, no usar |
| `gdb/` | cliente del stub GDB de Eden para debugging del juego en vivo |
| `eden-ai-env/` | runtime portable aislado de Eden: benchmark de boot, automatización no-intrusiva, inyección de input Switch, captura de pantalla |
| `ghidra_12.2_PUBLIC/` | ingeniería inversa del binario del juego |

Referencias útiles sin instalación: `docs/reference/exking_symbols.csv`
(137k símbolos nombrados por la comunidad para TOTK 1.2.1), objmap-totk
(web), restite.org (eventflows, web), EPD zeldamods wiki (motor, web).

## Nota sobre binarios y descargas

Los binarios grandes de terceros NO están en control de versiones (se
re-descargan). Cada tutorial explica de dónde obtenerlos y cómo. Lo que
sí está en control de versiones: nuestros scripts, shims, configs,
parches y documentación.
