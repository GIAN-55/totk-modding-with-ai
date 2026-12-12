# PhysicsTool 2.3.0 — físicas + mapas (VERIFICADO arranque GUI)

Exe: `app/PhysicsTool-2.3.0-win-x64/PhysicsTool.exe` — arranca OK (smoke test
2025-12). Activamente mantenido (KB0MB). No solo físicas: incluye edición de
mapas de TOTK (MainField/shrines) — alternativa/complemento a Starlight.

## Para qué sirve

- Cloth/physics params de actores (mods de físicas).
- Edición de mapas: colocar/mover actores en escenas — útil para el piloto de
  cofres si se prefiere GUI al scripting directo de .banc.
- Generación/edición de colisiones en algunos flujos.

## Uso humano

GUI; requiere apuntar al dump del romfs la primera vez. Documentación upstream
en el repo de KB0MB/PhysicsTool (gamebanana tiene tutoriales de usuarios).

## Uso IA

GUI-only para edición fina. La IA puede pre-procesar los .banc/.byml de la
escena con TKVSC y usar PhysicsTool para verificación visual humana.
Para colocación batch por coordenadas, preferir scripting directo (los .banc
son datos; TKVSC los edita) y reservar PhysicsTool para QA visual.

## Verificación

Cambios guardados → recargar escena en Eden (fast travel o título+save) →
actor aparece/comportamiento correcto.
