#!/usr/bin/env python3
"""Parches de entorno del runtime de test — aplicar SIEMPRE inmediatamente
antes de cada launch (eden reescribe qt-config.ini al salir con los valores
en memoria, revirtiendo cualquier parche anterior).

Lecciones duras consolidadas:
  - use_gdbstub: revierte en cada salida (ya lo maneja gdb_probe.patch_gdbstub)
  - airplane_mode=true rompe TODA la red emulada (bsd.cpp: "Airplane mode
    is enabled, cannot create socket") — debe ser false para lotuskit
  - network_interface=Tailscale es un túnel L3 inutilizable — debe ser
    la interfaz física activa (Wi-Fi en este PC)
  - TKMM colisiona con lotuskit (boot cuelga en rtld con ambos) —
    deshabilitable por [DisabledAddOns] sin tocar archivos del usuario
"""
from __future__ import annotations

from pathlib import Path


def patch_network(cfg_path: Path, interface: str = "Wi-Fi", log=print) -> None:
    """airplane_mode=false + network_interface física. Idempotente."""
    cfg = Path(cfg_path)
    if not cfg.exists():
        return
    txt = cfg.read_text(encoding="utf-8", errors="replace")
    out = []
    changed = False
    for line in txt.splitlines():
        s = line.strip()
        if s.startswith("airplane_mode") and s.endswith("=true"):
            line = line[:-len("true")] + "false"
            changed = True
        elif s.startswith("airplane_mode\\default") and s.endswith("=true"):
            line = line[:-len("true")] + "false"
            changed = True
        elif s.startswith("network_interface=") and not s.endswith("=" + interface):
            if "\\default" not in s:
                line = "network_interface=" + interface
                changed = True
        out.append(line)
    if changed:
        cfg.write_text("\n".join(out) + "\n", encoding="utf-8")
        log("[env] red parcheada: airplane off, interfaz física")


def patch_disable_mods(cfg_path: Path, mod_names: list[str], title_decimal: int = 72324500776771584,
                       log=print) -> None:
    """Deshabilita mods por nombre via [DisabledAddOns] — sin tocar archivos.

    La entrada del título debe existir ya en la config (eden la crea tras
    el primer boot); solo se activa size=N y se nombran los mods.
    Formato validado empíricamente:
        1\\disabled\\size=N
        1\\disabled\\1\\d\\default=false
        1\\disabled\\1\\d=TKMM
    """
    cfg = Path(cfg_path)
    if not cfg.exists():
        return
    txt = cfg.read_text(encoding="utf-8", errors="replace")
    # localizar la entrada del título y reescribir su bloque disabled
    import re
    lines = txt.splitlines()
    out = []
    in_section = False
    target_entry = None
    entries = {}
    # parseo simple: encontrar índices de entrada con el title_id objetivo
    i = 0
    for idx, line in enumerate(lines):
        if line.strip() == "[DisabledAddOns]":
            in_section = True
            continue
        if in_section and line.startswith("["):
            in_section = False
        if in_section and line.strip() == f"title_id={title_decimal}" or \
           in_section and line.strip().endswith(f"title_id={title_decimal}"):
            m = re.match(r"(\d+)\\title_id", line.strip())
            if m:
                target_entry = m.group(1)
    if target_entry is None:
        log("[env] aviso: entrada DisabledAddOns del título no hallada")
        return
    prefix = f"{target_entry}\\disabled\\"
    newlines = []
    for line in lines:
        s = line.strip()
        if s.startswith(prefix + "size="):
            newlines.append(f"{prefix}size={len(mod_names)}")
        elif re.match(re.escape(prefix) + r"\d+\\d(=|\\)", s):
            # reescribir entradas numeradas abajo
            continue
        else:
            newlines.append(line)
    # insertar entradas de mods tras la línea size
    final = []
    for line in newlines:
        final.append(line)
        if line.strip() == f"{prefix}size={len(mod_names)}":
            for n, name in enumerate(mod_names, 1):
                final.append(f"{prefix}{n}\\d\\default=false")
                final.append(f"{prefix}{n}\\d={name}")
    txt2 = "\n".join(final) + "\n"
    if txt2 != txt:
        cfg.write_text(txt2, encoding="utf-8")
        log(f"[env] mods deshabilitados por config: {mod_names}")
