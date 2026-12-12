#!/usr/bin/env python3
"""Utilidades Win32 (ctypes, sin dependencias) para el harness de Eden.

- Enumerar ventanas de un proceso (título, rect, visibilidad, minimizada).
- Observar qué ventana tiene el foco (para medir robo de foco).
- Mover/redimensionar ventanas sin activarlas (SWP_NOACTIVATE).
- Capturar una región de pantalla a BMP de 24 bits sin PIL.

Solo Windows. Pensado para M0.5+ del entorno eden-ai-env; ver tutorial.md.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import struct
import time
from pathlib import Path

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

SW_SHOWNOACTIVATE = 4
SW_RESTORE = 9

SRCCOPY = 0x00CC0020
DIB_RGB_COLORS = 0
BI_RGB = 0


def enum_windows_for_pid(pid: int) -> list[dict]:
    """Lista ventanas top-level visibles o no, pertenecientes a pid."""
    results: list[dict] = []

    @WNDENUMPROC
    def callback(hwnd, lparam):
        proc_id = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
        if proc_id.value == pid:
            length = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            rect = wt.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            results.append({
                "hwnd": int(hwnd),
                "title": buf.value,
                "visible": bool(user32.IsWindowVisible(hwnd)),
                "iconic": bool(user32.IsIconic(hwnd)),
                "rect": [rect.left, rect.top, rect.right, rect.bottom],
            })
        return True

    user32.EnumWindows(callback, 0)
    return results


def foreground_window() -> dict:
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return {"hwnd": 0, "pid": 0, "title": ""}
    proc_id = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return {"hwnd": int(hwnd), "pid": int(proc_id.value), "title": buf.value}


def move_window_noactivate(hwnd: int, x: int, y: int, width: int, height: int) -> bool:
    """Mueve/redimensiona sin activar ni cambiar z-order ni robar foco."""
    flags = SWP_NOACTIVATE | SWP_NOZORDER | SWP_SHOWWINDOW
    return bool(user32.SetWindowPos(hwnd, 0, x, y, width, height, flags))


def show_window_noactivate(hwnd: int) -> bool:
    return bool(user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE))


def capture_screen_region(x: int, y: int, width: int, height: int) -> bytes:
    """Captura una región de pantalla y la devuelve como bytes BMP 24 bits.

    Captura lo que realmente se ve en pantalla (si otra ventana tapa el
    objetivo, se captura la ventana que tapa). Sirve como evidencia visual
    objetiva del modo `visual` del harness.
    """
    screen_dc = user32.GetDC(0)
    mem_dc = gdi32.CreateCompatibleDC(screen_dc)
    bitmap = gdi32.CreateCompatibleBitmap(screen_dc, width, height)
    old_obj = gdi32.SelectObject(mem_dc, bitmap)
    gdi32.BitBlt(mem_dc, 0, 0, width, height, screen_dc, x, y, SRCCOPY)

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
            ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
            ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
            ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
        ]

    bmi = BITMAPINFOHEADER()
    bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.biWidth = width
    bmi.biHeight = -height  # top-down
    bmi.biPlanes = 1
    bmi.biBitCount = 24
    bmi.biCompression = BI_RGB

    row_size = (width * 3 + 3) & ~3
    pixel_bytes = row_size * height
    buf = (ctypes.c_byte * pixel_bytes)()
    gdi32.GetDIBits(mem_dc, bitmap, 0, height, buf, ctypes.byref(bmi), DIB_RGB_COLORS)

    gdi32.SelectObject(mem_dc, old_obj)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(mem_dc)
    user32.ReleaseDC(0, screen_dc)

    raw = ctypes.string_at(ctypes.addressof(buf), pixel_bytes)

    # BMP file header (24-bit, bottom-up). GetDIBits con altura negativa
    # devuelve filas top-down; las invertimos para escribir un BMP estándar.
    rows = []
    for row in range(height):
        start = row * row_size
        rows.append(raw[start:start + width * 3])
    rows.reverse()
    pixel_data = b"".join(rows)
    padding_len = row_size - width * 3
    if padding_len:
        pad = b"\x00" * padding_len
        rows = []
        for row in range(height):
            start = row * width * 3
            rows.append(pixel_data[start:start + width * 3] + pad)
        pixel_data = b"".join(rows)

    file_size = 54 + len(pixel_data)
    header = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, 54)
    info = struct.pack(
        "<IiiHHIIiiII",
        40, width, height, 1, 24, 0, len(pixel_data), 2835, 2835, 0, 0,
    )
    return header + info + pixel_data


def capture_window_screen(hwnd: int, out_path: Path, inset: int = 0) -> dict:
    """Captura el área de pantalla ocupada por hwnd a un BMP.

    Devuelve métricas básicas para comparar capturas sin dependencias:
    tamaño, hash simple y media de bytes.
    """
    rect = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    x = rect.left + inset
    y = rect.top + inset
    width = max(8, (rect.right - rect.left) - inset * 2)
    height = max(8, (rect.bottom - rect.top) - inset * 2)
    bmp = capture_screen_region(x, y, width, height)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(bmp)
    return {
        "path": str(out_path),
        "width": width,
        "height": height,
        "bytes": len(bmp),
        "sum": sum(bmp[54:]) % (2**31),
    }


def bmp_difference_metric(path_a: Path, path_b: Path) -> dict:
    """Porcentaje de bytes de píxeles distintos entre dos BMP del mismo tamaño."""
    a = path_a.read_bytes()
    b = path_b.read_bytes()
    if len(a) != len(b):
        return {"comparable": False, "reason": f"len {len(a)} vs {len(b)}"}
    payload_a = a[54:]
    payload_b = b[54:]
    total = len(payload_a)
    if total == 0:
        return {"comparable": False, "reason": "empty"}
    stride = max(1, total // 20000)  # muestrear ~20k bytes basta para detectar transiciones
    sample_a = payload_a[::stride]
    sample_b = payload_b[::stride]
    diff = sum(1 for x, y in zip(sample_a, sample_b) if x != y)
    ratio = diff / max(1, len(sample_a))
    return {"comparable": True, "diff_ratio": round(ratio, 4), "sampled": len(sample_a)}


def now_ms() -> int:
    return int(time.perf_counter() * 1000)


def capture_window_printwindow(hwnd: int, out_path: Path, flags: int = 2) -> dict | None:
    """Captura el contenido de una ventana con PrintWindow a BMP 24 bits.

    A diferencia de BitBlt sobre la pantalla, NO depende de que la ventana
    esté visible o por encima en z-order: validado en Eden/Vulkan con
    PW_RENDERFULLCONTENT (flags=2, default) mostrando el framebuffer del
    juego con la ventana totalmente tapada por otras aplicaciones.

    Limitación conocida: no funciona con la ventana minimizada (el sistema
    deja de actualizarla). El modo visual del harness la mantiene restaurada
    y pequeña en el monitor de VS Code por eso.
    """
    rect = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    width = rect.right - rect.left
    height = rect.bottom - rect.top
    if width < 8 or height < 8:
        return None
    screen_dc = user32.GetDC(0)
    mem_dc = gdi32.CreateCompatibleDC(screen_dc)
    bitmap = gdi32.CreateCompatibleBitmap(screen_dc, width, height)
    old_obj = gdi32.SelectObject(mem_dc, bitmap)
    ok = user32.PrintWindow(wt.HWND(hwnd), wt.HDC(mem_dc), flags)

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
            ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
            ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
            ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
        ]

    bmi = BITMAPINFOHEADER()
    bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.biWidth = width
    bmi.biHeight = -height
    bmi.biPlanes = 1
    bmi.biBitCount = 24
    bmi.biCompression = BI_RGB
    row_size = (width * 3 + 3) & ~3
    pixel_bytes = row_size * height
    buf = (ctypes.c_byte * pixel_bytes)()
    gdi32.GetDIBits(mem_dc, bitmap, 0, height, buf, ctypes.byref(bmi), DIB_RGB_COLORS)
    raw = ctypes.string_at(ctypes.addressof(buf), pixel_bytes)
    gdi32.SelectObject(mem_dc, old_obj)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(mem_dc)
    user32.ReleaseDC(0, screen_dc)

    rows = []
    pad = b"\x00" * (row_size - width * 3)
    for row in range(height):
        rows.append(raw[row * row_size: row * row_size + width * 3] + pad)
    rows.reverse()
    pixel_data = b"".join(rows)

    file_size = 54 + len(pixel_data)
    header = struct.pack("<2sIHHI", b"BM", file_size, 0, 0, 54)
    info = struct.pack(
        "<IiiHHIIiiII",
        40, width, height, 1, 24, 0, len(pixel_data), 2835, 2835, 0, 0,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(header + info + pixel_data)
    nonzero = sum(1 for i in range(0, len(pixel_data), 997) if pixel_data[i] != 0)
    return {
        "path": str(out_path), "ok": bool(ok), "width": width, "height": height,
        "bytes": len(pixel_data), "sum": sum(pixel_data) % (2**31),
        "nonzero_samples": nonzero,
    }


def biggest_window_for_pid(pid: int, min_width: int = 200) -> dict | None:
    """La ventana visible más grande del proceso (la principal del juego)."""
    best = None
    best_area = 0
    for w in enum_windows_for_pid(pid):
        width = w["rect"][2] - w["rect"][0]
        height = w["rect"][3] - w["rect"][1]
        if width >= min_width and w["visible"] and width * height > best_area:
            best = w
            best_area = width * height
    return best
