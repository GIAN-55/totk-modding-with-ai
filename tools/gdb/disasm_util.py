#!/usr/bin/env python3
"""Desensamblado rápido de funciones del NSO de TOTK 1.2.1 (análisis offline).

Uso:
    python disasm_util.py <offset_hex> [n_instrucciones]
    python disasm_util.py --name "game::component::Player::calcStaminaRecovery"

Requiere: capstone, nso_text_121.bin y exking_symbols.csv al lado o en
docs/reference/. Los offsets del CSV son offsets de archivo dentro del
.text (convención pchtxt), así que se leen directo del dump.

Sirve para extraer offsets de campos de structs sin Ghidra: las cargas
`ldr/ldrsw/str ... [xN, #imm]` revelan la disposición interna de las
estructuras del jugador/componentes.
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
    # búsqueda parcial si exacta falla
    with io.open(CSV, encoding="utf-8", newline="") as f:
        matches = [(r[0], r[1]) for r in csv.reader(f) if len(r) == 2 and name in r[1]]
    if len(matches) == 1:
        print(f"(única coincidencia parcial: {matches[0][1]})", file=sys.stderr)
        return int(matches[0][0], 16)
    for a, n in matches[:10]:
        print(f"  candidato: {a} {n}", file=sys.stderr)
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
    """Filtra cargas/almacenes con offset inmediato: revelan campos."""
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
            print("símbolo no encontrado", file=sys.stderr)
            return 1
        print(f"# {args[1]} @ {off:08x}")
    else:
        off = int(args[0], 16)
    if len(args) > 1 and args[-1].isdigit():
        count = int(args[-1])
    lines = disasm(off, count)
    for ln in lines:
        print(ln)
    print("\n# -- memops con offset (campos de struct) --")
    for ln in memop_offsets(lines):
        print(ln)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
