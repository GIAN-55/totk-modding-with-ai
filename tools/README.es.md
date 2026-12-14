# tools/: herramientas de modding y testing

Cada directorio de herramienta activa tiene un manual operativo: `tutorial.md` en
inglés y `tutorial_es.md` en español. Lee el manual antes de usar la
herramienta. Estos manuales están escritos para el agente de IA mod-dev y
también son legibles por humanos. El agente mod-dev usa las herramientas; no
las rediseña ni las reimplementa.

## Herramientas activas

| Directorio | Propósito | Estado |
|---|---|---|
| `tkvsc-aicli-bridge/` | bridge de VS Code que expone TKVSC por RPC/MCP para acceso estructurado y seguro a archivos de mods; incluye el helper de exefs | activa, núcleo |
| `eden-ai-env/` | entorno aislado y portable de tests Eden: boot, input, capturas, oráculo de memoria, escenarios, hotpatch y pipeline | activa, núcleo; harness validado, pipeline completo aún en endurecimiento |
| `tkmm-ai-env/` | mirror aislado de la instalación/perfil TKMM del usuario para probar compatibilidad contra su loadout real | entorno de soporte activo |
| `gdb/` | cliente y utilidades del protocolo GDB stub de Eden | activa |
| `subsdk/` | toolchain C++ de inyección de código con exlaunch/devkitPro | validada en Eden |
| `starlight/` | editor de mapas, terreno y colisión compilado localmente desde fuente | compilado y usable |
| `eventeditor/` | TOTK EventEditor para eventflows `.bfevfl` | GUI verificada |
| `physicstool/` | PhysicsTool para físicas y datos de mapas | GUI verificada |
| `MeshCodec/` | decodificador de compresión de meshes `.bfres.mc` | copia local validada solo para decode; afirmaciones upstream de encode requieren revalidación |
| `ghidra_12.2_PUBLIC/` | framework de ingeniería inversa para el binario del juego | ocasional; grepear primero `docs/reference/exking_symbols.csv` |

## Herramientas deprecated o rechazadas

No uses estas herramientas. Quedan documentadas para que futuros agentes no
repitan el mismo trabajo de evaluación. En la rama pública `main` sus
directorios no existen; estas filas son solo advertencias/referencias. En
`full` puede quedar un tombstone mínimo para arqueología del entorno.

| Directorio o herramienta | Razón |
|---|---|
| `msbt-editor/` | el ejecutable Electron muere silenciosamente en este entorno. Reemplazo: acceso MSBT mediante TKVSC y `tkvsc-aicli-bridge` |
| `McSharp/` | la salida local antigua nunca fue validada en juego. Versiones upstream nuevas afirman encode, pero no están validadas localmente. Solo tombstone |
| `MeshCodec-old-broken/` | experimento viejo roto, reemplazado por el decoder oficial MeshCodec. Eliminado |
| marshmallow | fork clang de exlaunch; su subsdk crashea en `rtldInit` dentro de Eden. Usar exlaunch clásico |

## Referencias sin instalación local

- `docs/reference/exking_symbols.csv`: nombres de símbolos comunitarios para TOTK 1.2.1.
- objmap-totk, restite.org y la wiki EPD zeldamods: referencias web.

Dependencias externas documentadas en tutoriales:

- devkitPro, normalmente en `C:\msys64\opt\devkitpro`.
- MSVC y el Windows SDK portable usado por el build de Starlight.
- Paquetes Python requeridos por cada herramienta Python.

## Política de binarios

Binarios grandes de terceros, datos derivados del juego, runtimes locales y
salidas de tests no se versionan. Los tutoriales explican cómo obtenerlos o
regenerarlos. Lo versionado: scripts, shims, configs, parches y documentación.

## Política de idioma y salidas

Los manuales existen en inglés y español. El inglés es el idioma público
principal. Los programas y logs machine-readable deben usar inglés para que
tanto usuarios humanos como agentes puedan consumirlos consistentemente.
