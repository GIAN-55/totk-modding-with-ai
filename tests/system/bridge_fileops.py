#!/usr/bin/env python3
"""Bridge file-ops cycle primitive: stat/write/read/rename/delete/backupInfo.

Runs against the live bridge session (bridge-session.json next to this
file's tool dir). Scratch files go under --dir (default: temp dir).
Exit 0 on success, 1 on any failed assertion, 2 if bridge is down.
Usage: python tests/system/bridge_fileops.py [scratch_dir]
"""
from __future__ import annotations

import json
import sys
import tempfile
import urllib.request
from pathlib import Path

BRIDGE_DIR = Path(__file__).resolve().parents[2] / "tools" / "tkvsc-aicli-bridge"
SESSION = BRIDGE_DIR / "bridge-session.json"


def rpc(method: str, params: dict) -> dict:
    session = json.loads(SESSION.read_text())
    req = urllib.request.Request(
        session["url"],
        data=json.dumps({"id": 1, "method": method, "params": params}).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + session["token"]},
        method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def call(method: str, params: dict) -> dict:
    res = rpc(method, params)
    if "error" in res:
        raise AssertionError(f"{method}: {res['error']}")
    return res.get("result", {})


def main() -> int:
    if not SESSION.is_file():
        print("bridge-session.json missing (bridge not running)")
        return 2
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="bridge-ops-"))
    scratch.mkdir(parents=True, exist_ok=True)
    f = scratch / "ops_probe.txt"
    fpath = f.as_posix()
    scheme = {"scheme": "totk-disk"}
    failures = []

    def step(name, fn, check):
        try:
            result = fn()
            ok = check(result)
        except Exception as exc:
            result, ok = str(exc), False
        print(("ok  " if ok else "FAIL") + f" {name}: {str(result)[:120]}")
        if not ok:
            failures.append(name)

    step("write", lambda: call("tkvsc.write", {"path": fpath, "content": "probe", **scheme}),
         lambda r: r.get("written") == 5)
    step("stat", lambda: call("tkvsc.stat", {"path": fpath, **scheme}),
         lambda r: r.get("size") == 5)
    step("read", lambda: call("tkvsc.read", {"path": fpath, **scheme}),
         lambda r: "probe" in r.get("text", ""))
    step("formatInfo", lambda: call("tkvsc.formatInfo", {"path": fpath}),
         lambda r: r.get("extension") == "txt")
    step("rename", lambda: call("tkvsc.rename", {"path": fpath, "newName": "ops_probe2.txt", **scheme}),
         lambda r: "ops_probe2" in r.get("to", ""))
    f2 = scratch / "ops_probe2.txt"
    step("delete", lambda: call("tkvsc.delete", {"path": f2.as_posix(), **scheme}),
         lambda r: r.get("deleted") is True)
    step("listProjects", lambda: call("tkvsc.listProjects", {}),
         lambda r: isinstance(r, list) and len(r) > 0)

    if failures:
        print("FAILED:", failures)
        return 1
    print("bridge file-ops cycle passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
