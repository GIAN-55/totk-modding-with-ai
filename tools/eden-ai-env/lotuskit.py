#!/usr/bin/env python3
"""Cliente e instalador de totk-lotuskit para el harness eden-ai-env.

lotuskit (aquacluck/totk-lotuskit, build totk121) es un mod exlaunch que
corre un servidor websocket dentro del juego (puerto 7072) y ejecuta
scripts AngelScript: spawn de actores, teleport, GameData r/w, control de
tiempo/clima, TAS input. Documentación de capabilities: docs/M3_RESEARCH.md.

Instalación: exefs+romfs en user/load/0100F2C0115B6000/lotuskit/ del
runtime portable. El romfs solo trae librerías (fonts/shaders), no pisa
datos del juego: compatible con mods bajo test. Toggle = mover la carpeta.

El servidor ws NO arranca solo: hay que inyectar el combo L+R+ZL+ZR+plus+minus
(todos a la vez) dentro del gameplay. El cliente de abajo lo hace vía DSU.

Protocolo ws (del frontend oficial): JSON por mensaje.
  enviar:   {"execScriptString": "void main() { ... }", "execScriptModule": "..."}
  recibir:  {"sys": {"ns": ...}, ...} | {"msg": ...} | {"err": ...}

REGLA DE ARQUITECTURA (docs/M3_RESEARCH.md sec.6): lotuskit es canal de
MANIPULACIÓN (preparación de escenarios), nunca de verificación. Los
veredictos de tests pasan por el oráculo vanilla (GDB+visual+save).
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

# combo que arranca el servidor ws dentro del gameplay (documentado por
# el autor): L R ZL ZR + - simultáneos
WS_START_COMBO = ["l", "r", "zl", "zr", "plus", "minus"]


def dist_dir() -> Path:
    """Directorio con la distribución totk121 descomprimida."""
    return DIST_CACHE / "totk121-lotuskit"


def fetch_dist(log=print) -> Path | None:
    """Descarga y descomprime el build totk121 si no está en caché."""
    if dist_dir().is_dir() and (dist_dir() / "exefs" / "subsdk9").exists():
        return dist_dir()
    import urllib.request
    import zipfile
    url = ("https://github.com/aquacluck/totk-lotuskit/releases/download/"
           "2026-04-20-59dcfccd77b6d4bcfa718bff806bc55be640edb7/"
           "totk121-lotuskit-59dcfccd77b6d4bcfa718bff806bc55be640edb7.zip")
    DIST_CACHE.mkdir(parents=True, exist_ok=True)
    zpath = DIST_CACHE / "lotuskit121.zip"
    log(f"[lotuskit] descargando build totk121...")
    urllib.request.urlretrieve(url, zpath)
    with zipfile.ZipFile(zpath) as z:
        z.extractall(DIST_CACHE)
    log("[lotuskit] distribución lista")
    return dist_dir() if dist_dir().is_dir() else None


def mod_dir(runtime: str | Path) -> Path:
    return Path(runtime) / "user" / "load" / TITLE_ID / MOD_DIRNAME


def is_installed(runtime: str | Path) -> bool:
    return (mod_dir(runtime) / "exefs" / "subsdk9").exists()



def rt_sdmc_mod_dir(runtime: str | Path) -> Path:
    """Ruta de mods en el sdmc portable: atmosphere/contents/<titleid>."""
    return Path(runtime) / "user" / "sdmc" / "atmosphere" / "contents" / TITLE_ID


def install(runtime: str | Path, log=print, use_autorun: bool = False) -> bool:
    """Instala el mod en el runtime. Idempotente."""
    # sin early-return idempotente: recopiar siempre refresca ips/autorun
    # y es barato (~20MB). is_installed solo informa al final.
    src = dist_dir()
    if not src.is_dir():
        src = fetch_dist(log=log)
        if not src:
            return False
    dst = mod_dir(runtime)
    dst.parent.mkdir(parents=True, exist_ok=True)
    for folder in ("exefs", "romfs"):
        shutil.copytree(src / folder, dst / folder, dirs_exist_ok=True)

    # HALLAZGO empírico: eden portable NO escanea user/load — los mods se
    # cargan desde %APPDATA%/eden/load (probado por línea "Applying IPS patch
    # from mod TKMM" en boots portable). Instalamos también ahí (aditivo,
    # reversible) y en el sdmc portable atmosphere (que sí está activo).
    roam = Path(os.environ.get("APPDATA", "")) / "eden" / "load" / TITLE_ID / MOD_DIRNAME
    try:
        if roam.exists():
            shutil.rmtree(roam)
        for folder in ("exefs", "romfs"):
            shutil.copytree(src / folder, roam / folder, dirs_exist_ok=True)
        log(f"[lotuskit] copiado a roaming load (ruta efectiva de eden)")
    except Exception as e:
        log(f"[lotuskit] aviso: no se pudo copiar a roaming: {e}")
    sdmc_mod = rt_sdmc_mod_dir(runtime)
    try:
        for folder in ("exefs", "romfs"):
            shutil.copytree(src / folder, sdmc_mod / folder, dirs_exist_ok=True)
        log("[lotuskit] copiado a sdmc atmosphere contents")
    except Exception as e:
        log(f"[lotuskit] aviso: no se pudo copiar a sdmc: {e}")

    # ips allocator-shrink (eden aplica exefs/*.ips por buildid). CRÍTICO:
    # sin ellos exlaunch no tiene heap y el juego se cuelga en boot.
    # Deben ir en TODAS las rutas que eden escanea de verdad.
    shrink = src / "exefs_patches" / "lotuskit-standardallocator-shrink-2MB"
    if shrink.is_dir():
        for exefs_dst in (dst / "exefs", roam / "exefs", sdmc_mod / "exefs"):
            if exefs_dst.is_dir():
                for ips in shrink.glob("*.ips"):
                    shutil.copy2(ips, exefs_dst / ips.name)
                log(f"[lotuskit] ips en {exefs_dst}")

    # layout atmosphere en la sd emulada: el mod lee runtime_patches de ahí
    rt = Path(runtime)
    rp_src = src / "runtime_patches"
    if rp_src.is_dir():
        rp_dst = (rt / "user" / "sdmc" / "atmosphere" / "contents"
                  / TITLE_ID.lower() / "runtime_patches")
        if rp_dst.exists():
            shutil.rmtree(rp_dst)
        shutil.copytree(rp_src, rp_dst, ignore=shutil.ignore_patterns("*.md"))
        log("[lotuskit] runtime_patches en sdmc atmosphere")

    # autorun.as: arranque automático del servidor ws sin combo de botones.
    # OPT-IN: bajo investigación — podría colgar el boot si wsListen se
    # ejecuta antes de que los servicios de red estén listos.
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
        log("[lotuskit] autorun.as con wsListen retardado+reintentos")

    log(f"[lotuskit] instalado en {dst}")
    return is_installed(runtime)


def uninstall(runtime: str | Path, log=print) -> bool:
    """Desinstala moviendo la carpeta a lotuskit.off (reversible, sin borrar)."""
    dst = mod_dir(runtime)
    off = dst.parent / (MOD_DIRNAME + ".off")
    if dst.exists():
        if off.exists():
            shutil.rmtree(off)
        dst.rename(off)
        log("[lotuskit] desinstalado (movido a .off)")
    rt = Path(runtime)
    roam = Path(os.environ.get("APPDATA", "")) / "eden" / "load" / TITLE_ID / MOD_DIRNAME
    sdmc_mod = rt_sdmc_mod_dir(runtime)
    for p in (rt / "user" / "sdmc" / "totk_lotuskit",
              rt / "user" / "sdmc" / "atmosphere" / "contents" / TITLE_ID.lower() / "runtime_patches",
              roam):
        if p.exists():
            shutil.rmtree(p, ignore_errors=True)
    # sdmc_mod: solo borrar exefs/romfs si los copiamos nosotros
    for sub in ("exefs", "romfs"):
        d = sdmc_mod / sub
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
    return not is_installed(runtime)


def ensure(runtime: str | Path, enabled: bool, log=print) -> bool:
    """Garantiza el estado deseado: instalado+habilitado o ausente."""
    dst = mod_dir(runtime)
    off = dst.parent / (MOD_DIRNAME + ".off")
    if enabled:
        if not dst.exists() and off.exists():
            off.rename(dst)
        return install(runtime, log=log)
    return uninstall(runtime, log=log)


class LotuskitClient:
    """Cliente websocket del servidor in-game. Requiere websocket-client."""

    def __init__(self, host: str = "127.0.0.1", port: int = WS_PORT,
                 timeout: float = 10.0):
        self.url = f"ws://{host}:{port}"
        self.timeout = timeout
        self.ws = None
        self.log_lines: list[str] = []

    def connect(self) -> bool:
        import websocket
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
        """Ejecuta un snippet AngelScript (envuelto en void main()).
        Devuelve {"sent": True, "msgs": [...], "errs": [...]}."""
        if not self.ws:
            return {"sent": False, "msgs": [], "errs": ["no conectado"]}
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
                    attempts: int = 5, log=print) -> bool:
        """Inyecta el combo de arranque vía DSU y espera conexión.
        server_state: PadState del DSUServer del harness."""
        for attempt in range(1, attempts + 1):
            for btn in WS_START_COMBO:
                server_state.press(btn)
            time.sleep(combo_hold)
            for btn in WS_START_COMBO:
                server_state.release(btn)
            time.sleep(1.2)
            if self.connect():
                log(f"[lotuskit] ws conectado (intento {attempt})")
                return True
            log(f"[lotuskit] ws aún no responde (intento {attempt})")
        return False
