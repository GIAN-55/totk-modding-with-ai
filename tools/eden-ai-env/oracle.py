#!/usr/bin/env python3
"""TOTK 1.2.1 memory oracle (M2): reusable assertion library.

Reads live game state through the Eden GDB stub. The central piece is the
functionally validated player pointer chain:

    [main+0x471DCB0] -> +0xC8 -> +0x178 -> +0x30  =>  player physics struct:
    xyz position at +0xa4/+0xb4/+0xc4 (mirror copy +0xd4/+0xe4/+0xf4)

Additional confirmed offsets are documented in this module.

Hard GDB stub rules:
- One persistent connection per session; NEVER disconnect.
- The guest suspends several times during boot: use the re-continue guard.
- Confirm TextSeg with qOffsets in every session (ASLR).
"""
from __future__ import annotations

import struct
import threading
import time
from pathlib import Path

CHAIN_START = 0x471DCB0
CHAIN_HOPS = [0xC8, 0x178, 0x30]

# Functionally validated offsets inside the final struct (final_base),
# from sprint/jump experiments with diff evidence, already distilled:
POS_X = 0xA4
POS_Y = 0xB4
POS_Z = 0xC4
# Position: synchronized mirror copy at +0xd4/+0xe4/+0xf4.
VEL_X = 0xF8
VEL_Y = 0xFC   # the moon-jump cheat writes 10.0 here: consistent
VEL_Z = 0x100
# Velocity: additional copies at +0x1ec/+0x1f0/+0x1f4 and +0x210/+0x214/+0x218.
# Validated signature: 0 at rest, about 5.7/5.7 m/s in diagonal sprint,
# negative velY while descending from a jump.


def u64le(mem: bytes, off: int = 0) -> int:
    return struct.unpack("<Q", mem[off:off + 8])[0]


def f32le(mem: bytes, off: int = 0) -> float:
    return struct.unpack("<f", mem[off:off + 4])[0]


def u32le(mem: bytes, off: int = 0) -> int:
    return struct.unpack("<I", mem[off:off + 4])[0]


class Oracle:
    """High-level access to game state over an RSP connection."""

    def __init__(self, rsp):
        self.g = rsp
        self.textseg: int | None = None
        self.final_base: int | None = None
        self.hops: dict = {}

    # ---- infrastructure ----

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
        """Read with retries: the stub fails transiently under render load
        (verified in already-distilled validations: intermittent None reads
        during sprint)."""
        for attempt in range(retries):
            mem = self.g.read_mem(addr, length)
            if mem is not None and len(mem) >= length:
                return mem
            time.sleep(0.15)
        return mem

    def walk_player_chain(self, retries: int = 7, wait: float = 5.0,
                          log=print) -> int | None:
        """Walk the player chain with retries (the spawn intro links the
        substructures late). Return final_base or None."""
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
            log(f"[oracle] walk attempt {attempt}: "
                f"{ {k: hex(v) if isinstance(v, int) else v for k, v in hops.items()} }")
            if ok:
                self.final_base = cur
                self.hops = hops
                return cur
            time.sleep(wait)
        return None

    # ---- validated assertions ----

    def player_position(self) -> tuple[float, float, float] | None:
        """Link position (x, y, z). Functionally validated: it changes
        coherently with injected movement.
        ONE read of the strided region (x@+0xa4,y@+0xb4,z@+0xc4), reducing
        the transient-failure surface 3x compared with separate reads."""
        if not self.final_base:
            return None
        mem = self.read(self.final_base + POS_X, 0x24)
        if not mem or len(mem) < 0x24:
            return None
        return (f32le(mem, 0), f32le(mem, 0x10), f32le(mem, 0x20))

    def player_velocity(self) -> tuple[float, float, float] | None:
        """Link velocity (vx, vy, vz) in m/s. Validated: zero at rest,
        nonzero while moving, negative vy while falling."""
        if not self.final_base:
            return None
        mem = self.read(self.final_base + VEL_X, 12)
        if not mem or len(mem) < 12:
            return None
        return (f32le(mem, 0), f32le(mem, 4), f32le(mem, 8))

    def speed(self) -> float | None:
        """Horizontal plus vertical speed magnitude."""
        v = self.player_velocity()
        if v is None:
            return None
        return sum(x * x for x in v) ** 0.5

    def is_airborne(self, window: float = 0.25) -> bool | None:
        """Heuristic: Y position changes without locomotion input or vy != 0
        is sustained."""
        v = self.player_velocity()
        if v is None:
            return None
        return abs(v[1]) > 0.5

    def player_region(self, start: int = 0x0, length: int = 0x200) -> bytes | None:
        """Raw dump of the player struct region, for analysis and discovery
        of new offsets."""
        if not self.final_base:
            return None
        return self.read(self.final_base + start, length)

    def is_moving(self, window: float = 0.5, threshold: float = 0.05) -> bool | None:
        """True if position changes by more than threshold within window
        seconds. Useful as a locomotion assertion."""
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
    """Compare two dumps as floats; return offsets that changed."""
    a, b = region_floats(before), region_floats(after)
    out = []
    for i, (x, y) in enumerate(zip(a, b)):
        if x == x and y == y and abs(x) < magnitude_max and abs(y) < magnitude_max:
            if abs(y - x) > min_delta:
                out.append({"off": base_off + i * 4, "pre": round(x, 4),
                            "post": round(y, 4), "delta": round(y - x, 4)})
    return out


