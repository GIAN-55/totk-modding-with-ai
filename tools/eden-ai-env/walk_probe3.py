#!/usr/bin/env python3
"""Validación de los offsets del research M3 (docs/M3_RESEARCH.md) en una
sola sesión: el walk canónico del jugador, enumeración de actores, stamina,
vida, animación y flags de pausa del actor.

Metodología: cada lectura se sanity-chequea (rangos, backpointers, strings
imprimibles) y las importantes se validan FUNCIONALMENTE (sprint => stamina
cae; moverse => posición actor == posición struct físicas).

Resultado: tabla PASS/FAIL + offsets confirmados para hornear en oracle.py.
"""
from __future__ import annotations

import json
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import bench_boot
import edenwin
import win32util
from bootstrap import Bootstrap
from dsu_server import DSUServer
from gdb_probe import RSP, patch_gdbstub
from input_poc import patch_input_config
from oracle import Oracle, RecontinuingGuard, VisualOracle, f32le, u32le, u64le
from rtroot import require_portable_user

SCENE_SLOT = 0x4728538          # walk canónico, rama 1.2.x (research sec.2)
PLAYERREF = 0x75                # GameComponentIndex::PlayerRef (lotuskit)
NAME_CANDIDATES = (0x218, 0x210)
STAMINA_EMBED = 0x1388          # StaminaCalculator embebido en PlayerComponent
STAMINA_OFF = 0x5C              # mStamina dentro del calculator
COMP_BACKPTR = 0x18             # GameComponentBase.mpActor


def printable(mem: bytes) -> bool:
    return all(32 <= b < 127 for b in mem if b != 0)


