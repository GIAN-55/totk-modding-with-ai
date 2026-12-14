#!/usr/bin/env python3
"""DSU/cemuhook input configuration helpers for the isolated Eden runtime."""
from __future__ import annotations

from pathlib import Path

import bench_boot

GUID_LOOPBACK = "00000000-0000-0000-0000-00007f000001"

# Switch button names to Eden PadButton enum values. These are enum bitmask
# values, not DSU bit indexes.
DSU_BUTTON_VALUES = {
    "button_a": 0x2000, "button_b": 0x4000, "button_x": 0x1000, "button_y": 0x8000,
    "button_plus": 0x0008, "button_minus": 0x0001,
    "button_dleft": 0x0080, "button_dup": 0x0010, "button_dright": 0x0020, "button_ddown": 0x0040,
    "button_l": 0x0400, "button_r": 0x0800, "button_zl": 0x0100, "button_zr": 0x0200,
    "button_lstick": 0x0002, "button_rstick": 0x0004,
    "button_home": 0x40000, "button_screenshot": 0x80000,
    "button_slleft": 0x0100, "button_srleft": 0x0200,
    "button_slright": 0x0100, "button_srright": 0x0200,
}


def udp_param(**extra) -> str:
    parts = ["engine:cemuhookudp", f"guid:{GUID_LOOPBACK}", "port:26760", "pad:0"]
    parts += [f"{k}:{v}" for k, v in extra.items()]
    return ",".join(parts)


def patch_input_config(config_path: Path) -> None:
    """Map player 0 to the local DSU server in an isolated Eden config.

    Eden rewrites qt-config.ini on exit, so callers must apply this immediately
    before every launch. This function must never be used on the user's real
    Eden configuration.
    """
    config_path = Path(config_path)
    text = config_path.read_text(encoding="utf-8", errors="replace")
    text = bench_boot.force_setting(text, "Controls", "enable_udp_controller", "true")
    text = bench_boot.force_setting(text, "Controls", "udp_input_servers", "127.0.0.1:26760")
    text = bench_boot.force_setting(text, "Controls", "player_0_connected", "true")
    for key, value in DSU_BUTTON_VALUES.items():
        text = bench_boot.force_setting(text, "Controls", f"player_0_{key}", udp_param(button=value))
    text = bench_boot.force_setting(text, "Controls", "player_0_lstick", udp_param(axis_x=0, axis_y=1))
    text = bench_boot.force_setting(text, "Controls", "player_0_rstick", udp_param(axis_x=2, axis_y=3))
    text = bench_boot.force_setting(text, "Controls", "player_0_motionleft", udp_param(motion=0))
    text = bench_boot.force_setting(text, "Controls", "player_0_motionright", udp_param(motion=0))
    config_path.write_text(text, encoding="utf-8", newline="\n")
