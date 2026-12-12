# eden-test — runtime portable aislado, benchmark de boot, modos de ejecución e input (M0+M0.5)

`bench_boot.py` lanza TOTK en una instalación portable de Eden construida
dentro del repo. Sirve para medir cambios de configuración y, más adelante,
para pruebas automatizadas del entorno de modding sin tocar la instalación
real del usuario.

Estado M0: harness funcional; baseline/optimizado medidos con endpoint de
log consistente. La medición es comparativa, no una promesa universal de
rendimiento: depende del hardware, del merge de mods, térmica, antivirus y
carga del sistema.

## Qué hace exactamente

- Copia `eden.exe` a `tools/eden-test/runtime/` (ignorado por git).
- Activa el modo portable de Eden creando `runtime/user/` junto al exe.
- Copia keys y cachés iniciales desde `%APPDATA%/eden` al runtime.
- Clona `nand/` y `sdmc/` una vez a `runtime/state-template/` y de ahí al
  runtime aislado. Esto incluye el update instalado y saves de prueba, pero
  queda fuera de git y no se escribe de vuelta al perfil real.
- Copia `qt-config.ini` y el override por juego `0100F2C0115B6000.ini`.
- Reescribe en la copia portable las rutas `nand`, `sdmc` y `tas` para que
  apunten dentro del repo.
- Mantiene `load/` apuntando al merge real de TKMM para medir el boot real
  del usuario. Ese directorio se usa como entrada de solo lectura; no se
  re-mergea ni se modifica.
- Mantiene `dump/` apuntando al dump real, también como entrada de solo
  lectura.
- Lanza Eden con `-g <juego>`, espera un hito del log y mata el proceso de
  forma controlada.
- Guarda logs crudos y un JSONL de resultados en `tools/eden-test/results/`
  (ignorado por git, puede contener rutas personales).

La instalación real de Eden, su config real, nand/sdmc reales y los perfiles
TKMM no se editan desde este harness.

## Requisitos

- Windows, Python 3.10+ en PATH.
- Un Eden Qt funcional (`eden.exe`; no `eden-cli.exe`, que en esta máquina
  moría al inicializar Vulkan).
- Una instalación real de Eden capaz de arrancar el juego manualmente.
- `tools/eden-test/local.json` (ignorado por git):

```json
{
  "eden_exe": "C:/ruta/a/Eden/eden.exe",
  "game": "C:/ruta/al/juego.xci",
  "eden_home": "C:/Users/<you>/AppData/Roaming/eden"
}
```

También se pueden pasar `--eden-exe`, `--game` y `--eden-home` por CLI.

## Uso

Desde la raíz del repo:

```powershell
# Baseline con la config efectiva actual del usuario
python tools/eden-test/bench_boot.py --profile baseline --runs 2 --timeout 150

# Perfil optimizado de pruebas
python tools/eden-test/bench_boot.py --profile optimized --runs 2 --timeout 150

# Estado steady-state: conservar la caché generada dentro del runtime
python tools/eden-test/bench_boot.py --profile optimized --keep-cache --runs 2

# Agregar todos los resultados guardados
python tools/eden-test/bench_boot.py --summarize
```

Opciones útiles:

- `--endpoint save_open` (default): primer `OpenSaveDataFileSystem` del log.
- `--endpoint audio1`: diagnóstico temprano; no equivale a boot completo.
- `--reset-state`: restaura nand/sdmc del runtime desde el template clonado.
- `--refresh-state`: vuelve a clonar nand/sdmc reales al template y resetea
  el runtime. Usar solo si se quiere actualizar el save/estado de prueba.
- `--keep-cache`: no resembrar cache/shader en cada run; útil para medir el
  estado real después de varios arranques.
- `--clean-load`: usa un `load/` vacío en vez del merge TKMM real. Es solo
  diagnóstico/control; no representa el boot del usuario.
- `--disable-driver-pipeline-cache`: experimento; en M0 no mejoró boot y no
  forma parte del perfil final.
- `--gpu-unswizzle`: experimento para mover decode/unswizzle BCn a GPU; no se
  adoptó en M0.
- `--settle N`: segundos que se deja vivo el proceso después del endpoint
  antes de cerrarlo (default 2).

## Perfil `optimized` de M0

