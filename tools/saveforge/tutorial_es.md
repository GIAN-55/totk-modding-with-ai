# saveforge tutorial (es)

## Estado

Tooling experimental diferido. No uses Saveforge como parte del flujo mínimo
activo de mod-dev.

Puede parsear y escribir archivos `progress.sav` de TOTK sin GUI envolviendo
el editor de saves de Marc Robledo, licencia MIT, vendorado en `vendor/`. El
roundtrip local de archivo se ejercitó, pero los saves escritos por el editor
aún no están verificados dentro del juego y el diseño aislado de fixtures
sigue incompleto.

## Comandos

```bat
node tools/saveforge/saveforge.js inspect <progress.sav>
node tools/saveforge/saveforge.js build <base.sav> <profile.json> -o <out.sav>
```

Un perfil puede describir posición, stats, items del pouch y flags
seleccionados del save. Trata todo save generado como no verificado hasta que
un boot controlado de Eden pruebe que el juego lo acepta y carga el estado
esperado.

## Reglas duras de aislamiento

- Nunca escribas en el perfil real de Eden ni en saves reales del usuario.
- Nunca escribas directamente en un slot compartido del runtime como diseño
  de aislamiento de fixtures.
- No commitees saves ni outputs generados de fixtures.
- Un roundtrip de escritura de archivo no prueba que el juego acepte el save.

## Verdad actual de integración

`edenctl run` tiene una opción experimental `--save-fixture`, pero el sistema
de fixtures no es una capacidad validada. No dependas de ella para veredictos
hasta que la creación determinista y aislada de saves esté probada end-to-end.

## Evidencia requerida antes de activarlo

1. Un save sintético bootea en un runtime Eden aislado.
2. El juego lo reescribe sin corrupción.
3. Memoria o readback del save confirma el estado esperado.
4. El runtime de prueba nunca comparte estado mutable con el perfil real.

Hasta que existan esas comprobaciones, Saveforge es tooling avanzado de
referencia solamente.

## Créditos

Construido sobre el Savegame Editor para The Legend of Zelda: Tears of the
Kingdom de Marc Robledo (https://github.com/marcrobledo/savegame-editors),
licencia MIT. `vendor/` contiene una copia adaptada del JavaScript del lado
cliente del editor; todo el crédito por la investigación e implementación
del formato de save corresponde al autor original.
