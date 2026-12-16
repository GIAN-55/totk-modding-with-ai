# gdb: live memory access to the running game

## What it is

Python clients for the GDB remote stub that Eden exposes on TCP port
6543: `daemon.py` (persistent client), `rsp.py` (reusable protocol
class), `scan.py` (memory scanning helpers). They let you read and write
the emulated game's memory, set breakpoints and watchpoints, and resolve
runtime addresses while TOTK runs.

## What it is for

The memory oracle for mod testing: verifying that a value changed in-game
without relying on pixels, locating actor data structures by walking
pointer chains, and reverse-engineering assistance. For simple memory
read/write needs inside automated tests, prefer `tools/eden-ai-env/gdbutil.py`
and the oracle/harness integration built on it. This folder remains the
canonical home of the standalone protocol client and daemon.

## Obtaining and installing

Nothing to download beyond this repository. Requires Python 3.11+ and a
running Eden nightly (see the eden-ai-env tutorial) with the GDB stub
enabled in its configuration.

`nso_text_121.bin` (TOTK 1.2.1 main .text dump, needed for offline
analysis) is game-derived data: it is NOT distributed or versioned. Keep it
machine-local at `%LOCALAPPDATA%/totk-modding-ai/gdb/nso_text_121.bin` and
produce it from your own game dump if it is missing.

## Setup (per machine)

1. Enable the stub in the Eden configuration: `use_gdbstub=true` with
   `use_gdbstub\default=false` in the `[Debugging]` section. Apply the
   same patch to the per-game config if it exists
   (`user/config/custom/<titleid>.ini` overrides the global file). Patch
   immediately before launching: Eden rewrites its config on clean exit.
2. The stub listens on port 6543 once the game boots.
3. When finished, set the stub back to off (`use_gdbstub=false`,
   `\default=true`). Leaving it on exposes a memory debugger on a TCP
   port and interferes with normal boot timing.

## Use, for the AI

Hard rules, violating them kills the session:

- NEVER disconnect the socket. When the client closes, the stub stops
  and the game freezes. One persistent connection per session.
- The guest suspends at launch until the debugger sends `c` (continue).
  With the stub on, the guest suspends SEVERAL times during boot: use a
  re-continue guardian that resends `c` every ~1.5 s until gameplay.
- Do not halt or scan memory during boot: unmapped regions spam errors
  and can break the stub.
- Use software breakpoints (Z0), not hardware (Z1).

Typical session with the daemon:

1. Launch the game (with stub enabled), start `python daemon.py` in the
   background from a scratch directory of the active project. It connects
   when the port opens, continues the boot, stays attached.
2. Commands via files: write one line to `cmd.txt`, read results appended
   to `res.txt` (both in the daemon's working directory):
   - `m <addr_hex> <len_hex>`: read memory (response as hex)
   - `bp <addr>` / `rbp <addr>`: set/remove code breakpoint
   - `wp <addr> <size>` / `rwp`: write watchpoints
   - `c` continue, `stop` halt, `wait <secs>` block for a stop reply
   - `q <packet>`: raw query, e.g. `q qOffsets` returns `TextSeg=...`,
     the runtime base of the main NSO.
3. Address math: guest address = `TextSeg` + NSO file offset. NSO file
   offsets match pchtxt cheat offsets. Always confirm TextSeg with
   qOffsets in each session (ASLR); never assume a fixed base.
4. Symbols: `docs/game-data/exking_symbols.csv` has 137k community-named
   symbols for TOTK 1.2.1. Grep it before any blind reverse engineering.

For pointer-chain walking and validated offsets, read `tools/eden-ai-env/oracle.py`;
that module is the canonical implementation source.

## Use, for the human

Nothing to operate directly. If the AI asks, what it needs from you is:
launching the game when interactive setup is required, or performing an
in-game action while it watches memory. You do not need to know GDB.

## Credits

- GDB remote stub: part of the **Eden emulator** (eden-emu.dev).
- Protocol client, daemon and scanning scripts: developed within this
  project.
- Community symbol names: the TOTK reverse-engineering community
  (exking dump, see `docs/game-data/`).
