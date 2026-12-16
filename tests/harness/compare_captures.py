#!/usr/bin/env python3
"""Compare two captures numerically: mean RGB of the sky band (top 40%)
and whole-frame stats. Usage: compare_captures.py A.png B.png
Prints per-image stats and deltas. No PIL needed: ffmpeg -> raw rgb24."""
import subprocess, sys, struct

FFMPEG = "ffmpeg"

def raw_pixels(path):
    out = subprocess.run(
        [FFMPEG, "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True).stdout
    # probe size via ffmpeg -i stderr is fragile; use fixed probe with scale
    info = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True).stderr
    w = h = None
    for line in info.splitlines():
        if "Video:" in line:
            # e.g. "Stream #0:0: Video: png, rgb24(pc), 464x254"
            import re
            m = re.search(r"(\d{2,5})x(\d{2,5})", line)
            if m:
                w, h = int(m.group(1)), int(m.group(2))
    if not w:
        raise RuntimeError(f"cannot parse size for {path}")
    return out, w, h

def stats(path):
    data, w, h = raw_pixels(path)
    n = w * h
    sky_rows = int(h * 0.4)
    # whole frame sums
    sr = sg = sb = 0
    kr = kg = kb = 0  # sky band
    cnt = 0
    kcnt = 0
    i = 0
    for y in range(h):
        row = data[y * w * 3:(y + 1) * w * 3]
        # sample every 4th pixel for speed
        for x in range(0, w * 3, 12):
            r, g, b = row[x], row[x + 1], row[x + 2]
            sr += r; sg += g; sb += b; cnt += 1
            if y < sky_rows:
                kr += r; kg += g; kb += b; kcnt += 1
        i += 1
    return {
        "w": w, "h": h,
        "frame_mean": (sr / cnt, sg / cnt, sb / cnt),
        "sky_mean": (kr / kcnt, kg / kcnt, kb / kcnt),
        "sky_rb": (kr / kcnt) - (kb / kcnt),
    }

if __name__ == "__main__":
    a, b = sys.argv[1], sys.argv[2]
    sa, sb = stats(a), stats(b)
    for name, s in (("A", sa), ("B", sb)):
        print(f"{name} {name== 'A' and a or b} {s['w']}x{s['h']}")
        print(f"  frame_mean RGB=({s['frame_mean'][0]:.1f},{s['frame_mean'][1]:.1f},{s['frame_mean'][2]:.1f})")
        print(f"  sky_mean   RGB=({s['sky_mean'][0]:.1f},{s['sky_mean'][1]:.1f},{s['sky_mean'][2]:.1f})  R-B={s['sky_rb']:.1f}")
    print(f"  delta sky R-B: {sb['sky_rb'] - sa['sky_rb']:+.1f}")
    print(f"  delta frame   : {sum(abs(sb['frame_mean'][i]-sa['frame_mean'][i]) for i in range(3)):.1f}")
