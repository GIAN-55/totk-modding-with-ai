# MeshCodec: lectura y decodificación de meshes .bfres.mc

## Qué es

Esta carpeta contiene la copia local de MeshCodec obtenida originalmente
de `dt-12345/MeshCodec` (`mesh_codec.exe`, release `SimpleCLIv1.0`). Ese
binario es un decodificador del formato propietario de compresión de
meshes de TOTK (`.bfres.mc`, `.chunk`).

El binario local está validado solo para decodificar. No asumas que esta
copia puede codificar.

## Verdad actual de capacidades

El estado upstream cambió después de la primera evaluación de esta
herramienta:

- `dt-12345/MeshCodec`: proyecto original, solo decodifica según su
  README.
- `BladesawStudios/MeshCodec`: fork cuyo README actual afirma soportar
  decodificación y re-codificación mediante `meshcodec_cli.exe -c`.
- `BladesawStudios/McSharp`: el README upstream actual afirma
  decodificación, codificación y roundtrip byte a byte para archivos
  retail decodificados.
- `UltimateBomb/totk-meshcodec`: packer independiente en Python que
  afirma escribir `.bfres.mc` cargables, incluyendo FMSH.

Esas capacidades de encode son afirmaciones upstream, no hechos validados
localmente. Antes de usarlas en un mod, el entorno debe hacer una prueba
de roundtrip y una prueba de carga en juego. Hasta entonces, escribir
`.mc` es una capacidad no validada.

## Para qué sirve

Leer datos de meshes vanilla: inspeccionar modelos, extraer geometría de
referencia y comparar formas comprimidas/descomprimidas. Es útil para
investigación aunque el encode siga sin validarse.

## Obtención e instalación

El decoder local validado es release `SimpleCLIv1.0` de
github.com/dt-12345/MeshCodec, asset `mesh_codec.exe`. Colócalo en
`%LOCALAPPDATA%/totk-modding-ai/MeshCodec/mesh_codec.exe`, no en git. Sin dependencias.

No lo reemplaces silenciosamente por un fork con encoder. Una actualización
futura debe quedar versionada, documentada y validada por separado.

## Setup (por máquina)

Nada más allá de colocar el exe.

## Uso, para la IA

```bash
mesh_codec.exe <dir_con_archivos_mc> <dir_salida>   # batch, recursivo
```

- Entrada: archivos `.bfres.mc`, por ejemplo del dump del juego bajo
  `romfs/Model/*.bfres.mc`.
- Salida: archivos `.bfres` estándar. Verifica el magic `FRES` para
  validar.
- Esta herramienta local no tiene operación inversa verificada. No la uses
  para escribir `.mc`.
- Si un mod requiere escribir `.mc`, detente y ejecuta el flujo de
  reevaluación de encoders en vez de asumir imposibilidad o éxito.

## Uso, para una persona

La misma línea de comandos; es herramienta batch, no interactiva. Si solo
necesitas mirar un modelo, decodifícalo y abre el `.bfres` en un visor
compatible o en los previews de TKVSC.

## Créditos

- **MeshCodec** original por **dt-12345** (github.com/dt-12345/MeshCodec).
- Las afirmaciones de encode mencionadas pertenecen a sus proyectos
  upstream respectivos; son referencias para validación futura, no parte
  de la herramienta local validada todavía.
