#!/usr/bin/env python3
"""edenctl: single facade over the Eden automation harness.

One stable surface for agents and humans. All state is file-based under
tests/results/edenctl/<run_id>/ so any process (or a cold agent session)
can inspect or drive a live run without shared memory.

Parent commands (run in the caller's shell):
    edenctl doctor [--json]
    edenctl launch [--mode visual|logic] [--boot-timeout S]
    edenctl list
    edenctl status [run_id]
    edenctl run <scenario.json> [more.json ...] [--mode M] [--boot-timeout S]
    edenctl capture <run_id> [name]
    edenctl mem <run_id> read <addr> <size>
    edenctl input <run_id> tap|press|release <button>
    edenctl scenario <run_id> <scenario.json>
    edenctl yield <run_id> | resume <run_id>
    edenctl stop <run_id>
    edenctl logs <run_id> [n]
    edenctl clean

Worker command (`_worker <run_dir>`, spawned detached by launch): boots
isolated Eden to gameplay, then serves command files until `stop`.

Exit codes: 0 ok/passed, 1 failed, 2 inconclusive/usage, 3 infra error.
Non-intrusion is measured every run (WindowEnforcer): eden_fg_count must
be 0 for a `passed` verdict or the run is marked failed.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

REPO = HERE.parent.parent
# Run state is test evidence: it lives under tests/results (gitignored),
# not inside the tool directory.
RUNS = REPO / "tests" / "results" / "edenctl"
DSU_PORT = 26760
TERMINAL = {"done", "failed", "inconclusive"}
VALID_BUTTONS = {"minus", "plus", "dup", "dright", "ddown", "dleft",
                 "zl", "zr", "l", "r", "x", "a", "b", "y",
                 "lstick", "rstick", "home", "screenshot"}
# Real-input watch floor: keys that hand control back to the user. DSU
# injection never generates these, so any hit means a human is typing.
WATCH_VKS = [0x01, 0x02, 0x04, 0x05, 0x06, 0x0D, 0x1B, 0x20,
             0x25, 0x26, 0x27, 0x28, 0x57, 0x41, 0x53, 0x44]


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def run_dir(run_id: str) -> Path:
    return RUNS / run_id


def _write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_state(run_id: str) -> dict | None:
    p = run_dir(run_id) / "state.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def pid_alive(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=10).stdout
        return f'"{pid}"' in out or f",{pid}," in out or str(pid) in out
    except Exception:
        return False


def list_runs() -> list[dict]:
    if not RUNS.is_dir():
        return []
    out = []
    for d in sorted(RUNS.iterdir()):
        st = read_state(d.name)
        if st:
            st["dir"] = str(d)
            out.append(st)
    return out


def active_run() -> dict | None:
    for st in list_runs():
        if st.get("stage") not in TERMINAL and pid_alive(st.get("pid")):
            return st
    return None


def send_cmd(run_id: str, cmd: str, timeout: float = 60.0, **args) -> dict:
    rd = run_dir(run_id)
    cmd_dir = rd / "cmd"
    cmd_dir.mkdir(exist_ok=True)
    seq = int(time.time() * 1000) % 10**12
    name = f"{seq:012d}-{cmd}"
    req = cmd_dir / f"{name}.json"
    res = cmd_dir / f"{name}.result.json"
    _write_json(req, {"cmd": cmd, "args": args, "ts": utcnow()})
    deadline = time.time() + timeout
    while time.time() < deadline:
        if res.is_file():
            try:
                return json.loads(res.read_text(encoding="utf-8"))
            except Exception as e:
                return {"ok": False, "error": f"bad result json: {e}"}
        st = read_state(run_id)
        if not st or st.get("stage") in TERMINAL:
            return {"ok": False, "error": f"run ended (stage={st and st.get('stage')})"}
        time.sleep(0.25)
    return {"ok": False, "error": f"timeout after {timeout}s"}


def wait_stage(run_id: str, wants: set[str], timeout: float) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = read_state(run_id)
        if st and st.get("stage") in wants:
            return st
        if st and st.get("stage") in TERMINAL:
            return st
        time.sleep(1.0)
    return read_state(run_id) or {"stage": "missing"}


# ---------------------------------------------------------------- parent cmds

def cmd_doctor(as_json: bool) -> int:
    checks = []

    def add(name, ok, detail="", fix=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail,
                       "fix": fix})

    runtime = None
    try:
        import bench_boot
        runtime = Path(bench_boot.DEFAULT_RUNTIME)
    except Exception as e:
        add("runtime_path", False, str(e))
    if runtime:
        add("runtime_dir", (runtime / "user").is_dir(), str(runtime),
            "run tools/eden-ai-env/envsetup.py or see tutorial.md")
        add("eden_exe", (runtime / "eden.exe").is_file(), str(runtime / "eden.exe"))
    add("local_json", (HERE / "local.json").is_file(), "game path config")
    try:
        import dsu_server
        dsu_server._find_pid_on_udp_port(DSU_PORT)  # noqa: SLF001 probe only
        pid = dsu_server._find_pid_on_udp_port(DSU_PORT)  # noqa: SLF001
        add("dsu_port_free", pid is None,
            f"udp/{DSU_PORT} free" if pid is None else f"owned by pid={pid}",
            "edenctl clean or close the owning process")
    except Exception as e:
        add("dsu_port_free", False, str(e))
    act = active_run()
    add("no_active_run", act is None,
        "none" if act is None else f"active: {act['run_id']} stage={act['stage']}")
    venv_py = Path(sys.executable)
    add("python", sys.version_info >= (3, 10), sys.version.split()[0],
        "use the repo .venv")

    ok = all(c["ok"] for c in checks)
    if as_json:
        print(json.dumps({"ok": ok, "checks": checks}, indent=2))
    else:
        for c in checks:
            print(f"  [{'OK' if c['ok'] else 'MISS'}] {c['name']}: {c['detail']}")
        print("edenctl doctor:", "GREEN" if ok else "NOT READY")
    return 0 if ok else 1


def _inject_save_fixture(runtime: Path, profile: str, log) -> None:
    """Build a saveforge fixture into the runtime's first save slot.

    The game reads runtime/user/nand (which persists between runs);
    state-template only seeds it when missing, so fixtures must be
    written into user/nand, never into state-template. slot_00 is the
    first slot the bootstrap loads (user-confirmed ordering).
    """
    save_roots = list((runtime / "user" / "nand" / "user" / "save")
                      .glob("*/*/0100F2C0115B6000"))
    if not save_roots:
        raise RuntimeError("no TOTK save dir under runtime/user/nand")
    slot = save_roots[0] / "slot_00"
    target = slot / "progress.sav"
    if not target.is_file():
        raise RuntimeError(f"fixture target missing: {target}")
    profile_path = Path(profile)
    if not profile_path.is_absolute():
        # worker cwd is tools/eden-ai-env; resolve repo-relative paths
        # against REPO, not cwd.
        cand = REPO / profile_path
        profile_path = cand if cand.exists() else Path.cwd() / profile_path
    bak = slot / "progress.sav.prefixture"
    if not bak.exists():
        bak.write_bytes(target.read_bytes())
    tmp = slot / "progress.sav.fixture.tmp"
    saveforge = REPO / "tools" / "saveforge" / "saveforge.js"
    cmd = ["node", str(saveforge), "build", str(target),
           str(profile_path), "-o", str(tmp)]
    log(f"save_fixture_build profile={profile_path} slot={slot}")
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not tmp.is_file():
        raise RuntimeError(f"saveforge build failed: {r.stderr.strip()[:400]}")
    os.replace(tmp, target)
    log(f"save_fixture_installed slot={slot}")


def cmd_launch(args) -> int:
    act = active_run()
    if act:
        print(json.dumps({"ok": False, "error": "active run exists",
                          "run_id": act["run_id"], "stage": act["stage"]}))
        return 3
    run_id = datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
    rd = run_dir(run_id)
    (rd / "cmd").mkdir(parents=True, exist_ok=True)
    (rd / "captures").mkdir(exist_ok=True)
    spec = {"run_id": run_id, "mode": args.mode,
            "created": utcnow(), "boot_timeout": args.boot_timeout,
            "allow_unverified": bool(getattr(args, "allow_unverified", False)),
            "save_fixture": getattr(args, "save_fixture", None),
            "gdbstub": not getattr(args, "no_gdbstub", False)}
    _write_json(rd / "spec.json", spec)
    _write_json(rd / "state.json", {"run_id": run_id, "stage": "starting",
                                    "pid": None, "created": utcnow()})
    logf = open(rd / "worker.log", "ab")
    popen_kw = {"stdout": logf, "stderr": subprocess.STDOUT,
                "stdin": subprocess.DEVNULL, "close_fds": True,
                "cwd": str(HERE)}
    if os.name == "nt":
        # Give the worker a HIDDEN console instead of no console at all:
        # grandchildren (tasklist/netstat/taskkill inside the harness
        # modules) then attach to it silently. With no console they would
        # each pop a visible conhost window in the foreground.
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0  # SW_HIDE
        popen_kw["startupinfo"] = si
        popen_kw["creationflags"] = subprocess.CREATE_NEW_CONSOLE
    subprocess.Popen(
        [sys.executable, str(HERE / "edenctl.py"), "_worker", str(rd)],
        **popen_kw)
    print(json.dumps({"ok": True, "run_id": run_id, "dir": str(rd),
                      "stage": "starting"}))
    return 0


def cmd_run(args) -> int:
    rc = cmd_launch(args)
    if rc != 0:
        return rc
    # recover run_id from the launch we just did: find newest state
    runs = [r for r in list_runs() if r.get("stage") == "starting"]
    if not runs:
        return 3
    run_id = max(runs, key=lambda r: r.get("created", ""))["run_id"]
    st = wait_stage(run_id, {"ready", "failed", "inconclusive"},
                    args.boot_timeout + 60)
    if st.get("stage") != "ready":
        print(json.dumps({"ok": False, "run_id": run_id,
                          "stage": st.get("stage"),
                          "error": st.get("error", "boot did not reach ready")}))
        return 3
    results = []
    all_ok = True
    try:
        for sp in args.scenarios:
            r = send_cmd(run_id, "scenario", timeout=600,
                         path=str(Path(sp).resolve()))
            data = r.get("data") or {}
            results.append({"scenario": sp, "ok": r.get("ok"),
                            "summary": data.get("summary"),
                            "error": r.get("error")})
            all_ok = all_ok and bool(r.get("ok"))
    finally:
        # never orphan the worker/Eden: always ask for teardown
        send_cmd(run_id, "stop", timeout=120)
    deadline = time.time() + 60
    while time.time() < deadline:
        st = read_state(run_id)
        if st and st.get("stage") in TERMINAL:
            break
        time.sleep(1)
    man = {}
    mp = run_dir(run_id) / "manifest.json"
    if mp.is_file():
        man = json.loads(mp.read_text(encoding="utf-8"))
    enf = (man.get("enforcer") or {})
    steals = enf.get("eden_fg_count")
    intrusion_ok = steals == 0
    verdict = "passed" if (all_ok and intrusion_ok
                           and st and st.get("stage") == "done") else "failed"
    if st and st.get("stage") == "inconclusive":
        verdict = "inconclusive"
    summary = {"ok": verdict == "passed", "verdict": verdict,
               "run_id": run_id, "dir": str(run_dir(run_id)),
               "scenarios": results,
               "focus_steals": steals,
               "vis_time_s": enf.get("vis_time_s"),
               "vis_primary_s": enf.get("vis_primary_s"),
               "priority": man.get("priority"),
               "mode": man.get("mode"),
               "manifest": str(mp)}
    print(json.dumps(summary, indent=2))
    if verdict == "passed":
        return 0
    if verdict == "inconclusive":
        return 2
    return 1


def cmd_status(args) -> int:
    rid = args.run_id or (active_run() or {}).get("run_id")
    if not rid:
        runs = list_runs()
        print(json.dumps({"runs": [
            {"run_id": r["run_id"], "stage": r.get("stage"),
             "pid": r.get("pid"), "created": r.get("created")}
            for r in runs[-10:]]}, indent=2))
        return 0
    st = read_state(rid)
    if not st:
        print(json.dumps({"ok": False, "error": f"no run {rid}"}))
        return 2
    st["pid_alive"] = pid_alive(st.get("pid"))
    print(json.dumps(st, indent=2))
    return 0


def cmd_logs(args) -> int:
    rd = run_dir(args.run_id)
    logf = rd / "worker.log"
    if not logf.is_file():
        print(json.dumps({"ok": False, "error": "no worker.log"}))
        return 2
    lines = logf.read_text(encoding="utf-8", errors="replace").splitlines()
    n = args.n or 40
    for l in lines[-n:]:
        print(l)
    return 0


def cmd_clean(args) -> int:
    removed = []
    reaped = []
    for st in list_runs():
        stage = st.get("stage")
        wpid = st.get("worker_pid")
        eden_pid = st.get("pid")
        if wpid is not None:
            worker_dead = not pid_alive(wpid)
        else:
            # legacy state without worker_pid: dead Eden means orphaned
            worker_dead = eden_pid is not None and not pid_alive(eden_pid)
        if stage in TERMINAL and not pid_alive(eden_pid):
            import shutil
            shutil.rmtree(run_dir(st["run_id"]), ignore_errors=True)
            removed.append(st["run_id"])
        elif stage not in TERMINAL and worker_dead:
            # orphaned run state: worker is gone, Eden may linger
            st["stage"] = "failed"
            st["error"] = "worker process died; marked failed by clean"
            st["updated"] = utcnow()
            _write_json(run_dir(st["run_id"]) / "state.json", st)
            reaped.append(st["run_id"])
    print(json.dumps({"ok": True, "removed": removed, "reaped": reaped}))
    return 0


# ------------------------------------------------------------------- worker

def _worker(run_dir_str: str) -> int:
    rd = Path(run_dir_str)
    spec = json.loads((rd / "spec.json").read_text(encoding="utf-8"))
    log_path = rd / "worker.log"
    events_path = rd / "events.jsonl"

    def log(msg):
        line = f"[{utcnow()}] {msg}"
        print(line, flush=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def event(kind, **kw):
        with open(events_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": utcnow(), "kind": kind, **kw}) + "\n")

    def set_stage(stage, **extra):
        st = read_state(spec["run_id"]) or {"run_id": spec["run_id"]}
        st.update({"stage": stage, "updated": utcnow(), **extra})
        _write_json(rd / "state.json", st)
        event("stage", stage=stage, **{k: v for k, v in extra.items()
                                       if k != "pid"})

    proc = None
    enf = None
    server = None
    guard = None
    channels = {}
    manifest = {"run_id": spec["run_id"], "created": spec["created"],
                "mode": spec["mode"], "runtime": None}
    handed_off = False
    last_input_check = 0.0
    input_streak = 0

    def teardown(final_stage="done"):
        nonlocal guard, server, enf, proc
        try:
            if guard:
                guard.stop()
        except Exception:
            pass
        try:
            if server:
                server.stop()
        except Exception:
            pass
        try:
            import bench_boot
            from gdbutil import patch_gdbstub
            patch_gdbstub(Path(bench_boot.DEFAULT_RUNTIME), on=False)
        except Exception:
            pass
        enf_summary = None
        if enf:
            try:
                enf.stop()
                enf_summary = enf.summary()
            except Exception:
                pass
        if proc and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
            try:
                proc.wait(timeout=10)
            except Exception:
                pass
        manifest["enforcer"] = enf_summary
        manifest["finished"] = utcnow()
        manifest["final_stage"] = final_stage
        _write_json(rd / "manifest.json", manifest)
        set_stage(final_stage)
        log(f"teardown complete: {final_stage}")

    try:
        import bench_boot
        import edenwin
        import win32util
        import envsetup
        from bootstrap import Bootstrap
        from dsu_server import DSUServer, ensure_dsu_port_free
        from gdbutil import RSP, patch_gdbstub
        from input_config import patch_input_config
        from oracle import (Oracle, RecontinuingGuard, VisualOracle,
                            ActorWalk, resolve_player_component)
        from rtroot import require_portable_user
        from scenario import ScenarioRunner, load_scenario

        runtime = Path(bench_boot.DEFAULT_RUNTIME)
        require_portable_user(runtime)
        manifest["runtime"] = str(runtime)
        local = json.loads((HERE / "local.json").read_text(encoding="utf-8"))
        game = local["game"]
        mode = spec.get("mode", "visual")

        set_stage("setup", worker_pid=os.getpid())
        ensure_dsu_port_free(DSU_PORT, log=log)
        use_stub = bool(spec.get("gdbstub", True))
        if use_stub:
            patch_gdbstub(runtime, on=True)
        patch_input_config(runtime / "user" / "config" / "qt-config.ini")
        envsetup.patch_network(runtime / "user" / "config" / "qt-config.ini",
                               log=log)

        fixture = spec.get("save_fixture")
        if fixture:
            _inject_save_fixture(runtime, fixture, log)

        set_stage("launching")
        show = edenwin.SW_SHOWMINNOACTIVE if mode == "visual" else None
        proc, enf = edenwin.launch_eden(runtime, game, mode=mode,
                                        show_mode=show)
        manifest["pid"] = proc.pid
        try:
            manifest["priority"] = edenwin.get_process_priority(proc.pid)
        except Exception:
            manifest["priority"] = None
        set_stage("launching", pid=proc.pid)
        server = DSUServer(port=DSU_PORT)
        server.start()
        guard = None
        g = None
        if use_stub:
            g = RSP(timeout_conn=40)
            g.cont()
            guard = RecontinuingGuard(
                g, connect=lambda: RSP(timeout_conn=40)).start()

        set_stage("booting")
        out = rd / "boot"
        out.mkdir(exist_ok=True)
        boot = Bootstrap(out, skip_map=True)
        if not boot._sequence(proc, server,
                              timeout_boot=spec.get("boot_timeout", 240.0),
                              runtime=runtime, rsp=g if use_stub else None):
            set_stage("failed", error="boot sequence failed")
            teardown("failed")
            return 1
        manifest["log_markers"] = boot.markers
        if guard is not None:
            manifest["gdb_guard"] = guard.stats()
        # Distinct stage: boot._sequence only returns after the log
        # confirmed the ResolveCallerProgramId REPEAT pattern (gameplay),
        # never at the title screen. ready still requires the gdb player
        # actor gate below.
        set_stage("gameplay", pid=proc.pid)
        log("gameplay reached; settling")
        time.sleep(12.0)  # same settle as run_scenarios.py

        oracle = Oracle(g) if g else None
        if oracle:
            oracle.resolve_textseg()
            oracle.walk_player_chain(log=log)
        hwnd_info = win32util.biggest_window_for_pid(proc.pid)
        vor = VisualOracle(hwnd_info["hwnd"], out / "visual") \
            if hwnd_info else None
        walk = ActorWalk(oracle) if oracle else None
        if walk:
            for _attempt in range(5):
                walk.resolve(log=log)
                if walk.player_actor:
                    break
                time.sleep(2.0)
        pc = resolve_player_component(oracle, walk.player_actor,
                                      log=log) \
            if oracle and walk and walk.player_actor else None
        channels = {
            "pad": server.state, "oracle": oracle, "visual": vor,
            "save": lambda: __import__("save_oracle").newest_progress(runtime),
            "lotuskit": None, "walk": walk, "pc": pc, "out": out,
        }
        runner = ScenarioRunner(channels, log=log,
                                allow_unverified=bool(
                                    spec.get("allow_unverified")))
        manifest["hwnd"] = hwnd_info["hwnd"] if hwnd_info else None

        # readiness gate: gdb is authoritative when the stub is enabled.
        # The player actor resolving through the memory oracle is decisive
        # proof of gameplay; the visual oracle is the fallback for stub-off
        # runs and a diagnostic otherwise.
        gdb_confirmed = bool(walk and walk.player_actor)
        vor_state = None
        if vor and not gdb_confirmed:
            deadline = time.time() + 60
            vstate = vor.state()
            while vstate != "gameplay" and time.time() < deadline:
                time.sleep(1.0)
                vstate = vor.state()
            vor_state = vstate
            log(f"visual gate: state={vstate}")
        manifest["gdb_confirmed"] = gdb_confirmed
        manifest["visual_state"] = vor_state
        if use_stub and not gdb_confirmed:
            set_stage("failed",
                      error="gdb oracle never resolved player actor")
            teardown("failed")
            return 1
        if not use_stub and vor_state != "gameplay":
            set_stage("failed",
                      error=f"visual oracle never reached gameplay ({vor_state})")
            teardown("failed")
            return 1
        set_stage("ready", pid=proc.pid)
        event("ready")

        # ---------------- command loop ----------------
        cmd_dir = rd / "cmd"
        cmd_dir.mkdir(exist_ok=True)
        while True:
            if proc.poll() is not None:
                set_stage("failed", error=f"eden exited rc={proc.returncode}")
                teardown("failed")
                return 1
            # external-input floor: SUSTAINED real input while Eden is
            # foreground => yield control. GetAsyncKeyState is GLOBAL:
            # it fires for keys pressed in ANY app, and input can only
            # reach the game when Eden is foreground — so a single
            # keypress or a quick look must NOT interrupt the run.
            # Require the watched input to persist across several
            # polls (~2s) before handing off; brief touches are ignored.
            # Full collaborative modes are Phase 7/8 scope.
            now = time.time()
            if (not handed_off and channels.get("pad") is not None
                    and now - last_input_check > 0.25):
                last_input_check = now
                try:
                    u32 = ctypes.windll.user32.GetAsyncKeyState
                    down = any(u32(vk) & 0x8000 for vk in WATCH_VKS)
                    if down:
                        fg = win32util.foreground_window()
                        down = fg["pid"] == proc.pid
                    input_streak = input_streak + 1 if down else 0
                    if input_streak >= 8:
                        handed_off = True
                        enf.yield_control()
                        event("input_handoff", reason="external_input")
                        log("sustained external input; enforcement yielded")
                        st = read_state(spec["run_id"]) or {}
                        st["handed_off"] = True
                        _write_json(rd / "state.json", st)
                except Exception:
                    pass
            pending = sorted(cmd_dir.glob("*.json"))
            pending = [p for p in pending
                       if not p.name.endswith(".result.json")
                       and not (cmd_dir / f"{p.stem}.result.json").is_file()]
            if not pending:
                time.sleep(0.2)
                continue
            req_path = pending[0]
            try:
                req = json.loads(req_path.read_text(encoding="utf-8"))
            except Exception as e:
                req = {"cmd": "_bad", "error": str(e)}
            name = req_path.stem
            res = {"ok": True, "data": {}, "ts": utcnow()}
            c = req.get("cmd")
            a = req.get("args") or {}
            try:
                if c == "ping":
                    res["data"] = {"stage": "ready", "uptime_s":
                                   round(time.time() - enf._t0, 1)}
                elif c == "status":
                    res["data"] = {"stage": "ready",
                                   "handed_off": handed_off,
                                   "enforcer": {k: v for k, v in
                                                enf.summary().items()
                                                if k != "eden_fg_events"},
                                   "priority": manifest.get("priority")}
                elif c == "capture":
                    nm = a.get("name") or f"cap_{int(time.time())}"
                    outp = rd / "captures" / f"{nm}.png"
                    hwnd = manifest.get("hwnd")
                    r = win32util.capture_window_printwindow(hwnd, outp) \
                        if hwnd else None
                    if not r:
                        r = win32util.capture_window_screen(
                            hwnd, outp) if hwnd else None
                    res["data"] = {"file": str(outp), "capture": r}
                elif c == "mem_read":
                    addr = int(str(a["addr"]), 0)
                    size = min(int(a.get("size", 64)), 4096)
                    mem = oracle.read(addr, size)
                    res["data"] = {"addr": addr, "size": size,
                                   "hex": mem.hex() if mem else None}
                elif c == "input":
                    action = a.get("action")
                    btn = a.get("button")
                    if btn not in VALID_BUTTONS:
                        raise ValueError(f"bad button {btn!r}")
                    if action == "tap":
                        server.state.tap(btn, hold_s=float(a.get("hold_s", 0.08)))
                    elif action == "press":
                        server.state.press(btn)
                    elif action == "release":
                        server.state.release(btn)
                    else:
                        raise ValueError(f"bad action {action!r}")
                    res["data"] = {"action": action, "button": btn}
                elif c == "stick":
                    server.state.set_stick(a.get("which", "l"),
                                           int(a.get("x", 128)),
                                           int(a.get("y", 128)))
                    res["data"] = {"which": a.get("which", "l")}
                elif c == "scenario":
                    sp = Path(a["path"])
                    sc = load_scenario(sp)
                    sres = runner.run(sc)
                    sdir = rd / "scenarios"
                    sdir.mkdir(exist_ok=True)
                    (sdir / f"{sp.stem}.json").write_text(json.dumps(
                        {"name": sres.name, "ok": sres.ok,
                         "checks": sres.checks, "error": sres.error},
                        indent=2), encoding="utf-8")
                    res["ok"] = bool(sres.ok)
                    res["data"] = {"name": sres.name, "ok": sres.ok,
                                   "summary": sres.summary()}
                elif c == "yield":
                    handed_off = True
                    enf.yield_control()
                    res["data"] = {"handed_off": True}
                elif c == "resume":
                    handed_off = False
                    input_streak = 0
                    enf.resume_control()
                    res["data"] = {"handed_off": False}
                elif c == "stop":
                    res["data"] = {"stopping": True}
                    _write_json(rd / "cmd" / f"{name}.result.json", res)
                    teardown("done")
                    return 0
                else:
                    res = {"ok": False, "error": f"unknown cmd {c!r}",
                           "ts": utcnow()}
            except Exception as e:
                res = {"ok": False, "error": str(e), "ts": utcnow()}
            _write_json(rd / "cmd" / f"{name}.result.json", res)
            try:
                req_path.unlink()  # consume: never re-execute a request
            except OSError:
                pass
            event("cmd", cmd=c, ok=res.get("ok"))
    except Exception as e:
        import traceback
        log("FATAL: " + traceback.format_exc())
        set_stage("failed", error=str(e))
        teardown("failed")
        return 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="edenctl")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("doctor"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("launch")
    p.add_argument("--mode", choices=["visual", "logic"], default="visual")
    p.add_argument("--boot-timeout", type=float, default=240.0)
    p.add_argument("--no-gdbstub", action="store_true",
                   help="boot without the GDB stub (visual-only diagnostics)")
    sub.add_parser("list")
    p = sub.add_parser("status"); p.add_argument("run_id", nargs="?")
    p = sub.add_parser("run")
    p.add_argument("scenarios", nargs="+")
    p.add_argument("--mode", choices=["visual", "logic"], default="visual")
    p.add_argument("--boot-timeout", type=float, default=300.0)
    p.add_argument("--allow-unverified", action="store_true",
                   help="let unverified oracles carry evidence (escape hatch)")
    p.add_argument("--save-fixture", metavar="PROFILE.json",
                   help="build a saveforge fixture into slot_00 before boot")
    p.add_argument("--no-gdbstub", action="store_true",
                   help="boot without the GDB stub (visual-only diagnostics)")
    for name in ("capture", "mem", "input", "scenario", "yield", "resume",
                 "stop", "logs"):
        p = sub.add_parser(name)
        p.add_argument("run_id")
        if name == "capture":
            p.add_argument("name", nargs="?")
        elif name == "mem":
            p.add_argument("op", choices=["read"])
            p.add_argument("addr")
            p.add_argument("size", type=lambda s: int(s, 0))
        elif name == "input":
            p.add_argument("action", choices=["tap", "press", "release"])
            p.add_argument("button")
            p.add_argument("--hold", type=float, default=0.08)
        elif name == "scenario":
            p.add_argument("path")
        elif name == "logs":
            p.add_argument("n", type=int, nargs="?", default=40)
    sub.add_parser("clean")
    sub.add_parser("_worker").add_argument("run_dir")

    # manual dispatch for commands with custom arg shapes
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "list":
        runs = list_runs()
        print(json.dumps({"runs": [
            {"run_id": r["run_id"], "stage": r.get("stage"),
             "pid": r.get("pid"), "created": r.get("created")}
            for r in runs]}, indent=2))
        return 0
    args = ap.parse_args(argv)

    if args.cmd == "doctor":
        return cmd_doctor(args.json)
    if args.cmd == "launch":
        return cmd_launch(args)
    if args.cmd == "run":
        return cmd_run(args)
    if args.cmd == "status":
        return cmd_status(args)
    if args.cmd == "logs":
        return cmd_logs(args)
    if args.cmd == "clean":
        return cmd_clean(args)
    if args.cmd == "_worker":
        return _worker(args.run_dir)

    # live commands -> command file
    if args.cmd == "capture":
        r = send_cmd(args.run_id, "capture", name=args.name or "")
    elif args.cmd == "mem":
        r = send_cmd(args.run_id, "mem_read", addr=args.addr, size=args.size)
    elif args.cmd == "input":
        r = send_cmd(args.run_id, "input", action=args.action,
                     button=args.button, hold_s=args.hold)
    elif args.cmd == "scenario":
        r = send_cmd(args.run_id, "scenario", timeout=600,
                     path=str(Path(args.path).resolve()))
    elif args.cmd in ("yield", "resume"):
        r = send_cmd(args.run_id, args.cmd)
    elif args.cmd == "stop":
        r = send_cmd(args.run_id, "stop", timeout=120)
    else:
        return 2
    print(json.dumps(r, indent=2))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
