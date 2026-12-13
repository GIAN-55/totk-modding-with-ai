#!/usr/bin/env python3
"""Sistema de escenarios de test (M3): definición y runner.

Un escenario es un documento JSON con pasos ordenados. Cada paso es una
acción (input, espera) o un assert (verificación por oráculo). El runner
los ejecuta contra el harness en vivo y produce veredicto PASS/FAIL por
assert con evidencia.

Formato:

    {
      "name": "sprint_desplaza_al_jugador",
      "description": "...",
      "prep": [ ... pasos de preparación, mismos comandos ... ],
      "steps": [
        {"stick":  {"which": "lstick", "x": 128, "y": 255, "seconds": 3}},
        {"wait":   {"seconds": 1.0}},
        {"assert_displacement": {"min_metros": 3.0}}
      ]
    }

Comandos de acción:
  press {button}              mantener botón (hasta release)
  release {button}            soltar botón
  tap {button, hold_s}        pulsación corta (default 0.08s)
  stick {which,x,y,seconds}   stick durante N segundos y volver a centro
  stick_hold {which,x,y}      stick y mantener
  wait {seconds}
  wait_visual {state,timeout} esperar estado visual (gameplay/map/loading/pause)
  combo_ws {}                 inyectar combo arranque ws lotuskit
  lk_exec {script}            ejecutar AngelScript vía lotuskit (requiere ws)
  lk_teleport {x,y,z}         teleport via lotuskit Player.setPos
  capture {tag}               captura de evidencia

Comandos de assert (no detienen el escenario: se acumula veredicto):
  assert_position {tol}            posición legible y finita
  assert_moving {expected}         is_moving == expected
  assert_speed {op,value}          velocidad comparada (m/s)
  assert_displacement {min_metros} desplazamiento desde mark_position
  assert_visual {state}            estado visual exacto
  assert_brightness {min,max}      brillo en banda
  assert_stamina {op,value}        stamina actual (memoria)
  assert_life {op,value}           vida en cuartos de corazón (memoria)
  assert_save_flag {name,op,value} flag GameData del save más reciente
  assert_save_age {max_seconds}    frescura del save (cadencia autosave)
  mark_position {}                 fija referencia para assert_displacement

Regla de arquitectura: los asserts NUNCA consultan lotuskit (canal de
manipulación). Verificación = GDB + visual + save exclusivamente.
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
        lines = [f"escenario {self.name}: {self.passed}/{len(self.checks)} asserts"]
        for c in self.checks:
            lines.append(f"  [{'PASS' if c['pass'] else 'FAIL'}] {c['assert']}: {c['evidence']}")
        if self.error:
            lines.append(f"  ERROR: {self.error}")
        return "\n".join(lines)


class ScenarioRunner:
    """Ejecuta escenarios contra el harness en vivo.

    channels: dict con los canales disponibles (todos opcionales menos pad):
      pad      — PadState del DSUServer
      oracle   — Oracle GDB conectado (memoria)
      visual   — VisualOracle
      save     — callable() -> SaveFile fresco (save_oracle.newest_progress)
      lotuskit — LotuskitClient conectado (manipulación solamente)
      walk     — ActorWalk resuelto (para stamina/vida/pc)
      pc       — dirección del PlayerComponent (stamina)
      out      — directorio de evidencia
    """

    def __init__(self, channels: dict, log=print):
        self.ch = channels
        self.log = log
        self._mark: tuple | None = None

    # ---- acciones ----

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
                raise RuntimeError("lk_exec sin canal lotuskit")
            r = lk.exec(args["script"], wait_s=args.get("wait_s", 2.0))
            if r["errs"]:
                raise RuntimeError(f"lk script errs: {r['errs']}")
        elif cmd == "lk_teleport":
            lk = self.ch.get("lotuskit")
            if not lk:
                raise RuntimeError("lk_teleport sin canal lotuskit")
            r = lk.exec(f"Player.setPosRot({args['x']:.2f}, {args['y']:.2f}, {args['z']:.2f}, 1,0,0, 0,1,0, 0,0,1);")
            if r["errs"]:
                raise RuntimeError(f"lk teleport errs: {r['errs']}")
        elif cmd == "capture":
            vor = self.ch.get("visual")
            if vor:
                vor.capture(args.get("tag", "ev"))
        elif cmd == "mark_position":
            oracle = self.ch.get("oracle")
            self._mark = oracle.player_position() if oracle else None
        else:
            raise ValueError(f"comando desconocido: {cmd}")

    # ---- asserts ----

    def _cmp(self, label: str, actual, op: str, value) -> None:
        if actual is None:
            self.res.check(label, False, "lectura None")
            return
        ok = OPS[op](actual, value)
        self.res.check(label, ok, f"{actual} {op} {value}")

    def _assert(self, cmd: str, args: dict) -> None:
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
            self._cmp(cmd, d, ">=", args.get("min_metros", 1.0))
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
                self.res.check(cmd, False, "sin save")
            else:
                raw = sav.get(args["name"])
                if raw is None:
                    self.res.check(cmd, False, f"flag {args['name']} ausente")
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
        else:
            raise ValueError(f"assert desconocido: {cmd}")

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
        self.res = ScenarioResult(scenario.get("name", "sin_nombre"))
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
