# Ghidra: reverse engineering of the game binary

## What it is

The NSA's open-source reverse engineering suite, used here for occasional
deep analysis of the TOTK main executable (NSO). The installation is machine-local and lives outside the
repository, normally at `%LOCALAPPDATA%/totk-modding-ai/ghidra`.
Only scripts and documentation are versioned here.

## What it is for

Occasional use only. Most manual RE is replaced by the community symbols
CSV (`docs/game-data/exking_symbols.csv`, 137k named symbols for 1.2.1);
grep the CSV before opening Ghidra. Ghidra is still needed for:

- Reading the decompiled CODE of a specific function (the CSV gives names
  and offsets, not logic).
- Verifying instruction context around a patch offset.

## Obtaining and installing

Release 12.2 from ghidra-sre.org or github.com/NationalSecurityAgency/ghidra.
Unzip into the machine-local path above. Requires Java 17+ (21 depending on version).

## Setup (per machine)

Nothing beyond the unzip and Java. NSO analysis projects are per-mod and
live in `projects/<name>/`, not here.

## Use, for the AI

- Headless analysis: `support/analyzeHeadless` with scripts. Full analysis
  of the NSO takes about an hour.
- Reusable scripts live in `scripts/`:
  - `ListProgs.java`: headless smoke test.
  - `DumpMem.java <out.txt>`: memory block inventory.
  - `DecompileList.java <out.txt> <addr...>`: decompile functions by address.
  - `DumpVtable.java <out.txt> <addr...>`: inspect vtable slots.
  Output paths are explicit arguments; do not use scripts that hardcode
  machine-specific paths.
- For quick questions, use the symbols CSV first. When instruction context
  or decompilation is required, use the headless scripts above; do not add
  an ad-hoc disassembly dependency to the reproducible Python environment.
- Live addresses come from the GDB stub (`qOffsets`), never from static
  assumptions.

## Use, for the human

`ghidraRun.bat` for the GUI. Import the NSO and run full analysis when a
task genuinely needs decompilation. Realistic expectation: this is a
specialist tool; the AI will tell you when a task actually needs it.

## Credits

- **Ghidra** by the **National Security Agency** (NSA), Apache 2.0,
  ghidra-sre.org.
