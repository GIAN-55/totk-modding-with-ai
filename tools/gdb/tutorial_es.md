# gdb: acceso a memoria del juego en vivo

## Qué es

Clientes Python para el stub remoto GDB que Eden expone en el puerto TCP
6543: `daemon.py` (cliente persistente), `rsp.py` (clase reusable del
protocolo), `scan.py` (helpers de escaneo de memoria). Permiten leer y
escribir la memoria del juego emulado, poner breakpoints y watchpoints, y
resolver direcciones en runtime mientras TOTK corre.

## Para qué sirve

El oráculo de memoria para testing de mods: verificar que un valor cambió
dentro del juego sin depender de píxeles, localizar estructuras de datos
de actores caminando cadenas de punteros, y asistencia a ingeniería
inversa. Para necesidades simples de lectura/escritura de memoria en
tests automatizados, preferir la maquinaria autocontenida de
`tools/eden-ai-env/gdbutil.py`, derivada de este mismo código; esta
carpeta sigue siendo el hogar canónico del cliente de protocolo y del
daemon.

## Obtención e instalación

Nada que descargar más allá de este repositorio. Requiere Python 3.11+ y
un Eden nightly corriendo (ver el tutorial de eden-ai-env) con el stub
GDB activado en su configuración.

`nso_text_121.bin` (dump del .text del main de TOTK 1.2.1, necesario para
análisis offline) es data derivada del juego: NO se distribuye ni se
versiona. Mantenerlo machine-local en
`%LOCALAPPDATA%/totk-modding-ai/gdb/nso_text_121.bin` y producirlo desde el
propio dump si falta.

## Setup (por máquina)

1. Activar el stub en la configuración de Eden: `use_gdbstub=true` con
   `use_gdbstub\default=false` en la sección `[Debugging]`. Aplicar el
   mismo parche a la config por juego si existe
   (`user/config/custom/<titleid>.ini` pisa a la global). Parchear
   inmediatamente antes de lanzar: Eden reescribe su config al salir
   limpiamente.
2. El stub escucha en el puerto 6543 una vez que el juego arranca.
3. Al terminar, devolver el stub a apagado (`use_gdbstub=false`,
   `\default=true`). Dejarlo activo expone un depurador de memoria en un
   puerto TCP e interfiere con el timing normal de arranque.

## Uso, para la IA

Reglas duras, violarlas mata la sesión:

- NUNCA desconectar el socket. Cuando el cliente cierra, el stub se
  detiene y el juego se congela. Una conexión persistente por sesión.
- El guest se suspende al arrancar hasta que el depurador manda `c`
  (continue). Con el stub activo, el guest se suspende VARIAS veces
  durante el boot: usar un guardián de re-continue que reenvíe `c` cada
  ~1.5 s hasta llegar a gameplay.
- No detener ni escanear memoria durante el boot: las regiones no
  mapeadas llenan de errores y pueden romper el stub.
- Usar breakpoints de software (Z0), no de hardware (Z1).

Sesión típica con el daemon:

1. Lanzar el juego (con stub activo), arrancar `python daemon.py` en
   segundo plano desde un directorio de trabajo del proyecto activo.
   Conecta cuando el puerto abre, continúa el boot, queda attached.
2. Comandos por archivos: escribir una línea en `cmd.txt`, leer
   resultados agregados a `res.txt` (ambos en el directorio de trabajo
   del daemon):
   - `m <addr_hex> <len_hex>`: leer memoria (respuesta en hex)
   - `bp <addr>` / `rbp <addr>`: poner/quitar breakpoint de código
   - `wp <addr> <size>` / `rwp`: watchpoints de escritura
   - `c` continue, `stop` halt, `wait <segs>` esperar un stop reply
   - `q <paquete>`: query cruda, ej. `q qOffsets` devuelve `TextSeg=...`,
     la base en runtime del NSO main.
3. Aritmética de direcciones: dirección guest = `TextSeg` + offset de
   archivo NSO. Los offsets de archivo NSO coinciden con los offsets de
   cheats pchtxt. Confirmar siempre TextSeg con qOffsets en cada sesión
   (ASLR); nunca asumir una base fija.
4. Símbolos: `docs/game-data/exking_symbols.csv` tiene 137k símbolos
   nombrados por la comunidad para TOTK 1.2.1. Grepearlo antes de cualquier
   ingeniería inversa a ciegas.

Para caminata de cadenas de punteros y ejemplos validados (posición de
Link), leer `tools/eden-ai-env/oracle.py`, la implementación de
referencia.

## Uso, para el humano

Nada que operar directamente. Si la IA lo pide, lo que necesita de ti es:
lanzar el juego cuando hace falta setup interactivo, o realizar una
acción dentro del juego mientras observa la memoria. No necesitas saber GDB.

## Créditos

- Stub remoto GDB: parte del **emulador Eden** (eden-emu.dev).
- Cliente de protocolo, daemon y scripts de escaneo: desarrollados dentro
  de este proyecto.
- Nombres de símbolos: la comunidad de ingeniería inversa de TOTK
  (dump exking, ver `docs/game-data/`).
