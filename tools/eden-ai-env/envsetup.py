#!/usr/bin/env python3
"""Environment patches for the test runtime. Apply them immediately before
every launch: Eden rewrites qt-config.ini on exit using the values in memory,
reverting earlier patches.

Hard-won consolidated lessons:
  - use_gdbstub reverts on every exit (already handled by gdbutil.patch_gdbstub)
  - airplane_mode=true breaks ALL emulated networking (bsd.cpp: "Airplane mode
    is enabled, cannot create socket"), so it must be false for lotuskit
  - network_interface=Tailscale is an unusable L3 tunnel; it must be the
    active physical interface (Wi-Fi on this PC)
  - TKMM collides with lotuskit (boot hangs in rtld with both), but can be
    disabled through [DisabledAddOns] without touching user files
"""
from __future__ import annotations

from pathlib import Path


def patch_network(cfg_path: Path, interface: str = "Wi-Fi", log=print) -> None:
    """Set airplane_mode=false and a physical network_interface. Idempotent."""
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
        log("[env] network patched: airplane off, physical interface")


def patch_disable_mods(cfg_path: Path, mod_names: list[str], title_decimal: int = 72324500776771584,
                       log=print) -> None:
    """Disable mods by name through [DisabledAddOns] without touching files.

    The title entry must already exist in the config (Eden creates it after
    the first boot); this only sets size=N and names the mods.
    Empirically validated format:
        1\\disabled\\size=N
        1\\disabled\\1\\d\\default=false
        1\\disabled\\1\\d=TKMM
    """
    cfg = Path(cfg_path)
    if not cfg.exists():
        return
    txt = cfg.read_text(encoding="utf-8", errors="replace")
    # locate the title entry and rewrite its disabled block
    import re
    lines = txt.splitlines()
    out = []
    in_section = False
    target_entry = None
    entries = {}
    # simple parse: find entry indexes with the target title_id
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
        log("[env] warning: title entry not found in DisabledAddOns")
        return
    prefix = f"{target_entry}\\disabled\\"
    newlines = []
    for line in lines:
        s = line.strip()
        if s.startswith(prefix + "size="):
            newlines.append(f"{prefix}size={len(mod_names)}")
        elif re.match(re.escape(prefix) + r"\d+\\d(=|\\)", s):
            # rewrite numbered entries below
            continue
        else:
            newlines.append(line)
    # insert mod entries after the size line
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
        log(f"[env] mods disabled through config: {mod_names}")
