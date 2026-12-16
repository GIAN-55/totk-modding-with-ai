#!/usr/bin/env python3
"""Read-only environment doctor for the cleaned repository surface.

The doctor distinguishes required repository setup from optional local
installations. Optional heavy or deferred tools are reported but never make
the overall result fail. The script never launches GUI applications, never
writes outside the current directory and never touches user save data.

Usage:
    python tests/doctor.py
    python tests/doctor.py --json
    python tests/doctor.py --root <path>
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE.parent


def run(cmd: list[str], cwd: Path, timeout: int = 20) -> tuple[int, str]:
    try:
        out = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                             timeout=timeout)
        text = (out.stdout or out.stderr or "").strip()
        return out.returncode, text
    except Exception as exc:
        return 999, str(exc)


def check(name: str, ok: bool, detail: str, *, required: bool,
          automation: str = "automated", fix: str | None = None,
          degraded: bool = False) -> dict:
    state = "ok" if ok else ("degraded" if degraded else "missing")
    return {
        "name": name,
        "state": state,
        "required": required,
        "automation": automation,
        "detail": detail,
        "fix": fix,
    }


def venv_python(root: Path) -> Path | None:
    for rel in (".venv/Scripts/python.exe", ".venv/bin/python.exe", ".venv/bin/python"):
        p = root / rel
        if p.exists():
            return p
    return None


def any_child(root: Path, name: str, depth: int = 2) -> Path | None:
    if not root.is_dir():
        return None
    frontier = [root]
    for _ in range(depth + 1):
        nxt = []
        for base in frontier:
            try:
                for child in base.iterdir():
                    if child.name == name:
                        return child
                    if child.is_dir():
                        nxt.append(child)
            except OSError:
                pass
        frontier = nxt
    return None


def run_checks(root: Path) -> list[dict]:
    results: list[dict] = []

    def add(*args, **kwargs):
        results.append(check(*args, **kwargs))

    # Required source/setup checks. These must pass on a prepared checkout.
    rc, branch = run(["git", "branch", "--show-current"], root)
    branch_name = branch.strip()
    add("git.branch-supported", rc == 0 and branch_name in {"full", "main"},
        f"branch={branch_name or 'unknown'}", required=True,
        fix="use the full development branch or the curated main branch",
        degraded=branch_name not in {"full", "main"})

    vp = venv_python(root)
    pins_ok = False
    pin_detail = "venv missing"
    if vp:
        rc, pins = run([str(vp), "-m", "pip", "list", "--format=freeze"], root, 30)
        pins_ok = rc == 0 and "websocket-client==" in pins and "ftputil==" in pins
        pin_detail = "venv present, pins " + ("ok" if pins_ok else "incomplete")
    add("python.venv-pins", vp is not None and pins_ok, pin_detail,
        required=True, fix="python SETUP/setup_repo_env.py")

    add("test.runner", (root / "tests" / "run.py").is_file(),
        "tests/run.py", required=True)

    bridge = root / "tools" / "tkvsc-aicli-bridge"
    bridge_files = ["bridge.js", "extension.js", "mcp-stdio.js", "rpc.js",
                    "keypath.js", "exefs_patch.js", "bridgectl.js", "package.json"]
    missing = [f for f in bridge_files if not (bridge / f).is_file()]
    nm = (bridge / "node_modules").is_dir()
    add("bridge.source-and-deps", not missing and nm,
        f"missing={missing or 'none'}, node_modules={'present' if nm else 'missing'}",
        required=True, fix="npm ci inside tools/tkvsc-aicli-bridge")

    tkmm = root / "tools" / "tkmm-ai-env"
    tkmm_files = ["setup_tkmm_ai_env.py", "build_tkmm_cli.py", "tkmmcli.py",
                  "tkmm-merge-cli.patch", "tksharp-byml-verbatim.patch"]
    missing = [f for f in tkmm_files if not (tkmm / f).is_file()]
    add("tkmm.source-inputs", not missing,
        f"missing={missing or 'none'}", required=True)

    eden = root / "tools" / "eden-ai-env"
    eden_files = ["edenctl.py", "setup_eden_ai_env.py", "bench_boot.py", "bootstrap.py", "dsu_server.py",
                  "edenwin.py", "envsetup.py", "gdbutil.py", "input_config.py",
                  "oracle.py", "rtroot.py", "save_oracle.py", "scenario.py",
                  "win32util.py"]
    missing = [f for f in eden_files if not (eden / f).is_file()]
    add("eden.harness-source", not missing,
        f"missing={missing or 'none'}", required=True)

    localapp = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))

    # Local core runtime state. Useful for end-to-end work, but not a source
    # correctness requirement and never a reason to launch anything here.
    rc, status = run(["node", "tools/tkvsc-aicli-bridge/bridgectl.js", "status"], root, 15)
    add("local.bridge-live", rc == 0,
        "live RPC reachable" if rc == 0 else "not running or stale session",
        required=False, automation="supervised",
        fix="start only when bridge work is needed: node tools/tkvsc-aicli-bridge/bridgectl.js start")

    local_override = os.environ.get("TOTK_MODDING_LOCAL")
    if local_override:
        local_root = Path(local_override).expanduser()
    else:
        local_root = localapp / "totk-modding-ai"
    tkmm_home = Path(os.environ.get("TKMM_AI_ENV_HOME", str(local_root / "tkmm-ai-env"))).expanduser()
    cli = tkmm_home / "Tkmm.CLI.exe"
    add("local.tkmm-mirror", bool(cli.is_file() and (tkmm_home / ".data2").is_dir()),
        f"home={tkmm_home}, cli={'present' if cli.is_file() else 'missing'}, .data2={'present' if (tkmm_home / '.data2').is_dir() else 'missing'}",
        required=False, automation="supervised",
        fix="python tools/tkmm-ai-env/setup_tkmm_ai_env.py --source <TKMM install> --verify")

    runtime = localapp / "eden-ai-env" / "runtime"
    exe = any_child(runtime, "eden.exe", depth=2) if runtime.is_dir() else None
    add("local.eden-runtime", bool(exe and (runtime / "user").is_dir()),
        f"runtime={'present' if runtime.is_dir() else 'missing'}, eden.exe={'present' if exe else 'missing'}",
        required=False, automation="supervised",
        fix="see tools/eden-ai-env/tutorial.md; never use the real Eden profile")

    # Advanced or deferred tools. Their absence is not a failure.
    gdb = root / "tools" / "gdb"
    add("optional.gdb-tools", all((gdb / f).is_file() for f in ("daemon.py", "rsp.py", "scan.py")),
        f"scripts={'present' if gdb.is_dir() else 'missing'}, nso_text={'present' if (local_root / 'gdb' / 'nso_text_121.bin').exists() else 'local-only/missing'}",
        required=False)

    dp = Path(os.environ.get("DEVKITPRO", r"C:\msys64\opt\devkitpro"))
    add("optional.subsdk", (root / "tools" / "subsdk" / "exlaunch").is_dir() and dp.is_dir(),
        f"exlaunch={'present' if (root / 'tools' / 'subsdk' / 'exlaunch').is_dir() else 'missing'}, devkitpro={'present' if dp.is_dir() else 'missing'}",
        required=False)

    gh = local_root / "ghidra"
    legacy_gh = local_root / "ghidra_12.2_PUBLIC"
    if not (gh / "support" / "analyzeHeadless.bat").is_file() and (legacy_gh / "support" / "analyzeHeadless.bat").is_file():
        gh = legacy_gh
    add("optional.ghidra", (gh / "support" / "analyzeHeadless.bat").is_file(),
        f"install present at {gh}" if (gh / "support" / "analyzeHeadless.bat").is_file() else "install missing or local-only",
        required=False, automation="supervised")

    add("optional.meshcodec", (local_root / "MeshCodec" / "mesh_codec.exe").is_file(),
        "local decoder present" if (local_root / "MeshCodec" / "mesh_codec.exe").is_file() else "local decoder missing",
        required=False)

    optional_dirs = {
        "optional.starlight": local_root / "starlight" / "src" / "rootDir",
        "optional.eventeditor": local_root / "eventeditor" / "app",
        "optional.physicstool": local_root / "physicstool" / "app",
    }
    for name, path in optional_dirs.items():
        add(name, path.is_dir(), "local installation present" if path.is_dir() else "local installation missing",
            required=False, automation="supervised")

    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="Read-only repository environment doctor.")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    args = ap.parse_args()
    root = Path(args.root).resolve()
    results = run_checks(root)
    ok = all(r["state"] == "ok" for r in results if r["required"])
    report = {"root": str(root), "ok": ok, "checks": results}
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"Doctor root: {root}")
        for r in results:
            mark = {"ok": "OK ", "missing": "MISS", "degraded": "DEGR"}[r["state"]]
            req = "required" if r["required"] else "optional"
            print(f"[{mark}] {r['name']:<24} {req:<9} {r['automation']:<10} {r['detail']}")
            if r["state"] != "ok" and r.get("fix"):
                print(f"       fix: {r['fix']}")
        print(f"\nOverall required setup: {'GREEN' if ok else 'NOT GREEN'}")
        print("Optional/deferred tools are informational and do not affect this verdict.")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