def diff_u32s(before: bytes, after: bytes, base_off: int = 0) -> list[dict]:
    """Compare two dumps as u32 values; for flags and counters."""
    a, b = region_u32s(before), region_u32s(after)
    out = []
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            out.append({"off": base_off + i * 4, "pre": x, "post": y})
    return out


class RecontinuingGuard:
    """Re-continue guard: the guest suspends several times during boot
    with the stub active. Resend c at each interval while alive.

    Health contract: a dead RSP socket used to fail silently forever,
    leaving the guest suspended and the boot stalled with no diagnostics.
    Now consecutive cont() failures trigger a reconnect through the
    optional connect() factory, and stats() exposes the guard state so
    callers can distinguish "game hung" from "debugger lost"."""

    def __init__(self, rsp, interval: float = 1.5, connect=None):
        self.g = rsp
        self.interval = interval
        self._connect = connect
        self.failures = 0
        self.reconnects = 0
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._loop, daemon=True)

    def _loop(self):
        while not self._stop.is_set():
            time.sleep(self.interval)
            try:
                self.g.cont()
                self.failures = 0
            except Exception:
                self.failures += 1
                if self.failures >= 8 and self._connect is not None:
                    try:
                        self.g = self._connect()
                        self.reconnects += 1
                        self.failures = 0
                    except Exception:
                        pass

    def start(self):
        self._t.start()
        return self

    def stop(self):
        self._stop.set()

    def stats(self) -> dict:
        return {"failures": self.failures, "reconnects": self.reconnects,
                "alive": not self._stop.is_set()}


# ---------------------------------------------------------------------------
# Complementary visual oracle (calibrated in M1): states that do not live
# in the physics struct are detected by image. Validated thresholds:
#   gameplay: inter-frame motion about 0.57-0.65+, full brightness 110-130
#   loading (sepia map): brightness about 52, motion about 0.001-0.005
#   open map: motion collapses to about 0.15 (animated icons), high brightness
# ---------------------------------------------------------------------------

