# tests/

Comprobaciones automáticas de integridad y plantillas ejecutables de validación.

## Comandos

```bash
python tests/doctor.py
python tests/run.py --list
python tests/run.py --suite unit
python tests/run.py --suite system
python tests/run.py --suite harness
```

`doctor` es de solo lectura y comprueba el setup requerido. `unit` cubre
lógica local. `system` comprueba integraciones cuando existen los servicios
locales requeridos. `harness` contiene escenarios Eden y puede lanzar
procesos del emulador; ejecútalo solo cuando el setup aislado de Eden esté
configurado.

Si falta un servicio opcional, el resultado debe ser `inconclusive`, no un
éxito silencioso. Inspecciona `tests/results/<run-id>/` para stdout, stderr
y artefactos de evidencia.

El output de runs tiene límite automático: el runner conserva solo los 10
directorios de run más recientes y borra los antiguos tras cada run. Usa
`--keep-results N` para cambiar el límite, por ejemplo al depurar un fallo
que necesita más historial.

## Estructura

- `system/`: comprobaciones de integración del repositorio y herramientas.
- `harness/`: escenarios Eden reutilizables y helpers de oráculos.
- `unit/`: tests rápidos de lógica y políticas.
- `fixtures/`: fixtures pequeños reutilizables.
- `templates/`: plantillas copiables para nuevos checks o briefs de mods.
- `results/`: output local ignorado, podado automáticamente a los runs más recientes.

## Escribir casos nuevos

Copia `templates/case.template.json` en el directorio `cases/` apropiado y
edita comando, timeout y salida esperada. Usa `{VENV_PYTHON}` para el Python
del repositorio y `{RUN_DIR}` para artefactos locales del run. No escribas
salida de tests fuera de `tests/results/`.

