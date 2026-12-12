# Ghidra 12.2 — NSO RE analysis (occasional use, no longer critical)

Used for deep NSO reverse engineering. Today manual RE is mostly replaced by the
community symbols CSV (docs/reference/exking_symbols.csv — 137k symbols
for 1.2.1) — grep the CSV before opening Ghidra.

## When it's still needed

- Seeing the decompiled CODE of a specific function (the CSV gives names and
  offsets, not logic). E.g. understanding what UltraHandVoxelRenderer::draw
  does before deciding the patch.
- Verifying instruction context around a patch offset.

## Human use

`ghidraRun.bat` — full analysis of the NSO takes ~1h. Symbol import scripts
live in the projects that use them.

## AI use

Headless: `support/analyzeHeadless` with scripts. For quick queries prefer:
symbols CSV + nso_text_121.bin (raw .text dump in tools/gdb/) read with a
python capstone disassembler — much faster than booting Ghidra for one
function.

## Obtaining it

ghidra-sre.org or GitHub NationalSecurityAgency/ghidra — release 12.2.
Requires Java 17+ (or 21 depending on version).
