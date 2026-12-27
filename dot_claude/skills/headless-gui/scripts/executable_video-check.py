#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=2"]
# ///
"""Is a recording good? Frame timing, stalls, and optionally how far something moves per frame.

Usage: video-check.py FILE [--sheet OUT.png] [--strip WxH+X+Y] [--max-shift N]

--sheet  up to twelve frames spread over the file in one picture. LOOK at it: numbers do not show frozen content.
--strip  a strip of the picture that scrolls up (a ruler, text, the page's edge) with nothing else in it.
         Prints how many pixels it moved in each frame. At full speed, even motion has one value or two neighbours;
         0 beside doubled values is stutter. --max-shift (default 24) is the largest step looked for: raise it for
         faster motion, but keep it below the distance at which the pattern in the strip repeats.
Repeated frames are only counted in lossless captures: encoding hides them.
"""
import argparse, collections, re, subprocess, sys
import numpy as np

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("file"); p.add_argument("--sheet"); p.add_argument("--strip"); p.add_argument("--max-shift", type=int, default=24)
a = p.parse_args()
ff = ["ffmpeg", "-v", "error", "-nostdin"]
probe = lambda what: subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", what,
                                              "-of", "csv=p=0", a.file], text=True).split()
t = sorted(float(x.strip(",")) for x in probe("packet=pts_time"))
if len(t) < 3:
    sys.exit(f"{a.file}: only {len(t)} frames")
d = np.diff(t) * 1000
print(f"{a.file}: {len(t)} frames, {np.median(d):.2f} ms apart (min {d.min():.2f}, max {d.max():.2f}), "
      f"gaps over 1.5x: {(d > 1.5 * np.median(d)).sum()}")
if probe("stream=pix_fmt")[0].startswith(("gbr", "rgb", "bgr")):          # what record.sh writes
    md5 = [l.split(",")[-1] for l in subprocess.check_output(
        ff + ["-i", a.file, "-fps_mode", "passthrough", "-f", "framemd5", "-"], text=True).splitlines() if l[0] != "#"]
    same = [x == y for x, y in zip(md5, md5[1:])]
    if all(same):
        print("NOTHING CHANGES in this recording")
    else:
        inner = same[same.index(False):len(same) - same[::-1].index(False)]
        print(f"identical to the frame before: {sum(same)}, of these between the first and last change: {sum(inner)}")
else:
    print("repeated frames: not counted in an encoded file, check the capture")

count = lambda steps: ", ".join(f"{k} px x{n}" for k, n in sorted(collections.Counter(steps).items()))
if a.strip:
    w, h, x, y = map(int, re.fullmatch(r"(\d+)x(\d+)\+(\d+)\+(\d+)", a.strip).groups())
    v = np.frombuffer(subprocess.check_output(
        ff + ["-i", a.file, "-vf", f"crop={w}:{h}:{x}:{y}:exact=1,format=gray", "-fps_mode", "passthrough",
              "-f", "rawvideo", "-"]), np.uint8).reshape(-1, h, w).astype(np.float32)
    limit = min(a.max_shift, h - 8)
    step, doubtful = [], 0
    for f, g in zip(v, v[1:]):
        err = [np.abs(f[s:] - g[:h - s]).mean() for s in range(limit + 1)]
        s = int(np.argmin(err)); step.append(s)
        doubtful += s == limit or (err[0] > 1 and err[s] > err[0] / 2)    # at the limit, or hardly better than no motion
    moving = np.flatnonzero(step)
    if len(moving):
        usual = collections.Counter(step[i] for i in moving).most_common(1)[0][0]
        full = [i for i in moving if step[i] == usual]                    # leaves out a soft start and stop
        print(f"strip: moves in frames {moving[0]}-{moving[-1]}, {sum(step)} px in all")
        print(f"at full speed (frames {full[0]}-{full[-1]}):", count(step[full[0]:full[-1] + 1]))
    else:
        print("the strip never moves")
    if doubtful:
        print(f"WARNING: {doubtful} steps do not match well, do not trust the values: something else is in the strip, "
              f"or it moves more than {limit} px a frame (--max-shift)")

if a.sheet:
    pick = sorted({round(i) for i in np.linspace(0, len(t) - 1, 12)})
    subprocess.run(ff + ["-y", "-i", a.file, "-vf", "select=" + "+".join(f"eq(n\\,{i})" for i in pick) +
                         ",scale=480:-2,tile=4x3:padding=4", "-frames:v", "1", a.sheet], check=True)
    print("sheet:", a.sheet)
