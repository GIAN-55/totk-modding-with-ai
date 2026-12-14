# Ghidra: reverse engineering of the game binary

## What it is

The NSA's open-source reverse engineering suite, used here for occasional
deep analysis of the TOTK main executable (NSO). Installation lives in
this folder on machines where it is set up; binaries are not in git.

## What it is for

Occasional use only. Most manual RE is replaced by the community symbols
CSV (`docs/reference/exking_symbols.csv`, 137k named symbols for 1.2.1);
grep the CSV before opening Ghidra. Ghidra is still needed for:

- Reading the decompiled CODE of a specific function (the CSV gives names
  and offsets, not logic).
- Verifying instruction context around a patch offset.

## Obtaining and installing

Release 12.2 from ghidra-sre.org or github.com/NationalSecurityAgency/ghidra.
Unzip here. Requires Java 17+ (21 depending on version).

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
- For quick questions, prefer the fast path: symbols CSV +
  `nso_text_121.bin` (raw .text dump, see the gdb tutorial) read with a
  python capstone disassembler. Much faster than booting Ghidra for one
  function.
- Live addresses come from the GDB stub (`qOffsets`), never from static
  assumptions.

## Use, for the human

`ghidraRun.bat` for the GUI. Import the NSO and run full analysis when a
task genuinely needs decompilation. Realistic expectation: this is a
specialist tool; the AI will tell you when a task actually needs it.

## Credits

- **Ghidra** by the **National Security Agency** (NSA), Apache 2.0,
  ghidra-sre.org.
