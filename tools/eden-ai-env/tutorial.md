# eden-ai-env: manual operativo (IA)

Harness para lanzar TOTK en un Eden portable aislado, medir boot, inyectar
input de emulador y capturar evidencia visual, sin tocar la instalación
real del usuario ni interrumpir su uso del PC.

**La historia de cómo se descubrió cada cosa NO va aquí**, está en
`docs/AI_MODDING_NOTES.md` (rama full). Este archivo es solo qué hacer,
cómo y en qué situación.

## Reglas de seguridad (leer primero, siempre)

1. **Nunca lances un `eden.exe` que no tenga `user/` portable al lado.**
   Sin esa carpeta, Eden escribe en `%APPDATA%/eden`, la instalación real
   del usuario. El harness aborta solo (`rtroot.require_portable_user`),
   pero si escribes código nuevo, respeta la misma regla.
2. El input se inyecta por UDP al emulador (cemuhook). Jamás uses
   mouse/teclado/foco del PC del usuario.
3. Mata solo el proceso que lanzaste, por PID, verificando el path.
4. `runtime/`, `results/`, `local.json` están gitignored: pueden contener
   rutas personales y saves. No los versiones ni copies fuera de la máquina.
5. La config real de Eden (`%APPDATA%/eden`) es de SOLO LECTURA para este
   harness: se copia como semilla, nunca se escribe.

## Setup (una vez por máquina)

`tools/eden-ai-env/local.json` (crearlo si no existe):

```json
{
  "eden_exe": "C:/ruta/a/Eden/eden.exe",
  "game": "C:/ruta/al/juego.xci",
  "eden_home": "C:/Users/<usuario>/AppData/Roaming/eden"
}
```

El runtime vive en `%LOCALAPPDATA%/eden-ai-env/runtime`, **fuera del repo a
propósito**: paths profundos superan MAX_PATH y eden crashea al boot
(`0xC0000409`). `rtroot.runtime_root()` lo resuelve (override:
`$EDEN_TEST_RUNTIME` o `local.json` → `runtime_root`). El primer
`bench_boot.py` lo construye: copia el exe, crea `user/` portable, clona
nand/sdmc (incluye saves del usuario) y siembra la config.

## Situación → qué usar

| Necesitas | Usa |
|---|---|
| Medir boot / comparar configs | `bench_boot.py --profile X --runs N` |
| Input Switch (botones, sticks) | `dsu_server.py` + config udp parcheada |
| Captura de pantalla del juego | `win32util.capture_window_printwindow(hwnd)` - SIEMPRE |
| Controlar ventana/foco/monitor | `edenwin.py` (launch + `WindowEnforcer`) |
| Test sin evidencia visual | `--null-render` + enforcement hide (modo logic) |
| Test con evidencia visual | Vulkan normal + ventana pequeña en monitor de VS Code (modo visual) |
| Boot de diagnóstico rápido | `--endpoint audio1` (NO es boot completo) |

## Workflow 1: medir boot

```powershell
python tools/eden-ai-env/bench_boot.py --profile baseline --runs 2 --timeout 150
python tools/eden-ai-env/bench_boot.py --profile optimized --keep-cache --runs 2
python tools/eden-ai-env/bench_boot.py --summarize
```

Opciones que importan:

- `--endpoint save_open` (default): primer `OpenSaveDataFileSystem`, proxy
  consistente de boot, NO es title screen ni control del jugador.
- `--reset-state`: restaura nand/sdmc desde el template (estado limpio).
- `--refresh-state`: re-clona nand/sdmc reales al template. Solo cuando el
  usuario confirme que quiere actualizar el save de prueba.
- `--keep-cache`: conserva shader cache entre runs (estado real steady).
- `--clean-load`: `load/` vacío, solo control/diagnóstico, no representa
  el boot del usuario.
- Comparaciones serias: intercala perfiles y usa cooldowns, la térmica
  deriva varios segundos en notebook.

## Workflow 2: input de emulador (DSU/cemuhook)

Eden stock acepta gamepad completo por cemuhook UDP (los 22 botones, sticks,
motion, touch) aunque su UI diga "motion y touch". No hace falta fork ni
AutoHotkey ni foco de ventana.

```python
from dsu_server import DSUServer
server = DSUServer(port=26760)   # streamea PadData ~64-100 pkt/s reales
server.state.tap("a")            # tap de 90 ms (fiable a este rate)
server.state.press("minus"); ... ; server.state.release("minus")
server.state.set_stick("l", x, y)
```

Requisitos de config en el runtime aislado (ver `input_poc.py` para el
parche completo): `enable_udp_controller=true` y `player_0_*` con
`engine:cemuhookudp,guid:00000000-0000-0000-0000-00007f000001,port:26760,pad:0`.

Máscaras `button:` del mapeo (enum PadButton, NO índices de bit):
A=8192, B=16384, X=4096, Y=32768, Plus=8, Minus=1, L=1024, R=2048,
ZL=256, ZR=512, LStick=2, RStick=4, Home=262144.

El input llega al juego con el usuario escribiendo en otras apps, es UDP
directo, no depende de foco. Tiempos medidos: `save_open` ~50 s tras
lanzar; título interactivo ~40 s después de `save_open` (en el perfil
modded del usuario).

## Workflow 3: captura de evidencia visual

```python
import win32util
win32util.capture_window_printwindow(hwnd, "salida.bmp")
```

**`PrintWindow(PW_RENDERFULLCONTENT)` es el único método correcto**: captura
el framebuffer del juego aunque la ventana esté totalmente tapada por otras
apps. Limitaciones:

- NO funciona con la ventana minimizada (captura una tira de 158x26) -
  modo visual = ventana restaurada-pequeña, nunca minimizada.
