#!/usr/bin/env python3
"""M3 test scenario system: definition and runner.

A scenario is a JSON document with ordered steps. Each step is either an
action (input, wait) or an assertion (oracle verification). The runner
executes them against the live harness and produces a PASS/FAIL verdict per
assertion with evidence.

Format:

    {
      "name": "sprint_moves_player",
      "description": "...",
      "prep": [ ... preparation steps, same commands ... ],
      "steps": [
        {"stick":  {"which": "lstick", "x": 128, "y": 255, "seconds": 3}},
        {"wait":   {"seconds": 1.0}},
        {"assert_displacement": {"min_meters": 3.0}}
      ]
    }

Action commands:
  press {button}              hold button (until release)
  release {button}            release button
  tap {button, hold_s}        short press (default 0.08s)
  stick {which,x,y,seconds}   move stick for N seconds and return to center
  stick_hold {which,x,y}      move stick and hold
  wait {seconds}
  wait_visual {state,timeout} wait for visual state (gameplay/map/loading/pause)
  combo_ws {}                 inject lotuskit websocket startup combo
  lk_exec {script}            execute AngelScript through lotuskit (requires ws)
  lk_teleport {x,y,z}         teleport through lotuskit Player.setPos
  capture {tag}               evidence capture
  probe_life {offset,size}    hex-dump life component struct (RE aid)

Assertion commands (they do not stop the scenario; verdicts accumulate):
  assert_position {tol}            readable finite position
  assert_moving {expected}         is_moving == expected
  assert_speed {op,value}          speed comparison (m/s)
  assert_displacement {min_meters} displacement since mark_position
  assert_visual {state}            exact visual state
  assert_brightness {min,max}      brightness in range
  assert_stamina {op,value}        current stamina (memory)
  assert_life {op,value}           life in quarter hearts (memory)
  assert_save_flag {name,op,value} GameData flag from the newest save
  assert_save_age {max_seconds}    save freshness (autosave cadence)
  mark_position {}                 set reference for assert_displacement

Every assert_* is gated by ORACLE_STATUS: unverified oracles fail closed
unless the runner allows them (edenctl run --allow-unverified). This is
what stops a mod-dev agent from building evidence on a dead oracle.

Architecture rule: assertions NEVER consult lotuskit (the manipulation
channel). Verification uses GDB, visual state and saves exclusively.
"""
from __future__ import annotations

import json
import operator
import time
from pathlib import Path

OPS = {
    "<": operator.lt, "<=": operator.le, ">": operator.gt,
    ">=": operator.ge, "==": operator.eq, "!=": operator.ne,
}

# Oracle confidence registry. Every assert_* command must be listed here.
#   verified   - proven in-game on the current Eden build, evidence recorded
#   unverified - implemented but never proven, or known-broken on this build
# Unregistered asserts fail closed as unverified. Unverified asserts FAIL
# unless the runner is created with allow_unverified=True, so evidence can
# never silently rest on an oracle that reads nothing.
ORACLE_STATUS = {
    "assert_position": "verified",
    "assert_moving": "verified",
    "assert_speed": "verified",
    "assert_displacement": "verified",
    "assert_visual": "verified",
    "assert_brightness": "verified",
    "assert_stamina": "verified",
    "assert_memory": "verified",
    # Mechanism verified, but the flag only changes when the game saves:
    # pair with assert_save_age and a forced save, never assume autosave.
    "assert_save_flag": "verified",
    "assert_save_age": "verified",
    # [actor+0x600]+0x248 -> +0x298 chain returns null on the current build
    # (2026-12-14 probe): needs RE before it can carry evidence.
    "assert_life": "unverified",
}


class ScenarioResult:
    def __init__(self, name: str):
        self.name = name
        self.checks: list[dict] = []
        self.error: str | None = None

    def check(self, label: str, cond: bool, evidence=""):
        self.checks.append({"assert": label, "pass": bool(cond),
                            "evidence": str(evidence)})

    @property
    def passed(self) -> int:
        return sum(1 for c in self.checks if c["pass"])

    @property
    def ok(self) -> bool:
        return bool(self.checks) and self.passed == len(self.checks) and self.error is None

    def summary(self) -> str:
        lines = [f"scenario {self.name}: {self.passed}/{len(self.checks)} assertions"]
        for c in self.checks:
            lines.append(f"  [{'PASS' if c['pass'] else 'FAIL'}] {c['assert']}: {c['evidence']}")
        if self.error:
            lines.append(f"  ERROR: {self.error}")
        return "\n".join(lines)