class VisualOracle:
    """State assertions based on PrintWindow captures. Complements memory:
    visual evidence validates what memory does not cover, and vice versa."""

    def __init__(self, hwnd: int, workdir: Path):
        self.hwnd = hwnd
        self.workdir = Path(workdir)
        self.workdir.mkdir(parents=True, exist_ok=True)
        self._last = None

    def capture(self, tag: str = "now") -> Path | None:
        import win32util
        import ctypes
        u32 = ctypes.windll.user32
        # PrintWindow does not work with a minimized window: restore without
        # activating before capture (does not steal focus; non-intrusive contract)
        if u32.IsIconic(self.hwnd):
            u32.ShowWindow(self.hwnd, 4)  # SW_SHOWNOACTIVATE
        p = self.workdir / f"voracle_{tag}.bmp"
        try:
            r = win32util.capture_window_printwindow(self.hwnd, p)
            if r is None:
                print(f"[vor] capture {tag}: PrintWindow returned None "
                      f"(window minimized or size <8px?)", flush=True)
                return None
            if not p.exists() or p.stat().st_size < 1000:
                print(f"[vor] capture {tag}: file did not materialize", flush=True)
                return None
            return p
        except Exception as e:
            print(f"[vor] capture {tag} EXCEPTION: {e}", flush=True)
            return None

    def motion_between(self, path_a: Path, path_b: Path) -> float:
        import win32util
        d = win32util.bmp_difference_metric(path_a, path_b)
        return d.get("diff_ratio", 0.0) if d.get("comparable") else 0.0

    def brightness(self, path: Path) -> float:
        from bootstrap import analyze_bmp
        return analyze_bmp(path)["full"]

    def measure(self, tag: str = "m", settle: float = 0.7) -> dict:
        """Combined sample: brightness plus motion against the previous capture."""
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
        """High-level state classifier:
        'loading' | 'map_or_menu' | 'gameplay' | 'unknown'.
        Thresholds from the M1 calibration, motion-first since 2026-12-14:
        gameplay scenes can be dark (caves, night, brightness about 78),
        so inter-frame motion decides gameplay before brightness bands.
        Calibration points: dark gameplay motion about 0.7, map about
        0.15, loading about 0.001, pause menu freezes the game (motion
        about 0)."""
        m = self.measure("state")
        if not m.get("ok"):
            return "unknown"
        br, mo = m["brightness"], m["motion"]
        # gameplay: world motion is the strongest signal, any brightness
        if mo > 0.3 and br >= 60:
            return "gameplay"
        # loading: static sepia screen, no animation
        if br < 70 and mo < 0.02:
            return "loading"
        # map: dark sepia (about 55) but with animated icons
        if br < 65 and mo >= 0.02:
            return "map"
        # pause/inventory: middle band (about 75-85) with dimmed game
        if 65 <= br < 105:
            return "pause_or_menu"
        # bright static frame: no world motion, no menu band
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
        """Transient measurement captures (state/m) are noise; evidence
        captures with their own tag (scenario capture steps) are the visual
        deliverable and are preserved."""
        for p in self.workdir.glob("voracle_*.bmp"):
            name = p.name
            transient = ("voracle_state_" in name or "voracle_m_" in name)
            if not transient:
                continue
            try:
                p.unlink()
            except OSError:
                pass


# ===== Canonical actor walk (validated in 1.2.1, 2026-12-13) =====
# Canonical actor walk; originally distilled from historical investigation.
# Validated in 1.2.1: resolves completely, enumerates resident actors with
# names at +0x218 (NOT 0x210), and the Player actor position at +0x2b4
# matches EXACTLY (distance 0.000m) the physics-struct position.
SCENE_SLOT = 0x4728538
ACTOR_NAME_OFF = 0x218
ACTOR_POS = 0x2B4
ACTOR_ROT = 0x2C0
PLAYERREF_INDEX = 0x75  # GameComponentIndex::PlayerRef (lotuskit exkingEnums)


