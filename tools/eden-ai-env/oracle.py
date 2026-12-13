#!/usr/bin/env python3
"""Oráculo de memoria de TOTK 1.2.1 (M2): biblioteca de asserts reusables.

Lee estado del juego en vivo vía el stub GDB de Eden. La pieza central es
la cadena de punteros del jugador (validada funcionalmente en pos_probe):

    [main+0x471DCB0] -> +0xC8 -> +0x178 -> +0x30  =>  struct de físicas del
    jugador: posición xyz en +0xa4/+0xb4/+0xc4 (doble copia +0xd4/+0xe4/+0xf4)

Los offsets adicionales se descubren y validan empíricamente con
oracle_discovery.py y se documentan aquí cuando quedan confirmados.

Reglas duras (heredadas de gdb_probe/pos_probe):
- Una sola conexión persistente por sesión; NUNCA desconectar.
- El guest se suspende varias veces en boot: guardián de re-continue.
- Confirmar TextSeg con qOffsets en cada sesión (ASLR).
"""
from __future__ import annotations

import struct
import threading
import time
from pathlib import Path

CHAIN_START = 0x471DCB0
CHAIN_HOPS = [0xC8, 0x178, 0x30]

# Offsets validados funcionalmente dentro del struct final (final_base),
# por oracle_discovery (sprint/salto con evidencia de diff):
POS_X = 0xA4
POS_Y = 0xB4
POS_Z = 0xC4
# Posición: doble copia sincronizada en +0xd4/+0xe4/+0xf4.
VEL_X = 0xF8
VEL_Y = 0xFC   # el cheat moon jump escribe aquí 10.0: consistente
VEL_Z = 0x100
# Velocidad: copias adicionales en +0x1ec/+0x1f0/+0x1f4 y +0x210/+0x214/+0x218.
# Signatura validada: 0 en reposo, ~5.7/5.7 m/s en sprint diagonal,
# velY negativa en descenso de salto.


def u64le(mem: bytes, off: int = 0) -> int:
    return struct.unpack("<Q", mem[off:off + 8])[0]


def f32le(mem: bytes, off: int = 0) -> float:
    return struct.unpack("<f", mem[off:off + 4])[0]


def u32le(mem: bytes, off: int = 0) -> int:
    return struct.unpack("<I", mem[off:off + 4])[0]


