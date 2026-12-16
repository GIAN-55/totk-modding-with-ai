#!/usr/bin/env python3
"""Project lifecycle state for mod projects (JSON, stdlib only).

Each project under projects/<name>/ carries project.json so any session
or agent can resume with zero oral context. Commands print JSON.

  python projects/utils/projectctl.py new <name> --objective "..."
  python projects/utils/projectctl.py import <path> --name <name> --objective "..."
  python projects/utils/projectctl.py status [name]
  python projects/utils/projectctl.py resume <name>        # prints full state for the agent
  python projects/utils/projectctl.py note <name> <text>   # append technical log entry
  python projects/utils/projectctl.py decision <name> <text>
  python projects/utils/projectctl.py pending <name> <text>
  python projects/utils/projectctl.py pending-done <name> <index>
  python projects/utils/projectctl.py evidence <name> <path>
  python projects/utils/projectctl.py close <name> [--state done|blocked|abandoned]

State file: projects/<name>/project.json
Schema: name, objective, state, created_at, updated_at, session,
        decisions[], pending[], evidence[], log[]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECTS = Path(os.environ["PROJECTS_DIR"]) if os.environ.get("PROJECTS_DIR") else ROOT / "projects"
STATES = {"active", "paused", "done", "blocked", "abandoned"}


def state_path(name: str) -> Path:
    return PROJECTS / name / "project.json"


def load(name: str) -> dict:
    p = state_path(name)
    if not p.is_file():
        raise SystemExit(json.dumps({"ok": False, "error": f"no project '{name}'"}))
    return json.loads(p.read_text(encoding="utf-8"))


def save(name: str, data: dict) -> None:
    data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    p = state_path(name)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def touch(data: dict) -> dict:
    data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("new"); p.add_argument("name"); p.add_argument("--objective", required=True)
    p = sub.add_parser("import"); p.add_argument("path"); p.add_argument("--name", required=True); p.add_argument("--objective", required=True)
    p = sub.add_parser("status"); p.add_argument("name", nargs="?")
    p = sub.add_parser("resume"); p.add_argument("name")
    for c in ("note", "decision", "pending", "evidence"):
        p = sub.add_parser(c); p.add_argument("name"); p.add_argument("text")
    p = sub.add_parser("pending-done"); p.add_argument("name"); p.add_argument("index", type=int)
    p = sub.add_parser("close"); p.add_argument("name"); p.add_argument("--state", default="done", choices=sorted(STATES))

    a = ap.parse_args()

    if a.cmd == "new":
        if state_path(a.name).exists():
            print(json.dumps({"ok": False, "error": f"project '{a.name}' already exists"})); return 1
        data = {"name": a.name, "objective": a.objective, "state": "active",
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "updated_at": None,
                "session": None, "decisions": [], "pending": [], "evidence": [], "log": []}
        save(a.name, touch(data))
        print(json.dumps({"ok": True, "project": a.name, "path": str(state_path(a.name).parent)}))
        return 0

    if a.cmd == "import":
        src = Path(a.path).resolve()
        dst = PROJECTS / a.name
        if dst.exists():
            print(json.dumps({"ok": False, "error": f"project '{a.name}' already exists"})); return 1
        dst.mkdir(parents=True)
        # Move content if source is a plain folder; if it already has project.json keep it.
        import shutil
        for item in src.iterdir():
            if not (dst / item.name).exists():
                shutil.move(str(item), str(dst / item.name))
        data = load(a.name) if state_path(a.name).exists() else {
            "name": a.name, "objective": a.objective, "state": "active",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "updated_at": None,
            "session": None, "decisions": [], "pending": [], "evidence": [], "log": []}
        data["objective"] = a.objective
        save(a.name, touch(data))
        print(json.dumps({"ok": True, "project": a.name, "path": str(dst)}))
        return 0

    if a.cmd == "status":
        if a.name:
            d = load(a.name); touch(d); save(a.name, d)
            print(json.dumps({k: d[k] for k in ("name", "objective", "state", "updated_at")}, ensure_ascii=False))
        else:
            rows = []
            for pj in sorted(PROJECTS.glob("*/project.json")):
                d = json.loads(pj.read_text(encoding="utf-8"))
                rows.append({k: d.get(k) for k in ("name", "state", "objective", "updated_at")})
            print(json.dumps({"projects": rows}, ensure_ascii=False, indent=2))
        return 0

    if a.cmd == "resume":
        d = load(a.name); touch(d); save(a.name, d)
        print(json.dumps(d, ensure_ascii=False, indent=2))
        return 0

    d = load(a.name)
    if a.cmd == "note":
        d["log"].append({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "text": a.text})
    elif a.cmd == "decision":
        d["decisions"].append({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "text": a.text})
    elif a.cmd == "pending":
        d["pending"].append(a.text)
    elif a.cmd == "pending-done":
        if 0 <= a.index < len(d["pending"]):
            d["pending"].pop(a.index)
        else:
            print(json.dumps({"ok": False, "error": "bad index"})); return 1
    elif a.cmd == "evidence":
        d["evidence"].append(a.text)
    elif a.cmd == "close":
        d["state"] = a.state
    save(a.name, touch(d))
    print(json.dumps({"ok": True, "project": a.name, "state": d["state"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
