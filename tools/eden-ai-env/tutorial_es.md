# eden-ai-env: entorno aislado de tests para TOTK

## Qué es

`eden-ai-env` es un harness Python alrededor de una copia portable y aislada del emulador Eden. Puede bootear TOTK, inyectar input de Switch por UDP, capturar la ventana del juego, leer y escribir memoria mediante el stub GDB, manipular el juego por canales controlados, ejecutar escenarios JSON de test y recolectar evidencia.

Existe para probar mods dentro del juego sin tocar la instalación normal de Eden del usuario, su teclado, su ratón ni su perfil real de mods.

## Para qué sirve

Úsalo para responder preguntas que la inspección de archivos no puede responder:

- ¿El juego bootea con este mod?
- ¿El mod mergea correctamente con el loadout real de TKMM del usuario?
- ¿Se llega a gameplay?
- ¿Realmente ocurrió un input, teleport, cambio de stamina o manipulación de actores?
- ¿Un byte patch se aplica y revierte en el juego corriendo?
- ¿Desaparece el problema visual exacto en una captura cercana y sin efectos que lo enmascaren?

El harness es una herramienta de testing, no una prueba por sí mismo. Una escritura correcta de archivos o una captura ambigua no son validación. Las claims finales requieren evidencia decisiva dentro del juego.

## Componentes actuales

| Archivo | Rol |
|---|---|
| `rtroot.py` | resuelve el runtime fuera del repositorio |
| `envsetup.py` | aplica parches obligatorios de config antes del launch |
| `bench_boot.py` | construye/refresca el runtime y mide boot |
| `edenwin.py` | lanza Eden y controla ventana/foco |
| `win32util.py` | enumeración de ventanas y captura PrintWindow |
| `dsu_server.py` | servidor local de gamepad UDP DSU/cemuhook |
| `input_config.py` | mapeo reusable de input en config aislada |
| `bootstrap.py` | secuencia reactiva de boot desde título a gameplay/mapa |
| `gdbutil.py` | utilidades persistentes del cliente GDB stub |
| `oracle.py` | biblioteca de oráculo de memoria, actores y visual |
| `save_oracle.py` | oráculo de save para `progress.sav` |
| `manipulate.py` | helpers de manipulación por escritura de memoria |
| `lotuskit.py` | integración de instalación/cliente lotuskit |
| `lkcli.py` | cliente CLI pequeño para scripts lotuskit |
| `hotpatch.py` | apply/revert/verify de byte patches en el juego corriendo |
| `scenario.py` | intérprete de pasos/asserts de escenarios |
| `run_scenarios.py` | bootea una vez y ejecuta escenarios JSON |
| `pipeline.py` | pipeline experimental de test de mods en un boot |
| `validate_input.py` | selftest controlado de input |
| `gdb_selftest.py` | selftest de lectura/escritura GDB |
| `validate_hotpatch.py` | selftest de plumbing hotpatch |
| `scenarios/` | escenarios reusables de smoke y cross-validation |

La interfaz unificada final todavía está en diseño. Hasta entonces usa estos scripts directamente en vez de editar su implementación.

## Setup

Requisitos:

1. Eden nightly. No uses Eden 0.2.0 stable para TOTK: ese build crashea al boot por un assert del sistema de saves.
2. Python 3.10+ inicializado con `python tools/setup_repo_env.py` desde la raíz del repositorio. Activa el `.venv` de la raíz antes de ejecutar cualquier comando Python de abajo.
3. Una instalación Eden del usuario funcionando con keys, firmware, saves y archivos de juego propios. Este repositorio no proporciona contenido del juego.

Crea `tools/eden-ai-env/local.json` localmente. Está ignorado por git:

```json
{
  "eden_exe": "C:/ruta/a/Eden/eden.exe",
  "game": "C:/ruta/al/game.xci",
  "eden_home": "C:/Users/<usuario>/AppData/Roaming/eden"
}
```

