#!/usr/bin/env python3
"""Bootstrap reactivo de TOTK (M1): title -> save -> gameplay -> mapa.

Máquina de estados que lanza el runtime aislado en modo visual, inyecta
input por DSU/cemuhook y detecta transiciones de estado analizando
capturas PrintWindow (oráculo de pantalla transitorio, hasta que exista
oráculo de memoria). Evidencia BMP en cada transición + reporte JSON.

Uso:
    python bootstrap.py [--timeout-boot 240] [--skip-map]
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import bench_boot
import edenwin
import win32util
from dsu_server import DSUServer
from input_poc import patch_input_config
from rtroot import require_portable_user

# ---------------------------------------------------------------------------
# análisis de capturas BMP
# ---------------------------------------------------------------------------

def analyze_bmp(path: Path) -> dict:
    """Brillo medio por regiones de un BMP (bottom-up, 24/32bpp)."""
    data = Path(path).read_bytes()
    off = struct.unpack("<I", data[10:14])[0]
    w, h = struct.unpack("<ii", data[18:26])
    bpp = struct.unpack("<H", data[28:30])[0] // 8
    payload = data[off:]
    stride = w * bpp

    def region(x0, y0, x1, y1):
        total = cnt = 0
        for y in range(y0, min(y1, h)):
            row = (h - 1 - y) * stride
            for x in range(x0, min(x1, w), 3):
                idx = row + x * bpp
                if idx + 2 < len(payload):
                    total += (payload[idx] + payload[idx + 1] + payload[idx + 2]) / 3
                    cnt += 1
        return total / max(1, cnt)

    return {
        "w": w, "h": h,
        "full": round(region(0, 0, w, h), 1),
        "top_left": round(region(0, 0, w // 4, h // 4), 1),
        "top_right": round(region(3 * w // 4, 0, w, h // 4), 1),
        "bot_right": round(region(3 * w // 4, 3 * h // 4, w, h), 1),
        "bot_left": round(region(0, 3 * h // 4, w // 4, h), 1),
        "center": round(region(w // 3, h // 3, 2 * w // 3, 2 * h // 3), 1),
    }


# ---------------------------------------------------------------------------
# bootstrap
# ---------------------------------------------------------------------------

class Bootstrap:
    """Secuencia reactiva title->save->gameplay->mapa con evidencia."""

    def __init__(self, out_dir: Path, skip_map: bool = False):
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.skip_map = skip_map
        self.events: list[dict] = []
        self.t0 = time.perf_counter()
        self.frames: list[dict] = []  # diagnóstico de brillo por frame

    # -- utilidades internas ------------------------------------------------

    def t(self) -> float:
        return time.perf_counter() - self.t0

    def log(self, name: str, **extra) -> None:
        ev = {"t": round(self.t(), 1), "event": name}
        ev.update(extra)
        self.events.append(ev)
        print(f"[{self.t():7.1f}s] {name} {extra if extra else ''}", flush=True)

    def capture(self, hwnd: int, tag: str) -> dict | None:
        out = self.out_dir / f"{tag}_{int(self.t())}s.bmp"
        res = win32util.capture_window_printwindow(hwnd, out)
        if res is None:
            return None
        stats = analyze_bmp(out)
        stats["file"] = out.name
        self.frames.append({"t": round(self.t(), 1), "tag": tag,
                            **{k: stats[k] for k in ("full", "center", "bot_right", "top_left")}})
        return stats

    def game_hwnd(self, pid: int) -> int | None:
        w = win32util.biggest_window_for_pid(pid)
        return w["hwnd"] if w else None

    # -- detecciones calibradas --------------------------------------------

    @staticmethod
    def looks_like_title(stats: dict) -> bool:
        # calibrado 2026-12-12: full~44, center~33-37, bot_right~63-70
        return 35 < stats["full"] < 60 and stats["center"] < 50 and stats["bot_right"] > 50

    @staticmethod
    def looks_like_save_menu(stats: dict) -> bool:
        # calibrado: center salta a 65+ por los paneles de saves
        return stats["center"] > 55

    @staticmethod
    def looks_like_loading(stats: dict) -> bool:
        return stats["full"] < 25

    # -- la secuencia --------------------------------------------------------

    def run(self, runtime: Path, game: str, timeout_boot: float = 240.0) -> dict:
        require_portable_user(runtime)
        config = runtime / "user" / "config" / "qt-config.ini"
        patch_input_config(config)

        server = DSUServer(port=26760)
        server.start()
        self.log("dsu_up")

        proc, enf = edenwin.launch_eden(
            runtime, game, mode="visual",
            show_mode=edenwin.SW_SHOWMINNOACTIVE)
        self.log("eden_launched", pid=proc.pid)
        report: dict = {"pid": proc.pid, "ok": False}
        try:
            ok = self._sequence(proc, server, timeout_boot, Path(runtime))
            report["ok"] = ok
        finally:
            report["events"] = self.events
            report["frames"] = self.frames[-60:]  # cola reciente para no inflar
            report["enforcer"] = enf.summary()
            enf.stop()
            server.stop()
            if proc.poll() is None:
                proc.kill()
            (self.out_dir / "report.json").write_text(
                json.dumps(report, indent=1), encoding="utf-8")
        return report

    def _wait_log_marker(self, runtime: Path, marker: str, timeout: float) -> bool:
        """Espera un hito en eden_log.txt del runtime (fuente estructural,
        inmune a falsos positivos de píxeles durante el arranque)."""
        log = Path(runtime) / "user" / "log" / "eden_log.txt"
        deadline = self.t() + timeout
        pos = 0
        while self.t() < deadline:
            if log.exists():
                try:
                    text = log.read_text(encoding="utf-8", errors="replace")
                    idx = text.find(marker, pos)
                    if idx >= 0:
                        return True
                    pos = max(0, len(text) - 4096)
                except OSError:
                    pass
            time.sleep(0.5)
        return False

    def _sequence(self, proc, server: DSUServer, timeout_boot: float, runtime: Path) -> bool:
        # --- fase 1: esperar título interactivo ---------------------------
        # Estructural primero: save_open en el log (~50 s). Las comprobaciones
        # de píxeles antes de ese hito son falsos-positivos típicos (splashes
        # de boot con distribución de brillo parecida al título).
        hwnd = None
        title_at = None
        save_open_at = None
        log_checked = False
        while self.t() < timeout_boot:
            if hwnd is None:
                hwnd = self.game_hwnd(proc.pid)
                time.sleep(1.0)
                continue
            if not log_checked:
                # chequeo no bloqueante del log en cada iteración
                log = runtime / "user" / "log" / "eden_log.txt"
                if log.exists():
                    try:
                        if "OpenSaveDataFileSystem" in log.read_text(encoding="utf-8", errors="replace"):
                            save_open_at = self.t()
                            log_checked = True
                            self.log("save_open_log", t=round(save_open_at, 1))
                    except OSError:
                        pass
            stats = self.capture(hwnd, "boot")
            if stats is None:
                time.sleep(1.0)
                continue
            # gate estructural: el título no existe antes de save_open+25 s
            time_gate_ok = log_checked and (self.t() - save_open_at) > 25
            if time_gate_ok and self.looks_like_title(stats):
                # confirmar con una segunda captura ~2s después
                time.sleep(2.0)
                stats2 = self.capture(hwnd, "title_confirm")
                if stats2 and self.looks_like_title(stats2):
                    title_at = self.t()
                    self.log("title_detected", **{k: stats2[k] for k in ("full", "center")})
                    break
            time.sleep(1.5)
        if title_at is None:
            self.log("FAIL_title_timeout")
            return False

        # --- fase 2: A -> menú de saves ------------------------------------
        server.state.tap("a")
        self.log("A_injected_title")
        menu_at = None
        deadline = self.t() + 20
        while self.t() < deadline:
            time.sleep(1.2)
            stats = self.capture(hwnd, "menu_check")
            if stats and self.looks_like_save_menu(stats):
                menu_at = self.t()
                self.log("save_menu_detected", center=stats["center"])
                break
        if menu_at is None:
            self.log("FAIL_menu_timeout")
            return False

        # --- fase 3: A -> cargar primer save -------------------------------
        # Flujo real verificado (run 2): A en el slot NO carga directo, abre
        # un diálogo de confirmación "¿Seguro que quieres cargar estos datos?"
        # con "Cargar" preseleccionado. Hace falta un segundo A.
        server.state.tap("a")
        self.log("A_injected_load_save")
        time.sleep(2.0)
        server.state.tap("a")
        self.log("A_injected_confirm_load")

        # --- fase 4: esperar gameplay --------------------------------------
        # Calibrado con datos reales (run 3): el loading de TOTK es el mapa
        # sepia (brillo ~53, motion ~0.001-0.005), NO una pantalla oscura.
        # Al entrar en gameplay el movimiento inter-frame salta a 0.57-0.65
        # sostenido — dos órdenes de magnitud sobre el loading. Umbral 0.1.
        gameplay_at = None
        deadline = self.t() + 180
        prev_stats = None
        motion_streak = 0
        while self.t() < deadline:
            time.sleep(2.0)
            stats = self.capture(hwnd, "load")
            if stats is None:
                continue
            motion = 0.0
            if prev_stats is not None and prev_stats.get("file") != stats.get("file"):
                d = win32util.bmp_difference_metric(
                    self.out_dir / prev_stats["file"], self.out_dir / stats["file"])
                motion = d.get("diff_ratio", 0.0) if d.get("comparable") else 0.0
            if motion > 0.1:
                motion_streak += 1
                if motion_streak >= 2:
                    gameplay_at = self.t()
                    self.log("gameplay_detected", motion=round(motion, 3),
                             **{k: stats[k] for k in ("full", "center", "bot_right")})
                    break
            else:
                motion_streak = 0
            prev_stats = stats
        if gameplay_at is None:
            self.log("FAIL_gameplay_timeout")
            return False

        # --- fase 5: Minus -> mapa/Purah Pad -------------------------------
        if self.skip_map:
            self.log("DONE_skip_map")
            return True
        # Control real != movimiento alto: la intro de spawn mueve cámara
        # con input bloqueado (run 4: minus a los 161 s fue comido por la
        # intro; el HUD/control llegó ~4 s después). Prueba funcional con
        # reintentos: pulsar minus y verificar COLAPSO de motion (juego
        # pausado, mapa sepia estático). Solo se reintenta si motion sigue
        # alto (mapa NO abierto), así nunca cerramos un mapa ya abierto.
        pre = self.capture(hwnd, "pre_map")
        # Trampa de la transición (run 5): el zoom del mapa anima varios
        # segundos — medir pronto ve motion alto aunque el mapa sí abrió, y
        # re-pulsar minus en ese estado CIERRA el mapa (oscilación sepia/
        # gameplay en los datos). Regla: esperar 6 s de settle tras minus
        # antes de medir, y medir dos frames separados 2.5 s.
        opened = False
        for attempt in range(1, 5):
            server.state.tap("minus")
            self.log("minus_injected", attempt=attempt)
            time.sleep(6.0)  # settle: la transición del zoom debe terminar
            m1 = self.capture(hwnd, "map_check")
            time.sleep(2.5)
            m2 = self.capture(hwnd, "map_check")
            if not (m1 and m2):
                continue
            d = win32util.bmp_difference_metric(
                self.out_dir / m1["file"], self.out_dir / m2["file"])
            motion_map = d.get("diff_ratio", 1.0) if d.get("comparable") else 1.0
            self.log("map_evidence", attempt=attempt,
                     motion_in_map=round(motion_map, 4), full=m2["full"])
            # El mapa interactivo NO es estático como el de carga: tiene
            # cursor/iconos animados (motion ~0.15 vs ~0.005 del loading).
            # Discriminante real: motion muy por debajo de gameplay (0.6)
            # Y caída fuerte de brillo hacia el sepia respecto al gameplay.
            sepia_drop = pre is not None and m2["full"] < pre["full"] * 0.7
            if motion_map < 0.3 and sepia_drop:
                self.log("DONE_full_sequence", attempts=attempt)
                opened = True
                break
            time.sleep(4.0)  # respirar antes del reintento real
        if not opened:
            self.log("FAIL_map_never_opened")
            return False
        return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runtime", default=str(bench_boot.DEFAULT_RUNTIME))
    ap.add_argument("--timeout-boot", type=float, default=240.0)
    ap.add_argument("--skip-map", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    local = json.loads((Path(__file__).parent / "local.json").read_text(encoding="utf-8"))
    out = Path(args.out) if args.out else \
        Path(__file__).parent / "results" / f"bootstrap_{time.strftime('%H%M%S')}"
    boot = Bootstrap(out, skip_map=args.skip_map)
    report = boot.run(Path(args.runtime), local["game"],
                      timeout_boot=args.timeout_boot)
    print("\nRESULTADO:", "OK" if report["ok"] else "FAIL")
    enf = report["enforcer"]
    print(f"steals={enf['eden_fg_count']} vis_primary={enf['vis_primary_s']:.2f}s "
          f"events={len(report['events'])}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
