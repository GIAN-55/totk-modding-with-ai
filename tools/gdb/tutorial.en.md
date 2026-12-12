# Eden GDB stub debugging — persistent client (VERIFIED in RE sessions)

Eden (nightly — NOT 0.2.0 stable, that build crashes TOTK at boot on the
fsp_srv SaveDataSpaceId::Temporary assert) exposes a remote GDB stub on
TCP 6543. Tools here: `daemon.py` (persistent client), `rsp.py` (RSP class),
`scan.py` (scans). Scripts rescued from volatile C:/tmp/dbg — THIS is their
permanent home.

## Hard rules (violating them kills the session)

- **NEVER disconnect the socket**: when the client closes, the stub stops
  and the game freezes. ONE persistent connection per session.
- The guest process suspends at launch until the debugger sends `c`.
- No halt/scan during boot (unmapped regions spam and can break the stub).
- Use software breakpoints (Z0), not hardware (Z1).

## Usage

1. Enable "Enable GDB Stub" (port 6543) in Eden settings and launch the game.
2. `python daemon.py` in background — connects, continues the boot, stays
   attached.
3. File-based commands: write one line to `cmd.txt`, read `res.txt`:
   `m <addr> <len>` read memory · `bp/rbp <addr>` breakpoints · `wp/rwp`
   watchpoints · `c` continue · `stop` halt · `wait <s>` wait for stop ·
   `q qOffsets` → TextSeg = runtime NSO base.
4. `daemon.py` defaults to cmd.txt/res.txt in CWD — launch it from a scratch
   dir of the active project (e.g. `projects/<mod>/dbg/`).

## Offsets

- NSO 1.2.1 .text: file offsets = pchtxt offsets; guest = TextSeg+offset.
- Symbols: `docs/reference/exking_symbols.csv` (137k symbols, 1.2.1).
- The relation `memory ≈ 0x80019000 + file_offset` was partially confirmed —
  VERIFY with qOffsets at each site, do not assume.

## Note on nso_text_121.bin

`nso_text_121.bin` (TOTK 1.2.1 main .text dump) is required for offline
analysis. It is game-derived data — not redistributable. Produce it locally
from your own dump if missing.
