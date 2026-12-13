# eden-ai-env: entorno automatizado de pruebas de TOTK

## Qué es

Un harness en Python que lanza TOTK en un emulador Eden portable y
aislado: arranca el juego, inyecta input real de Switch por UDP, captura
evidencia visual, lee/escribe memoria del juego por el stub GDB y navega
menús por sí solo. Todo sin tocar la instalación real de Eden del usuario
ni interrumpir su uso del PC.

## Para qué sirve

Pruebas de mods end-to-end autónomas: la IA prepara un escenario, juega
con input emulado y verifica con lecturas de memoria y capturas si el mod
hace lo que debería. Es la fundación de todo el pipeline de testing.

Componentes clave (todos en esta carpeta):

- `rtroot.py`: resolución de la ubicación del runtime.
- `bench_boot.py`: medición de arranque y construcción del runtime.
- `edenwin.py`: control de ventanas, enforcement de foco, lanzamiento.
- `dsu_server.py`: servidor UDP cemuhook/DSU, inyección de gamepad completo.
- `win32util.py`: captura de pantalla vía PrintWindow.
- `bootstrap.py`: máquina de estados reactiva, boot a gameplay a mapa.
- `gdb_probe.py` / `pos_probe.py`: validación de lectura/escritura de
  memoria y oráculo de posición de Link.
- `oracle.py`: biblioteca oráculo de memoria — posición, velocidad,
  movimiento, enumeración de actores residentes con nombres (walk de
  escena), cross-check de posición del actor, vida en cuartos de corazón,
  stamina vía PlayerComponent, más detección híbrida visual de estados
  (loading/mapa/pausa/gameplay).
- `save_oracle.py`: oráculo GameData por saves — parsea progress.sav del
  disco (cero inyección), 30k+ flags resueltos a nombres (vida, rupias,
  stamina máx, quests, inventario) vía docs/reference/gamedata_flags.csv.
- `oracle_discovery*.py`, `oracle_validation*.py`, `walk_probe*.py`:
  harnesses de descubrimiento de offsets y validación.

## Obtención e instalación

1. **Emulador Eden, build nightly** (NO la 0.2.0 estable: ese build
   crashea TOTK al arrancar por un assert del sistema de saves).
   Releases oficiales en eden-emu.dev. Cualquier nightly reciente sirve;
   el runtime portable copia el ejecutable, así que actualizar Eden
   después implica re-sembrar el runtime.
2. **Python 3.11+** con `pywin32` y `Pillow` (`pip install pywin32 pillow`).
3. Los archivos del juego, keys y firmware del propio usuario, ya
   funcionando en su instalación normal de Eden. Este harness copia esa
   configuración como semilla; no provee ni gestiona contenido del juego.

## Setup (por máquina, la IA lo hace)

`tools/eden-ai-env/local.json` (crear si falta):

```json
{
  "eden_exe": "C:/ruta/a/Eden/eden.exe",
  "game": "C:/ruta/al/juego.xci",
  "eden_home": "C:/Users/<usuario>/AppData/Roaming/eden"
}
```

El runtime vive en `%LOCALAPPDATA%/eden-ai-env/runtime`, fuera del repo a
propósito: rutas profundas exceden MAX_PATH y Eden crashea al arrancar.
`rtroot.runtime_root()` lo resuelve (override: `$EDEN_TEST_RUNTIME` o
`runtime_root` en local.json). La primera corrida de `bench_boot.py`
construye el runtime automáticamente: copia el exe, crea el `user/`
portable, clona nand/sdmc (incluidos los saves del usuario) y siembra la
config. Verificar con una corrida de benchmark: si el endpoint del log
dispara, el entorno está operativo.

## Uso, para la IA

Reglas de seguridad primero:

1. Nunca lanzar un `eden.exe` que no tenga un `user/` portable junto a él;
   sin eso, Eden escribe en la instalación real del usuario.
