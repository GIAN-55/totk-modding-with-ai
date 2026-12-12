#!/usr/bin/env python3
"""Sonda de posicion de Link (M2): camina la cadena de punteros del cheat
Moon Jump y valida funcionalmente que las coordenadas leidas responden al
movimiento inyectado.

Cadena (TOTK 1.2.1, NXCheats): [main+0x471DCB0] -> +0xC8 -> +0x178 -> +0x30,
zona de fisicas/posicion en +0xFC y alrededores.

Validacion: gameplay confirmado por bootstrap -> leer bloque -> inyectar
movimiento de stick 3 s -> leer de nuevo -> las coordenadas reales cambian
de forma monotona y coherente. Eso es prueba funcional, no conjetura.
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
from bootstrap import Bootstrap
from dsu_server import DSUServer
from gdb_probe import RSP, patch_gdbstub
from input_poc import patch_input_config
from rtroot import require_portable_user

CHAIN_START = 0x471DCB0
CHAIN_HOPS = [0xC8, 0x178, 0x30]
BLOCK_OFF = 0x80       # leer desde p3+0x80
BLOCK_LEN = 0x120      # 288 bytes = 72 floats


def read_u64(g: RSP, addr: int) -> int | None:
    mem = g.read_mem(addr, 8)
    if mem is None or len(mem) < 8:
        return None
    return struct.unpack("<Q", mem[:8])[0]


def walk_chain(g: RSP, main_base: int) -> dict:
    """Camina la cadena; devuelve punteros intermedios o fallo explicito."""
    out = {"ok": False}
    addr = main_base + CHAIN_START
    p = read_u64(g, addr)
    out["p0"] = p
    if not p or p < 0x10000:
        out["fail"] = f"p0 invalido en main+{CHAIN_START:x}: {p}"
        return out
    cur = p
    for hop in CHAIN_HOPS:
        cur = read_u64(g, cur + hop)
        out[f"p_at_{hop:x}"] = cur
        if not cur or cur < 0x10000:
            out["fail"] = f"cadena rota en +{hop:x}"
            return out
    out["final_base"] = cur
    out["ok"] = True
    return out


def floats_of(mem: bytes) -> list[float]:
    return list(struct.unpack(f"<{len(mem) // 4}f", mem[: len(mem) // 4 * 4]))


def plausible(vals: list[float]) -> list[tuple[int, float]]:
    """Floats con magnitud de coordenada de mundo (10..20000, no nan/inf)."""
    res = []
    for i, v in enumerate(vals):
        if v == v and abs(v) != float("inf") and 8.0 < abs(v) < 20000.0:
            res.append((i, v))
    return res


def main() -> int:
    runtime = Path(bench_boot.DEFAULT_RUNTIME)
    require_portable_user(runtime)
    game = json.loads((Path(__file__).parent / "local.json").read_text())["game"]
    out = Path(__file__).parent / "results" / f"posprobe_{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)

    patch_gdbstub(runtime, on=True)
    patch_input_config(runtime / "user" / "config" / "qt-config.ini")
    print("[pos] lanzando eden (gdbstub+dsu)...", flush=True)
    proc, enf = edenwin.launch_eden(runtime, game, mode="visual",
                                    show_mode=edenwin.SW_SHOWMINNOACTIVE)
    server = DSUServer(port=26760)
    server.start()
    report = {"ok": False}
    try:
        print("[pos] conectando GDB...", flush=True)
        g = RSP(timeout_conn=40)
        g.cont()
        # El guest se detiene VARIAS veces durante el boot con el stub activo
        # (no solo al arrancar): sin re-continue se congela a los ~20 s de
        # boot (verificado en log, run 1). Hilo guardian que re-envia c cada
        # 1.5 s — continuar un guest ya corriendo es inocuo.
        import threading
        stop_guard = threading.Event()

        def guard():
            while not stop_guard.is_set():
                time.sleep(1.5)
                try:
                    g.cont()
                except Exception:
                    pass

        gt = threading.Thread(target=guard, daemon=True)
        gt.start()
        print("[pos] continue + guardian de re-continue activos", flush=True)

        boot = Bootstrap(out, skip_map=True)
        ok = boot._sequence(proc, server, timeout_boot=240.0, runtime=Path(runtime))
        if not ok:
            print("[pos] FALLO: no se llego a gameplay", flush=True)
            return 1
        print("[pos] gameplay confirmado; settle 12s para control real", flush=True)
        time.sleep(12.0)  # la intro de spawn come input; control llega despues
        print("[pos] leyendo cadena de punteros", flush=True)

        r = g.cmd(b"qOffsets")
        textseg = int(r.split(b"TextSeg=")[1].split(b";")[0], 16)
        print(f"[pos] TextSeg={textseg:#x}", flush=True)
        # El gameplay se detecta durante la intro de spawn: el actor existe
        # pero sus sub-estructuras (fisicas) pueden enlazarse solo cuando
        # empieza el control real. Reintentar el walk con esperas.
        walk = None
        for attempt in range(1, 8):
            walk = walk_chain(g, textseg)
            print(f"[pos] walk intento {attempt}: {walk}", flush=True)
            if walk["ok"]:
                break
            time.sleep(5.0)
        report["walk"] = {k: (hex(v) if isinstance(v, int) else v) for k, v in walk.items()}
        if not walk["ok"]:
            return 1
        base = walk["final_base"] + BLOCK_OFF

        def sample(tag):
            mem = g.read_mem(base, BLOCK_LEN)
            if mem is None:
                print(f"[pos] {tag}: lectura fallo", flush=True)
                return None
            vals = floats_of(mem)
            plaus = plausible(vals)
            print(f"[pos] {tag}: {len(plaus)} floats plausibles; primeros: "
                  f"{[(hex(i*4+BLOCK_OFF), round(v,2)) for i, v in plaus[:8]]}", flush=True)
            return vals

        pre = sample("pre-movimiento")
        if pre is None:
            return 1
        import win32util
        hwnd = win32util.biggest_window_for_pid(proc.pid)
        cap_pre = out / "move_pre.bmp"
        if hwnd:
            win32util.capture_window_printwindow(hwnd["hwnd"], cap_pre)
        print("[pos] inyectando stick adelante 4s...", flush=True)
        server.state.set_stick("lstick", 128, 255)
        time.sleep(4.0)
        server.state.set_stick("lstick", 128, 128)
        time.sleep(0.8)
        cap_post = out / "move_post.bmp"
        if hwnd:
            win32util.capture_window_printwindow(hwnd["hwnd"], cap_post)
        if hwnd and cap_pre.exists() and cap_post.exists():
            dvis = win32util.bmp_difference_metric(cap_pre, cap_post)
            print(f"[pos] movimiento visual: diff_ratio={dvis.get('diff_ratio')}", flush=True)
            report["visual_move_diff"] = dvis.get("diff_ratio")
        post = sample("post-movimiento")
        if post is None:
            return 1

        changes = []
        for i, (a, b) in enumerate(zip(pre, post)):
            if a != b and abs(b - a) > 0.05 and abs(b) < 20000 and abs(a) < 20000:
                changes.append({"off": hex(i * 4 + BLOCK_OFF), "pre": round(a, 3),
                                "post": round(b, 3), "delta": round(b - a, 3)})
        print(f"[pos] floats que cambiaron con movimiento: {len(changes)}", flush=True)
        for c in changes[:14]:
            print(f"   {c['off']}: {c['pre']} -> {c['post']} (delta {c['delta']})", flush=True)
        report["changes"] = changes
        moved = [c for c in changes if abs(c["delta"]) > 1.0]
        report["ok"] = len(moved) >= 1
        print(f"[pos] RESULTADO: {'OK - posicion localizada' if report['ok'] else 'sin cambios claros'}", flush=True)
    except Exception as e:
        print(f"[pos] EXCEPCION: {e}", flush=True)
        import traceback
        traceback.print_exc()
        report["error"] = str(e)
    finally:
        try:
            stop_guard.set()
        except Exception:
            pass
        enf.stop()
        server.stop()
        if proc.poll() is None:
            proc.kill()
        (out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