El runtime generado vive fuera del repositorio, normalmente en `%LOCALAPPDATA%/eden-ai-env/runtime`, porque las rutas profundas del repo pueden superar `MAX_PATH` y romper el boot de Eden. `rtroot.py` lo resuelve; `EDEN_TEST_RUNTIME` o `runtime_root` en `local.json` pueden sobrescribirlo.

Construye o refresca el runtime con un benchmark de boot:

```bash
cd tools/eden-ai-env
python bench_boot.py --profile optimized --runs 1 --keep-cache
```

`runtime/`, `results/` y `local.json` son estado local y nunca deben commitearse.

## Reglas de aislamiento

Estas reglas son duras:

1. Nunca lances un `eden.exe` que no tenga un directorio portable `user/` junto al ejecutable.
2. Nunca escribas en el `%APPDATA%/eden` real del usuario: config, nand, sdmc, load, saves o cachés.
3. Inyecta input solo mediante el servidor DSU local. Nunca uses el ratón, teclado o foco de ventana del usuario.
4. Mata solo el proceso Eden lanzado por el harness, por PID y ruta.
5. Aplica parches de config inmediatamente antes del launch. Eden reescribe la config al salir limpiamente.
6. No uses el mismo canal para manipular y verificar. Si lotuskit cambia stamina, verifica por GDB o save, no por lotuskit.

## Verdad sobre carga de mods

La raíz canónica aislada de despliegue de mods es:

```text
<runtime>/load/0100F2C0115B6000/<mod-name>/
```

El pipeline actual también puede preparar copias aisladas de respaldo bajo el `user/load` portable o el `sdmc/atmosphere/contents` portable cuando un mod requiere ese layout. Siguen estando dentro del runtime de pruebas. Las conclusiones históricas sobre exactamente qué rutas escanea Eden fueron inconsistentes, así que no dependas de suposiciones: inspecciona el estado efectivo del runtime y el log de boot, y nunca uses el perfil roaming del usuario como objetivo de test.

La salida real de TKMM del usuario se representa mediante el estado aislado del runtime o mediante un despliegue controlado producido con `tools/tkmm-ai-env/`. Usa el mirror TKMM cuando importe la compatibilidad con el loadout real.

## Operaciones comunes

### Medir o verificar boot

```bash
python bench_boot.py --profile optimized --runs 1 --keep-cache
python bench_boot.py --summarize
```

Usa `--clean-load` para diagnósticos controlados sin el merge TKMM. Usa `--reset-state` o `--refresh-state` solo cuando realmente necesites rebuild de estado limpio.

### Boot autónomo a gameplay

```bash
python bootstrap.py --skip-map
```

La evidencia va a un directorio timestamped bajo `results/`.

### Validar inyección de input

Ejecuta una pasada control y una de inyección:

```bash
python validate_input.py --control
python validate_input.py --inject
```

La pasada inject debe producir una transición clara mientras control no la produce. Si ambas cambian o ninguna cambia, el resultado es inconcluso.

### Ejecutar escenarios

```bash
python run_scenarios.py scenarios/smoke_movement.json scenarios/ui_states.json
python run_scenarios.py --lotuskit scenarios/lotuskit_crossval.json scenarios/teleport_crossval.json
```

Un escenario JSON es una secuencia declarativa de pasos: taps, holds, sticks, waits, captures, asserts de memoria, asserts visuales, asserts de save y opcionalmente ejecución lotuskit. Lee `scenario.py` antes de escribir pasos nuevos.

### Validar acceso de memoria GDB

```bash
python gdb_selftest.py
```

El selftest conecta al stub, continúa boot, lee memoria en la base NSO y hace una escritura no-op.

### Validar plumbing hotpatch

```bash
python validate_hotpatch.py
```

Esto valida apply/revert/verify de bytes. No es por sí mismo prueba de que un cheat tenga el efecto de gameplay deseado.

### Ejecutar el pipeline experimental de mods

```bash
python pipeline.py ruta/a/pipeline_spec.json
```

El pipeline despliega un mod en el runtime aislado, bootea, ejecuta escenarios, aplica experimentos hotpatch opcionales y escribe `results.json` más `report.md`. El orquestador existe, pero no afirmes éxito end-to-end de un mod salvo que la evidencia específica sea decisiva.