El baseline copia la config efectiva actual. En este entorno ya traía
`use_asynchronous_shaders=true` por override de TOTK, caches activadas,
memory layout extendido y `resolution_setup=Res1X` (1x). Por tanto la
mejora medida no puede atribuirse simplemente a “activar async shaders”:
ya estaba activo.

El perfil optimized deja las caches activadas y cambia principalmente:

| Setting | baseline efectivo | optimized M0 |
|---|---:|---:|
| `Renderer.resolution_setup` | `Res1X` | `Res1_2X` (0.5x) |
| `Renderer.use_asynchronous_shaders` | true | true |
| `Renderer.use_disk_shader_cache` | true | true |
| `Renderer.use_vulkan_driver_pipeline_cache` | true | true |
| `Renderer.debug` | true | false |
| `Debugging.use_debug_asserts` | true | false |
| `Debugging.gpu_log_vulkan_calls` | true | false |
| `Debugging.gpu_log_memory_tracking` | true | false |
| `Renderer.post_shader_enabled` | true | false |
| `Miscellaneous.log_filter` | `*.*` | `*:Info` |

Además ambos perfiles desactivan el update check dentro del runtime de
benchmark. Esto no es una optimización de juego; evita que una ventana de
actualización bloquee o contamine la medición.

La resolución 0.5x es deliberada para tests autónomos: baja carga GPU y
tiempo de boot sin importar la calidad visual. No se aplicó a la config real
del usuario.

## Resultado de boot M0

Endpoint: primer `OpenSaveDataFileSystem`. Es un proxy consistente de
“proceso de boot llegó a acceso de save” en el setup modded del usuario, no
una detección exacta de title screen ni de juego controlable.

Serie final controlada (estado aislado persistente, caché warm, perfiles
intercalados, cooldown inicial 150 s y 60 s entre runs):

| Perfil | n | media `save_open` | min | max | media `layeredfs` |
|---|---:|---:|---:|---:|---:|
| baseline `Res1X` | 2 | 49.42 s | 48.44 s | 50.40 s | 40.15 s |
| optimized `Res1_2X` | 2 | 48.49 s | 47.99 s | 48.99 s | 39.26 s |

**Delta medido: -0.93 s (-1.9%).** Es una mejora pequeña y debe tratarse como
preliminar por n=2, no como una aceleración grande de boot. Las corridas
exploratorias previas sugerían 3-4 s, pero mezclaban cambios de metodología,
caché y estado; la serie intercalada es la referencia válida de M0.

Lectura prudente:

- La diferencia de boot es pequeña comparada con el coste total del boot
  modded. El tiempo dominante está en carga/inicialización de juego+mods,
  no en el render resolution scale.
- Los valores absolutos variaban varios segundos por térmica/carga del PC;
  por eso la serie final debe intercalarse baseline/optimizado y usarse la
  mediana o media de varias repeticiones.
- `fast` (`use_speed_limit=false`, multiplicador 200) solo fue una prueba de
  una corrida y no se adoptó: puede distorsionar timings y no aportó una
  mejora suficientemente robusta.
- Desactivar `use_vulkan_driver_pipeline_cache` no redujo el endpoint en la
  prueba A/B; se deja activado.
- `--gpu-unswizzle` queda experimental: en una corrida no crasheó pero tampoco
  mostró beneficio en la iGPU de prueba; no forma parte del perfil final.

## Hitos parseados

El JSONL guarda tiempos de emulador para:

- `boot_game`: primer `Booting game`.
- `pipeline_resources`: creación de pipeline cache/layout de Vulkan.
- `layeredfs`: primer tipo de contenido `LayeredFS` aplicado.
- `nvdrv_init`: `nvdrv` empieza a inicializarse.
- `audio1`/`audio2`: aperturas de streams cubeb (solo diagnóstico).
- `save_open`: primer `OpenSaveDataFileSystem`.

También cuenta `ExceptionRaised` y `Unmapped*`. Los runs M0 válidos tuvieron
0 excepciones y 0 unmapped.

## Trampas resueltas / conocimiento durable

1. **`-c` no es fiable para el frontend Qt.** El SDL/CLI sí consume una
   config path, pero el frontend Qt construye su config normal. Para
   aislamiento hay que usar el modo portable `user/` junto a `eden.exe`.
