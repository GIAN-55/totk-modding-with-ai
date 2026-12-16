# MeshCodec: reading and decoding .bfres.mc mesh files

## What it is

This folder contains the local MeshCodec command-line copy originally
obtained from `dt-12345/MeshCodec` (`mesh_codec.exe`, release
`SimpleCLIv1.0`). That binary is a decoder for TOTK's proprietary mesh
compression format (`.bfres.mc`, `.chunk`).

The local binary is validated only for decoding. Do not assume that this
copy can encode.

## Current capability truth

Capability status changed upstream after this tool was first evaluated:

- `dt-12345/MeshCodec`: original project, decode-only according to its
  README.
- `BladesawStudios/MeshCodec`: fork whose current README claims both
  decoding and re-encoding through `meshcodec_cli.exe -c`.
- `BladesawStudios/McSharp`: current upstream README claims decoding,
  encoding and byte-for-byte roundtrip for decoded retail files.
- `UltimateBomb/totk-meshcodec`: independent Python packer that claims to
  write loadable `.bfres.mc`, including FMSH.

Those encoder claims are upstream claims, not locally validated facts.
Before using any of them in a mod, the environment must perform a
roundtrip test and an in-game load test. Until then, treat writing `.mc`
as an unvalidated capability.

## What it is for

Reading vanilla mesh data: inspecting models, extracting reference
geometry and comparing compressed/decompressed forms. It is useful for
research even while encoding remains unvalidated.

## Obtaining and installing

The validated local decoder is release `SimpleCLIv1.0` from
github.com/dt-12345/MeshCodec, asset `mesh_codec.exe`. Place it at
`%LOCALAPPDATA%/totk-modding-ai/MeshCodec/mesh_codec.exe`, not in git. No dependencies.

Do not replace it with an encoder fork silently. A future update must be
versioned, documented and validated separately.

## Setup (per machine)

Nothing beyond placing the exe.

## Use, for the AI

```bash
mesh_codec.exe <dir_with_mc_files> <output_dir>   # batch, recursive
```

- Input: `.bfres.mc` files, for example from the game dump under
  `romfs/Model/*.bfres.mc`.
- Output: standard `.bfres` files. Check the `FRES` magic to validate.
- This local tool has no verified reverse operation. Do not use it to
  write `.mc`.
- If a mod requires writing `.mc`, stop and run the encoder reevaluation
  workflow instead of assuming impossibility or assuming success.

## Use, for the human

Same command line; it is a batch tool, not interactive. If you only need
to look at a model, decode it and open the `.bfres` in a bfres-capable
viewer or in TKVSC previews.

## Credits

- Original **MeshCodec** by **dt-12345** (github.com/dt-12345/MeshCodec).
- Encoder claims noted above belong to their respective upstream projects;
  they are references for future validation, not part of the validated
  local tool yet.
