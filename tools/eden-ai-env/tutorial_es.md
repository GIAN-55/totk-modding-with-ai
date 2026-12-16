# eden-ai-env: harness aislado de pruebas para TOTK

## Estado

Infraestructura experimental en reparación. Este harness puede bootear un
runtime Eden aislado, inyectar input, capturar la ventana, leer memoria
mediante el stub GDB y ejecutar escenarios JSON. Todavía no es un sistema
confiable de validación de mods.

No uses boot exitoso, capturas o brillo como prueba suficiente de que un
mod funciona.

## Entrada activa

Usa solo `edenctl.py` cuando el trabajo con Eden sea explícitamente
necesario:

```bash
python tools/eden-ai-env/edenctl.py doctor
python tools/eden-ai-env/edenctl.py list
python tools/eden-ai-env/edenctl.py run tests/harness/scenarios/smoke_movement.json
python tools/eden-ai-env/edenctl.py status <run_id>
python tools/eden-ai-env/edenctl.py stop <run_id>
python tools/eden-ai-env/edenctl.py clean
```

`edenctl` guarda estado en `tests/results/edenctl/<run_id>/`, evidencia
efímera ignorada por git. Inspecciona `manifest.json`, `state.json`, logs
y resultados de escenarios antes de interpretar un veredicto.

## Módulos internos

Estos archivos son bibliotecas o detalles de implementación, no entradas
activas independientes:

- `bench_boot.py`: preparación del runtime usada por `edenctl`;
- `bootstrap.py`: secuencia de boot y análisis de capturas usada por
  `edenctl` y el oráculo visual;
- `edenwin.py`, `win32util.py`: control de proceso/ventana y captura;
- `dsu_server.py`, `input_config.py`: input UDP de gamepad;
- `gdbutil.py`, `oracle.py`, `save_oracle.py`: primitivas de memoria y save;
- `scenario.py`: intérprete declarativo de escenarios;
- `envsetup.py`, `rtroot.py`: configuración y localización del runtime.

No los ejecutes directamente salvo que estés reparando el harness.

## Módulos avanzados diferidos

`hotpatch.py`, `lotuskit.py`, `lkcli.py` y `manipulate.py` son piezas
avanzadas de manipulación runtime. No forman parte del flujo mínimo activo
y no deben usarse como prueba de que el tooling de mods para usuario final
funciona.

## Entradas legacy archivadas

Las entradas antiguas `pipeline.py`, `run_scenarios.py`,
`validate_input.py`, `gdb_selftest.py` y `validate_hotpatch.py` salieron de
la superficie activa. No las restaures ni las imites. La validación nueva
pertenece a casos reutilizables en `tests/` o al camino reparado de
`edenctl`.

## Instalación y setup local

Instala un nightly reciente de Eden por separado y ejecútalo una vez con
normalidad para que exista su configuración. Las keys, el firmware y la
imagen del juego deben venir de tu propia consola y nunca se redistribuyen
en este repositorio.

Después configura el runtime aislado de pruebas desde la raíz del repo:

```bash
python tools/eden-ai-env/setup_eden_ai_env.py   --eden-exe "C:/ruta/a/Eden/eden.exe"   --game "C:/ruta/a/TOTK.nsp"   --eden-home "%APPDATA%/eden"
```

El script valida las rutas, crea el esqueleto portable del runtime, copia
`eden.exe` y las DLL necesarias, y escribe el `local.json` ignorado y
específico de la máquina. El runtime por defecto es
`%LOCALAPPDATA%/eden-ai-env/runtime`; se puede sobreescribir con
`--runtime` o `EDEN_TEST_RUNTIME`. Usa `--print-only` para validar sin
escribir.

La primera ejecución real clona el estado necesario desde el home Eden
configurado hacia el runtime aislado. El perfil fuente se trata como solo
lectura. Nunca uses el perfil real de Eden ni saves reales del usuario
como estado mutable de prueba.

## Reglas de evidencia

- `passed` significa solo lo que el escenario midió realmente.
- La evidencia de memoria sirve solo para direcciones o estado conocidos.
- La evidencia visual no basta por sí sola para veredictos de mods.
- La evidencia de save está bloqueada hasta validar creación determinista
  de saves en un perfil aislado.
- La evidencia de deploy de archivos no prueba efecto dentro del juego.
