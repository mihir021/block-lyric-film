"""Camera speed, light, colour and number of new looks of a finished film, measured the same way as the best videos of this kind.

    .venv/bin/python -I tools/blocklyric/measure.py film.mp4 [more.mp4 ...]        about 1.6 s of work per second of film

What the best ones have (24 Dec 2026):
    ICE "falling in love" (4.6 M views)   speed 1.04 / 1.52   light 110   colour 149   11.1 looks in 10 s
    ICE "Lover Girl" (4.3 M)              speed  .85 / 1.12   light  92   colour 115    4.9
    puffin. "From the Start" (1.3 M)      speed 1.03 / 1.75   light  90   colour 121    5.8
    ours "Fairytale"                      speed  .71 / 1.47   light 101   colour 128    7.0
speed = how far the picture moves from one frame to the next, in % of its width (median / mean of 9 x 9 spots in the middle square);
light and colour 0..255; a new look = more than half of the picture has changed its colours since the last one.
Looks are seen in the middle square: if the same two people always fill it, there are fewer looks than places.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np

cv2.setNumThreads(1)
W, S, R, N = 144, 16, 12, 9                                                    # picture, spot, reach of the search, spots per side
D = 2 * R + 1
SHIFTS = [(dx, dy, slice(max(0, -dy), W - max(0, dy)), slice(max(0, -dx), W - max(0, dx)), slice(max(0, dy), W + min(0, dy)), slice(max(0, dx), W + min(0, dx)))
          for dy in range(-R, R + 1) for dx in range(-R, R + 1)]


def spots(q):
    return q.reshape(N, S, N, S).sum((1, 3))


def counts():
    out = []
    for _, _, ya, xa, _, _ in SHIFTS:
        m = np.zeros((W, W), np.float32)
        m[ya, xa] = 1
        out.append(spots(m))
    return np.array(out)


COUNT = counts()
PENALTY = np.array([.02 * (abs(s[0]) + abs(s[1])) for s in SHIFTS], np.float32)[:, None, None]


def flow(A, B):
    """Median movement of the spots between two pictures, in % of the width."""
    cost, buf = np.empty((len(SHIFTS), N, N), np.float32), np.zeros((W, W), np.float32)
    for k, (_, _, ya, xa, yb, xb) in enumerate(SHIFTS):
        buf[:] = 0
        buf[ya, xa] = np.abs(A[ya, xa] - B[yb, xb])
        cost[k] = spots(buf)
    cost = np.where(COUNT < 110, 1e9, cost / np.maximum(COUNT, 1))
    best, c = (cost + PENALTY).argmin(0), cost.reshape(D, D, N, N)
    var = A.reshape(N, S, N, S).transpose(0, 2, 1, 3).reshape(N, N, -1).var(2)
    out = []
    for i, j in zip(*np.nonzero(var >= 12)):
        iy, ix = divmod(int(best[i, j]), D)
        mid = c[iy, ix, i, j]

        def sub(l, r):
            return max(-.5, min(.5, .5 * (l - r) / (l + r - 2 * mid))) if l + r - 2 * mid > 1e-6 else 0
        sx = sub(c[iy, ix - 1, i, j], c[iy, ix + 1, i, j]) if 0 < ix < D - 1 else 0
        sy = sub(c[iy - 1, ix, i, j], c[iy + 1, ix, i, j]) if 0 < iy < D - 1 else 0
        out.append(np.hypot(ix - R + sx, iy - R + sy))
    return float(np.median(out)) * 100 / W if len(out) >= 6 else 0.0


def _pair(a):
    return flow(*a)


def measure(path):
    cap = cv2.VideoCapture(path)
    fps, n = cap.get(cv2.CAP_PROP_FPS), int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    long, t, first, second = n / fps, .15, {}, {}
    while t < long - .3:
        a = int(t * fps + 1e-6)
        first[a] = t
        second[a + max(1, round(fps / 30))] = a
        t += .125
    pairs, stats, hold, k = [], [], {}, 0
    while cap.grab():
        if k in first or k in second:
            im = cap.retrieve()[1]
            s = min(im.shape[:2])
            y0, x0 = (im.shape[0] - s) // 2, (im.shape[1] - s) // 2
            q = cv2.resize(im[y0:y0 + s, x0:x0 + s], (W, W), interpolation=cv2.INTER_AREA)
            g = q.astype(np.float32) @ np.array([.114, .587, .299], np.float32)
            if k in second and second[k] in hold:
                pairs.append((hold.pop(second[k]), g))
            if k in first:
                f = q.reshape(-1, 3).astype(int)
                mx, mn = f.max(1), f.min(1)
                stats.append((float(g.mean()), float(np.where(mx > 0, (mx - mn) / np.maximum(mx, 1) * 255, 0).mean()), np.bincount((f[:, 2] >> 6) * 16 + (f[:, 1] >> 6) * 4 + (f[:, 0] >> 6), minlength=64) / len(f)))
                hold[k] = g
        k += 1
    with ProcessPoolExecutor(3) as pool:
        v = np.array(list(pool.map(_pair, pairs, chunksize=8)))
    looks, at = 1, stats[0][2]
    for s in stats[1:]:
        if np.abs(s[2] - at).sum() / 2 > .5:
            looks, at = looks + 1, s[2]
    return (f"{path.split('/')[-1]}: {long:.1f} s, speed {np.median(v):.2f} / {v.mean():.2f} % a frame, fast {np.mean(v > 3):.0%}, still {np.mean(v < .1):.0%}, "
            f"light {np.mean([s[0] for s in stats]):.0f}, colour {np.mean([s[1] for s in stats]):.0f}, {looks} looks = {looks / long * 10:.1f} in 10 s")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(measure(p), flush=True)
