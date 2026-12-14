#!/usr/bin/env python3
"""Fast offline disassembly of TOTK 1.2.1 NSO functions.

Usage:
    python disasm_util.py <offset_hex> [instruction_count]
    python disasm_util.py --name "game::component::Player::calcStaminaRecovery"

Requires: capstone, nso_text_121.bin and exking_symbols.csv beside the tool
or in docs/reference/. CSV offsets are file offsets inside .text (pchtxt
convention), so they can be read directly from the dump.

Useful for extracting struct field offsets without Ghidra: `ldr/ldrsw/str
... [xN, #imm]` memory operations reveal the internal layout of player and
component structures.
"""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

NSO = Path(__file__).parent / "nso_text_121.bin"
CSV = Path(__file__).parent.parent.parent / "docs" / "reference" / "exking_symbols.csv"


def find_symbol(name: str) -> int | None:
    with io.open(CSV, encoding="utf-8", newline="") as f:
        for row in csv.reader(f):
            if len(row) == 2 and row[1] == name:
                return int(row[0], 16)
    # partial search if the exact lookup fails
    with io.open(CSV, encoding="utf-8", newline="") as f:
        matches = [(r[0], r[1]) for r in csv.reader(f) if len(r) == 2 and name in r[1]]
    if len(matches) == 1:
        print(f"(single partial match: {matches[0][1]})", file=sys.stderr)
        return int(matches[0][0], 16)
    for a, n in matches[:10]:
        print(f"  candidate: {a} {n}", file=sys.stderr)
    return None


def disasm(offset: int, count: int = 80, highlight_memops: bool = True) -> list[str]:
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    data = NSO.read_bytes()[offset:offset + count * 4]
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    lines = []
    for ins in md.disasm(data, offset):
        line = f"{ins.address:08x}: {ins.mnemonic:10s} {ins.op_str}"
        lines.append(line)
        if ins.mnemonic in ("ret",):
            break
    return lines


def memop_offsets(lines: list[str]) -> list[str]:
    """Filter loads/stores with immediate offsets: they reveal fields."""
    out = []
    for ln in lines:
        low = ln.lower()
        if any(k in low for k in ("ldr", "str")) and "#0x" in low:
            out.append(ln.strip())
    return out


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 1
    count = 120
    if args[0] == "--name":
        off = find_symbol(args[1])
        if off is None:
            print("symbol not found", file=sys.stderr)
            return 1
        print(f"# {args[1]} @ {off:08x}")
    else:
        off = int(args[0], 16)
    if len(args) > 1 and args[-1].isdigit():
        count = int(args[-1])
    lines = disasm(off, count)
    for ln in lines:
        print(ln)
    print("\n# -- memory operations with offsets (struct fields) --")
    for ln in memop_offsets(lines):
        print(ln)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
