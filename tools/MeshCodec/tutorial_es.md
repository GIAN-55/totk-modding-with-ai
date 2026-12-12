# MeshCodec: decodificación de meshes .bfres.mc (solo lectura)

## Qué es

Un decodificador del formato propietario de compresión de meshes de TOTK
(`.bfres.mc`, `.chunk`). Verdad upstream, del README oficial: solo se
soporta descompresión/decodificación y no hay planes de implementar
codificación. `mesh_codec.exe` (release SimpleCLIv1.0) es el binario.

## Para qué sirve

Leer data de meshes vanilla: inspeccionar modelos, extraer geometría de
referencia. Limitación crítica que moldea el diseño de mods: **no existe
ningún codificador público en ninguna parte**, así que los modelos
editados no se pueden reempaquetar a `.mc`. Los mods deben diseñarse para
no necesitar meshes nuevos (reusar actores existentes) o parchar código
en vez de meshes.

## Obtención e instalación

Release `SimpleCLIv1.0` de github.com/dt-12345/MeshCodec, asset
`mesh_codec.exe`. Colocarlo en esta carpeta. Sin dependencias.

## Setup (por máquina)

Nada más allá de colocar el exe.

## Uso, para la IA

```bash
mesh_codec.exe <dir_con_archivos_mc> <dir_salida>   # batch, recursivo
```

- Entrada: archivos `.bfres.mc`, ej. del dumpeo del juego bajo
  `romfs/Model/*.bfres.mc`.
- Salida: archivos `.bfres` estándar (verificar el magic `FRES` para
  validar).
- No existe operación inversa. No intentar escribir `.mc` con ninguna
  herramienta; no existe codificador público funcional.

## Uso, para el humano

La misma línea de comandos; es herramienta batch, no interactiva. Si solo
necesitas mirar un modelo, decodifícalo y abre el `.bfres` en un visor
compatible o en los previews de TKVSC.

## Créditos

- **MeshCodec** por **dt-12345** (github.com/dt-12345/MeshCodec).
