#!/usr/bin/env python3
"""End-to-end selftest for the Eden GDB stub in the isolated runtime."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import bench_boot
import edenwin
from gdbutil import RSP, patch_gdbstub
from rtroot import require_portable_user


def main() -> int:
    if "--help" in sys.argv or "-h" in sys.argv:
        print("usage: python gdb_selftest.py")
        print("Launches the isolated runtime once and verifies GDB memory read/write plumbing.")
        return 0
    runtime = Path(bench_boot.DEFAULT_RUNTIME)
    require_portable_user(runtime)
    patch_gdbstub(runtime, on=True)
    game = json.loads((Path(__file__).parent / "local.json").read_text(encoding="utf-8"))["game"]

    print("[gdb-selftest] launching Eden with gdbstub...", flush=True)
    proc, enf = edenwin.launch_eden(runtime, game, mode="visual",
                                    show_mode=edenwin.SW_SHOWMINNOACTIVE)
    result = {"ok": False}
    try:
        print("[gdb-selftest] waiting for port 6543...", flush=True)
        g = RSP(timeout_conn=40)
        print("[gdb-selftest] connected; sending boot continue", flush=True)
        g.cont()
        boot_t0 = time.time()
        time.sleep(30)
        r = g.cmd(b"qOffsets")
        print(f"[gdb-selftest] qOffsets: {r}", flush=True)
        textseg = None
        if b"TextSeg=" in r:
            textseg = int(r.split(b"TextSeg=")[1].split(b";")[0], 16)
            print(f"[gdb-selftest] TextSeg = {textseg:#x}", flush=True)
        if textseg:
            nso = Path(__file__).parent.parent / "gdb" / "nso_text_121.bin"
            head = nso.read_bytes()[:64]
            mem = None
            for attempt in range(9):
                mem = g.read_mem(textseg, 64)
                elapsed = time.time() - boot_t0
                print(f"[gdb-selftest] read attempt {attempt} t={elapsed:.0f}s: {'OK' if mem else 'E/null'}", flush=True)
                if mem:
                    break
                time.sleep(10)
            if mem is None:
                print("[gdb-selftest] FAIL: memory read still failing after retries", flush=True)
            elif mem == head:
                print(f"[gdb-selftest] READ VERIFIED: memory at TextSeg == nso_text_121.bin[0:64] ({head[:16].hex()}...)", flush=True)
                result["read_ok"] = True
            else:
                print(f"[gdb-selftest] read differs from NSO: mem={mem[:16].hex() if mem else None} file={head[:16].hex()}", flush=True)
                result["read_mismatch"] = True
            if mem:
                wr = g.write_mem(textseg, mem)
                print(f"[gdb-selftest] no-op write response: {wr}", flush=True)
                result["write_ok"] = wr == b"OK"
        result["ok"] = bool(result.get("read_ok") or result.get("read_mismatch"))
    except Exception as e:
        print(f"[gdb-selftest] EXCEPTION: {e}", flush=True)
        result["error"] = str(e)
    finally:
        enf.stop()
        if proc.poll() is None:
            proc.kill()
        patch_gdbstub(runtime, on=False)
        print(f"[gdb-selftest] RESULT: {result}", flush=True)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
