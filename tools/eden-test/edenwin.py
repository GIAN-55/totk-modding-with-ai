#!/usr/bin/env python3
"""Gestión de ventanas/proceso de Eden para el entorno de test no-intrusivo.

Enforcement engine: hilo que cada ~25 ms fuerza las ventanas del proceso
a la posición/tamaño objetivo (o las oculta en modo logic), sin activarlas
nunca. Métricas honestas: timeline de visibilidad, eventos de foco con
timestamp, tiempo acumulado visible y en qué monitor.

Ver tutorial.md — el objetivo es que el usuario no note que Eden corre.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import subprocess
import threading
import time
from pathlib import Path

from win32util import enum_windows_for_pid, foreground_window, user32

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
SW_SHOWMINNOACTIVE = 7
STARTF_USESHOWWINDOW = 0x1
STARTF_USEPOSITION = 0x4

DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
IDLE_PRIORITY_CLASS = 0x00000040
PROCESS_SET_INFORMATION = 0x0200
PROCESS_QUERY_INFORMATION = 0x0400

MONITOR_DEFAULTTONEAREST = 2


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT), ("rcWork", wt.RECT),
                ("dwFlags", wt.DWORD), ("szDevice", ctypes.c_wchar * 32)]


def list_monitors() -> list[dict]:
    """Enumera monitores: device, rect completo y work area."""
    MONITORENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HMONITOR, wt.HDC,
                                         ctypes.POINTER(wt.RECT), wt.LPARAM)
    mons = []

    @MONITORENUMPROC
    def cb(hmon, hdc, lprect, lparam):
        mi = MONITORINFOEXW()
        mi.cbSize = ctypes.sizeof(MONITORINFOEXW)
        user32.GetMonitorInfoW(hmon, ctypes.byref(mi))
        mons.append({
            "device": mi.szDevice,
            "primary": bool(mi.dwFlags & 1),
            "rect": [mi.rcMonitor.left, mi.rcMonitor.top, mi.rcMonitor.right, mi.rcMonitor.bottom],
            "work": [mi.rcWork.left, mi.rcWork.top, mi.rcWork.right, mi.rcWork.bottom],
        })
        return True

    user32.EnumDisplayMonitors(0, 0, cb, 0)
    return mons


def find_vscode_monitor() -> dict | None:
    """Monitor donde está la ventana principal de VS Code."""
    WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    result: list[dict] = []

    @WNDENUMPROC
    def cb(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        if "Visual Studio Code" in buf.value and "Extension Development Host" not in buf.value:
            hmon = user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
            mi = MONITORINFOEXW()
            mi.cbSize = ctypes.sizeof(MONITORINFOEXW)
            user32.GetMonitorInfoW(hmon, ctypes.byref(mi))
            result.append({
                "device": mi.szDevice,
                "rect": [mi.rcMonitor.left, mi.rcMonitor.top, mi.rcMonitor.right, mi.rcMonitor.bottom],
                "work": [mi.rcWork.left, mi.rcWork.top, mi.rcWork.right, mi.rcWork.bottom],
            })
            return False  # basta con la primera
        return True

    user32.EnumWindows(cb, 0)
    return result[0] if result else None


def target_rect_on_monitor(mon: dict, width: int = 464, height: int = 254,
                           margin: int = 8) -> list[int]:
    """Esquina inferior derecha del work area del monitor elegido."""
    work = mon["work"]
    x1 = work[2] - width - margin
    y1 = work[3] - height - margin
    return [x1, y1, x1 + width, y1 + height]


def choose_target_monitor() -> dict:
    """Preferencia: monitor de VS Code; si no, el no-primario; si no, el primario."""
    vsc = find_vscode_monitor()
    if vsc:
        return vsc
    mons = list_monitors()
    for m in mons:
        if not m["primary"]:
            return m
    return mons[0] if mons else {"work": [0, 0, 1280, 760], "device": "fallback"}


def set_process_priority(pid: int, priority_class: int = BELOW_NORMAL_PRIORITY_CLASS) -> bool:
    handle = ctypes.windll.kernel32.OpenProcess(PROCESS_SET_INFORMATION | PROCESS_QUERY_INFORMATION,
                                                False, pid)
    if not handle:
        return False
    ok = ctypes.windll.kernel32.SetPriorityClass(handle, priority_class)
    ctypes.windll.kernel32.CloseHandle(handle)
    return bool(ok)


def get_process_priority(pid: int) -> int:
    handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_INFORMATION, False, pid)
    if not handle:
        return -1
    pc = ctypes.windll.kernel32.GetPriorityClass(handle)
    ctypes.windll.kernel32.CloseHandle(handle)
    return pc


class WindowEnforcer:
    """Fuerza ventanas de un proceso a un rect objetivo (o las oculta).

    Métricas:
      - vis_events: primera aparición visible de cada hwnd (t, rect, title).
      - fg_events: cada cambio de foreground window del sistema.
      - vis_time_s / vis_primary_s: tiempo acumulado con alguna ventana
        visible, total y en el monitor primario.
      - enforce_count: correcciones de posición aplicadas.
      - eden_fg_count: veces que una ventana de Eden llegó al foreground.
    """

    def __init__(self, pid: int, mode: str = "visual",
                 target: list[int] | None = None, interval: float = 0.025,
                 primary_right: int = 1280):
        self.pid = pid
        self.mode = mode  # "visual" | "logic"
        self.target = target  # [x1,y1,x2,y2] o None (logic)
        self.interval = interval
        self.primary_right = primary_right
        self.vis_events: list[dict] = []
        self.fg_events: list[dict] = []
        self.vis_time_s = 0.0
        self.vis_primary_s = 0.0
        self.enforce_count = 0
        self.hidden_count = 0
        self.eden_fg_count = 0
        self._seen: set[int] = set()
        self._eden_hwnds: set[int] = set()
        self._resized: set[int] = set()
        self._main_hwnd: int = 0
        self._main_area: int = 0
        self.yielded = False
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._t0 = 0.0
        self._last_fg_hwnd = None

    def start(self):
        self._t0 = time.perf_counter()
        fg = foreground_window()
        self._last_fg_hwnd = fg["hwnd"]
        self.fg_events.append({"t": 0.0, "hwnd": fg["hwnd"], "pid": fg["pid"],
                               "title": "INITIAL:" + fg["title"][:60]})
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def yield_control(self) -> None:
        """Handoff al usuario: el enforcement deja de actuar. La ventana
        queda donde esté y el usuario puede moverla/redimensionarla/usarla
        sin que el harness pelee. Base de los modos 3-4 de interacción."""
        self.yielded = True

    def resume_control(self) -> None:
        """Retoma el enforcement tras un handoff."""
        self.yielded = False

    def _loop(self):
        last_tick = time.perf_counter()
        while not self._stop.is_set():
            now = time.perf_counter()
            t = now - self._t0
            dt = now - last_tick
            last_tick = now
            # foco del sistema
            fg = foreground_window()
            if fg["hwnd"] != self._last_fg_hwnd:
                is_eden = fg["pid"] == self.pid or fg["hwnd"] in self._eden_hwnds
                self.fg_events.append({"t": round(t, 3), "hwnd": fg["hwnd"],
                                       "pid": fg["pid"], "title": fg["title"][:70],
                                       "eden": is_eden})
                if is_eden:
                    self.eden_fg_count += 1
                self._last_fg_hwnd = fg["hwnd"]
            if self.yielded:
                # handoff activo: seguir registrando foco pero no tocar ventanas
                time.sleep(self.interval)
                continue
            # ventanas del proceso
            any_vis = False
            any_vis_primary = False
            for w in enum_windows_for_pid(self.pid):
                self._eden_hwnds.add(w["hwnd"])
                if not w["visible"]:
                    continue
                width = w["rect"][2] - w["rect"][0]
                height = w["rect"][3] - w["rect"][1]
                # Ojo: las ventanas minimizadas reportan un rect chico en
                # (-32000,-32000) — hay que restaurarlas ANTES del filtro de tamaño.
                if w["iconic"]:
                    if self.mode == "visual" and self.target and width >= 50 \
                       and self._is_main_candidate(w):
                        # nacen minimizadas con SW_SHOWMINNOACTIVE. Posicionar
                        # ANTES de restaurar: restaurar primero las deja un
                        # instante en la posición por defecto (monitor primario).
                        tr = self.target
                        user32.SetWindowPos(
                            wt.HWND(w["hwnd"]), 0,
                            tr[0], tr[1], tr[2] - tr[0], tr[3] - tr[1],
                            SWP_NOACTIVATE | SWP_NOZORDER)
                        user32.ShowWindow(wt.HWND(w["hwnd"]), SW_SHOWNOACTIVATE)
                        self.enforce_count += 1
                        w["iconic"] = False
                    elif self.mode == "logic":
                        continue  # minimizada ya está fuera de la vista
                if width < 50 or height < 30:
                    continue  # ventanas de mensaje/invisibles de Qt
                if w["hwnd"] not in self._seen:
                    self._seen.add(w["hwnd"])
                    self.vis_events.append({"t": round(t, 3), "hwnd": w["hwnd"],
                                            "rect": list(w["rect"]), "title": w["title"][:50],
                                            "iconic": w["iconic"]})
                if self.mode == "logic":
                    user32.ShowWindow(wt.HWND(w["hwnd"]), SW_HIDE)
                    self.hidden_count += 1
                    continue
                # visual: solo la ventana principal del juego queda visible;
                # splash/cargas/diálogos auxiliares se ocultan para que nunca
                # parpadeen en el monitor primario durante el boot.
                if not self._is_main_candidate(w):
                    if not w["iconic"]:
                        user32.ShowWindow(wt.HWND(w["hwnd"]), SW_HIDE)
                        self.hidden_count += 1
                    continue
                any_vis = True
                cx = (w["rect"][0] + w["rect"][2]) / 2
                if 0 <= cx < self.primary_right:
                    any_vis_primary = True
                if self.target and not w["iconic"]:
                    tr = self.target
                    cur = w["rect"]
                    # Solo posición — no tamaño: Qt impone un alto mínimo a la
                    # ventana principal (~318 px) y pelear el resize hace que
                    # nunca converja (medido: miles de correcciones sin fin).
                    if abs(cur[0] - tr[0]) > 4 or abs(cur[1] - tr[1]) > 4:
                        user32.SetWindowPos(
                            wt.HWND(w["hwnd"]), 0,
                            tr[0], tr[1], 0, 0,
                            SWP_NOACTIVATE | SWP_NOZORDER | SWP_SHOWWINDOW | SWP_NOSIZE)
                        self.enforce_count += 1
                    # resize una sola vez cuando la posición ya es estable
                    if w["hwnd"] not in self._resized and \
                       abs(cur[0] - tr[0]) <= 4 and abs(cur[1] - tr[1]) <= 4 and \
                       (cur[2] - cur[0]) > (tr[2] - tr[0]):
                        user32.SetWindowPos(
                            wt.HWND(w["hwnd"]), 0,
                            0, 0, tr[2] - tr[0], tr[3] - tr[1],
                            SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOMOVE)
                        self._resized.add(w["hwnd"])
            if any_vis:
                self.vis_time_s += dt
            if any_vis_primary:
                self.vis_primary_s += dt
            time.sleep(self.interval)

    def _is_main_candidate(self, w: dict) -> bool:
        """Heurística de ventana principal del juego.

        La ventana real del emulador titula 'Eden Nightly | ...' — esa manda
        siempre y reemplaza al candidato provisional. Mientras no aparezca,
        se usa la de mayor área (el splash inicial) para no dejarla visible.
        """
        width = w["rect"][2] - w["rect"][0]
        height = w["rect"][3] - w["rect"][1]
        area = width * height
        # Solo la ventana del emulador propiamente ('Eden Nightly | ...')
        # merece mostrarse. El splash de carga y auxiliares NO son candidatos:
        # ocultarlos es exactamente lo que evita flashes en el boot.
        if "eden nightly" in w["title"].lower():
            if self._main_hwnd != w["hwnd"]:
                self._main_hwnd = w["hwnd"]
                self._main_area = area
            return True
        return False

    def summary(self) -> dict:
        return {
            "vis_time_s": round(self.vis_time_s, 2),
            "vis_primary_s": round(self.vis_primary_s, 2),
            "n_windows_seen": len(self._seen),
            "enforce_count": self.enforce_count,
            "hidden_count": self.hidden_count,
            "eden_fg_count": self.eden_fg_count,
            "first_vis": self.vis_events[0] if self.vis_events else None,
            "eden_fg_events": [e for e in self.fg_events if e.get("eden")],
        }


def launch_eden(runtime: Path, game: str, mode: str = "visual",
                show_mode: int | None = None,
                priority: int = BELOW_NORMAL_PRIORITY_CLASS,
                enforcer_interval: float = 0.025) -> tuple[subprocess.Popen, WindowEnforcer]:
    """Lanza eden -g game con enforcement activo desde t=0.

    mode visual: ventana pequeña fija en el monitor de VS Code.
    mode logic: ventanas ocultas tan pronto aparecen.
    """
    runtime = Path(runtime)
    if not (runtime / "user").is_dir():
        raise RuntimeError(f"portable user/ no existe en {runtime} — abortado "
                           "(sin portable mode eden escribiría en %APPDATA%)")
    mon = choose_target_monitor()
    target = target_rect_on_monitor(mon) if mode == "visual" else None
    kw = {"cwd": str(runtime), "creationflags": DETACHED, "close_fds": True}
    if show_mode is not None:
        si = subprocess.STARTUPINFO()
        si.dwFlags = STARTF_USESHOWWINDOW
        si.wShowWindow = show_mode
        if target:
            si.dwFlags |= STARTF_USEPOSITION
            si.dwX = target[0]
            si.dwY = target[1]
        kw["startupinfo"] = si
    proc = subprocess.Popen([str(runtime / "eden.exe"), "-g", str(game)], **kw)
    if priority:
        set_process_priority(proc.pid, priority)
    enf = WindowEnforcer(proc.pid, mode=mode, target=target,
                         interval=enforcer_interval)
    enf.start()
    enf.monitor_info = mon  # type: ignore[attr-defined]
    return proc, enf
