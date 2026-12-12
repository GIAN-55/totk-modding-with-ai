# MeshCodec: decoding .bfres.mc mesh files (read-only)

## What it is

A decoder for TOTK's proprietary mesh compression format (`.bfres.mc`,
`.chunk`). Upstream truth, from the official README: only
decompression/decoding is supported and there are no plans to implement
encoding. `mesh_codec.exe` (release SimpleCLIv1.0) is the binary.

## What it is for

Reading vanilla mesh data: inspecting models, extracting reference
geometry. Critical limitation that shapes mod design: **no public encoder
exists anywhere**, so edited models cannot be repacked into `.mc`. Mods
must be designed to avoid needing new meshes (reuse existing actors) or
to patch code instead of meshes.

## Obtaining and installing

Release `SimpleCLIv1.0` from github.com/dt-12345/MeshCodec, asset
`mesh_codec.exe`. Place it in this folder. No dependencies.

## Setup (per machine)

Nothing beyond placing the exe.

## Use, for the AI

```bash
mesh_codec.exe <dir_with_mc_files> <output_dir>   # batch, recursive
```

- Input: `.bfres.mc` files, e.g. from the game dump under
  `romfs/Model/*.bfres.mc`.
- Output: standard `.bfres` files (check the `FRES` magic to validate).
- There is no reverse operation. Do not attempt to write `.mc` with any
  tool; no working public encoder exists.

## Use, for the human

Same command line; it is a batch tool, not interactive. If you only need
to look at a model, decode it and open the `.bfres` in a bfres-capable
viewer or in TKVSC previews.

## Credits

- **MeshCodec** by **dt-12345** (github.com/dt-12345/MeshCodec).