## Reglas de memoria y GDB

- El stub GDB de Eden escucha en el puerto 6543 cuando está activo.
- El guest puede suspenderse varias veces durante boot. Usa el guard de re-continue implementado por el harness/oracle.
- No desconectes casualmente un socket GDB. En builds afectados el stub puede detenerse y congelar el juego. Prefiere una conexión persistente por sesión.
- No escanees memoria durante boot temprano.
- Desactiva el stub al terminar la sesión de memoria.
- Los offsets de cheats comunitarios validados aquí son offsets de memoria relativos a la base text del NSO. Verifica bytes antes de interpretar resultados.

## Reglas de input

- El neutro de sticks DSU es 128, no 0.
- Los sticks usan valores 0-255. `lstick` mueve a Link; `rstick` mueve la cámara. El movimiento de cámara puede fingir evidencia visual de movimiento.
- Valida locomoción con dos canales independientes, normalmente captura visual más posición en memoria.
- Tras llegar a gameplay desde una intro de spawn, espera unlock/settle antes de medir movimiento.
- Un proceso Python zombie puede retener el puerto UDP 26760. El guard DSU en `dsu_server.py` es obligatorio; no lo evites.

## Reglas de captura y ventana

- `PrintWindow(PW_RENDERFULLCONTENT)` es la ruta correcta de captura.
- No funciona con la ventana del juego minimizada.
- Modo visual significa ventana restaurada pequeña, normalmente fuera del paso del usuario.
- No muevas, redimensiones, minimices ni cierres la ventana del harness durante un test.
- Highlight glow, motion blur, distancia y oclusión pueden invalidar evidencia visual. Usa capturas cercanas del elemento exacto validado.

## Reglas de lotuskit

lotuskit es un plano de manipulación y preparación, no un oráculo independiente de verdad. Puede ejecutar AngelScript dentro del juego por websocket tras ser instalado en el runtime aislado.

Restricciones importantes:

- lotuskit y TKMM colisionan en boot si ambos están activos. Deshabilita TKMM en sesiones lotuskit o no uses lotuskit en tests de compatibilidad TKMM.
- Settings que bloquean red, como airplane mode, rompen el websocket. `envsetup.py` debe parchear la config de red aislada antes del launch.
- Nunca copies lotuskit a la instalación roaming Eden del usuario.
- Si lotuskit cambia estado del juego, verifica el efecto por memoria, save o evidencia visual desde un canal separado.

## Reglas de hotpatch

`hotpatch.py` permite apply/revert/verify de byte patches en el juego corriendo. Los offsets de cheats deben verificarse contra bytes originales antes de interpretar. Que un byte cambie en memoria prueba plumbing, no comportamiento de gameplay. La prueba funcional requiere un escenario que ejercite la ruta de código afectada.

## Estándares de evidencia

Reporta estado honestamente como probado, probable, no testeado o fallido.

Estándares mínimos:

- Las claims visuales requieren capturas cercanas, bien encuadradas y en condiciones equivalentes.
- Las comparaciones vanilla/parcheado deben usar la misma escena, cámara y estado en lo posible.
- No conviertas evidencia ambigua en confirmada porque un test terminó.
- Si el mod debe funcionar con la lista real de mods del usuario, valida contra el loadout mergeado representado por `tkmm-ai-env` o un despliegue aislado equivalente.

## Uso para una persona

Mientras la IA ejecuta tests:

- No muevas, redimensiones, minimices ni cierres la ventana Eden de prueba.
- No cierres el terminal que ejecuta el test.
- Puedes usar otras aplicaciones normalmente. La inyección de input no roba teclado ni ratón.
- Si la posición de la ventana molesta, díselo a la IA para que la reubique.

## Créditos

- Eden emulator por el equipo Eden: https://eden-emu.dev
- Protocolo cemuhook/DSU por rajkosto
- totk-lotuskit por sus autores upstream
- Código del harness desarrollado dentro de este repositorio
