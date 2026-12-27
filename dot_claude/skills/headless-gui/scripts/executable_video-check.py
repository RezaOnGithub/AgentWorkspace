#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=2"]
# ///
"""Is a recording good? Frame timing, stalls, and optionally how far something moves per frame.

Usage: video-check.py FILE [--sheet OUT.png] [--strip WxH+X+Y] [--max-shift N]

--sheet  twelve frames spread over the file in one picture. LOOK at it: numbers do not show frozen content.
--strip  a strip of the picture that scrolls up (a ruler, text, the page's edge) with nothing else in it.
         Prints how many pixels it moved in each frame. Even motion has one value, or two neighbours; 0 beside
         doubled values is stutter. A pattern that repeats must do so in more than --max-shift (default 24) pixels.
"""
import argparse, collections, re, subprocess
import numpy as np

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("file"); p.add_argument("--sheet"); p.add_argument("--strip"); p.add_argument("--max-shift", type=int, default=24)
a = p.parse_args()
ff = ["ffmpeg", "-v", "error", "-nostdin"]

t = sorted(float(x.strip(",")) for x in subprocess.check_output(
    ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=pts_time", "-of", "csv=p=0", a.file],
    text=True).split())
d = np.diff(t) * 1000
md5 = [l.split(",")[-1] for l in subprocess.check_output(
    ff + ["-i", a.file, "-fps_mode", "passthrough", "-f", "framemd5", "-"], text=True).splitlines() if l[0] != "#"]
same = [x == y for x, y in zip(md5, md5[1:])]
inner = same[same.index(False):len(same) - same[::-1].index(False)] if False in same else []
print(f"{a.file}: {len(t)} frames, {np.median(d):.2f} ms apart (min {d.min():.2f}, max {d.max():.2f}), "
      f"gaps over 1.5x: {(d > 1.5 * np.median(d)).sum()}")
print(f"identical to the frame before: {sum(same)}, of these between the first and last change: {sum(inner)}")

if a.strip:
    w, h, x, y = map(int, re.fullmatch(r"(\d+)x(\d+)\+(\d+)\+(\d+)", a.strip).groups())
    v = np.frombuffer(subprocess.check_output(
        ff + ["-i", a.file, "-vf", f"crop={w}:{h}:{x}:{y}:exact=1,format=gray", "-fps_mode", "passthrough",
              "-f", "rawvideo", "-"]), np.uint8).reshape(-1, h, w).astype(np.float32)
    step = [min(range(a.max_shift + 1), key=lambda s: np.abs(p[s:] - q[:h - s]).mean()) for p, q in zip(v, v[1:])]
    moving = np.flatnonzero(step)
    if len(moving):
        used = step[moving[0]:moving[-1] + 1]
        print(f"moves in frames {moving[0]}-{moving[-1]}, {sum(step)} px in all; pixels per frame:",
              ", ".join(f"{k} px x{n}" for k, n in sorted(collections.Counter(used).items())))
    else:
        print("the strip never moves")

if a.sheet:
    every = max(1, len(t) // 12)
    subprocess.run(ff + ["-y", "-i", a.file, "-vf", f"select=not(mod(n\\,{every})),scale=480:-2,tile=4x3:padding=4",
                         "-frames:v", "1", a.sheet], check=True)
    print("sheet:", a.sheet)
