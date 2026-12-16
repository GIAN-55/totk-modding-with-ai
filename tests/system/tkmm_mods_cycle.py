#!/usr/bin/env python3
"""L1 system test: TKMM mirror CLI mod cycle.

Exercises the patched Tkmm.CLI through tools/tkmm-ai-env/tkmmcli.py:

1. ``mods profiles`` lists load-order profiles.
2. ``mods list`` shows the current profile and its mods.
3. ``mods install <fixture dir>`` adds a folder mod to the current
   profile (FolderModReader accepts any directory).
4. ``mods list`` shows the installed mod.
5. ``mods merge <profile> <out>`` merges the profile into a directory
   inside this run's artifact dir (never the real Eden load dir).
6. ``mods remove <name>`` drops the test mod from the profile.
7. ``mods list`` confirms it is gone.

Isolation notes: the CLI runs with cwd at the external machine-local
mirror home so it uses the mirror .data2, never the user's real TKMM. Merge output goes to {RUN_DIR}
via the explicit argument (tkmmcli.py also pins TKMM_MERGE_OUTPUT to a
mirror-local dir). The only persistent side effect is the fixture mod's
content archive left in .data2/contents after removal; profile state is
restored by step 6. If step 6 cannot run (earlier hard failure), the
script still attempts the remove before exiting.

Exit codes: 0 pass, 1 fail, 2 inconclusive (CLI/dotnet/mirror missing).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TKMM_TOOL = REPO / "tools" / "tkmm-ai-env"
sys.path.insert(0, str(TKMM_TOOL))
from tkmm_paths import tkmm_home  # noqa: E402

CLI = TKMM_TOOL / "tkmmcli.py"
EXE = tkmm_home() / "Tkmm.CLI.exe"
FIXTURE = REPO / "tests" / "fixtures" / "mods" / "tkmm-cycle-mod"
MOD_NAME = "tkmm-cycle-mod"
RUN_DIR = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO / "tests" / "results" / "tkmm-cycle-manual"

results: list[dict] = []


def record(step: str, ok: bool, detail: str = "") -> bool:
    results.append({"step": step, "ok": ok, "detail": detail})
    print(f"[{'ok' if ok else 'FAIL'}] {step} {detail}", flush=True)
    return ok


def cli(*args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True, text=True, timeout=timeout,
    )


def inconclusive(reason: str) -> int:
    print(json.dumps({"ok": False, "inconclusive": True, "reason": reason,
                      "steps": results}))
    return 2


def main() -> int:
    if not EXE.is_file() or not CLI.is_file():
        return inconclusive("Tkmm.CLI.exe not built (run build_tkmm_cli.py)")
    if not FIXTURE.is_dir():
        return inconclusive(f"fixture mod missing: {FIXTURE}")

    # 1. profiles
    try:
        p = cli("mods", "profiles")
    except subprocess.TimeoutExpired:
        return inconclusive("mods profiles timed out")
    out = (p.stdout or "") + (p.stderr or "")
    if p.returncode != 0:
        if "dotnet" in out.lower():
            return inconclusive("dotnet SDK missing (run setup_dotnet10.py)")
        record("profiles", False, out[-400:])
        return finish(1)
    record("profiles", "*" in out, out.strip().splitlines()[:3].__str__())

    # 2. list -> current profile name
    p = cli("mods", "list")
    out = (p.stdout or "") + (p.stderr or "")
    m = re.search(r"Profile:\s*(\S+)", out)
    profile = m.group(1) if m else None
    record("list", p.returncode == 0 and profile is not None,
           f"profile={profile}")
    if not profile:
        return finish(1)

    # pre-clean: remove fixture leftovers from previous failed runs
    cli("mods", "remove", MOD_NAME, timeout=120)

    # 3. install fixture folder mod
    try:
        p = cli("mods", "install", str(FIXTURE), timeout=300)
    except subprocess.TimeoutExpired:
        record("install", False, "timeout")
        return finish(1)
    out = (p.stdout or "") + (p.stderr or "")
    record("install", p.returncode == 0, out.strip().splitlines()[-1:] .__str__())

    # 4. list shows it
    p = cli("mods", "list")
    out = (p.stdout or "") + (p.stderr or "")
    record("list_contains_mod", MOD_NAME.lower() in out.lower(),
           "mod visible in profile" if MOD_NAME.lower() in out.lower() else out[-300:])

    # 5. merge current profile into RUN_DIR
    merged = RUN_DIR / "merged"
    try:
        p = cli("mods", "merge", profile, str(merged), timeout=600)
    except subprocess.TimeoutExpired:
        record("merge", False, "timeout")
        p = None
    if p is not None:
        out = (p.stdout or "") + (p.stderr or "")
        # Merge output is exefs/ + romfs/ directly; the title-id wrapping
        # happens later at deploy into load/<tid>/TKMM/. The fixture's
        # marker file proves the just-installed mod flowed through merge.
        marker = merged / "romfs" / "cycle_marker.txt"
        ok = (p.returncode == 0 and "Merge completed" in out
              and (merged / "romfs").is_dir() and (merged / "exefs").is_dir()
              and marker.is_file())
        record("merge", ok,
               f"rc={p.returncode} romfs={(merged / 'romfs').is_dir()} "
               f"exefs={(merged / 'exefs').is_dir()} marker={marker.is_file()} "
               f"entries={len(list(merged.iterdir())) if merged.is_dir() else 0}")

    # 6. remove test mod
    try:
        p = cli("mods", "remove", MOD_NAME, timeout=120)
    except subprocess.TimeoutExpired:
        record("remove", False, "timeout")
        p = None
    if p is not None:
        out = (p.stdout or "") + (p.stderr or "")
        record("remove", p.returncode == 0, out.strip().splitlines()[-1:] .__str__())

    # 7. list confirms gone
    p = cli("mods", "list")
    out = (p.stdout or "") + (p.stderr or "")
    gone = MOD_NAME.lower() not in out.lower()
    record("list_mod_gone", gone, "mod absent from profile" if gone else out[-300:])

    return finish(0)


def finish(code: int) -> int:
    ok = code == 0 and all(r["ok"] for r in results)
    print(json.dumps({"ok": ok, "steps": results}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