class Oracle:
    """Acceso de alto nivel al estado del juego sobre una conexión RSP."""

    def __init__(self, rsp):
        self.g = rsp
        self.textseg: int | None = None
        self.final_base: int | None = None
        self.hops: dict = {}

    # ---- infraestructura ----

    def resolve_textseg(self) -> int:
        r = self.g.cmd(b"qOffsets")
        self.textseg = int(r.split(b"TextSeg=")[1].split(b";")[0], 16)
        return self.textseg

    def read_u64(self, addr: int) -> int | None:
        mem = self.read(addr, 8)
        if mem is None or len(mem) < 8:
            return None
        return u64le(mem)

    def read(self, addr: int, length: int, retries: int = 4) -> bytes | None:
        """Lectura con reintentos: el stub falla transitoriamente bajo
        carga de render (verificado en oracle_validation run 1: lecturas
        None intermitentes durante sprint)."""
        for attempt in range(retries):
            mem = self.g.read_mem(addr, length)
            if mem is not None and len(mem) >= length:
                return mem
            time.sleep(0.15)
        return mem

    def walk_player_chain(self, retries: int = 7, wait: float = 5.0,
                          log=print) -> int | None:
        """Camina la cadena del jugador con reintentos (la intro de spawn
        enlaza las sub-estructuras tarde). Devuelve final_base o None."""
        if self.textseg is None:
            self.resolve_textseg()
        for attempt in range(1, retries + 1):
            addr = self.textseg + CHAIN_START
            p = self.read_u64(addr)
            hops = {"p0": p}
            cur = p
            ok = bool(p and p >= 0x10000)
            if ok:
                for hop in CHAIN_HOPS:
                    cur = self.read_u64(cur + hop) if cur else None
                    hops[f"at_{hop:x}"] = cur
                    if not cur or cur < 0x10000:
                        ok = False
                        break
            log(f"[oracle] walk intento {attempt}: "
                f"{ {k: hex(v) if isinstance(v, int) else v for k, v in hops.items()} }")
            if ok:
                self.final_base = cur
                self.hops = hops
                return cur
            time.sleep(wait)
        return None

    # ---- asserts validados ----

    def player_position(self) -> tuple[float, float, float] | None:
        """Posición de Link (x, y, z). Validada funcionalmente: cambia de
        forma coherente con movimiento inyectado (pos_probe run final).
        UNA sola lectura de la región strided (x@+0xa4,y@+0xb4,z@+0xc4) —
        reduce la superficie de fallo transitorio 3x frente a lecturas
        separadas."""
        if not self.final_base:
            return None
        mem = self.read(self.final_base + POS_X, 0x24)
        if not mem or len(mem) < 0x24:
            return None
        return (f32le(mem, 0), f32le(mem, 0x10), f32le(mem, 0x20))

    def player_velocity(self) -> tuple[float, float, float] | None:
        """Velocidad de Link (vx, vy, vz) en m/s. Validada: 0 en reposo,
        distinta de 0 en movimiento, vy negativa al caer."""
        if not self.final_base:
            return None
        mem = self.read(self.final_base + VEL_X, 12)
        if not mem or len(mem) < 12:
            return None
        return (f32le(mem, 0), f32le(mem, 4), f32le(mem, 8))

    def speed(self) -> float | None:
        """Magnitud de velocidad horizontal+vertical."""
        v = self.player_velocity()
        if v is None:
            return None
        return sum(x * x for x in v) ** 0.5

    def is_airborne(self, window: float = 0.25) -> bool | None:
        """Heurística: posición Y cambia sin input de locomoción o vy != 0
        de forma sostenida."""
        v = self.player_velocity()
        if v is None:
            return None
        return abs(v[1]) > 0.5

    def player_region(self, start: int = 0x0, length: int = 0x200) -> bytes | None:
        """Volcado crudo de la región del struct del jugador, para análisis
        y descubrimiento de nuevos offsets."""
        if not self.final_base:
            return None
        return self.read(self.final_base + start, length)

    def is_moving(self, window: float = 0.5, threshold: float = 0.05) -> bool | None:
        """Verdadero si la posición cambia más que threshold en window
        segundos. Útil como assert de locomoción."""
        p0 = self.player_position()
        if p0 is None:
            return None
        time.sleep(window)
        p1 = self.player_position()
        if p1 is None:
            return None
        d = sum((a - b) ** 2 for a, b in zip(p0, p1)) ** 0.5
        return d > threshold


def region_floats(mem: bytes) -> list[float]:
    n = len(mem) // 4 * 4
    return list(struct.unpack(f"<{n // 4}f", mem[:n]))


def region_u32s(mem: bytes) -> list[int]:
    n = len(mem) // 4 * 4
    return list(struct.unpack(f"<{n // 4}I", mem[:n]))


def diff_floats(before: bytes, after: bytes, base_off: int = 0,
                min_delta: float = 0.01, magnitude_max: float = 30000.0
                ) -> list[dict]:
    """Compara dos volcados como floats; devuelve offsets que cambiaron."""
    a, b = region_floats(before), region_floats(after)
    out = []
    for i, (x, y) in enumerate(zip(a, b)):
        if x == x and y == y and abs(x) < magnitude_max and abs(y) < magnitude_max:
            if abs(y - x) > min_delta:
                out.append({"off": base_off + i * 4, "pre": round(x, 4),
                            "post": round(y, 4), "delta": round(y - x, 4)})
    return out


def diff_u32s(before: bytes, after: bytes, base_off: int = 0) -> list[dict]:
    """Compara dos volcados como u32; para flags y contadores."""
    a, b = region_u32s(before), region_u32s(after)
    out = []
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            out.append({"off": base_off + i * 4, "pre": x, "post": y})
    return out


class RecontinuingGuard:
    """Guardián de re-continue: el guest se suspende varias veces en boot
    con el stub activo. Reenvía c cada intervalo mientras viva."""

    def __init__(self, rsp, interval: float = 1.5):
        self.g = rsp
        self.interval = interval
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._loop, daemon=True)

    def _loop(self):
        while not self._stop.is_set():
            time.sleep(self.interval)
            try:
                self.g.cont()
            except Exception:
                pass

    def start(self):
        self._t.start()
        return self

    def stop(self):
        self._stop.set()


# ---------------------------------------------------------------------------
# Oráculo visual complementario (calibrado en M1): los estados que no viven
# en el struct de físicas se detectan por imagen. Umbrales validados:
#   gameplay: motion inter-frame ~0.57-0.65+, brillo full ~110-130
#   loading (mapa sepia): brillo ~52, motion ~0.001-0.005
#   mapa abierto: motion colapsa a ~0.15 (iconos animados), brillo alto
# ---------------------------------------------------------------------------