2. **`\default=true` significa “ignorar el valor guardado”.** Si una línea
   Qt queda como `setting\default=true`, Eden usa el default interno aunque
   `setting=...` exista. Para override real: `setting\default=false`.
3. **Per-game overrides además necesitan `\use_global=false`.**
4. **Enum de resolución:** en este Eden `Res1_2X` = 0.5x y `Res1X` = 1x.
   Un intento inicial con `Res1_4X` (0.25x) se descartó como corrida válida.
5. **`flush_line=false` impide tail en vivo confiable.** El harness siempre
   reparsea el log final tras matar Eden antes de reportar PASS/FAIL.
6. **Update check es ruido de benchmarking.** Puede dejar el proceso vivo
   sin juego o robar tiempo; se desactiva solo en el runtime aislado.
7. **`save_open` no es universal.** Sin el merge/mod stack real, el juego
   puede quedarse en loading/title o esperar input sin generar ese hito.
   `--clean-load` queda como diagnóstico, no como baseline.
8. **Copiar nand cada run distorsiona.** Las copias frescas de 350+ MB son
   reescaneadas por antivirus/NTFS y calientan el disco. Por eso el estado
   aislado persiste por defecto; `--reset-state` es opt-in.
9. **La térmica importa.** Boots repetidos en notebook producen deriva de
   varios segundos. Una comparación seria debe alternar perfiles y usar
   cooldowns.
10. **No confundir presencia de ReShade con actividad.** Hay archivos
    ReShade junto a la instalación real, pero el harness no prueba ni asume
    que estén activos.

## Seguridad y privacidad

- `runtime/`, `runtime_staging/`, `results/` y `local.json` están ignorados
  por git.
- `runtime/state-template/` contiene copias locales de nand/sdmc, incluidos
  saves. No subir ni copiar fuera de la máquina.
- Los logs crudos contienen rutas de usuario; no versionarlos. Si se usa un
  extracto en documentación, sanitizar rutas.
- El proceso puede mostrar ventana de Eden. El input automatizado se inyecta
  por UDP al emulador (cemuhook), nunca por mouse/teclado del usuario ni
  foco de ventana; el PC del usuario queda libre durante los tests.
- El harness mata solo el `eden.exe` que lanzó, usando taskkill sobre su PID
  y verificando que el path de comando corresponda al runtime.

## M0.5: modos de ejecución verificados (logic/visual)

`probe_modes.py` lanza el runtime aislado en distintos modos y registra:
boot al endpoint, ventanas creadas (título/rect/visibilidad a 4 Hz), robo de
foco (foreground real de Windows) y escrituras fuera del runtime (monitor de
seguridad sobre la config real). Resultados medidos 2026-12-12:

| Modo | Comando | Resultado | Veredicto |
|---|---|---|---|
| `qt-null-hidden` | `eden.exe --null-render` + SW_HIDE del harness | boot 55.8 s, ventanas visibles solo ~7 s iniciales, foco jamás robado | **modo logic elegido** |
| `qt-visual-managed` | `eden.exe` + `SetWindowPos` NOACTIVATE a 20,20 ~480x270 | boot 54.8 s, ventana fija en objetivo 151/152 muestras, 0 cambios de foreground | **modo visual elegido** |
| `qt-null` | `eden.exe --null-render` | boot 54.7 s pero 2 ventanas visibles | base del anterior |
| `cli-null` | `eden-cli.exe --null-render` | el huésped crashea ~21.5 s tras nvdrv (servicios que el frontend SDL no implementa) | NO viable para TOTK |
| `qt-null-offscreen` | `eden.exe -platform offscreen --null-render` | cuelgue en diálogo modal "eden" antes del log | NO viable |

Notas durables:

- Windows foreground-lock + lanzamiento detached hace que Eden **nunca robe
  foco** en ningún modo, incluso el visual. Verificado con el usuario usando
  el PC durante los tests.
- `eden-cli` lee `sdl2-config.ini`, NO `qt-config.ini`. El probe lo siembra
  como copia del qt-config preparado (mismo formato INI); sin semilla muere
  al inicializar por paths vacíos. De todas formas cli no sirve para TOTK.