2. El input se inyecta solo por UDP. Nunca usar el mouse, teclado ni foco
   de ventanas del usuario.
3. Matar solo el proceso que lanzaste, por PID, verificando su ruta.
4. `runtime/`, `results/`, `local.json` están gitignored: rutas y saves
   personales. Nunca versionarlos.
5. La config real de Eden es SOLO LECTURA para este harness: se copia como
   semilla, nunca se escribe.

Tabla de situaciones:

| Necesitas | Usa |
|---|---|
| Medir boot / comparar configs | `bench_boot.py --profile X --runs N` |
| Input de Switch (botones, sticks) | `dsu_server.py` + config udp parcheada |
| Captura del juego | `win32util.capture_window_printwindow(hwnd)` |
| Control de ventana/foco/monitor | `edenwin.py` launch + `WindowEnforcer` |
| Boot a gameplay autónomo | `bootstrap.py` (máquina de estados reactiva) |
| Leer/escribir memoria del juego | maquinaria de `gdb_probe.py` + guardián re-continue |
| Localizar posición de Link | `pos_probe.py` (implementación de referencia) |

Hechos operativos ganados a pulso (violarlos desperdicia horas):

- Sintaxis INI de Eden: `setting\default=true` significa "ignora el valor
  guardado". Un override real requiere `setting\default=false`. Los
  overrides por juego además necesitan `\use_global=false`, y la config
  por juego (`user/config/custom/<titleid>.ini`) pisa la global; parchear
  ambas cuando aplique.
- Eden reescribe `qt-config.ini` al salir limpiamente con los valores en
  memoria: los parches de config deben aplicarse inmediatamente antes de
  cada lanzamiento.
- El stub GDB vive en la sección `[Debugging]`, puerto 6543. Con el stub
  activo, el guest se suspende VARIAS veces durante el boot: un solo
  continue no basta. Correr un hilo guardián que reenvíe `c` cada ~1.5 s
  hasta llegar a gameplay. Nunca desconectar el socket GDB: el stub se
  detiene y el juego se congela. Desactivar el stub al terminar.
- Sticks: el neutro es 127, no 0. `set_stick` acepta `l`/`lstick`/`left`
  para el stick izquierdo; un mismatch manda el input al stick derecho
  (cámara), que parece movimiento pero no mueve a Link.
- Validar que el input funcionó requiere dos canales independientes: diff
  visual de capturas Y diff de memoria. El movimiento de cámara confunde
  el canal visual por sí solo.
- La intro de spawn mueve la cámara con el input bloqueado: esperar el
  settle (~12 s tras detectar gameplay) antes de inyectar locomoción.
- `PrintWindow(PW_RENDERFULLCONTENT)` es el único método correcto de
  captura; NO funciona minimizada. Modo visual = ventana pequeña restaurada.
- `eden-cli` no funciona para TOTK. `-c` no aísla; el aislamiento es la
  carpeta portable `user/`.
- El audio debe estar muteado en la config del runtime, y
  `Screenshots\enable_screenshot_save_as=false`; si no, el hotkey de
  captura abre un diálogo modal que pausa el juego.

## Uso, para el humano

No operas este harness; la IA lo opera. Tu parte mientras trabaja:

- NO muevas, redimensiones, minimices ni cierres la ventana de Eden que abrió.
- NO cierres VS Code ni la terminal que corre el test.
- Puedes seguir usando otras aplicaciones normalmente; la inyección de
  input no roba tu teclado ni tu mouse.
- Si la ventana de pruebas te estorba, díselo a la IA; puede reubicarla.

## Créditos

- **Emulador Eden** por el equipo Eden (eden-emu.dev), emulador de Switch
  del linaje yuzu. El harness usa Eden de fábrica, sin fork.
- Protocolo cemuhook/DSU por **rajkosto** (cemuhook): el estándar UDP de
  gamepad que Eden implementa.
- Código del harness: desarrollado dentro de este proyecto.
