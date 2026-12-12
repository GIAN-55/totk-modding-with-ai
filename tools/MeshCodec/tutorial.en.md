# MeshCodec — .bfres.mc / .chunk: READ-ONLY (facts verified 2025-12-12)

TOTK's proprietary compression for bfres meshes. Upstream truth (official
README): **"only decompression/decoding is supported and there are no plans
to implement compression/encoding"**. An encoder never existed — earlier
sessions misread the README bullets. `MeshCodec-old-broken/` holds a custom
mc_cli.cpp from old tests — do not use, safe to delete.

## Real status

- **Decompress .mc → bfres: VERIFIED** with the official binary
  `mesh_codec.exe` (340 KB, release SimpleCLIv1.0, already in this directory):
  `Animal_Bass.Bass.bfres.mc` 11,281 B → bfres 32,768 B with valid `FRES`
  magic. Test material: the 1.2.1 dump under
  `<eden>\dump\0100F2C0115B6000\romfs\Model\*.bfres.mc`.
- **Compress bfres → .mc: DOES NOT EXIST in any known tool**
  (neither MeshCodec nor McSharp). Open community problem.

## Usage

```bash
mesh_codec.exe <dir_with_mc_files> <output_dir>   # batch, recursive
```

## Strategic consequence for mods

Editing MODELS and repacking them is closed today. Mods must avoid it:
- NoUltraGlue: no need to touch the .mc — the good path is a byte-patch/hook
  on `UltraHandVoxelRenderer::draw` (0xc321a4 in exking_symbols.csv).
- Chests/islands/shops use EXISTING actors — they don't require new .mc.

## Obtaining it

GitHub: dt-12345/MeshCodec — release `SimpleCLIv1.0`, asset `mesh_codec.exe`.
