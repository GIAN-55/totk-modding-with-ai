#!/usr/bin/env python3
"""M4: end-to-end hot-reload validation in a single boot.

Sequence (all against the running game, without restarting):
  1. boot with lotuskit and resolved oracle
  2. addressing self-check: bytes at main+0x9F1DC4 must be the documented
     originals (1E212841, the community restore code)
  3. CHANNEL A (gdbstub): apply inf-stamina -> verify bytes -> functional
     test (stamina probe: if the cheat executes, stamina regen disappears)
     -> revert -> verify -> probe
  4. CHANNEL B (lotuskit patchInstall): own ips file in sdmc runtime_patches
     -> sys::patchInstall -> verify bytes via gdbstub -> patchRevert -> verify
  5. safety net: revert_all plus final verification of vanilla bytes

PASS/FAIL verdict per step. The functional test is evidence that the JIT
retranslated, not merely that bytes changed.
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
import lotuskit
from bootstrap import Bootstrap
from dsu_server import DSUServer
from gdbutil import RSP, patch_gdbstub
from input_config import patch_input_config
from oracle import (Oracle, RecontinuingGuard, ActorWalk,
                    resolve_player_component, read_stamina)
from rtroot import require_portable_user
from hotpatch import HotPatcher
import envsetup
import manipulate

# infinite stamina 1.2.1: main+0x9F1DC4 = stamina drain instruction
CHEAT_OFF = 0x9F1DC4
PATCHED_INST = bytes.fromhex("4140201e")  # 1E204041 (LE) - cheat version
ORIG_INST = bytes.fromhex("4128211e")     # 1E212841 (LE) - documented restore code
BUILDID_121 = "9B4E43650501A4D4489B4BBFDB740F26AF3CF850"


def make_ips(offset: int, payload: bytes) -> bytes:
    """IPS32: magic + records(offset 4B BE +0x100, size 2B BE, payload) + EEOF."""
    ips_off = offset + 0x100  # exlaunch convention: offset includes the NSO header
    return (b"IPS32" + struct.pack(">I", ips_off) + struct.pack(">H", len(payload))
            + payload + b"EEOF")


def main() -> int:
    if "--help" in sys.argv or "-h" in sys.argv:
        print("usage: python validate_hotpatch.py")
        print("Launches the isolated runtime once and validates hotpatch apply/revert/verify plumbing.")
        return 0
    runtime = Path(bench_boot.DEFAULT_RUNTIME)
    require_portable_user(runtime)
    game = json.loads((Path(__file__).parent / "local.json").read_text())["game"]
    out = Path(__file__).parent / "results" / f"m4_{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)

    def log(msg):
        print(msg, flush=True)
        with open(out / "log.txt", "a", encoding="utf-8") as f:
            f.write(msg + "\n")

    checks = []

    def check(name, ok, detail=""):
        checks.append((name, bool(ok), detail))
        log(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    log("[m4] installing lotuskit plus environment patches...")
    lotuskit.install(runtime, log=log, use_autorun=True)
    patch_gdbstub(runtime, on=True)
    patch_input_config(runtime / "user" / "config" / "qt-config.ini")
    cfgp = runtime / "user" / "config" / "qt-config.ini"
    envsetup.patch_network(cfgp, log=log)
    txt = cfgp.read_text(encoding="utf-8", errors="replace")
    if "1\\disabled\\size=0" in txt:
        cfgp.write_text(txt.replace("1\\disabled\\size=0", "1\\disabled\\size=1"),
                        encoding="utf-8")

    # own patchset for channel B: inf-stamina ips in sdmc runtime_patches
    sdmc_rp = (runtime / "user" / "sdmc" / "atmosphere" / "contents"
               / "0100F2C0115B6000" / "runtime_patches" / "m4-inf-stamina")
    sdmc_rp.mkdir(parents=True, exist_ok=True)
    (sdmc_rp / f"{BUILDID_121}.ips").write_bytes(make_ips(CHEAT_OFF, PATCHED_INST))
    log(f"[m4] channel B patchset installed in sdmc ({sdmc_rp.name})")

    log("[m4] launching Eden...")
    proc, enf = edenwin.launch_eden(runtime, game, mode="visual",
                                    show_mode=edenwin.SW_SHOWMINNOACTIVE)
    server = DSUServer(port=26760)
    server.start()
    guard = None
    hp = None
    try:
        g = RSP(timeout_conn=40)
        g.cont()
        guard = RecontinuingGuard(g).start()
        boot = Bootstrap(out, skip_map=True)
        if not boot._sequence(proc, server, timeout_boot=240.0, runtime=Path(runtime)):
            log("[m4] boot FAILED")
            return 1
        log("[m4] gameplay; settle 12s")
        time.sleep(12.0)

        oracle = Oracle(g)
        oracle.resolve_textseg()
        oracle.walk_player_chain(log=log)
        walk = ActorWalk(oracle)
        walk.resolve(log=log)
        pc = resolve_player_component(oracle, walk.player_actor, log=log) if walk.player_actor else None
        if not pc:
            log("[m4] warning: PlayerComponent unresolved; stamina unreadable")
        hp = HotPatcher(oracle, state_file=out / "hotpatch_state.json", log=log)

        # lotuskit websocket: needed only for channel B. Functional probes use
        # direct gdbstub writes (manipulate), so channel A remains validated
        # even if websocket startup fails.
        lk = lotuskit.LotuskitClient(timeout=6.0)
        ws_ok = False
        for attempt in range(1, 6):
            if lk.connect():
                log(f"[m4] websocket connected directly (attempt {attempt})")
                ws_ok = True
                break
            time.sleep(4)
        if not ws_ok:
            log("[m4] autorun did not start websocket; using physical combo")
            ws_ok = lk.wait_server(server.state, log=log)
        for _ in range(4):
            server.state.tap("b")
            time.sleep(1.2)
        if not ws_ok:
            log("[m4] warning: no websocket; channel B not validated, channel A remains complete")

        # --- 0. self-check addressing ---
        cur = hp.read_bytes(CHEAT_OFF, 4)
        check("addressing main+0x9F1DC4 = documented vanilla instruction",
              cur == ORIG_INST, f"read={cur.hex() if cur else None} expected={ORIG_INST.hex()}")

        # --- baseline: without patch, setStamina works ---
        def probe_stamina(tag):
            # vanilla regen is about 675/s (measured in M3): sample densely and
            # immediately after the write. Vanilla: the series RISES from about 500.
            # Patched (fmov discards delta): the series remains FLAT near 500.
            manipulate.set_stamina(oracle, pc, 500.0, log=log)
            vals = []
            for _ in range(6):
                st = read_stamina(oracle, pc) if pc else None
                vals.append(st)
                time.sleep(0.25)
            vals = [v for v in vals if v is not None]
            log(f"[m4] probe {tag}: stamina={vals}")
            return vals

        base = probe_stamina("baseline without patch")
        # vanilla: writing 500 works (low first reading) AND the series rises due to regen
        write_sticks = bool(base) and base[0] < 800
        base_regens = bool(base) and len(base) >= 2 and base[-1] - base[0] > 80
        check("baseline: gdbstub stamina write works (low initial reading)",
              write_sticks, f"vals={base}")
        check("baseline: vanilla regen active (series rises after write)",
              base_regens, f"vals={base}")

        # --- CANAL A: gdbstub hotpatch ---
        log("[m4] == CANAL A: gdbstub ==")
        ok_apply = hp.apply("inf_stamina", [(CHEAT_OFF, PATCHED_INST)])
        check("A.apply: byte patch write", ok_apply)
        va = hp.verify("inf_stamina")
        check("A.verify: bytes parcheados presentes en memoria", va is True,
              f"verify={va}")
        pa = probe_stamina("with channel A patch")
        # cheat = fmov s1,s2: the stamina delta is discarded, so there is NO regen.
        # stamina stays flat near 500, proving the JIT retranslated.
        patch_active = (bool(pa) and len(pa) >= 2
                        and max(pa) - min(pa) < 120 and all(v < 900 for v in pa)
                        and pa[0] < 800)
        check("A.functional: cheat ACTIVE during execution (stamina frozen without regen, JIT retranslated)",
              patch_active, f"vals={pa}")
        ok_rev = hp.revert("inf_stamina")
        check("A.revert: restauracion de bytes", ok_rev)
        vr = hp.verify("inf_stamina")
        check("A.verify-revert: bytes originales de vuelta", vr is False,
              f"verify={vr}")
        pr = probe_stamina("after channel A revert")
        rev_inactive = bool(pr) and len(pr) >= 2 and pr[-1] - pr[0] > 80 and pr[0] < 800
        check("A.functional-revert: cheat INACTIVE again (vanilla regen returns)",
              rev_inactive, f"vals={pr}")

        # --- CANAL B: lotuskit patchInstall ---
        log("[m4] == CANAL B: lotuskit patchInstall ==")
        if not ws_ok:
            check("B.install: bytes patched through in-game patchInstall", False,
                  "no websocket; channel B not executed")
            check("B.functional: cheat active through channel B (stamina frozen)", False, "no websocket")
            check("B.revert: original bytes restored through patchRevert", False, "no websocket")
        else:
            lk.exec('sys::patchInstall("m4-inf-stamina");')
            time.sleep(1.0)
            curB = hp.read_bytes(CHEAT_OFF, 4)
            check("B.install: bytes patched through in-game patchInstall",
                  curB == PATCHED_INST, f"read={curB.hex() if curB else None}")
            pb = probe_stamina("with channel B patch")
            b_active = (bool(pb) and len(pb) >= 2
                        and max(pb) - min(pb) < 120 and all(v < 900 for v in pb)
                        and pb[0] < 800)
            check("B.functional: cheat active through channel B (stamina frozen)", b_active, f"vals={pb}")
            lk.exec('sys::patchRevert("m4-inf-stamina");')
            time.sleep(1.0)
            curB2 = hp.read_bytes(CHEAT_OFF, 4)
            check("B.revert: original bytes restored through patchRevert",
                  curB2 == ORIG_INST, f"read={curB2.hex() if curB2 else None}")

        # --- final safety net ---
        hp.revert_all()
        final = hp.read_bytes(CHEAT_OFF, 4)
        check("shutdown: game is left vanilla (original bytes)", final == ORIG_INST,
              f"final={final.hex() if final else None}")

        lk.close()
    except Exception as e:
        import traceback
        log(f"[m4] EXCEPTION: {e}")
        log(traceback.format_exc())
    finally:
        if guard:
            guard.stop()
        try:
            server.stop()
        except Exception:
            pass
        try:
            proc.terminate()
        except Exception:
            pass
        import shutil
        shutil.rmtree(sdmc_rp, ignore_errors=True)

    log("")
    log("[m4] == FINAL TABLE ==")
    nok = sum(1 for c in checks if c[1])
    for name, ok, detail in checks:
        log(f"  {'PASS' if ok else 'FAIL'}  {name}")
    log(f"[m4] {nok}/{len(checks)} checks PASS")
    (out / "results.json").write_text(json.dumps(
        [{"name": n, "ok": o, "detail": d} for n, o, d in checks], indent=2))
    return 0 if nok == len(checks) else 2


if __name__ == "__main__":
    sys.exit(main())
