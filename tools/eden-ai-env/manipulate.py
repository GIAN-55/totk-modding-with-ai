#!/usr/bin/env python3
"""Memory-manipulation plane (fallback without injected mods).

Manipulates game state by writing memory through gdbstub, a channel that
does not depend on any mod and therefore works in any configuration.
Complementary to lotuskit: where lotuskit is rich (spawn, time, weather),
this plane is basic but hard to disable (teleport, stamina, life).

Validated capabilities:
  - teleport: position writes to BOTH copies of the physics struct
  - set_stamina: write to the StaminaCalculator (pc+0x13E4)
  - set_life: write through the life pointer chain

Same architecture rule as lotuskit: manipulation is one channel and
verification is ALWAYS another (or the same channel read back afterwards;
that crosscheck is valid here because the channel is direct, with no
intermediate logic).
"""
from __future__ import annotations

import struct


def write_f32(oracle, addr: int, value: float) -> bool:
    r = oracle.g.write_mem(addr, struct.pack("<f", value))
    return r is not None and not (isinstance(r, bytes) and r.startswith(b"E"))


def teleport(oracle, base: int, x: float, y: float, z: float,
             log=print) -> bool:
    """Write the player position to both copies of the physics struct.

    base: address of the physics struct (oracle.walk_player_chain).
    Copy A at +0xa4/+0xb4/+0xc4, mirror copy B at +0xd4/+0xe4/+0xf4.
    The game can re-impose position from other copies; writing both
    maximizes the chance that the teleport sticks. A later verification
    with oracle.player_position() is mandatory.
    """
    ok = True
    # ordered mapping: x=+0xa4/+0xd4, y=+0xb4/+0xe4, z=+0xc4/+0xf4
    writes = [
        (base + 0xA4, x), (base + 0xD4, x),
        (base + 0xB4, y), (base + 0xE4, y),
        (base + 0xC4, z), (base + 0xF4, z),
    ]
    for addr, v in writes:
        if not write_f32(oracle, addr, v):
            ok = False
            log(f"[manip] write failed at {addr:#x}")
    return ok


def teleport_relative(oracle, base: int, dx=0.0, dy=0.0, dz=0.0,
                      log=print) -> bool:
    pos = oracle.player_position()
    if not pos:
        log("[manip] no base position; teleport aborted")
        return False
    return teleport(oracle, base, pos[0] + dx, pos[1] + dy, pos[2] + dz, log=log)


def set_stamina(oracle, pc: int, value: float, log=print) -> bool:
    """Current stamina: pc+0x13E4 (StaminaCalculator+0x5C in 1.2.1)."""
    ok = write_f32(oracle, pc + 0x13E4, value)
    if not ok:
        log("[manip] set_stamina failed")
    return ok


def set_life(oracle, player_actor: int, quarter_hearts: int, log=print) -> bool:
    """Life in quarter hearts: [[actor+0x600]+0x248]+0x298."""
    o600 = oracle.read_u64(player_actor + 0x600)
    if not o600:
        return False
    l248 = oracle.read_u64(o600 + 0x248)
    if not l248:
        return False
    r = oracle.g.write_mem(l248 + 0x298, struct.pack("<i", quarter_hearts))
    ok = r is not None and not (isinstance(r, bytes) and r.startswith(b"E"))
    if not ok:
        log("[manip] set_life failed")
    return ok