- Captura la ventana entera incluyendo chrome de Qt (menús). El área del
  juego está dentro.
- BitBlt de pantalla está DESCARTADO: captura lo que tape la ventana.

## Workflow 4: ventanas, foco y monitor (edenwin.py)

```python
import edenwin
mon = edenwin.find_vscode_monitor()          # monitor donde está VS Code
target = edenwin.target_rect_on_monitor(mon) # esquina inferior derecha
proc = edenwin.launch_eden(...)              # SW_SHOWMINNOACTIVE + BELOW_NORMAL
enf = edenwin.WindowEnforcer(pid, mode="visual", target=target)
enf.start()  # hilo de enforcement a 25 ms; enf.stop() al terminar
```

Reglas validadas, violarlas reintroduce intrusiones:

1. Posicionar ANTES de restaurar la ventana (si no, flash en el primario).
2. NO pelear el tamaño: Qt impone alto mínimo (~318 px) y el resize nunca
   converge. Solo posición continua + resize único.
3. Solo la ventana titulada `Eden Nightly` queda visible; splash/auxiliares
   se ocultan.
4. `SW_SHOWMINNOACTIVE` al lanzar evita la activación inicial; el
   lanzamiento debe ser detached.
5. Residual conocido: ~3.5 s de presencia en el monitor primario al
   arrancar, una vez por sesión, Qt ignora la posición inicial. No
   intentes "arreglarlo" peleando más; la vía correcta sería desktop
   aislado de Windows (no implementado).

## Config del runtime aislado (valores que deben estar)

```ini
[Audio]
volume\default=false
volume=0
audio_muted\default=false
audio_muted=true
muteWhenInBackground\default=false
muteWhenInBackground=true
```

Y en la sección UI: `Screenshots\enable_screenshot_save_as=false`, con el
default de fábrica (true), el hotkey de captura de Eden abre un diálogo
modal que PAUSA el juego. Re-parchear antes de cada lanzamiento: si eden se
cierra limpiamente puede reescribir la config.

Sintaxis INI de Eden que importa:

- `setting\default=true` significa "ignorar el valor guardado", para
  override real hace falta `setting\default=false`.
- Overrides por juego además necesitan `\use_global=false`.
- Resolución: `Res1_2X` = 0.5x, `Res1X` = 1x. 0.5x es deliberado para
  tests autónomos (menos GPU), no para jugar.

## Trampas operativas (consulta rápida)

- `-c` NO aplica al frontend Qt, el aislamiento es portable `user/`, no flag.
- `eden-cli` NO sirve para TOTK: el huésped crashea ~21 s tras nvdrv (el
  frontend SDL no implementa servicios que el juego exige). Además lee
  `sdl2-config.ini`, no `qt-config.ini`.
- Qt `-platform offscreen` se cuelga en un diálogo modal antes del log.
- `flush_line=false` impide tail fiable del log en vivo, reparsea el log
  final tras matar eden antes de reportar.
- El spinner de carga es casi todo negro, NO uses "estabilidad de píxeles"
  como oráculo de título.
- `log_filter` en Debug duplica el tiempo de boot, usa `*:Info` en tests.
- Los hotkeys de controller de Eden NO disparan con input DSU, usa
  PrintWindow, no el botón Capture del emulador.
- Copiar nand/sdmc en cada run distorsiona (antivirus/NTFS recalientan
  350+ MB), el estado persiste por defecto.
- TAS nativo descartado: playback exige acción de UI y los scripts son
  estáticos por frame.

## Privacidad

Logs crudos y `results/` contienen rutas de usuario, gitignored, no
versionar. Extractos en documentación: sanitizar rutas siempre.

---

## Bootstrap reactivo (M1) — bootstrap.py

Secuencia completa verificada: boot -> título -> menú de saves -> confirmación
-> gameplay -> mapa. Máquina de estados con oráculo de pantalla transitorio
(brillo por regiones + motion inter-frame sobre capturas PrintWindow) hasta
que exista oráculo de memoria.

Uso: `python bootstrap.py` (requiere local.json con `game`; salida en
results/bootstrap_HHMMSS/ con BMP por transición + report.json).

### Reglas duras del oráculo de pantalla

- NUNCA detectar estados por píxeles antes del hito `OpenSaveDataFileSystem`
  del log (~50 s): los splashes de boot imitan la distribución de brillo del
  título. El gate estructural es obligatorio: título solo se busca 25 s
  después de save_open.
- Título: full 35-60, center < 50, bot_right > 50, confirmado 2 s después.
- Menú de saves: center > 55 (paneles claros). Transición en ~1.3 s tras A.
- Slot + A NO carga: abre diálogo "¿Seguro...?" con "Cargar" preseleccionado.
  Confirmar con segundo A ~2 s después.
- Loading de TOTK = mapa sepia ESTÁTICO (full ~53, motion ~0.001-0.005).
  No es una pantalla oscura: no usar brillo bajo como señal de loading.
- Gameplay = motion inter-frame > 0.1 sostenido 2 frames (4 s). El mundo en
  gameplay se mueve a 0.57-0.65; los menús/loading a < 0.006.
- Mapa (Minus) = COLAPSO de motion a < 0.02 con brillo en rango sepia 30-80.
  Un diff positivo contra gameplay no prueba nada (el mundo ya difiere solo).

### Handoff (base de modos 3-4)

`WindowEnforcer.yield_control()` cede la ventana al usuario (el enforcement
deja de tocarla; el foco se sigue registrando). `resume_control()` retoma.
Cuando el usuario tiene el control, no streamear input DSU (estado neutro)
para no pelear con su teclado/mando.

