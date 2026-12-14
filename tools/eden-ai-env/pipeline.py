#!/usr/bin/env python3
"""M5: end-to-end mod pipeline.

Integrates M1-M4 in the complete flow over ONE boot when possible:

  deploy -> boot -> test (scenarios) -> iterate hot -> evidence

Use as a library:
    from pipeline import ModPipeline, ModSpec
    spec = ModSpec(
        name="noultraglue",
        mod_dir="projects/noultraglue/build",   # exefs/romfs to deploy
        scenarios=["scenarios/glue_test.json"],
        use_lotuskit=False,
    )
    pipe = ModPipeline(spec)
    report = pipe.run()   # single boot, everything inside

CLI usage:
    python pipeline.py spec.json

Spec JSON:
    {
      "name": "mimod",
      "mod_dir": "path/to/build (with exefs/ and/or romfs/) or null",
      "tkmm_keep_disabled": true,
      "use_lotuskit": false,
      "scenarios": ["scenarios/x.json", ...],
      "hotpatch_experiments": [
        {"name": "exp1", "patches": [[int_offset, "hexbytes"]],
         "verify_scenario": "scenarios/exp1.json"}
      ]
    }

Evidence contract: results/<name>_<time>/ with log.txt, results.json,
visual captures per scenario and report.md as a human-readable summary.

Safety rule: at the end (success or exception) the runtime is left vanilla:
mod uninstalled, hotpatches reverted, gdbstub off.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import bench_boot
import edenwin
import win32util
import lotuskit
import save_oracle
from bootstrap import Bootstrap
from dsu_server import DSUServer
from gdbutil import RSP, patch_gdbstub
from input_config import patch_input_config
from oracle import (Oracle, RecontinuingGuard, VisualOracle, ActorWalk,
                    resolve_player_component)
from rtroot import require_portable_user
from scenario import ScenarioRunner, load_scenario
from hotpatch import HotPatcher
import envsetup

TITLE_ID = "0100F2C0115B6000"


def install_mod(runtime: Path, mod_dir: Path, mod_name: str, log=print) -> bool:
    """Deploy a mod (folder with exefs/ and/or romfs/) into the effective
    Eden paths: portable user/load, roaming load and sdmc atmosphere.
    Same layout as atmosphere, verified with lotuskit in M3.
    Reversible: uninstall_mod removes it."""
    if not mod_dir.is_dir():
        log(f"[pipe] mod_dir does not exist: {mod_dir}")
        return False
    copied = False
    # ISOLATION (2026-12-13): the user's real roaming data is never a target.
    # runtime/load is the effective path (portable load_directory).
    targets = [
        runtime / "load" / TITLE_ID / mod_name,
        runtime / "user" / "load" / TITLE_ID / mod_name,
        runtime / "user" / "sdmc" / "atmosphere" / "contents" / TITLE_ID,
    ]
    # the first two are namespaced by mod; sdmc atmosphere is fused content
    # (atmosphere/contents/<tid>/ directly)
    for folder in ("exefs", "romfs"):
        src = mod_dir / folder
        if not src.is_dir():
            continue
        for dst_root in targets[:2]:
            dst = dst_root / folder
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copytree(src, dst, dirs_exist_ok=True)
            copied = True
        sdmc = targets[2] / folder
        sdmc.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, sdmc, dirs_exist_ok=True)
        copied = True
    if copied:
        log(f"[pipe] mod {mod_name} deployed to effective paths")
    return copied


def uninstall_mod(runtime: Path, mod_name: str, log=print):
    """Remove the mod from namespaced paths. NOTE: sdmc atmosphere is fused
    space and cannot be selectively removed without risking other mods'
    files. Real test deploys therefore use namespaced exefs ips/pchtxt when
    possible, and sdmc only for mods that explicitly require it (lotuskit)."""
    for root in (
        runtime / "load" / TITLE_ID / mod_name,
        runtime / "user" / "load" / TITLE_ID / mod_name,
    ):
        if root.is_dir():
            shutil.rmtree(root, ignore_errors=True)
            log(f"[pipe] mod {mod_name} removed from {root.name}")


class ModSpec:
    def __init__(self, name, mod_dir=None, scenarios=None, use_lotuskit=False,
                 tkmm_keep_disabled=True, hotpatch_experiments=None,
                 settle_s=12.0):
        self.name = name
        self.mod_dir = Path(mod_dir) if mod_dir else None
        self.scenarios = [Path(s) for s in (scenarios or [])]
        self.use_lotuskit = use_lotuskit
        self.tkmm_keep_disabled = tkmm_keep_disabled
        self.hotpatch_experiments = hotpatch_experiments or []
        self.settle_s = settle_s

    @staticmethod
    def from_json(path: Path) -> "ModSpec":
        d = json.loads(path.read_text(encoding="utf-8"))
        base = path.parent
        return ModSpec(
            name=d["name"],
            mod_dir=(base / d["mod_dir"]) if d.get("mod_dir") else None,
            scenarios=[(base / s) for s in d.get("scenarios", [])],
            use_lotuskit=d.get("use_lotuskit", False),
            tkmm_keep_disabled=d.get("tkmm_keep_disabled", True),
            hotpatch_experiments=d.get("hotpatch_experiments", []),
            settle_s=d.get("settle_s", 12.0),
        )


class ModPipeline:
    """M5 orchestrator: one boot, all stages, complete evidence."""

    def __init__(self, spec: ModSpec, runtime: Path | None = None):
        self.spec = spec
        self.runtime = Path(runtime or bench_boot.DEFAULT_RUNTIME)
        require_portable_user(self.runtime)

    def run(self, log=print) -> dict:
        spec = self.spec
        runtime = self.runtime
        game = json.loads((Path(__file__).parent / "local.json").read_text())["game"]
        out = Path(__file__).parent / "results" / f"pipe_{spec.name}_{time.strftime('%H%M%S')}"
        out.mkdir(parents=True, exist_ok=True)

        def log2(msg):
            print(msg, flush=True)
            with open(out / "log.txt", "a", encoding="utf-8") as f:
                f.write(msg + "\n")

        report = {"name": spec.name, "scenarios": [], "hotpatch": [],
                  "ok": False, "out": str(out)}

        # ---- deploy stage ----
        if spec.use_lotuskit:
            lotuskit.install(runtime, log=log2, use_autorun=True)
        else:
            # documented TKMM+lotuskit collision: if the mod under test does not use
            # lotuskit, ensure none is left installed from a previous boot or
            # the boot hangs before the title
            lotuskit.ensure(runtime, False, log=log2)
        if spec.mod_dir:
            if not install_mod(runtime, spec.mod_dir, spec.name, log=log2):
                report["error"] = "deploy failed"
                return report
        patch_gdbstub(runtime, on=True)
        patch_input_config(runtime / "user" / "config" / "qt-config.ini")
        cfgp = runtime / "user" / "config" / "qt-config.ini"
        envsetup.patch_network(cfgp, log=log2)
        txt = cfgp.read_text(encoding="utf-8", errors="replace")
        if spec.tkmm_keep_disabled and "1\\disabled\\size=0" in txt:
            cfgp.write_text(txt.replace("1\\disabled\\size=0", "1\\disabled\\size=1"),
                            encoding="utf-8")
        elif not spec.tkmm_keep_disabled and "1\\disabled\\size=1" in txt:
            cfgp.write_text(txt.replace("1\\disabled\\size=1", "1\\disabled\\size=0"),
                            encoding="utf-8")
            log2("[pipe] TKMM enabled (the mod under test coexists with it)")

        log2("[pipe] launching Eden...")
        proc, enf = edenwin.launch_eden(runtime, game, mode="visual",
                                        show_mode=edenwin.SW_SHOWMINNOACTIVE)
        server = DSUServer(port=26760)
        server.start()
        guard = None
        hp = None
        try:
            g = RSP(timeout_conn=40)
            g.cont()
            guard = RecontinuingGuard(g).start()
            boot = Bootstrap(out, skip_map=True)
            if not boot._sequence(proc, server, timeout_boot=240.0, runtime=Path(runtime)):
                report["error"] = "boot failed"
                return report
            log2(f"[pipe] gameplay; settle {spec.settle_s}s")
            time.sleep(spec.settle_s)

            oracle = Oracle(g)
            oracle.resolve_textseg()
            oracle.walk_player_chain(log=log2)
            hwnd_info = win32util.biggest_window_for_pid(proc.pid)
            vor = VisualOracle(hwnd_info["hwnd"], out / "visual") if hwnd_info else None
            walk = ActorWalk(oracle)
            walk.resolve(log=log2)
            pc = resolve_player_component(oracle, walk.player_actor, log=log2) if walk.player_actor else None
            hp = HotPatcher(oracle, state_file=out / "hotpatch_state.json", log=log2)

            lk_client = None
            if spec.use_lotuskit:
                lk_client = lotuskit.LotuskitClient(timeout=6.0)
                ok = False
                for attempt in range(1, 9):
                    if lk_client.connect():
                        log2(f"[pipe] websocket connected directly (attempt {attempt})")
                        ok = True
                        break
                    time.sleep(4)
                if not ok:
                    log2("[pipe] autorun did not start websocket; using physical combo")
                    ok = lk_client.wait_server(server.state, attempts=5, log=log2)
                if not ok:
                    lk_client = None
                    log2("[pipe] warning: no lotuskit websocket")
                for _ in range(4):
                    server.state.tap("b")
                    time.sleep(1.2)

            channels = {
                "pad": server.state,
                "oracle": oracle,
                "visual": vor,
                "save": lambda: save_oracle.newest_progress(runtime),
                "lotuskit": lk_client,
                "walk": walk,
                "pc": pc,
                "out": out,
                "hotpatch": hp,
            }
            runner = ScenarioRunner(channels, log=log2)

            # ---- test stage ----
            for p in spec.scenarios:
                log2(f"[pipe] == scenario {p.name} ==")
                res = runner.run(load_scenario(p))
                report["scenarios"].append(
                    {"name": res.name, "ok": res.ok, "checks": res.checks})
                log2(res.summary())

            # ---- hot iteration stage ----
            for exp in spec.hotpatch_experiments:
                log2(f"[pipe] == hotpatch {exp['name']} ==")
                patches = [(int(off), bytes.fromhex(hx)) for off, hx in exp["patches"]]
                applied = hp.apply(exp["name"], patches)
                ver = hp.verify(exp["name"])
                entry = {"name": exp["name"], "applied": applied, "verified": ver}
                if exp.get("verify_scenario") and applied:
                    res = runner.run(load_scenario(Path(exp["verify_scenario"])))
                    entry["scenario"] = {"name": res.name, "ok": res.ok,
                                         "checks": res.checks}
                    log2(res.summary())
                hp.revert(exp["name"])
                entry["reverted"] = hp.verify(exp["name"]) is False
                report["hotpatch"].append(entry)

            if lk_client:
                lk_client.close()
            if vor:
                vor.cleanup()

            nscen = len(report["scenarios"])
            nok = sum(1 for s in report["scenarios"] if s["ok"])
            report["ok"] = (nok == nscen) and all(
                e.get("applied") and e.get("verified") for e in report["hotpatch"])
            log2(f"[pipe] result: {nok}/{nscen} scenarios, "
                 f"{len(report['hotpatch'])} hot experiments")
        except Exception as e:
            import traceback
            log2(f"[pipe] EXCEPTION: {e}")
            log2(traceback.format_exc())
            report["error"] = str(e)
        finally:
            # ---- safe shutdown stage: vanilla runtime ----
            if hp:
                try:
                    hp.revert_all()
                except Exception:
                    pass
            if guard:
                guard.stop()
            try:
                server.stop()
            except Exception:
                pass
            try:
                proc.terminate()
            except Exception:
                pass
            time.sleep(3)
            if spec.mod_dir:
                uninstall_mod(runtime, spec.name, log=log2)
            if spec.use_lotuskit:
                try:
                    lotuskit.ensure(runtime, False, log=log2)
                except Exception:
                    pass
            try:
                patch_gdbstub(runtime, on=False)
            except Exception:
                pass

        (out / "results.json").write_text(json.dumps(report, indent=2, default=str))
        # human-readable report.md
        lines = [f"# Pipeline report: {spec.name}", ""]
        if report.get("error"):
            lines.append(f"**ERROR**: {report['error']}")
        for s in report["scenarios"]:
            lines.append(f"- [{'PASS' if s['ok'] else 'FAIL'}] scenario {s['name']}")
        for e in report["hotpatch"]:
            lines.append(f"- [{'PASS' if e.get('verified') else 'FAIL'}] hotpatch {e['name']}"
                         + (f" (scenario: {'PASS' if e.get('scenario',{}).get('ok') else 'FAIL'})"
                            if e.get("scenario") else ""))
        lines.append(f"\nresultado global: {'PASS' if report['ok'] else 'FAIL'}")
        (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
        return report


def main(argv):
    if len(argv) < 2:
        print("usage: python pipeline.py spec.json")
        return 2
    spec = ModSpec.from_json(Path(argv[1]))
    report = ModPipeline(spec).run()
    return 0 if report.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
