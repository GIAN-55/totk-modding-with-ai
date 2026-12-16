#!/usr/bin/env python3
"""Unit tests for projects/utils/projectctl.py. Self-asserting; exit 0 on success.

Run: python tests/unit/test_projectctl.py
Uses PROJECTS_DIR pointing at a temp dir so the real projects/ tree is
never touched.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CTL = ROOT / "projects" / "utils" / "projectctl.py"
PY = sys.executable
FAILED = []


def run(*args, projects_dir):
    env = dict(os.environ, PROJECTS_DIR=str(projects_dir))
    proc = subprocess.run([PY, str(CTL), *args], capture_output=True, text=True, env=env)
    return proc


def check(name, cond, detail=""):
    if cond:
        print(f"  ok   {name}")
    else:
        FAILED.append(name)
        print(f"  FAIL {name} {detail}")


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        pdir = Path(td) / "projects"

        r = run("new", "alpha", "--objective", "test objective", projects_dir=pdir)
        check("new exits 0", r.returncode == 0, r.stderr)
        data = json.loads((pdir / "alpha" / "project.json").read_text())
        check("state file created", data["state"] == "active" and data["objective"] == "test objective")

        r = run("new", "alpha", "--objective", "dup", projects_dir=pdir)
        check("duplicate rejected", r.returncode == 1)

        run("note", "alpha", "first note", projects_dir=pdir)
        run("decision", "alpha", "chose approach A", projects_dir=pdir)
        run("pending", "alpha", "task one", projects_dir=pdir)
        run("pending", "alpha", "task two", projects_dir=pdir)
        run("evidence", "alpha", "tests/results/x/manifest.json", projects_dir=pdir)

        r = run("resume", "alpha", projects_dir=pdir)
        d = json.loads(r.stdout)
        check("resume returns full state", d["log"][-1]["text"] == "first note"
              and len(d["decisions"]) == 1 and len(d["pending"]) == 2 and len(d["evidence"]) == 1)

        r = run("pending-done", "alpha", "0", projects_dir=pdir)
        d = json.loads((pdir / "alpha" / "project.json").read_text())
        check("pending-done removes item", d["pending"] == ["task two"])

        r = run("pending-done", "alpha", "9", projects_dir=pdir)
        check("pending-done bad index fails", r.returncode == 1)

        run("close", "alpha", "--state", "done", projects_dir=pdir)
        d = json.loads((pdir / "alpha" / "project.json").read_text())
        check("close sets state", d["state"] == "done")

        r = run("status", projects_dir=pdir)
        rows = json.loads(r.stdout)["projects"]
        check("status lists project", len(rows) == 1 and rows[0]["name"] == "alpha")

        r = run("resume", "missing", projects_dir=pdir)
        check("resume missing fails", r.returncode != 0)

    if FAILED:
        print(f"FAILED: {FAILED}")
        return 1
    print("all projectctl tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
