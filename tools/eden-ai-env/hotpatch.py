#!/usr/bin/env python3
"""M4: development hot reload, apply/revert byte patches live in the
running game, commanded from outside.

Channel A (this module): pure gdbstub. The Eden stub invalidates the JIT
icache range on every `M` write (verified in the gdbstub.cpp source:
Core::InvalidateInstructionCacheRange after WriteBlock), so patched code
is retranslated and the effect is immediate, without restarting.

Channel B: lotuskit sys::patchInstall/patchRevert (ips/rips in sdmc), the
same result through the in-game path (exl::patch::CodePatcher flushes the
guest icache, dynarmic intercepts it and retranslates).

Usage model:
    hp = HotPatcher(oracle)
    hp.apply("inf_stamina", [(0x9F1DC4, bytes.fromhex("4140201E"))])
    hp.verify("inf_stamina")   # read and compare
    hp.revert("inf_stamina")   # restore captured original bytes

Golden rule: FUNCTIONAL verification of the effect belongs to the oracle
(stamina, position, visual), never to the write channel itself.
"""
from __future__ import annotations

import json
import time
from pathlib import Path


class HotPatcher:
    """Apply/revert byte patches on the main NSO through gdbstub."""

    def __init__(self, oracle, state_file: str | Path | None = None,
                 log=print):
        self.orc = oracle
        self.log = log
        self.patches: dict[str, dict] = {}
        self.state_file = Path(state_file) if state_file else None
        if self.state_file and self.state_file.exists():
            try:
                self.patches = json.loads(self.state_file.read_text())
            except Exception:
                self.patches = {}

    def _save_state(self):
        if self.state_file:
            self.state_file.write_text(json.dumps(self.patches, indent=1))

    def guest_addr(self, nso_offset: int) -> int:
        """cheat/pchtxt offset to guest address (TextSeg + offset).

        Validated in M2: cheat-format offsets correspond to the .text of
        the NSO loaded at TextSeg (gdbstub qOffsets).
        """
        if self.orc.textseg is None:
            self.orc.resolve_textseg()
        return self.orc.textseg + nso_offset

    def read_bytes(self, nso_offset: int, length: int) -> bytes | None:
        return self.orc.read(self.guest_addr(nso_offset), length)

    def write_bytes(self, nso_offset: int, data: bytes) -> bool:
        addr = self.guest_addr(nso_offset)
        r = self.orc.g.write_mem(addr, data)
        ok = r is not None and r == b"OK"
        if not ok:
            self.log(f"[hotpatch] write failed at main+{nso_offset:#x}: {r}")
        return ok

    def apply(self, name: str, patches: list[tuple[int, bytes]],
              force: bool = False) -> bool:
        """Apply a patchset: list of (nso_offset, bytes).

        Capture original bytes before writing (needed for revert).
        Idempotent: if already applied with the same bytes, do not rewrite.
        """
        if name in self.patches and self.patches[name].get("applied") and not force:
            self.log(f"[hotpatch] {name}: already applied, skipping")
            return True
        originals = []
        for off, data in patches:
            orig = self.read_bytes(off, len(data))
            if orig is None:
                self.log(f"[hotpatch] {name}: could not read original at {off:#x}")
                return False
            originals.append((off, orig.hex(), len(data)))
        ok = True
        for off, data in patches:
            cur = self.read_bytes(off, len(data))
            if cur == data:
                continue  # patched bytes are already present
            if not self.write_bytes(off, data):
                ok = False
        self.patches[name] = {
            "originals": originals,
            "patched": [(off, data.hex()) for off, data in patches],
            "applied": ok,
        }
        self._save_state()
        if ok:
            self.log(f"[hotpatch] {name}: applied ({len(patches)} records)")
        return ok

    def revert(self, name: str) -> bool:
        """Restore the original bytes captured by apply."""
        if name not in self.patches:
            self.log(f"[hotpatch] {name}: unknown patchset, nothing to revert")
            return False
        ok = True
        for off, orig_hex, length in self.patches[name]["originals"]:
            orig = bytes.fromhex(orig_hex)
            cur = self.read_bytes(off, length)
            if cur == orig:
                continue
            if not self.write_bytes(off, orig):
                ok = False
        if ok:
            self.patches[name]["applied"] = False
            self._save_state()
            self.log(f"[hotpatch] {name}: reverted")
        return ok

    def verify(self, name: str) -> bool | None:
        """Read current bytes and compare with the expected state.

        True = patched bytes present, False = original bytes present
        (reverted), None = neither (corruption or another patch on top).
        """
        if name not in self.patches:
            return None
        st = self.patches[name]
        all_patched = all_orig = True
        origs = {off: (oh, ln) for off, oh, ln in st["originals"]}
        for off, patched_hex in st["patched"]:
            data = bytes.fromhex(patched_hex)
            cur = self.read_bytes(off, len(data))
            if cur != data:
                all_patched = False
            oh, ln = origs[off]
            if cur != bytes.fromhex(oh):
                all_orig = False
        if all_patched:
            return True
        if all_orig:
            return False
        return None

    def revert_all(self):
        """Safety net: revert everything applied. Call this when closing any
        development session; the game must end up vanilla."""
        for name in list(self.patches):
            if self.patches[name].get("applied"):
                self.revert(name)


def parse_pchtxt_cheat(lines: list[str]) -> list[tuple[int, bytes]]:
    """Parse cheat lines like `040A0000 009F1DC4 1E204041`.

    Type 04 = write32 at main+offset (the value is big-endian in the file
    but is the little-endian guest instruction; it is written to memory as
    the u32 LE representation of the hex value).
    Return a list of (nso_offset, bytes).
    """
    import struct as st
    out = []
    for line in lines:
        parts = line.split()
        if len(parts) != 3:
            continue
        typew = int(parts[0], 16)
        off = int(parts[1], 16)
        val = int(parts[2], 16)
        if typew & 0xFF == 0x04 or parts[0].startswith("04"):
            out.append((off, st.pack("<I", val)))
        elif parts[0].startswith("08"):
            # write64: offset in parts[1], 64-bit value in parts[2] (high word).
            # The real format uses two lines; here we only mark it
            raise NotImplementedError("type 08 cheats require pair parsing")
    return out
