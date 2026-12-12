# MeshCodec — .bfres.mc / .chunk: SOLO LECTURA (hechos verificados 2025-12-12)

Compresión propietaria de TOTK para mallas bfres. Verdad upstream (README
oficial): **"only decompression/decoding is supported and there are no plans
to implement compression/encoding"**. Nunca existió encoder — las sesiones
anteriores malinterpretaron los bullets del README. `MeshCodec-old-broken/`
contiene un mc_cli.cpp custom de pruebas viejas — no usar, borrable.

## Estado real

- **Descomprimir .mc → bfres: VERIFICADO** con el binario oficial
  `mesh_codec.exe` (340 KB, release SimpleCLIv1.0, ya en este directorio):
  `Animal_Bass.Bass.bfres.mc` 11.281 B → bfres 32.768 B con magic `FRES`
  válido. Material de test: el dump 1.2.1 en
  `C:\Users\giang\AppData\Roaming\eden\dump\0100F2C0115B6000\romfs\Model\*.bfres.mc`.
- **Comprimir bfres → .mc: NO EXISTE en ninguna herramienta conocida**
  (ni MeshCodec ni McSharp). Problema abierto de la comunidad.

## Uso

```bash
mesh_codec.exe <directorio_con_mc> <directorio_salida>   # batch, recursivo
```

## Consecuencia estratégica para los mods

Editar MODELOS y reempaquetarlos está cerrado hoy. Los mods deben evitarlo:
- NoUltraGlue: NO hace falta tocar el .mc — la vía buena es byte-patch/hook
  sobre `UltraHandVoxelRenderer::draw` (0xc321a4 en exking_symbols.csv).
- Cofres/islas/shops usan actores EXISTENTES — no requieren .mc nuevo.
