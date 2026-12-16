#!/usr/bin/env python3
"""
Isolated Eden/TOTK boot benchmark.

Creates a portable runtime in %LOCALAPPDATA%/eden-ai-env/runtime (eden.exe +
user/), seeded from the user's real installation, launches TOTK and measures
log milestones without modifying Eden's normal configuration or data.

No external dependencies are required. See tutorial.md / tutorial_es.md.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

TITLE_ID = "0100F2C0115B6000"
SCRIPT_DIR = Path(__file__).resolve().parent
try:
    from rtroot import runtime_root as _rt_root
    DEFAULT_RUNTIME = _rt_root()
except ImportError:
    DEFAULT_RUNTIME = SCRIPT_DIR / "runtime"
DEFAULT_RESULTS = SCRIPT_DIR / "results"
DEFAULT_LOCAL_CONFIG = SCRIPT_DIR / "local.json"

# Milestones visible in eden_log.txt. The main endpoint is save_open: in TOTK
# it occurs when game initialization reaches save/title access, after renderer,
# LayeredFS, NVDRV and audio. It is consistent and does not depend on human input.
EVENT_PATTERNS = {
    "game_load": "core.cpp:339:Load: Loading",
    "boot_game": "BootGame: Booting game:",
    "pipeline_resources": "LoadDiskResources: Total Pipeline Count",
    "romfs_patch": "PatchRomFS: Patching RomFS for title_id",
    "layeredfs": "ApplyLayeredFS",
    "nvdrv_init": "nvdrv_interface.cpp:158:Initialize",
    "audio0": "ADSP_RenderStream-0",
    "audio1": "ADSP_RenderStream-1",
    "save_open": "OpenSaveDataFileSystem",
    "cache_storage": "CreateCacheStorage",
}
ENDPOINT = "save_open"


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def as_bool(value: bool) -> str:
    return "true" if value else "false"


def set_ini_key(text: str, section: str, key: str, value: str) -> str:
    """Set key=value inside [section] without reordering the complete INI."""
    lines = text.splitlines()
    section_header = f"[{section}]"
    try:
        start = lines.index(section_header)
    except ValueError:
        if lines and lines[-1] != "":
            lines.append("")
        lines.extend([section_header, f"{key}={value}"])
        return "\n".join(lines) + "\n"

    end = len(lines)
    for i in range(start + 1, len(lines)):
        if lines[i].startswith("[") and lines[i].endswith("]"):
            end = i
            break

    prefix = f"{key}="
    for i in range(start + 1, end):
        if lines[i].startswith(prefix):
            lines[i] = prefix + value
            return "\n".join(lines) + "\n"

    insert_at = end
    while insert_at > start + 1 and lines[insert_at - 1] == "":
        insert_at -= 1
    lines.insert(insert_at, prefix + value)
    return "\n".join(lines) + "\n"


def force_setting(text: str, section: str, key: str, value: str, use_global: bool | None = None) -> str:
    """Force a Qt setting: default=false so the written value actually applies."""
    text = set_ini_key(text, section, key, value)
    text = set_ini_key(text, section, key + r"\default", "false")
    if use_global is not None:
        text = set_ini_key(text, section, key + r"\use_global", as_bool(use_global))
    return text


def apply_noise_reduction(text: str) -> str:
    """Normalize external noise in baseline and optimized profiles.

    The Qt frontend auto-updater is not part of game boot; in the portable
    runtime eden-updater.exe does not exist and it can block measurement with
    dialogs/network access. Disable it in both profiles to compare TOTK boot
    only.
    """
    return force_setting(text, "UI", "check_for_updates", "false")


def apply_optimized_settings(text: str, per_game: bool, fast: bool = False) -> str:
    """Test profile: remove expensive debug work, lower resolution, keep caches.

    CPU/GPU accuracy and memory layout are untouched: compatibility wins.
    Resolution 1 is 0.5x in current Eden (0=0.25x, 1=0.5x, 3=1x), sufficient
    for AI tests without degrading capture legibility too much.
    """
    renderer_settings = [
        ("resolution_setup", "1"),
        ("use_asynchronous_shaders", "true"),
        ("use_disk_shader_cache", "true"),
        ("use_vulkan_driver_pipeline_cache", "true"),
        ("use_asynchronous_gpu_emulation", "true"),
        ("post_shader_enabled", "false"),
        ("debug", "false"),
    ]
    debugging_settings = [
        ("use_debug_asserts", "false"),
        ("gpu_logging_enabled", "false"),
        ("gpu_log_vulkan_calls", "false"),
        ("gpu_log_memory_tracking", "false"),
        ("gpu_log_driver_debug", "false"),
        ("gpu_log_shader_dumps", "false"),
    ]

    for key, value in renderer_settings:
        text = force_setting(text, "Renderer", key, value, use_global=False if per_game else None)
    for key, value in debugging_settings:
        text = force_setting(text, "Debugging", key, value, use_global=False if per_game else None)

    # Info keeps the milestones used by the benchmark; Trace only adds noise and cost.
    text = force_setting(text, "Miscellaneous", "log_filter", "*:Info", use_global=False if per_game else None)

    if fast:
        # Experimental: faster boot/development, but changes game execution time.
        # It is not the safe default profile.
        text = force_setting(text, "Core", "use_speed_limit", "false", use_global=False if per_game else None)

    return text


def copy_if_stale(src: Path, dst: Path) -> None:
    if not dst.exists() or dst.stat().st_size != src.stat().st_size or int(dst.stat().st_mtime) != int(src.stat().st_mtime):
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def reset_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def copy_tree_if_exists(src: Path, dst: Path) -> None:
    if src.exists():
        shutil.copytree(src, dst, dirs_exist_ok=True)


def prepare_runtime(eden_exe: Path, eden_home: Path, runtime: Path, profile: str, clean_load: bool = False, refresh_state: bool = False, reset_state: bool = False, keep_cache: bool = False, disable_driver_pipeline_cache: bool = False, gpu_unswizzle: bool = False) -> None:
    """Recreate only the volatile parts of the portable runtime.

    nand/sdmc are cloned once into runtime/state-template and from there into
    the isolated runtime. By default that state persists between runs (avoiding
    antivirus rescans and artificial I/O accumulation); --reset-state forces a
    clean copy for tests that need an exact starting point.
    """
    user = runtime / "user"
    template = runtime / "state-template"
    runtime.mkdir(parents=True, exist_ok=True)
    user.mkdir(parents=True, exist_ok=True)

    copy_if_stale(eden_exe, runtime / "eden.exe")

    if refresh_state and template.exists():
        shutil.rmtree(template)
    for dirname in ("nand", "sdmc"):
        src = eden_home / dirname
        dst = template / dirname
        if not dst.exists() and src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src, dst)

    # Config/log are always reset. nand/sdmc are reseeded only if missing or if
    # the caller passes --reset-state. Caches may be kept to measure a profile's
    # real steady state; by default they are reseeded so baseline and optimized
    # start from the same snapshot.
    volatile_dirs = ["config", "log"]
    if reset_state:
        volatile_dirs.extend(["nand", "sdmc"])
    if not keep_cache:
        volatile_dirs.extend(["cache", "shader"])
    for dirname in volatile_dirs:
        reset_dir(user / dirname)

    for dirname in ("nand", "sdmc"):
        src = template / dirname
        dst = user / dirname
        # reset_state leaves an empty dir behind via reset_dir; reseed it
        # from the template instead of skipping because dst exists.
        needs_seed = not dst.exists() or (reset_state and not any(dst.iterdir()))
        if src.exists() and needs_seed:
            shutil.copytree(src, dst, dirs_exist_ok=True)

    # Seed caches from the real installation only if they were reset or the
    # runtime has no cache of its own. Never write back to the real profile.
    if not (user / "cache").exists():
        reset_dir(user / "cache")
    if not (user / "shader").exists():
        reset_dir(user / "shader")
    if not keep_cache or not any((user / "cache").iterdir()):
        copy_tree_if_exists(eden_home / "cache", user / "cache")
    if not keep_cache or not any((user / "shader").iterdir()):
        copy_tree_if_exists(eden_home / "shader", user / "shader")

    # Keys: required for boot. They remain only in the gitignored runtime/.
    keys_src = eden_home / "keys"
    keys_dst = user / "keys"
    keys_dst.mkdir(parents=True, exist_ok=True)
    if keys_src.exists():
        for item in keys_src.iterdir():
            if item.is_file():
                shutil.copy2(item, keys_dst / item.name)

    # Copy global config plus per-game override. Then nand, sdmc and tas are
    # rewritten to the isolated runtime; load/dump remain external reads.
    config_src = eden_home / "config" / "qt-config.ini"
    if not config_src.exists():
        raise FileNotFoundError(f"No existe config global de Eden: {config_src}")
    config_dst = user / "config" / "qt-config.ini"
    shutil.copy2(config_src, config_dst)

    custom_src = eden_home / "config" / "custom" / f"{TITLE_ID}.ini"
    custom_dst = user / "config" / "custom" / f"{TITLE_ID}.ini"
    custom_dst.parent.mkdir(parents=True, exist_ok=True)
    has_custom = custom_src.exists()
    if has_custom:
        shutil.copy2(custom_src, custom_dst)

    config_text = apply_noise_reduction(config_dst.read_text(encoding="utf-8", errors="replace"))
    for key, path in (
        ("nand_directory", user / "nand"),
        ("sdmc_directory", user / "sdmc"),
        ("tas_directory", user / "tas"),
    ):
        config_text = force_setting(config_text, "Data%20Storage", key, str(path.resolve()).replace("\\", "/"))
    if clean_load:
        # Diagnostic/future controlled tests: do not load the real TKMM merge.
        # This is NOT the user baseline; it only isolates the cost of mods.
        test_load = (user / "load").resolve()
        test_load.mkdir(parents=True, exist_ok=True)
        config_text = force_setting(config_text, "Data%20Storage", "load_directory", str(test_load).replace("\\", "/"))
    config_dst.write_text(config_text, encoding="utf-8", newline="\n")

    if profile in ("optimized", "fast"):
        fast = profile == "fast"
        config_dst.write_text(apply_optimized_settings(config_dst.read_text(encoding="utf-8", errors="replace"), per_game=False, fast=fast), encoding="utf-8", newline="\n")
        if has_custom:
            custom_dst.write_text(apply_optimized_settings(custom_dst.read_text(encoding="utf-8", errors="replace"), per_game=True, fast=fast), encoding="utf-8", newline="\n")

    if disable_driver_pipeline_cache:
        config_text = force_setting(config_dst.read_text(encoding="utf-8", errors="replace"), "Renderer", "use_vulkan_driver_pipeline_cache", "false")
        config_dst.write_text(config_text, encoding="utf-8", newline="\n")
        if has_custom:
            custom_text = force_setting(custom_dst.read_text(encoding="utf-8", errors="replace"), "Renderer", "use_vulkan_driver_pipeline_cache", "false", use_global=False)
            custom_dst.write_text(custom_text, encoding="utf-8", newline="\n")

    if gpu_unswizzle:
        config_text = force_setting(config_dst.read_text(encoding="utf-8", errors="replace"), "Renderer", "gpu_unswizzle_enabled", "true")
        config_dst.write_text(config_text, encoding="utf-8", newline="\n")
        if has_custom:
            custom_text = force_setting(custom_dst.read_text(encoding="utf-8", errors="replace"), "Renderer", "gpu_unswizzle_enabled", "true", use_global=False)
            custom_dst.write_text(custom_text, encoding="utf-8", newline="\n")


def eden_processes() -> list[str]:
    proc = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq eden.exe", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        errors="replace",
    )
    rows = []
    for line in proc.stdout.splitlines():
        if line.lower().startswith('"eden.exe"'):
            rows.append(line)
    return rows


def wait_no_eden(timeout_s: float = 10.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if not eden_processes():
            return
        time.sleep(0.25)
    raise RuntimeError("eden.exe processes are still alive; refusing to continue to avoid interference")


def kill_process_tree(pid: int) -> None:
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    deadline = time.time() + 8
    while time.time() < deadline:
        rows = [r for r in eden_processes() if f'"{pid}"' in r or f", {pid}," in r]
        if not rows:
            return
        time.sleep(0.2)


def parse_emu_time(line: str) -> float | None:
    m = re.match(r"^\[\s*([0-9]+(?:\.[0-9]+)?)\]", line)
    return float(m.group(1)) if m else None


def analyze_log(path: Path) -> dict:
    if not path.exists():
        return {"exists": False}
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    settings = {}
    for line in lines:
        m = re.search(r"LogSettings: (?:MC|MM|M-|-C|--)?\s*([A-Za-z0-9_.]+):\s*(.*)$", line)
        if m:
            settings[m.group(1)] = m.group(2).strip()
    return {
        "exists": True,
        "lines": len(lines),
        "exceptions": text.count("ExceptionRaised"),
        "unmapped": text.count("Unmapped"),
        "fatal": text.count("<Fatal>"),
        "settings": settings,
    }


def run_once(args: argparse.Namespace, run_index: int) -> dict:
    runtime = Path(args.runtime).resolve()
    results = Path(args.results).resolve()
    eden_exe = Path(args.eden_exe)
    eden_home = Path(args.eden_home)
    game = Path(args.game)

    if eden_processes():
        raise RuntimeError("An eden.exe process is already open. Close it before benchmarking so the wrong session is not killed.")

    prepare_runtime(
        eden_exe,
        eden_home,
        runtime,
        args.profile,
        clean_load=args.clean_load,
        refresh_state=args.refresh_state,
        reset_state=args.reset_state or args.refresh_state,
        keep_cache=args.keep_cache,
        disable_driver_pipeline_cache=args.disable_driver_pipeline_cache,
        gpu_unswizzle=args.gpu_unswizzle,
    )

    user_log = runtime / "user" / "log" / "eden_log.txt"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_log = results / "logs" / f"{stamp}-{args.profile}-run{run_index}.log"
    raw_log.parent.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)

    DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    started = time.perf_counter()
    if not (runtime / "user").is_dir():
        raise RuntimeError(f"portable user/ does not exist in {runtime}; aborted (avoids contaminating %APPDATA%)")
    proc = subprocess.Popen(
        [str(runtime / "eden.exe"), "-g", str(game)],
        cwd=str(runtime),
        creationflags=DETACHED,
        close_fds=True,
    )

    events: dict[str, dict] = {}
    endpoint_name = args.endpoint
    endpoint_wall_s = None
    error = None
    deadline = started + args.timeout
    try:
        while time.perf_counter() < deadline:
            if user_log.exists():
                try:
                    lines = user_log.read_text(encoding="utf-8", errors="replace").splitlines()
                except OSError:
                    lines = []
                for line in lines:
                    emu_t = parse_emu_time(line)
                    for name, needle in EVENT_PATTERNS.items():
                        if name not in events and needle in line:
                            events[name] = {
                                "emu_s": emu_t,
                                "wall_detect_s": round(time.perf_counter() - started, 3),
                                "line": line[:300],
                            }
                if endpoint_name in events and endpoint_wall_s is None:
                    endpoint_wall_s = time.perf_counter() - started
                    break
            if proc.poll() is not None and endpoint_name not in events:
                error = f"Eden exited before the endpoint (exit={proc.returncode})"
                break
            time.sleep(args.poll_interval)

        if endpoint_name not in events and error is None:
            error = f"Timeout of {args.timeout}s waiting for {endpoint_name}"

        if endpoint_name in events:
            time.sleep(args.settle)
    finally:
        if proc.poll() is None:
            kill_process_tree(proc.pid)
        wait_no_eden(timeout_s=8)

    # Copy the local raw log (gitignored) for auditing.
    if user_log.exists():
        try:
            shutil.copy2(user_log, raw_log)
        except OSError:
            pass

    # flush_line=false can hide lines during live tailing and flush them only
    # when Eden closes. Always reparse the final log before deciding.
    final_log = raw_log if raw_log.exists() else user_log
    if final_log.exists():
        for line in final_log.read_text(encoding="utf-8", errors="replace").splitlines():
            emu_t = parse_emu_time(line)
            for name, needle in EVENT_PATTERNS.items():
                if name not in events and needle in line:
                    events[name] = {"emu_s": emu_t, "wall_detect_s": None, "line": line[:300]}
        if endpoint_name in events:
            error = None

    loginfo = analyze_log(final_log)
    endpoint_emu_s = events.get(endpoint_name, {}).get("emu_s")
    record = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "profile": args.profile,
        "clean_load": bool(args.clean_load),
        "state_isolated": True,
        "reset_state": bool(args.reset_state or args.refresh_state),
        "keep_cache": bool(args.keep_cache),
        "driver_pipeline_cache_disabled": bool(args.disable_driver_pipeline_cache),
        "gpu_unswizzle": bool(args.gpu_unswizzle),
        "run_index": run_index,
        "success": endpoint_emu_s is not None and not error,
        "endpoint": endpoint_name,
        "endpoint_emu_s": endpoint_emu_s,
        "endpoint_wall_detect_s": round(endpoint_wall_s, 3) if endpoint_wall_s else None,
        "events": events,
        "error": error,
        "log": loginfo,
        "raw_log": str(raw_log) if raw_log.exists() else None,
    }

    results_file = results / "boot_results.jsonl"
    with results_file.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    context_file = results / "boot_context.json"
    if not context_file.exists():
        context = {
            "timestamp_utc": record["timestamp_utc"],
            "runtime": str(runtime),
            "results": str(results),
            "profile": args.profile,
            "runs": int(getattr(args, "runs", 1)),
            "endpoint": args.endpoint,
            "clean_load": bool(args.clean_load),
            "refresh_state": bool(args.refresh_state),
            "reset_state": bool(args.reset_state),
            "keep_cache": bool(args.keep_cache),
            "disable_driver_pipeline_cache": bool(args.disable_driver_pipeline_cache),
            "gpu_unswizzle": bool(args.gpu_unswizzle),
            "timeout": float(args.timeout),
            "settle": float(args.settle),
            "poll_interval": float(args.poll_interval),
        }
        context_file.write_text(json.dumps(context, indent=2, ensure_ascii=False), encoding="utf-8")
    return record


def print_record(record: dict) -> None:
    state = "PASS" if record["success"] else "FAIL"
    endpoint = record.get("endpoint_emu_s")
    endpoint_text = f"{endpoint:.2f}s" if isinstance(endpoint, (int, float)) else "no endpoint"
    print(f"[{state}] {record['profile']} run{record['run_index']}: boot={endpoint_text}", end="")
    if record.get("error"):
        print(f" error={record['error']}", end="")
    loginfo = record.get("log") or {}
    print(
        " exceptions={} unmapped={} lines={}".format(
            loginfo.get("exceptions", "?"), loginfo.get("unmapped", "?"), loginfo.get("lines", "?")
        )
    )
    for name in ("boot_game", "pipeline_resources", "layeredfs", "nvdrv_init", record.get("endpoint", ENDPOINT)):
        ev = (record.get("events") or {}).get(name)
        if ev and isinstance(ev.get("emu_s"), (int, float)):
            print(f"  {name:20s} {ev['emu_s']:7.2f}s")


def print_summary(records: list[dict]) -> None:
    successful = [r for r in records if r.get("success") and isinstance(r.get("endpoint_emu_s"), (int, float))]
    if not successful:
        print("No successful runs to summarize")
        return
    values = [float(r["endpoint_emu_s"]) for r in successful]
    print(
        "Summary {}: n={} mean={:.2f}s min={:.2f}s max={:.2f}s".format(
            successful[0]["profile"], len(values), sum(values) / len(values), min(values), max(values)
        )
    )


def summarize_results_file(path: Path) -> int:
    if not path.exists():
        print(f"Missing file: {path}", file=sys.stderr)
        return 2
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    groups: dict[tuple, list[dict]] = {}
    for r in records:
        loginfo = r.get("log") or {}
        raw_log = r.get("raw_log")
        if raw_log and Path(raw_log).exists():
            # Re-analyze with the current parser: early records may have been
            # saved before the M-/-C log-prefix parsing fix.
            loginfo = analyze_log(Path(raw_log))
        resolution = ((loginfo.get("settings") or {}).get("Renderer.resolution_setup", "?"))
        key = (r.get("profile"), bool(r.get("clean_load")), r.get("endpoint"), resolution, bool(r.get("reset_state")), bool(r.get("keep_cache")), bool(r.get("driver_pipeline_cache_disabled")), bool(r.get("gpu_unswizzle")))
        groups.setdefault(key, []).append(r)
    for key in sorted(groups, key=lambda x: tuple(str(v) for v in x)):
        rows = groups[key]
        good = [float(r["endpoint_emu_s"]) for r in rows if r.get("success") and isinstance(r.get("endpoint_emu_s"), (int, float))]
        profile, clean, endpoint, resolution, reset_state, keep_cache, no_driver_cache, unswizzle = key
        label = f"{profile} clean_load={clean} endpoint={endpoint} res={resolution} reset_state={reset_state} keep_cache={keep_cache} no_driver_cache={no_driver_cache} unswizzle={unswizzle}"
        if good:
            print(f"{label}: ok={len(good)}/{len(rows)} mean={sum(good)/len(good):.2f}s min={min(good):.2f}s max={max(good):.2f}s")
        else:
            print(f"{label}: ok=0/{len(rows)} no endpoint")
    return 0


def main() -> int:
    local = load_json(DEFAULT_LOCAL_CONFIG)
    parser = argparse.ArgumentParser(description="Isolated Eden/TOTK boot benchmark")
    parser.add_argument("--eden-exe", default=local.get("eden_exe"), help="Path to the real eden.exe")
    parser.add_argument("--game", default=local.get("game"), help="Path to the TOTK XCI/NSP")
    parser.add_argument("--eden-home", default=local.get("eden_home", str(Path.home() / "AppData" / "Roaming" / "eden")), help="Eden roaming folder")
    parser.add_argument("--runtime", default=str(DEFAULT_RUNTIME), help="Generated portable runtime")
    parser.add_argument("--results", default=str(DEFAULT_RESULTS), help="Local results/logs")
    parser.add_argument("--profile", choices=["baseline", "optimized", "fast"], default="baseline")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=150.0)
    parser.add_argument("--endpoint", choices=list(EVENT_PATTERNS), default=ENDPOINT, help="Log milestone used as end of boot (default: save_open)")
    parser.add_argument("--settle", type=float, default=2.0, help="Wait after endpoint before closing")
    parser.add_argument("--poll-interval", type=float, default=0.25)
    parser.add_argument("--clean-load", action="store_true", help="Use an empty runtime load/ instead of the real TKMM merge (diagnostic/controlled tests)")
    parser.add_argument("--refresh-state", action="store_true", help="Reclone real nand/sdmc into the template before the run")
    parser.add_argument("--reset-state", action="store_true", help="Restore runtime nand/sdmc from the template before the run")
    parser.add_argument("--keep-cache", action="store_true", help="Keep the runtime shader cache between runs (steady state)")
    parser.add_argument("--disable-driver-pipeline-cache", action="store_true", help="Experimental: disable use_vulkan_driver_pipeline_cache")
    parser.add_argument("--gpu-unswizzle", action="store_true", help="Experimental: enable GPU BCn texture decode/unswizzle")
    parser.add_argument("--summarize", action="store_true", help="Only group existing results; do not launch Eden")
    args = parser.parse_args()

    if args.summarize:
        return summarize_results_file(Path(args.results).resolve() / "boot_results.jsonl")

    missing = [name for name in ("eden_exe", "game", "eden_home") if not getattr(args, name, None)]
    if missing:
        print(f"Missing parameters {missing}; create local.json or use --eden-exe/--game/--eden-home", file=sys.stderr)
        return 2
    for label, value in [("eden_exe", args.eden_exe), ("game", args.game), ("eden_home", args.eden_home)]:
        if not Path(value).exists():
            print(f"Missing {label}: {value}", file=sys.stderr)
            return 2

    records = []
    try:
        for i in range(1, args.runs + 1):
            record = run_once(args, i)
            records.append(record)
            print_record(record)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print_summary(records)
    return 0 if all(r.get("success") for r in records) else 1


if __name__ == "__main__":
    sys.exit(main())