- Los ~60 hwnd extra de Qt son helpers/IME ocultos, no ventanas reales.
- Mejora pendiente del modo logic: hook WinEvent para ocultar ventanas en
  <100 ms en vez del barrido a 4 Hz (flash inicial de ~7 s).

Uso:

```bash
python probe_modes.py --mode qt-null-hidden      # lógico/headless-like
python probe_modes.py --mode qt-visual-managed   # visual con ventana controlada
python probe_modes.py --mode MODE --timeout 100  # cualquiera de la tabla
```

Resultados en `results/mode_results.jsonl` + `results/logs/*-windows.json`
(ignorados por git).

## M0.5: input Switch end-to-end vía DSU/cemuhook (VERIFICADO)

Eden stock incluye un cliente cemuhook UDP (`udp_client.cpp`) que acepta un
**gamepad completo** — los 22 botones Switch, ambos sticks, motion y touch —
aunque la UI lo describe como "motion y touch". Eso permite inyectar input
real de emulador sin fork, sin AutoHotkey y sin foco de ventana:

- `dsu_server.py` — servidor DSU/cemuhook en Python stdlib puro. Streamea
  PadData a 100 Hz con CRC correcto (protocolo verificado contra
  `udp_protocol.h` de Eden). API: `server.state.press/release/tap("a")`,
  `set_stick("l", x, y)`.
- `input_poc.py` — prepara el runtime, parchea la config AISLADA
  (`enable_udp_controller=true` + `player_0_*` mapeado a
  `engine:cemuhookudp,guid:00000000-0000-0000-0000-00007f000001,port:26760,pad:0`),
  bootea en modo visual y corre el experimento control+inject en un solo boot.

Resultado verificado 2026-12-12: tras `save_open` + 42 s el título queda
interactivo; fase control de 18 s sin input (título estático) y **transición
al menú de saves 1.6 s después del primer tap de A inyectado** (evidencia BMP
en `results/input-poc/`). El título aparece interactivo ~88-90 s wall desde
el lanzamiento en este perfil (endpoint ~46-52 s + ~40 s).

Trampas aprendidas:

- El spinner de carga es casi todo negro: engaña a la detección de
  "estabilidad por píxeles". No usar estabilidad como oráculo de título.
- La captura por región de pantalla captura lo que esté encima: si el usuario
  tapa la ventana de Eden, la evidencia sale corrupta. M1 debe verificar
  oclusión (z-order) o capturar por ventana.
- Los valores `button:` del mapeo son las máscaras enum PadButton de Eden
  (A=8192, B=16384, X=4096, Y=32768, Plus=8, Minus=1, L=1024, R=2048,
  ZL=256, ZR=512, LStick=2, RStick=4, Home=262144), no índices de bit.
- TAS nativo descartado: playback requiere acción de UI (`StartStop`) y los
  scripts son estáticos por frame. No sirve como bootstrap headless.
- El fork eden-control/eden-mcp queda innecesario para input.

## Próximos pasos (fuera de M0/M0.5)

- M1: bootstrap emulator-level completo con `dsu_server.py` + oráculo de
  pantalla transitorio (pixel-diffs/regiones en modo visual) hasta tener
  memoria; flujo reactivo `wait_state`/`assert`. Secuencia objetivo:
  title→A→menú saves→A→carga→control del jugador→Minus→mapa confirmado.
  En paralelo, agente subsdk para memoria/oráculo real; una vez activo, el
  modo logic (null-render) pasa a ser default para tests sin evidencia visual.
- M2: oráculo de estado por memoria; permitirá endpoints reales como
  “title screen visible”, “save cargado”, “Link controlable”, “mapa/Purah
  Pad abierto” o asserts de actores en vez de proxies de log. También debe
  medir transiciones de carga in-game (fast travel, shrine enter/exit) antes
  de optimizar esas cargas por intuición.
- M3/M4: escenarios de test y hot-reload. Para esos casos conviene definir
  un save/estado de prueba explícito con `--refresh-state` y restaurarlo con
  `--reset-state`.

Conocimiento relacionado fuera de este tutorial: los presets manuales de
rendimiento para hardware concreto se mantienen en documentación privada del
autor. No forman parte del runtime de benchmark ni se aplican
automáticamente a la instalación real.
