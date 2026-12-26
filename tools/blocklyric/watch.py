"""Watch the finished film the way a strict viewer would: joins, dark or frozen moments, jumps, speed, sound.

    .venv/bin/python -I tools/blocklyric/watch.py [film.mp4] [--ref reference.mp4]      (about a minute)

Prints what stands out; an empty list under a heading means nothing was found. Run it after every film.py join.
A film that loops is watched once round: its first frames follow the last one as they do on a phone.
BLOCKLYRIC_PROJECT=<name> picks the film (left out: block-lyric).
"""
import argparse
import json
import os
import re
import subprocess
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film  # noqa: E402

cv2.setNumThreads(2)
W = 144


def read(path, again=0, every=1):
    """Middle square of every frame, W x W: mean brightness, difference to the frame before, median flow, all in one pass.
    again: this many first frames are seen once more after the last one (for a loop). every: 2 = every second picture only."""
    n = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    w, h = map(int, n.strip().split(",")[:2])
    side = min(w, h)
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", path, "-vf", (f"select=not(mod(n\\,{every}))," if every > 1 else "") + f"crop={side}:{side},scale={W}:{W}:flags=area,format=bgr24", "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    luma, diff, flow, prev, first = [], [], [], None, []
    while True:
        b = p.stdout.read(W * W * 3)
        if len(b) < W * W * 3:
            if not first or not again:
                break
            b = first.pop(0)
            again -= 1
        elif len(first) < again:
            first.append(b)
        im = np.frombuffer(b, np.uint8).reshape(W, W, 3)
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        luma.append(float(g.mean()))
        if prev is None:
            diff.append(0.0)
            flow.append(0.0)
        else:
            diff.append(float(np.abs(im.astype(np.float32) - prev[0]).mean()))
            f = cv2.calcOpticalFlowFarneback(prev[1], g, None, .5, 3, 21, 3, 5, 1.1, 0)
            flow.append(float(np.median(np.linalg.norm(f, axis=2))) * 100 / W)
        prev = (im.astype(np.float32), g)
    p.wait()
    return np.array(luma), np.array(diff), np.array(flow)


def halves(path, n=2):
    """A film with 60 pictures a second: does every picture take an even share of the movement? A half frame that was not
    really rendered shows as no change, a wrong one as a step that is much bigger than the one beside it."""
    _, diff, flow = read(path)
    a, b = diff[1:-1:2], diff[2::2]                          # whole > half, half > next whole
    m = min(len(a), len(b))
    a, b = a[:m], b[:m]
    moving = a + b > 1.5
    uneven = np.abs(a - b) / np.maximum(a + b, 1e-6)
    bad = [i for i in np.flatnonzero(moving & (uneven > .45))]
    print(f"half frames: {m} looked at, {int(moving.sum())} with movement, uneven share median {np.median(uneven[moving]):.2f}, "
          f"copies (no change at all) {int((np.minimum(a, b) < .02)[moving].sum())}, clearly uneven at film frames {bad[:40]}{' ...' if len(bad) > 40 else ''}")


def runs(mask, least=1):
    """[(first, last)] of every stretch of True."""
    e = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return [(int(a), int(b - 1)) for a, b in zip(e[::2], e[1::2]) if b - a >= least]


def sound(path):
    r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    tail = r[r.rfind("Summary"):]
    get = lambda k: float(re.search(k + r":\s+(-?[\d.]+)", tail).group(1))
    return get("I"), get("LRA"), get("Peak")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("film", nargs="?", default=os.path.join(film.PROJECT, "renders", film.NAME + "_9x16.mp4"))
    a.add_argument("--ref", default=os.path.join(film.ROOT, "reference", "block-lyric-ref.mp4"))
    o = a.parse_args()
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", o.film], capture_output=True, text=True).stdout)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    s = next((s for s in info["streams"] if s["codec_type"] == "audio"), {})
    print(f"file: {v['width']}x{v['height']} {v['codec_name']} {v['pix_fmt']} {v.get('color_space')} {v['r_frame_rate']} fps, {v.get('nb_frames')} frames, {float(info['format']['duration']):.2f} s, "
          f"{s.get('codec_name')} {s.get('sample_rate')}, {int(info['format']['size']) / 1e6:.1f} MB")
    loop = 8 if film.CONFIG.get("picture_loop", film.CONFIG.get("loop")) else 0
    every = max(1, round(eval(v["r_frame_rate"].replace("/", "*1./")) / 30))                # everything below is told in film frames (30 a second)
    if every > 1:
        halves(o.film)
    luma, diff, flow = read(o.film, loop, every)
    if loop:
        end = len(luma) - loop
        k = range(end - 6, end + loop)
        print(f"loop: change per frame", " ".join(("| " if i == end else "") + f"{diff[i]:.1f}" for i in k), "  speed", " ".join(("| " if i == end else "") + f"{flow[i]:.1f}" for i in k),
              "  light", " ".join(("| " if i == end else "") + f"{luma[i]:.0f}" for i in k))
        luma, diff, flow = luma[:end], diff[:end], flow[:end]
    n = len(luma)
    print("dark frames (mean under 12 of 255):", runs(luma < 12))
    print("frozen (no change for 4 frames or more):", runs(diff[1:] < .02, 4))
    # a jump is a frame that differs much more from the one before than its neighbours do
    around = np.array([np.median(np.r_[diff[max(1, i - 4):i], diff[i + 1:i + 5]]) for i in range(n)])
    odd = [i for i in range(2, n - 2) if diff[i] > 8 and diff[i] > 1.8 * around[i]]
    print("jumps (frame: change against its neighbours):", {i: (round(float(diff[i]), 1), round(float(around[i]), 1)) for i in odd})
    for x, y, mid, half in film.SEAM:
        k = range(mid - half - 3, mid + half + 4)
        print(f"join {x}>{y} at {mid}: change per frame", " ".join(f"{diff[i]:.1f}" for i in k), "| speed", " ".join(f"{flow[i]:.1f}" for i in k), "| light", " ".join(f"{luma[i]:.0f}" for i in k))
    calm = [(i, float(flow[i:i + 30].mean())) for i in range(0, n - 180, 15)]
    print("calm seconds before the last six (median speed under .25 % of the width a frame):", [f"{i / 30:.1f}s {m:.2f}" for i, m in calm if m < .25])
    rows = [("ours", flow, luma, sound(o.film))]
    if os.path.exists(o.ref):
        rl, _, rf = read(o.ref)
        rows.insert(0, ("reference", rf, rl, sound(o.ref)))
    for name, f, l, (i, lra, peak) in rows:
        f = f[1:]
        print(f"{name:10s} speed median {np.median(f):.2f} mean {f.mean():.2f} | still {np.mean(f < .1):.0%} drift {np.mean((f >= .1) & (f < 1)):.0%} moving {np.mean((f >= 1) & (f < 3)):.0%} whip {np.mean(f >= 3):.0%}"
              f" | light {l.mean():.0f} | {i:.1f} LUFS, range {lra:.1f} LU, peak {peak:.1f} dB")


if __name__ == "__main__":
    main()
