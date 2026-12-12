# tools/: herramientas de modding instaladas

Cada directorio de herramienta tiene su manual operativo: `tutorial.md`
(inglés) y `tutorial_es.md` (español), escritos para el agente de IA que
las opera y legibles por humanos. Leer antes de usar.

## Herramientas activas

| Dir | Qué es |
|---|---|
| `tkvsc-aicli-bridge/` | extensión VS Code que puente la API de TKVSC a RPC + MCP para que la IA lea/escriba archivos de mods de forma segura; incluye `exefs_patch.js` |
| `eden-ai-env/` | runtime Eden portable aislado: boot autónomo, inyección de input, captura de pantalla, oráculo de memoria |
| `gdb/` | cliente del stub GDB de Eden para depuración del juego en vivo |
| `subsdk/` | exlaunch + devkitPro: toolchain de mods de inyección de código C++ |
| `starlight/` | editor de mapas/terreno/colisión, compilado localmente desde fuente GPL |
| `eventeditor/` | TOTK EventEditor: eventflows .bfevfl |
| `physicstool/` | PhysicsTool: físicas + mapas |
| `MeshCodec/` | decodificación .bfres.mc. Solo lectura: no existe codificador público en ninguna parte |
| `ghidra_12.2_PUBLIC/` | ingeniería inversa del binario del juego |

## Deprecated / no compatibles en este entorno

Estas herramientas fueron evaluadas y no funcionan aquí. Fueron eliminadas
de esta rama; esta lista existe para que la IA sepa que no debe buscarlas
ni recomendarlas, y qué las reemplaza.

| Herramienta | Por qué deprecated | Reemplazo |
|---|---|---|
| MSBT Editor (AeonSake) | el ejecutable muere silenciosamente al arrancar en este entorno | TKVSC lee/escribe MSBT a través del bridge |
| McSharp | salida nunca validada en el juego; el formato .mc de todos modos no tiene codificador público funcional | MeshCodec para leer; escribir .mc es imposible en cualquier parte, diseñar los mods en torno a eso |
| marshmallow (fork de exlaunch) | su subsdk9 crashea en rtldInit dentro de Eden | exlaunch clásico (en `subsdk/`) |
| MapEditor | archivado upstream | Starlight |

## Nota sobre binarios y descargas

Los binarios grandes de terceros NO están en control de versiones (son
re-descargables). Cada tutorial explica dónde obtenerlos y cómo hacer el
setup en una máquina nueva. Lo que sí está en control de versiones:
nuestros scripts, shims, configs, parches y documentación.