class ScenarioRunner:
    """Execute scenarios against the live harness.

    channels: dict with the available channels (all optional except pad):
      pad      - PadState from DSUServer
      oracle   - connected GDB Oracle (memory)
      visual   - VisualOracle
      save     - callable() -> fresh SaveFile (save_oracle.newest_progress)
      lotuskit - connected LotuskitClient (manipulation only)
      walk     - resolved ActorWalk (for stamina/life/pc)
      pc       - PlayerComponent address (stamina)
      out      - evidence directory
    """

    def __init__(self, channels: dict, log=print, allow_unverified: bool = False):
        self.ch = channels
        self.log = log
        self.allow_unverified = allow_unverified
        self._mark: tuple | None = None

    # ---- actions ----

    def _act(self, cmd: str, args: dict) -> None:
        pad = self.ch.get("pad")
        if cmd == "press":
            pad.press(args["button"])
        elif cmd == "release":
            pad.release(args["button"])
        elif cmd == "tap":
            pad.tap(args["button"], args.get("hold_s", 0.08))
        elif cmd == "stick":
            pad.set_stick(args.get("which", "lstick"), args["x"], args["y"])
            time.sleep(args.get("seconds", 1.0))
            pad.set_stick(args.get("which", "lstick"), 128, 128)
        elif cmd == "stick_hold":
            pad.set_stick(args.get("which", "lstick"), args["x"], args["y"])
        elif cmd == "wait":
            time.sleep(args["seconds"])
        elif cmd == "wait_visual":
            vor = self.ch.get("visual")
            timeout = args.get("timeout", 30.0)
            deadline = time.time() + timeout
            while time.time() < deadline:
                if vor and vor.state() == args["state"]:
                    return
                time.sleep(0.5)
            raise TimeoutError(f"wait_visual {args['state']} timeout {timeout}s")
        elif cmd == "lk_exec":
            lk = self.ch.get("lotuskit")
            if not lk:
                raise RuntimeError("lk_exec without lotuskit channel")
            r = lk.exec(args["script"], wait_s=args.get("wait_s", 2.0))
            if r["errs"]:
                raise RuntimeError(f"lk script errs: {r['errs']}")
        elif cmd == "lk_teleport":
            lk = self.ch.get("lotuskit")
            if not lk:
                raise RuntimeError("lk_teleport without lotuskit channel")
            r = lk.exec(f"Player.setPosRot({args['x']:.2f}, {args['y']:.2f}, {args['z']:.2f}, 1,0,0, 0,1,0, 0,0,1);")
            if r["errs"]:
                raise RuntimeError(f"lk teleport errs: {r['errs']}")
        elif cmd == "capture":
            vor = self.ch.get("visual")
            if vor:
                vor.capture(args.get("tag", "ev"))
        elif cmd == "probe_life":
            # RE aid: hex-dump the life component struct (same pointer chain
            # as _read_life) so agents can locate fields such as max life.
            oracle = self.ch.get("oracle")
            walk = self.ch.get("walk")
            if not oracle or not walk or not walk.player_actor:
                raise RuntimeError("probe_life: no player actor")
            actor = walk.player_actor
            o600 = oracle.read_u64(actor + 0x600)
            l248 = oracle.read_u64(o600 + 0x248) if o600 else None
            self.log(f"  [probe_life] actor=0x{actor:x} o600={o600 and hex(o600)} "
                     f"l248={l248 and hex(l248)}")
            # always dump the actor pointer region so failed chains are
            # diagnosable in one run
            for off, ptr, size in (
                    (0x5E0, actor, 0x60),
                    (0x200, o600, 0x80) if o600 else (None, None, 0),
                    (None, l248, int(args.get("size", 0x80))) if l248 else (None, None, 0)):
                if ptr is None:
                    continue
                base = ptr + (int(args.get("offset", 0x280), 0) if off is None else 0)
                data = oracle.read(base, min(size, 0x400)) or b""
                self.log(f"    dump base=0x{base:x} (ptr+0x{off or 0:x}):")
                for i in range(0, len(data), 16):
                    self.log(f"      +0x{i:03x}: {data[i:i + 16].hex(' ')}")
        elif cmd == "mark_position":
            oracle = self.ch.get("oracle")
            self._mark = oracle.player_position() if oracle else None
        else:
            raise ValueError(f"unknown command: {cmd}")

    # ---- asserts ----

    def _cmp(self, label: str, actual, op: str, value) -> None:
        if actual is None:
            self.res.check(label, False, "None read")
            return
        ok = OPS[op](actual, value)
        self.res.check(label, ok, f"{actual} {op} {value}")

    def _assert(self, cmd: str, args: dict) -> None:
        status = ORACLE_STATUS.get(cmd, "unverified")
        if status == "unverified" and not self.allow_unverified:
            self.res.check(
                cmd, False,
                "oracle unverified on this build; validate it first or "
                "rerun with --allow-unverified")
            return
        oracle = self.ch.get("oracle")
        vor = self.ch.get("visual")
        if cmd == "assert_position":
            pos = oracle.player_position() if oracle else None
            ok = pos and all(abs(v) < 30000 for v in pos)
            self.res.check(cmd, bool(ok), pos)
        elif cmd == "assert_moving":
            v = oracle.is_moving() if oracle else None
            self.res.check(cmd, v is args.get("expected", True), f"is_moving={v}")
        elif cmd == "assert_speed":
            sp = oracle.speed() if oracle else None
            self._cmp(cmd, sp, args.get("op", ">"), args["value"])
        elif cmd == "assert_displacement":
            pos = oracle.player_position() if oracle else None
            if pos and self._mark:
                d = sum((a - b) ** 2 for a, b in zip(pos, self._mark)) ** 0.5
            else:
                d = None
            self._cmp(cmd, d, ">=", args.get("min_meters", 1.0))
        elif cmd == "assert_visual":
            st = vor.state() if vor else None
            self.res.check(cmd, st == args["state"], f"state={st}")
        elif cmd == "assert_brightness":
            if vor:
                b = vor.brightness(vor.capture("brightchk"))
            else:
                b = None
            ok = b is not None and args.get("min", 0) < b < args.get("max", 255)
            self.res.check(cmd, ok, f"brightness={b}")
        elif cmd == "assert_stamina":
            from oracle import read_stamina
            pc = self.ch.get("pc")
            s = read_stamina(oracle, pc) if oracle and pc else None
            self._cmp(cmd, s, args.get("op", ">"), args["value"])
        elif cmd == "assert_life":
            q = self._read_life()
            self._cmp(cmd, q, args.get("op", ">"), args["value"])
        elif cmd == "assert_save_flag":
            sav = self._fresh_save()
            if not sav:
                self.res.check(cmd, False, "no save")
            else:
                raw = sav.get(args["name"])
                if raw is None:
                    self.res.check(cmd, False, f"flag {args['name']} missing")
                else:
                    import struct
                    tname, v = raw
                    if args.get("type") == "float":
                        v = struct.unpack('<f', struct.pack('<I', v))[0]
                    self._cmp(cmd, v, args.get("op", "=="), args["value"])
        elif cmd == "assert_save_age":
            sav = self._fresh_save()
            age = sav.age_seconds() if sav else None
            self._cmp(cmd, age, "<=", args.get("max_seconds", 300))
        elif cmd == "assert_memory":
            # bytes at textseg+offset (or absolute addr) must start with the given hex.
            # The key assertion for exefs mods: prove the patch is REALLY
            # applied before interpreting any visual evidence.
            if not oracle:
                self.res.check(cmd, False, "no oracle")
                return
            if oracle.textseg is None:
                oracle.resolve_textseg()
            addr = int(args["addr"], 16) if "addr" in args else oracle.textseg + int(args["offset"], 16)
            want = args["expect_hex"].lower()
            b = oracle.read(addr, len(want) // 2)
            got = b.hex() if b else None
            self.res.check(cmd, got == want, f"{got} == {want}")
        else:
            raise ValueError(f"unknown assertion: {cmd}")

    def _read_life(self):
        oracle = self.ch.get("oracle")
        walk = self.ch.get("walk")
        if not oracle or not walk or not walk.player_actor:
            return None
        import struct
        o600 = oracle.read_u64(walk.player_actor + 0x600)
        l248 = oracle.read_u64(o600 + 0x248) if o600 else None
        mem = oracle.read(l248 + 0x298, 4) if l248 else None
        return struct.unpack("<i", mem)[0] if mem else None

    def _fresh_save(self):
        fn = self.ch.get("save")
        return fn() if fn else None

    # ---- runner ----

    def run(self, scenario: dict) -> ScenarioResult:
        self.res = ScenarioResult(scenario.get("name", "unnamed"))
        try:
            for step in scenario.get("prep", []):
                for cmd, args in step.items():
                    self.log(f"  [prep] {cmd} {args if cmd != 'lk_exec' else ''}")
                    self._act(cmd, args or {})
            for step in scenario.get("steps", []):
                for cmd, args in step.items():
                    args = args or {}
                    if cmd.startswith("assert"):
                        self._assert(cmd, args)
                    else:
                        self.log(f"  [step] {cmd}")
                        self._act(cmd, args)
        except Exception as e:
            self.res.error = str(e)
            self.log(f"  [error] {e}")
        return self.res


def load_scenario(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