class ActorWalk:
    """Enumeration of resident actors through the scene (memory channel).

    Resident actors are the permanent system actors: Player, PlayerCamera,
    EventCamera, Parasail, CameraXLinkControl, ThrowBox and Exterminator.
    Dynamic actors (NPCs, enemies, objects) are NOT here: they live in the
    ActorMgr/BaseProcMgr lists (M3 frontier).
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
            log("[walk] scene resolution failed")
            return False
        mem = o.read(scene + 0x50, 4)
        count = u32le(mem) if mem else 0
        comps = o.read_u64(scene + 0x58)
        if not (14 <= count <= 256) or not comps:
            log(f"[walk] invalid scene count={count}")
            return False
        resident = o.read_u64(comps + 13 * 8)
        if not resident:
            log("[walk] no resident manager")
            return False
        mem = o.read(resident + 0x20, 4)
        nact = u32le(mem) if mem else 0
        links = o.read_u64(resident + 0x28)
        if not links or not (1 <= nact <= 64):
            log(f"[walk] invalid resident manager nact={nact}")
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
        log(f"[walk] {len(self.actors)} resident actors: "
            f"{[n for _, n in self.actors if n]}")
        return self.player_actor is not None

    def actor_position(self, actor: int) -> tuple[float, float, float] | None:
        mem = self.o.read(actor + ACTOR_POS, 12)
        if not mem:
            return None
        return (f32le(mem, 0), f32le(mem, 4), f32le(mem, 8))

    def player_position_actor(self) -> tuple[float, float, float] | None:
        """Player position through the actor object (second channel,
        redundant with the physics struct: free cross-check)."""
        if not self.player_actor:
            return None
        return self.actor_position(self.player_actor)

    def positions_consistent(self, tol: float = 1.0) -> bool | None:
        """Cross-check the two position channels: they must match.
        None if either one cannot be read."""
        if not self.player_actor or not self.o.final_base:
            return None
        a = self.actor_position(self.player_actor)
        b = self.o.player_position()
        if not a or not b:
            return None
        d = sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5
        return d < tol


# ===== PlayerComponent / stamina (layout deduced from validated measurements) =====
# Empirical data: actor+0x220 holds a small count (0xa7=167, plausible:
# the component enum reaches >0x93 and Player has many), and actor+0x228
# holds a valid heap pointer. Interpretation: count@0x220, component-pointer
# array at [actor+0x228], stride 8. PlayerComponent = comps[0x75] (PlayerRef).
# Validation: backptr pc+0x18 == actor.
# StaminaCalculator embedded at PlayerComponent+0x1388 (TOTK_121, lotuskit);
# mStamina float at calculator+0x5c => pc+0x13e4.
COMP_COUNT_OFF = 0x220
COMP_ARRAY_OFF = 0x228
PC_BACKPTR = 0x18
STAMINA_ADDR_OFF = 0x1388 + 0x5C  # = 0x13e4


def resolve_player_component(oracle: "Oracle", player_actor: int,
                             log=print) -> int | None:
    """Resolve the Player actor PlayerComponent with backpointer
    verification. Return the component address or None."""
    o = oracle
    memn = o.read(player_actor + COMP_COUNT_OFF, 4)
    num = u32le(memn) if memn else 0
    arr = o.read_u64(player_actor + COMP_ARRAY_OFF)
    log(f"[pc] count@0x220={num} array@0x228={hex(arr) if arr else None}")
    if not arr or not (20 <= num <= 300):
        return None
    pc = o.read_u64(arr + PLAYERREF_INDEX * 8)
    if not pc:
        log("[pc] comps[0x75] is null")
        return None
    back = o.read_u64(pc + PC_BACKPTR)
    log(f"[pc] pc={hex(pc)} backptr={hex(back) if back else None} actor={hex(player_actor)}")
    if back != player_actor:
        return None
    return pc


def read_stamina(oracle: "Oracle", pc: int) -> float | None:
    """Current stamina (float, 1000 per wheel). Maximum stamina comes from
    the save (PlayerStatus.MaxStamina); current stamina only exists in memory."""
    mem = oracle.read(pc + STAMINA_ADDR_OFF, 4)
    if not mem:
        return None
    v = f32le(mem)
    return v if 0 <= v <= 5200 else None