class VisualOracle:
    """Asserts de estado basados en capturas PrintWindow. Complementa la
    memoria: lo visual valida lo que la memoria no cubre (y viceversa)."""

    def __init__(self, hwnd: int, workdir: Path):
        self.hwnd = hwnd
        self.workdir = Path(workdir)
        self.workdir.mkdir(parents=True, exist_ok=True)
        self._last = None

    def capture(self, tag: str = "now") -> Path | None:
        import win32util
        p = self.workdir / f"voracle_{tag}.bmp"
        try:
            win32util.capture_window_printwindow(self.hwnd, p)
            return p
        except Exception:
            return None

    def motion_between(self, path_a: Path, path_b: Path) -> float:
        import win32util
        d = win32util.bmp_difference_metric(path_a, path_b)
        return d.get("diff_ratio", 0.0) if d.get("comparable") else 0.0

    def brightness(self, path: Path) -> float:
        from bootstrap import analyze_bmp
        return analyze_bmp(path)["full"]

    def measure(self, tag: str = "m", settle: float = 0.7) -> dict:
        """Muestra combinada: brillo + motion contra captura anterior."""
        import time as _t
        a = self.capture(tag + "_a")
        _t.sleep(settle)
        b = self.capture(tag + "_b")
        if not a or not b:
            return {"ok": False}
        return {"ok": True,
                "brightness": self.brightness(b),
                "motion": self.motion_between(a, b)}

    def state(self) -> str:
        """Clasificador de estado de alto nivel:
        'loading' | 'map_or_menu' | 'gameplay' | 'unknown'.
        Umbrales de la calibración M1."""
        m = self.measure("state")
        if not m.get("ok"):
            return "unknown"
        br, mo = m["brightness"], m["motion"]
        # loading: pantalla sepia estática, sin animación
        if br < 70 and mo < 0.02:
            return "loading"
        # mapa: sepia oscuro (~55) pero con iconos animados
        if br < 65 and mo >= 0.02:
            return "map"
        # pausa/inventario: banda intermedia (~75-85) con juego atenuado
        if 65 <= br < 105:
            return "pause_or_menu"
        # gameplay: brillante y con movimiento de mundo
        if br >= 105 and mo > 0.3:
            return "gameplay"
        if br >= 105:
            return "gameplay_static_frame"
        return "unknown"

    def is_loading(self) -> bool:
        return self.state() == "loading"

    def is_map(self) -> bool:
        return self.state() == "map"

    def is_pause_menu(self) -> bool:
        return self.state() == "pause_or_menu"

    def is_gameplay(self) -> bool:
        return self.state() == "gameplay"

    def cleanup(self):
        """Los BMPs son evidencia temporal: borrar tras consumir."""
        for p in self.workdir.glob("voracle_*.bmp"):
            try:
                p.unlink()
            except OSError:
                pass


# ===== Walk canónico del actor (validado en walk_probe v2, 2026-12-13) =====
# Fuente: docs/M3_RESEARCH.md sec.2. Tres proyectos independientes coinciden.
# Validado en 1.2.1: resuelve completo, enumera actores residentes con
# nombres en +0x218 (NO 0x210) y la posición del actor Player en +0x2b4
# coincide EXACTAMENTE (dist 0.000m) con la del struct de físicas.
SCENE_SLOT = 0x4728538
ACTOR_NAME_OFF = 0x218
ACTOR_POS = 0x2B4
ACTOR_ROT = 0x2C0
PLAYERREF_INDEX = 0x75  # GameComponentIndex::PlayerRef (lotuskit exkingEnums)


