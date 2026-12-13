#!/usr/bin/env python3
"""Oráculo de saves de TOTK (canal GameData sin inyección).

Lee los archivos progress.sav que eden escribe en disco y expone las
entradas GameData por nombre. Validado offline (2026-12-13):

- magic 0x01020304 al inicio; campo +8 = fin del área de entradas
- entradas de 8 bytes desde 0x20: (hash32, value32); hash 0 = marcador
  de tipo, el value del marcador es el tipo de las entradas siguientes
- hash = MurmurHash3 x86_32 seed 0 del nombre de la flag, verificado
  byte-exacto contra pares ground truth de lotuskit (GamePause et al)
  y contra flags conocidos en un save real (PlayerStatus.Life=152,
  IsGet.Weapon_Sword_001=1, SageOfSky_IsOpenShutterInWakeUpRoom=1)

Tipos observados en un save real (conteo): 0=bool(20459), 2=int(5518),
4=float(34), arrays y otros en tipos mayores. La interpretación de value
depende del tipo: int directo, float como bits IEEE754.

Limitación inherente: el save solo se escribe cuando el juego guarda
(TOTK autosavea con frecuencia: transiciones, inventario, quests, timer).
Frescura típica por determinar empíricamente (M3).
"""
from __future__ import annotations

import struct
import time
from pathlib import Path

MAGIC = 0x01020304

# tipos de valor GameData (convención de la comunidad, por confirmar en detalle)
T_BOOL = 0
T_INT = 2
T_FLOAT = 4


def murmur32(data: bytes, seed: int = 0) -> int:
    """MurmurHash3 x86_32. Validado contra pares ground-truth:
    GamePause=0xba597383, LoadingPause=0x0eafe200,
    GamePauseWithoutEvent=0x9310c8ed, ClickPause=0xfbad2d6a."""
    c1, c2 = 0xcc9e2d51, 0x1b873593
    h = seed & 0xffffffff
    n = len(data)
    rounded = n & ~3
    for i in range(0, rounded, 4):
        k = int.from_bytes(data[i:i + 4], 'little')
        k = (k * c1) & 0xffffffff
        k = ((k << 15) | (k >> 17)) & 0xffffffff
        k = (k * c2) & 0xffffffff
        h ^= k
        h = ((h << 13) | (h >> 19)) & 0xffffffff
        h = (h * 5 + 0xe6546b64) & 0xffffffff
    k = 0
    tail = data[rounded:]
    if len(tail) == 3:
        k ^= tail[2] << 16
    if len(tail) >= 2:
        k ^= tail[1] << 8
    if len(tail) >= 1:
        k ^= tail[0]
        k = (k * c1) & 0xffffffff
        k = ((k << 15) | (k >> 17)) & 0xffffffff
        k = (k * c2) & 0xffffffff
        h ^= k
    h ^= n
    h ^= h >> 16
    h = (h * 0x85ebca6b) & 0xffffffff
    h ^= h >> 13
    h = (h * 0xc2b2ae35) & 0xffffffff
    h ^= h >> 16
    return h


def key_hash(name: str) -> int:
    return murmur32(name.encode())


class SaveFile:
    """Un progress.sav parseado."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        raw = self.path.read_bytes()
        if struct.unpack('<I', raw[:4])[0] != MAGIC:
            raise ValueError(f"no es un progress.sav: {path}")
        self.mtime = self.path.stat().st_mtime
        limit = struct.unpack('<I', raw[8:12])[0]
        if not (0x20 < limit <= len(raw)):
            limit = len(raw)
        self.entries: dict[int, tuple[int, int]] = {}
        cur_type = -1
        p = 0x20
        while p + 8 <= limit:
            h, v = struct.unpack('<II', raw[p:p + 8])
            if h == 0:
                cur_type = v
            else:
                self.entries[h] = (cur_type, v)
            p += 8

    def get(self, name: str) -> tuple[int, int] | None:
        """(tipo, valor crudo) por nombre de flag, o None."""
        return self.entries.get(key_hash(name))

    def get_int(self, name: str) -> int | None:
        e = self.get(name)
        if e is None:
            return None
        return e[1] if e[1] < 0x80000000 else e[1] - 0x100000000

    def get_bool(self, name: str) -> bool | None:
        e = self.get(name)
        return bool(e[1]) if e is not None else None

    def get_float(self, name: str) -> float | None:
        e = self.get(name)
        if e is None:
            return None
        return struct.unpack('<f', struct.pack('<I', e[1]))[0]

    def age_seconds(self) -> float:
        return time.time() - self.mtime


def save_root(runtime: str | Path) -> Path:
    """Raíz de saves de TOTK dentro del runtime portable de eden."""
    base = Path(runtime) / "user" / "nand" / "user" / "save" / "0000000000000000"
    for user_dir in base.iterdir():
        totk = user_dir / "0100F2C0115B6000"
        if totk.is_dir():
            return totk
    raise FileNotFoundError(f"save de TOTK no encontrado bajo {base}")


def newest_progress(runtime: str | Path) -> SaveFile | None:
    """El progress.sav más reciente entre todos los slots."""
    root = save_root(runtime)
    best = None
    for slot in sorted(root.glob("slot_*")):
        p = slot / "progress.sav"
        if p.exists():
            if best is None or p.stat().st_mtime > best.stat().st_mtime:
                best = p
    return SaveFile(best) if best else None


def load_flag_names(csv_path: str | Path | None = None) -> dict[int, tuple[str, str]]:
    """Mapa hash -> (tipo, nombre) desde docs/reference/gamedata_flags.csv
    (McSpazzy/totk-gamedata GameDataListFull.csv, 35447 flags)."""
    if csv_path is None:
        csv_path = Path(__file__).parent.parent.parent / "docs" / "reference" / "gamedata_flags.csv"
    import csv as csvmod
    out = {}
    with open(csv_path, encoding='utf-8') as f:
        for row in csvmod.reader(f):
            if len(row) == 5:
                out[int(row[1], 16)] = (row[3], row[4])
    return out


def decode_save(sav: SaveFile, names: dict[int, tuple[str, str]] | None = None) -> dict[str, tuple[str, object]]:
    """Decodifica todas las entradas conocidas: nombre -> (tipo, valor)."""
    if names is None:
        names = load_flag_names()
    out = {}
    for h, (t, v) in sav.entries.items():
        info = names.get(h)
        if not info:
            continue
        tname, name = info
        if tname == "Bool":
            val: object = bool(v)
        elif tname == "Float":
            val = struct.unpack('<f', struct.pack('<I', v))[0]
        elif tname in ("Int", "UInt", "Enum"):
            val = v if v < 0x80000000 else v - 0x100000000
        else:
            val = v  # arrays/structs/binarios: crudo
        out[name] = (tname, val)
    return out
