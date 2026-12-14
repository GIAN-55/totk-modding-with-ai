#!/usr/bin/env python3
"""totk-lotuskit client and installer for the eden-ai-env harness.

lotuskit (aquacluck/totk-lotuskit, totk121 build) is an exlaunch mod that
runs a websocket server inside the game (port 7072) and executes AngelScript:
actor spawning, teleport, GameData read/write, time/weather control and TAS
input. Current capabilities are distilled in docs/AI_MODDING_NOTES.md and in
tutorial.md.

Installation: exefs+romfs under user/load/0100F2C0115B6000/lotuskit/ in the
portable runtime. The romfs only ships libraries (fonts/shaders) and does not
overwrite game data, so it is compatible with mods under test. Toggling means
moving the folder.

The websocket server does NOT start by itself: inject the L+R+ZL+ZR+plus+minus
combo (all at once) while in gameplay. The client below does it through DSU.

Websocket protocol (from the official frontend): JSON per message.
  send:     {"execScriptString": "void main() { ... }", "execScriptModule": "..."}
  receive:  {"sys": {"ns": ...}, ...} | {"msg": ...} | {"err": ...}

ARCHITECTURE RULE: lotuskit is a MANIPULATION channel (scenario preparation),
never a verification channel. Test verdicts go through the vanilla oracle
(GDB+visual+save).
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

TITLE_ID = "0100F2C0115B6000"
MOD_DIRNAME = "lotuskit"
DIST_CACHE = Path.home() / "AppData" / "Local" / "eden-ai-env" / "lotuskit_dist"
WS_PORT = 7072

# combo that starts the websocket server in gameplay (documented by
# the author): L R ZL ZR + - simultaneously
WS_START_COMBO = ["l", "r", "zl", "zr", "plus", "minus"]


def dist_dir() -> Path:
    """Directory containing the extracted totk121 distribution."""
    return DIST_CACHE / "totk121-lotuskit"


def fetch_dist(log=print) -> Path | None:
    """Download and extract the totk121 build if it is not cached."""
    if dist_dir().is_dir() and (dist_dir() / "exefs" / "subsdk9").exists():
        return dist_dir()
    import urllib.request
    import zipfile
    url = ("https://github.com/aquacluck/totk-lotuskit/releases/download/"
           "2026-04-20-59dcfccd77b6d4bcfa718bff806bc55be640edb7/"
           "totk121-lotuskit-59dcfccd77b6d4bcfa718bff806bc55be640edb7.zip")
    DIST_CACHE.mkdir(parents=True, exist_ok=True)
    zpath = DIST_CACHE / "lotuskit121.zip"
    log(f"[lotuskit] downloading totk121 build...")
    urllib.request.urlretrieve(url, zpath)
    with zipfile.ZipFile(zpath) as z:
        z.extractall(DIST_CACHE)
    log("[lotuskit] distribution ready")
    return dist_dir() if dist_dir().is_dir() else None


def mod_dir(runtime: str | Path) -> Path:
    return Path(runtime) / "user" / "load" / TITLE_ID / MOD_DIRNAME


def is_installed(runtime: str | Path) -> bool:
    return (mod_dir(runtime) / "exefs" / "subsdk9").exists()



def rt_sdmc_mod_dir(runtime: str | Path) -> Path:
    """Mod path in the portable sdmc: atmosphere/contents/<titleid>."""
    return Path(runtime) / "user" / "sdmc" / "atmosphere" / "contents" / TITLE_ID


def install(runtime: str | Path, log=print, use_autorun: bool = False) -> bool:
    """Install the mod in the runtime. Idempotent."""
    # no idempotent early return: recopying always refreshes ips/autorun
    # and is cheap (about 20 MB). is_installed only reports at the end.
    src = dist_dir()
    if not src.is_dir():
        src = fetch_dist(log=log)
        if not src:
            return False
    dst = mod_dir(runtime)
    dst.parent.mkdir(parents=True, exist_ok=True)
    for folder in ("exefs", "romfs"):
        shutil.copytree(src / folder, dst / folder, dirs_exist_ok=True)

    # ISOLATION (2026-12-13): NEVER copy into the user's real roaming data.
    # The old M3 belief that roaming was the effective path is obsolete:
    # the portable runtime load_directory points at runtime/load and the
    # gold-standard boot verified patches applied from there. Copying to
    # roaming contaminates the user's Eden install (lotuskit+TKMM = boot
    # hang).
    roam = Path(os.environ.get("APPDATA", "")) / "eden" / "load" / TITLE_ID / MOD_DIRNAME
    if roam.exists():
        log("[lotuskit] WARNING: copy found in user roaming data; removing it for isolation")
        shutil.rmtree(roam, ignore_errors=True)
    sdmc_mod = rt_sdmc_mod_dir(runtime)
    try:
        for folder in ("exefs", "romfs"):
            shutil.copytree(src / folder, sdmc_mod / folder, dirs_exist_ok=True)
        log("[lotuskit] copied to sdmc atmosphere contents")
    except Exception as e:
        log(f"[lotuskit] warning: could not copy to sdmc: {e}")

    # allocator-shrink ips files (Eden applies exefs/*.ips by buildid). CRITICAL:
    # without them exlaunch has no heap and the game hangs during boot.
    # They must be present in every path Eden actually scans.
    shrink = src / "exefs_patches" / "lotuskit-standardallocator-shrink-2MB"
    if shrink.is_dir():
        for exefs_dst in (dst / "exefs", sdmc_mod / "exefs"):
            if exefs_dst.is_dir():
                for ips in shrink.glob("*.ips"):
                    shutil.copy2(ips, exefs_dst / ips.name)
                log(f"[lotuskit] ips files in {exefs_dst}")

    # atmosphere layout in the emulated SD card: the mod reads runtime_patches there
    rt = Path(runtime)
    rp_src = src / "runtime_patches"
    if rp_src.is_dir():
        rp_dst = (rt / "user" / "sdmc" / "atmosphere" / "contents"
                  / TITLE_ID.lower() / "runtime_patches")
        if rp_dst.exists():
            shutil.rmtree(rp_dst)
        shutil.copytree(rp_src, rp_dst, ignore=shutil.ignore_patterns("*.md"))
        log("[lotuskit] runtime_patches in sdmc atmosphere")

    # autorun.as: automatic websocket server startup without a button combo.
    # OPT-IN: under investigation; it could hang boot if wsListen executes
    # before network services are ready.
    lk_sd = rt / "user" / "sdmc" / "totk_lotuskit"
    lk_sd.mkdir(parents=True, exist_ok=True)
    if use_autorun:
        (lk_sd / "autorun.as").write_text(
            "void main() {\n"
            "    for (int t = 0; t < 600; t++) { yield(); }\n"
            "    for (int attempt = 0; attempt < 40; attempt++) {\n"
            "        sys::wsListen();\n"
            "        for (int i = 0; i < 300; i++) { yield(); }\n"
            "    }\n"
            "}\n", encoding="utf-8")
        log("[lotuskit] autorun.as with delayed wsListen plus retries")

    log(f"[lotuskit] installed in {dst}")
    return is_installed(runtime)


def uninstall(runtime: str | Path, log=print) -> bool:
    """Uninstall by moving the folder to lotuskit.off (reversible, no deletion)."""
    dst = mod_dir(runtime)
    off = dst.parent / (MOD_DIRNAME + ".off")
    if dst.exists():
        if off.exists():
            shutil.rmtree(off)
        dst.rename(off)
        log("[lotuskit] uninstalled (moved to .off)")
    rt = Path(runtime)
    roam = Path(os.environ.get("APPDATA", "")) / "eden" / "load" / TITLE_ID / MOD_DIRNAME
    sdmc_mod = rt_sdmc_mod_dir(runtime)
    for p in (rt / "user" / "sdmc" / "totk_lotuskit",
              rt / "user" / "sdmc" / "atmosphere" / "contents" / TITLE_ID.lower() / "runtime_patches",
              roam):
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
    # sdmc_mod: delete exefs/romfs only because we copied them
    for sub in ("exefs", "romfs"):
        d = sdmc_mod / sub
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
    return not is_installed(runtime)


def ensure(runtime: str | Path, enabled: bool, log=print) -> bool:
    """Ensure the desired state: installed+enabled or absent."""
    dst = mod_dir(runtime)
    off = dst.parent / (MOD_DIRNAME + ".off")
    if enabled:
        if not dst.exists() and off.exists():
            off.rename(dst)
        return install(runtime, log=log)
    return uninstall(runtime, log=log)


class LotuskitClient:
    """Websocket client for the in-game server. Requires websocket-client."""

    def __init__(self, host: str = "127.0.0.1", port: int = WS_PORT,
                 timeout: float = 10.0):
        self.url = f"ws://{host}:{port}"
        self.timeout = timeout
        self.ws = None
        self.log_lines: list[str] = []

    def connect(self) -> bool:
        try:
            import websocket
        except ImportError:
            return False
        try:
            self.ws = websocket.create_connection(self.url, timeout=self.timeout)
            return True
        except Exception:
            self.ws = None
            return False

    def close(self):
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass
        self.ws = None

    def exec(self, script: str, wait_s: float = 2.0) -> dict:
        """Execute an AngelScript snippet (wrapped in void main()).
        Return {"sent": True, "msgs": [...], "errs": [...]}."""
        if not self.ws:
            return {"sent": False, "msgs": [], "errs": ["not connected"]}
        payload = {
            "execScriptString": f"void main() {{ {script}\n}}",
            "execScriptModule": "lotuskit_harness",
        }
        out = {"sent": True, "msgs": [], "errs": []}
        try:
            self.ws.send(json.dumps(payload))
        except Exception as e:
            return {"sent": False, "msgs": [], "errs": [str(e)]}
        deadline = time.time() + wait_s
        self.ws.settimeout(0.5)
        while time.time() < deadline:
            try:
                raw = self.ws.recv()
                msg = json.loads(raw)
                if "err" in msg:
                    out["errs"].append(str(msg["err"]))
                elif "msg" in msg:
                    out["msgs"].append(str(msg["msg"]))
                else:
                    out["msgs"].append(json.dumps(msg)[:200])
            except Exception:
                pass
        return out

    def wait_server(self, server_state, combo_hold: float = 0.35,
                    attempts: int = 8, log=print) -> bool:
        """Inject the startup combo through DSU and wait for connection.
        server_state: PadState from the harness DSUServer."""
        for attempt in range(1, attempts + 1):
            for btn in WS_START_COMBO:
                server_state.press(btn)
            time.sleep(combo_hold)
            for btn in WS_START_COMBO:
                server_state.release(btn)
            time.sleep(1.2)
            if self.connect():
                log(f"[lotuskit] websocket connected (attempt {attempt})")
                return True
            log(f"[lotuskit] websocket not responding yet (attempt {attempt})")
        return False
