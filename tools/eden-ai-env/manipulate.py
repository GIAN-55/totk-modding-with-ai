#!/usr/bin/env python3
"""Plano de manipulación por memoria (fallback sin mods inyectados).

Manipula el estado del juego escribiendo memoria via gdbstub — canal que
no depende de ningún mod y por tanto funciona en cualquier configuración.
Complementario a lotuskit: donde lotuskit es rico (spawn, tiempo, clima),
esto es básico pero indestructible (teleport, stamina, vida).

Capacidades validadas:
  - teleport: escritura de posición en las DOS copias del struct físico
  - set_stamina: escritura en el StaminaCalculator (pc+0x13E4)
  - set_life: escritura en la cadena de vida

Regla de arquitectura igual que lotuskit: la manipulación es un canal,
la verificación SIEMPRE otro (o el mismo canal leyendo después — crosscheck
válido aquí porque el canal es directo, sin lógica interpuesta).
"""
from __future__ import annotations

import struct


def write_f32(oracle, addr: int, value: float) -> bool:
    r = oracle.g.write_mem(addr, struct.pack("<f", value))
    return r is not None and not (isinstance(r, bytes) and r.startswith(b"E"))


def teleport(oracle, base: int, x: float, y: float, z: float,
             log=print) -> bool:
    """Escribe la posición del jugador en ambas copias del struct físico.

    base: dirección del struct de físicas (oracle.walk_player_chain).
    Copia A en +0xa4/+0xb4/+0xc4, copia espejo B en +0xd4/+0xe4/+0xf4.
    El juego puede re-imponer la posición desde otras copias — escribir
    ambas maximiza la probabilidad de que pegue. Verificación posterior
    con oracle.player_position() es obligatoria.
    """
    ok = True
    # correspondencia ordenada: x=+0xa4/+0xd4, y=+0xb4/+0xe4, z=+0xc4/+0xf4
    writes = [
        (base + 0xA4, x), (base + 0xD4, x),
        (base + 0xB4, y), (base + 0xE4, y),
        (base + 0xC4, z), (base + 0xF4, z),
    ]
    for addr, v in writes:
        if not write_f32(oracle, addr, v):
            ok = False
            log(f"[manip] escritura falló en {addr:#x}")
    return ok


def teleport_relative(oracle, base: int, dx=0.0, dy=0.0, dz=0.0,
                      log=print) -> bool:
    pos = oracle.player_position()
    if not pos:
        log("[manip] sin posición base — teleport abortado")
        return False
    return teleport(oracle, base, pos[0] + dx, pos[1] + dy, pos[2] + dz, log=log)


def set_stamina(oracle, pc: int, value: float, log=print) -> bool:
    """Stamina actual: pc+0x13E4 (StaminaCalculator+0x5C en 1.2.1)."""
    ok = write_f32(oracle, pc + 0x13E4, value)
    if not ok:
        log("[manip] set_stamina falló")
    return ok


def set_life(oracle, player_actor: int, quarter_hearts: int, log=print) -> bool:
    """Vida en cuartos de corazón: [[actor+0x600]+0x248]+0x298."""
    o600 = oracle.read_u64(player_actor + 0x600)
    if not o600:
        return False
    l248 = oracle.read_u64(o600 + 0x248)
    if not l248:
        return False
    r = oracle.g.write_mem(l248 + 0x298, struct.pack("<i", quarter_hearts))
    ok = r is not None and not (isinstance(r, bytes) and r.startswith(b"E"))
    if not ok:
        log("[manip] set_life falló")
    return ok
