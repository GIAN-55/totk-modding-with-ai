#!/usr/bin/env python3
"""Eden boot-mode check driver for harness cases.

Launches one isolated Eden run through ``edenctl launch`` with the
requested mode / gdbstub / boot-timeout combination, polls the run's
``state.json`` until it reaches a verdict stage (ready/failed/
inconclusive), optionally exercises ``yield``/``resume``, then always
asks the worker to ``stop`` and waits for a terminal stage.

Polling is deterministic file reads of state.json, never fixed sleeps.

Exit codes: 0 expectation met, 1 expectation not met, 2 inconclusive
(runtime/local.json missing, launch refused, driver error).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EDENCTL = REPO / "tools" / "eden-ai-env" / "edenctl.py"
LOCAL = REPO / "tools" / "eden-ai-env" / "local.json"
RUNS = REPO / "tests" / "results" / "edenctl"
TERMINAL = {"done", "failed", "inconclusive"}


def run_cli(*args: str, timeout: float = 120) -> dict:
    proc = subprocess.run(
        [sys.executable, str(EDENCTL), *args],
        capture_output=True, text=True, timeout=timeout,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    try:
        return json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return {"ok": False, "error": out[-500:], "exit": proc.returncode}


def read_stage(run_id: str) -> dict:
    p = RUNS / run_id / "state.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def preflight() -> str | None:
    if not EDENCTL.is_file():
        return "edenctl.py missing"
    try:
        local = json.loads(LOCAL.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return f"local.json unreadable: {exc}"
    for key in ("eden_exe", "game"):
        if not local.get(key) or not Path(local[key]).exists():
            return f"local.json {key} missing: {local.get(key)!r}"
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["visual", "logic"], default="visual")
    ap.add_argument("--no-gdbstub", action="store_true")
    ap.add_argument("--boot-timeout", type=float, default=300.0)
    ap.add_argument("--expect", default="ready",
                    help="comma-separated acceptable stages")
    ap.add_argument("--exercise-yield", action="store_true")
    ap.add_argument("--wait-margin", type=float, default=180.0,
                    help="extra seconds beyond boot-timeout to wait for a stage")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    report: dict = {"mode": args.mode, "gdbstub": not args.no_gdbstub,
                    "boot_timeout": args.boot_timeout, "expect": args.expect}
    problem = preflight()
    if problem:
        report.update(ok=False, inconclusive=True, reason=problem)
        print(json.dumps(report, indent=2))
        return 2

    launch_args = ["launch", "--mode", args.mode,
                   "--boot-timeout", str(args.boot_timeout)]
    if args.no_gdbstub:
        launch_args.append("--no-gdbstub")
    try:
        res = run_cli(*launch_args, timeout=60)
    except subprocess.TimeoutExpired:
        report.update(ok=False, inconclusive=True, reason="launch timed out")
        print(json.dumps(report, indent=2))
        return 2
    report["launch"] = res
    if not res.get("ok"):
        # active-run conflict or infra refusal: environment issue, not a
        # product failure
        report.update(ok=False, inconclusive=True,
                      reason=res.get("error", "launch refused"))
        print(json.dumps(report, indent=2))
        return 2
    run_id = res["run_id"]
    report["run_id"] = run_id

    deadline = time.time() + args.boot_timeout + args.wait_margin
    stage = ""
    while time.time() < deadline:
        st = read_stage(run_id)
        stage = st.get("stage", "")
        if stage in TERMINAL or stage == "ready":
            break
        time.sleep(2.0)
    report["stage_at_wait_end"] = stage
    report["state"] = read_stage(run_id)

    if stage == "ready" and args.exercise_yield:
        y = run_cli("yield", run_id, timeout=30)
        r = run_cli("resume", run_id, timeout=30)
        report["yield"] = y
        report["resume"] = r
        report["yield_ok"] = bool(y.get("ok") and r.get("ok"))

    if stage not in TERMINAL:
        try:
            report["stop"] = run_cli("stop", run_id, timeout=130)
        except subprocess.TimeoutExpired:
            report["stop"] = {"ok": False, "error": "stop timed out"}
        stop_deadline = time.time() + 120
        while time.time() < stop_deadline:
            st = read_stage(run_id)
            if st.get("stage") in TERMINAL:
                break
            time.sleep(2.0)
    report["final_state"] = read_stage(run_id)
    report["final_stage"] = report["final_state"].get("stage")

    expected = {s.strip() for s in args.expect.split(",") if s.strip()}
    ok = report["final_stage"] in expected
    if args.exercise_yield:
        ok = ok and report.get("yield_ok", False)
    report["ok"] = ok

    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "boot_check.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