class ActorWalk:
    """Enumeración de actores residentes vía la escena (canal memoria).

    Los actores residentes son los permanentes del sistema: Player,
    PlayerCamera, EventCamera, Parasail, CameraXLinkControl, ThrowBox,
    Exterminator. Los actores dinámicos (NPCs, enemigos, objetos) NO están
    aquí: viven en las listas del ActorMgr/BaseProcMgr (frontera M3).
    """

    def __init__(self, oracle: "Oracle"):
        self.o = oracle
        self.player_actor: int | None = None
        self.actors: list[tuple[int, str | None]] = []

    def resolve(self, log=print) -> bool:
        o = self.o
        if o.textseg is None:
            o.resolve_textseg()
        module = o.read_u64(o.textseg + SCENE_SLOT)
        scene = o.read_u64(module + 0x1E8) if module else None
        if not scene:
            log("[walk] no resuelve scene")
            return False
        mem = o.read(scene + 0x50, 4)
        count = u32le(mem) if mem else 0
        comps = o.read_u64(scene + 0x58)
        if not (14 <= count <= 256) or not comps:
            log(f"[walk] scene inválida count={count}")
            return False
        resident = o.read_u64(comps + 13 * 8)
        if not resident:
            log("[walk] sin resident mgr")
            return False
        mem = o.read(resident + 0x20, 4)
        nact = u32le(mem) if mem else 0
        links = o.read_u64(resident + 0x28)
        if not links or not (1 <= nact <= 64):
            log(f"[walk] resident inválido nact={nact}")
            return False
        self.actors = []
        for i in range(nact):
            data = o.read_u64(links + i * 0x70 + 8)
            actor = o.read_u64(data + 0x40) if data else None
            if not actor:
                continue
            nptr = o.read_u64(actor + ACTOR_NAME_OFF)
            mem = o.read(nptr, 32) if nptr else None
            name = None
            if mem:
                raw = mem.split(b"\0")[0]
                if len(raw) >= 3 and all(32 <= c < 127 for c in raw):
                    name = raw.decode("ascii")
            self.actors.append((actor, name))
            if name == "Player":
                self.player_actor = actor
        log(f"[walk] {len(self.actors)} actores residentes: "
            f"{[n for _, n in self.actors if n]}")
        return self.player_actor is not None

    def actor_position(self, actor: int) -> tuple[float, float, float] | None:
        mem = self.o.read(actor + ACTOR_POS, 12)
        if not mem:
            return None
        return (f32le(mem, 0), f32le(mem, 4), f32le(mem, 8))

    def player_position_actor(self) -> tuple[float, float, float] | None:
        """Posición del jugador vía el objeto actor (segundo canal,
        redundante con el struct de físicas: cross-check gratis)."""
        if not self.player_actor:
            return None
        return self.actor_position(self.player_actor)

    def positions_consistent(self, tol: float = 1.0) -> bool | None:
        """Cross-check de los dos canales de posición: deben coincidir.
        None si alguno no lee."""
        if not self.player_actor or not self.o.final_base:
            return None
        a = self.actor_position(self.player_actor)
        b = self.o.player_position()
        if not a or not b:
            return None
        d = sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5
        return d < tol


# ===== PlayerComponent / stamina (layout deducido de datos walk_probe v2) =====
# Datos empíricos: en actor+0x220 hay un count pequeño (0xa7=167, plausible:
# el enum de componentes llega a >0x93 y Player tiene muchos), y en
# actor+0x228 un puntero heap válido: interpretación count@0x220, array de
# punteros de componentes en [actor+0x228], stride 8. PlayerComponent =
# comps[0x75] (PlayerRef). Validación: backptr pc+0x18 == actor.
# StaminaCalculator embebido en PlayerComponent+0x1388 (TOTK_121, lotuskit);
# mStamina float en calculator+0x5c => pc+0x13e4.
COMP_COUNT_OFF = 0x220
COMP_ARRAY_OFF = 0x228
PC_BACKPTR = 0x18
STAMINA_ADDR_OFF = 0x1388 + 0x5C  # = 0x13e4


def resolve_player_component(oracle: "Oracle", player_actor: int,
                             log=print) -> int | None:
    """Resuelve el PlayerComponent del actor Player con verificación de
    backpointer. Devuelve la dirección del componente o None."""
    o = oracle
    memn = o.read(player_actor + COMP_COUNT_OFF, 4)
    num = u32le(memn) if memn else 0
    arr = o.read_u64(player_actor + COMP_ARRAY_OFF)
    log(f"[pc] count@0x220={num} array@0x228={hex(arr) if arr else None}")
    if not arr or not (20 <= num <= 300):
        return None
    pc = o.read_u64(arr + PLAYERREF_INDEX * 8)
    if not pc:
        log("[pc] comps[0x75] nulo")
        return None
    back = o.read_u64(pc + PC_BACKPTR)
    log(f"[pc] pc={hex(pc)} backptr={hex(back) if back else None} actor={hex(player_actor)}")
    if back != player_actor:
        return None
    return pc


def read_stamina(oracle: "Oracle", pc: int) -> float | None:
    """Stamina actual (float, 1000 por rueda). El máximo viene del save
    (PlayerStatus.MaxStamina); la actual solo existe en memoria."""
    mem = oracle.read(pc + STAMINA_ADDR_OFF, 4)
    if not mem:
        return None
    v = f32le(mem)
    return v if 0 <= v <= 5200 else None