def main() -> int:
    runtime = Path(bench_boot.DEFAULT_RUNTIME)
    require_portable_user(runtime)
    game = json.loads((Path(__file__).parent / "local.json").read_text())["game"]
    out = Path(__file__).parent / "results" / f"walkp_{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    results = []

    def log(msg):
        print(msg, flush=True)
        with open(out / "log.txt", "a", encoding="utf-8") as f:
            f.write(msg + "\n")

    def check(name, cond, evidence=""):
        results.append({"assert": name, "pass": bool(cond), "evidence": str(evidence)})
        log(f"  [{'PASS' if cond else 'FAIL'}] {name}: {evidence}")

    patch_gdbstub(runtime, on=True)
    patch_input_config(runtime / "user" / "config" / "qt-config.ini")
    log("[probe] lanzando eden...")
    proc, enf = edenwin.launch_eden(runtime, game, mode="visual",
                                    show_mode=edenwin.SW_SHOWMINNOACTIVE)
    server = DSUServer(port=26760)
    server.start()
    guard = None
    try:
        g = RSP(timeout_conn=40)
        g.cont()
        guard = RecontinuingGuard(g).start()
        boot = Bootstrap(out, skip_map=True)
        ok = boot._sequence(proc, server, timeout_boot=240.0, runtime=Path(runtime))
        if not ok:
            log("[probe] FALLO boot")
            return 1
        log("[probe] gameplay; settle 12s")
        time.sleep(12.0)

        oracle = Oracle(g)
        oracle.resolve_textseg()
        ts = oracle.textseg
        base = oracle.walk_player_chain(log=log)
        if not base:
            log("[probe] cadena físicas no resolvió")
            return 1
        phys_pos = oracle.player_position()
        log(f"[probe] posición struct físicas: {phys_pos}")

        # ============ 1. WALK DEL ACTOR ============
        log("[probe] --- walk del actor (research sec.2) ---")

        def rd(a, n):
            return oracle.read(a, n)

        def rd_ptr(a):
            return oracle.read_u64(a)

        module = rd_ptr(ts + SCENE_SLOT)
        log(f"  module=[main+{SCENE_SLOT:x}]={hex(module) if module else None}")
        scene = rd_ptr(module + 0x1E8) if module else None
        log(f"  scene=[module+0x1e8]={hex(scene) if scene else None}")
        walk_ok = bool(scene)
        count = 0
        comps = None
        if scene:
            mem = rd(scene + 0x50, 4)
            count = u32le(mem) if mem else 0
            comps = rd_ptr(scene + 0x58)
            log(f"  scene comp count={count} comps={hex(comps) if comps else None}")
            walk_ok = 14 <= count <= 256 and bool(comps)
        resident = rd_ptr(comps + 13 * 8) if comps else None
        log(f"  resident=comps[13]={hex(resident) if resident else None}")
        nact = 0
        links = None
        if resident:
            mem = rd(resident + 0x20, 4)
            nact = u32le(mem) if mem else 0
            links = rd_ptr(resident + 0x28)
            log(f"  resident count={nact} links={hex(links) if links else None}")
        check("walk_resuelve_hasta_resident",
              walk_ok and resident and 1 <= nact <= 64 and links,
              f"count={count} nact={nact}")

        # ============ 2. ENUMERACIÓN + NOMBRES ============
        actors = []
        name_off_used = None
        if links and 1 <= nact <= 64:
            for name_off in NAME_CANDIDATES:
                names = []
                for i in range(min(nact, 24)):
                    data = rd_ptr(links + i * 0x70 + 8)
                    actor = rd_ptr(data + 0x40) if data else None
                    if not actor:
                        names.append((None, None))
                        continue
                    nptr = rd_ptr(actor + name_off)
                    mem = rd(nptr, 32) if nptr else None
                    if mem and printable(mem[:8]):
                        names.append((actor, mem.split(b"\0")[0].decode("ascii", "replace")))
                    else:
                        names.append((actor, None))
                good = sum(1 for a, nm in names if nm)
                log(f"  name_off {hex(name_off)}: {good}/{len(names)} nombres legibles")
                if good >= 2 and name_off_used is None:
                    name_off_used = name_off
                    actors = [(a, nm) for a, nm in names if a]  # tuples (addr, name|None)
            if not name_off_used:
                # fallback: quedarse con el mejor intento para diagnóstico
                actors = [(a, nm) for a, nm in names if a]
        for a, nm in actors[:16]:
            log(f"    actor {hex(a)}: {nm}")
        check("enumeracion_actores_con_nombres",
              name_off_used is not None and len(actors) >= 2,
              f"name_off={hex(name_off_used or 0)} actores={len(actors)}")

        player_actor = None
        for a, nm in actors:
            if nm == "Player":
                player_actor = a
                break
        check("player_actor_encontrado", player_actor is not None,
              hex(player_actor) if player_actor else "no Player en residentes")

        # ============ 3. POSICIÓN ACTOR vs STRUCT FÍSICAS ============
        if player_actor and phys_pos:
            mem = rd(player_actor + 0x2B4, 12)
            if mem:
                ax, ay, az = f32le(mem, 0), f32le(mem, 4), f32le(mem, 8)
                log(f"  actor+0x2b4 pos=({ax:.2f},{ay:.2f},{az:.2f}) vs físicas {phys_pos}")
                d = sum((a - b) ** 2 for a, b in zip((ax, ay, az), phys_pos)) ** 0.5
                check("posicion_actor_coincide_fisicas", d < 2.0,
                      f"dist={d:.3f}m actor=({ax:.1f},{ay:.1f},{az:.1f})")

        # ============ 4. PLAYERCOMPONENT + STAMINA ============
        pc = None
        if player_actor:
            # scan empírico del array de componentes en 0x200-0x260:
            # hipótesis A (datos v2): count en 0x220 (167), ptrs en 0x228
            scan = rd(player_actor + 0x200, 0x60)
            if scan:
                log("  volcado 0x200-0x260:")
                for off in range(0, 0x60, 8):
                    log(f"    +{hex(0x200+off)}: {hex(u64le(scan, off))}")
            comp_ptrs = comp_num = None
            for ptrs_off, num_off, tag in ((0x228, 0x220, "A:num@220/ptrs@228"),
                                           (0x220, 0x228, "B:ptrs@220/num@228"),
                                           (0x228, 0x22c, "C:ptrs@228/num@22c")):
                ptrs = rd_ptr(player_actor + ptrs_off)
                memn = rd(player_actor + num_off, 4)
                num = u32le(memn) if memn else 0
                log(f"  hip {tag}: ptrs={hex(ptrs) if ptrs else None} num={num}")
                if ptrs and 0x21000000000 <= ptrs <= 0x22000000000 and 20 <= num <= 300:
                    pc_test = rd_ptr(ptrs + PLAYERREF * 8)
                    if pc_test:
                        back = rd_ptr(pc_test + COMP_BACKPTR)
                        log(f"    comps[0x75]={hex(pc_test)} backptr={hex(back) if back else None}")
                        if back == player_actor:
                            comp_ptrs, comp_num, pc = ptrs, num, pc_test
                            log(f"    CONFIRMADO: {tag}")
                            break
            check("playercomponent_resuelto", pc is not None,
                  f"pc={hex(pc) if pc else None} num={comp_num}")
            if pc:
                stam_addr = pc + STAMINA_EMBED + STAMINA_OFF
                mem1 = rd(stam_addr, 4)
                s1 = f32le(mem1) if mem1 else None
                log(f"  stamina reposo: {s1} (addr pc+{hex(STAMINA_EMBED+STAMINA_OFF)})")
                server.state.press("y")
                time.sleep(3.5)
                mem2 = rd(stam_addr, 4)
                server.state.release("y")
                s2 = f32le(mem2) if mem2 else None
                log(f"  stamina durante carga Y: {s2}")
                sane = lambda s: s is not None and 0 <= s <= 5200
                if sane(s1) and sane(s2):
                    check("stamina_legible_y_drena", s2 < s1 - 30,
                          f"{s1:.0f} -> {s2:.0f} (delta {s1-s2:.0f})")
                else:
                    check("stamina_legible_y_drena", False,
                          f"fuera de rango: {s1} -> {s2}")
                time.sleep(4.0)

        # ============ 5. VIDA ============
        if player_actor:
            o = rd_ptr(player_actor + 0x600)
            l = rd_ptr(o + 0x248) if o else None
            qmem = rd(l + 0x298, 4) if l else None
            q = struct.unpack("<i", qmem)[0] if qmem else None
            log(f"  vida chain: [actor+0x600]={hex(o) if o else None} "
                f"[+0x248]={hex(l) if l else None} q={q}")
            log(f"  [info] vida en memoria difiere en 1.2.1; canal save la cubre")

        # ============ 6. ANIMACIÓN ============
        if player_actor:
            m = rd_ptr(player_actor + 0x238)
            c = rd_ptr(m + 0xC8) if m else None
            aplayer = rd_ptr(c + 0x118) if c else None
            fska = rd_ptr(aplayer + 0x80) if aplayer else None
            anim_name = None
            if fska:
                magic = rd(fska, 4)
                log(f"  anim chain: m={hex(m) if m else 0} c={hex(c) if c else 0} "
                    f"player={hex(aplayer) if aplayer else 0} fska={hex(fska)} magic={magic}")
                if magic == b"FSKA":
                    nptr = rd_ptr(fska + 8)
                    raw = rd(nptr, 64) if nptr else None
                    if raw:
                        # BFRES string pool: a veces prefijo de longitud de 2 bytes
                        for skip in (2, 0):
                            txt = raw[skip:skip + 48].split(b"\0")[0]
                            if len(txt) >= 3 and printable(txt):
                                anim_name = txt.decode("ascii", "replace")
                                break
            log(f"  animación actual: {anim_name}")
            check("animacion_nombre_legible", bool(anim_name),
                  f"anim={anim_name} (cadena 1.4.3, puede variar)")

        # ============ 7. PAUSA: noise floor + scan con verificación visual ============
        if player_actor:
            log("[probe] --- noise floor: dos lecturas 3s aparte en gameplay ---")
            n1 = rd(player_actor, 0x4B8)
            time.sleep(3.0)
            n2 = rd(player_actor, 0x4B8)
            if n1 and n2:
                noise = sum(1 for off in range(0, 0x4B8 - 4, 4) if u32le(n1, off) != u32le(n2, off))
                log(f"  campos u32 que difieren en reposo (noise floor): {noise}")
            log("[probe] --- abriendo pausa (+) con captura de verificación ---")
            before = rd(player_actor, 0x4B8)
            server.state.tap("plus")
            time.sleep(3.0)
            # verdad visual del menú
            try:
                hwnd_info = win32util.biggest_window_for_pid(proc.pid)
                if hwnd_info:
                    import edenwin as ew
                    bmp = ew.capture_window(hwnd_info[0], out / "pause_check.bmp") if hasattr(ew, "capture_window") else None
            except Exception as e:
                log(f"  (captura no disponible: {e})")
            after = rd(player_actor, 0x4B8)
            server.state.tap("b")
            time.sleep(1.5)
            if before and after:
                diffs = []
                for off in range(0, 0x4B8 - 4, 4):
                    b4, af = u32le(before, off), u32le(after, off)
                    if b4 != af:
                        diffs.append((off, b4, af))
                log(f"  campos u32 que cambian con pausa: {len(diffs)}")
                for off, b4, af in diffs[:24]:
                    log(f"    +{hex(off)}: {hex(b4)} -> {hex(af)}")
                check("pausa_scan_informativo", True,
                      f"diffs={len(diffs)} (interpretar contra noise floor)")
            else:
                log("  lecturas antes/después fallaron")

        # ============ resumen ============
        log("")
        passed = sum(1 for r in results if r["pass"])
        log(f"[probe] RESULTADO: {passed}/{len(results)} (informativos cuentan como pass) asserts PASS")
        (out / "results.json").write_text(json.dumps(results, indent=2))
        for r in results:
            log(f"  [{'PASS' if r['pass'] else 'FAIL'}] {r['assert']}")
        return 0 if passed == len(results) else 2

    finally:
        if guard:
            guard.stop()
        try:
            server.stop()
        except Exception:
            pass
        try:
            patch_gdbstub(runtime, on=False)
        except Exception:
            pass
        if proc and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=8)
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
