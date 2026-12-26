"""How fast, bright and colourful a film is, measured exactly like the reference videos of 26 Dec 2026 (refsheet.js in the browser).

    .venv/bin/python -I tools/blocklyric/pace.py film.mp4 [more.mp4 ...]

The whole picture is pressed into 144 x 144; 7 x 7 spots look for themselves in the picture 1/30 s earlier. speed = mean way of the spots in %
of the picture side. The numbers are NOT those of measure.py (another method): compare them only with REFS below.
"""
import subprocess
import sys

import cv2
import numpy as np

cv2.setNumThreads(1)
N, R, B = 144, 10, 16
SPOTS = [(x, y) for y in range(R, N - R - B + 1, 18) for x in range(R, N - R - B + 1, 18)]
G = np.arange(-R, R + 1)
FAR = (.05 * (G[None, :] ** 2 + G[:, None] ** 2)).astype(np.float32)
#        speed median, mean, light, colour; first three seconds: speed
REFS = {"1 portal chain, 23.8 s": (1.59, 1.75, 71, 126, 1.7), "2 story of two, 40.7 s": (2.17, 2.36, 137, 88, 3.5), "3 word signs, 60.1 s": (1.37, 1.61, 92, 132, 2.6)}


def frames(path, fps=30):
    """Every picture at 30 a second, N x N, BGR."""
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-i", path, "-an", "-vf", f"fps={fps},scale={N}:{N}:flags=area,format=bgr24", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    while len(b := p.stdout.read(N * N * 3)) == N * N * 3:
        yield np.frombuffer(b, np.uint8).reshape(N, N, 3)
    p.wait()


def way(g, old):
    out = []
    for x, y in SPOTS:
        q = g[y:y + B, x:x + B]
        if int(q.max()) - int(q.min()) < 14:
            continue
        d = np.abs(np.lib.stride_tricks.sliding_window_view(old[y - R:y + B + R, x - R:x + B + R], (B, B))[:, :, ::2, ::2].astype(np.int16) - q[::2, ::2]).sum((2, 3)) + FAR
        i, j = divmod(int(d.argmin()), 2 * R + 1)
        out.append(np.hypot(i - R, j - R))
    return 100 * float(np.mean(out)) / N if out else 0.0


def measure(path):
    """-> speed, change, light, colour of every picture (30 a second). path: a film, or its pictures N x N (gate.py has them already)."""
    speed, change, light, colour, old = [], [], [], [], None
    for im in frames(path) if isinstance(path, str) else path:
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        speed.append(way(g, old) if old is not None else 0.0)
        change.append(float(np.abs(g.astype(np.int16) - old).mean()) if old is not None else 0.0)
        light.append(float(g.mean()))
        colour.append(float(cv2.cvtColor(im, cv2.COLOR_BGR2HSV)[..., 1].mean()))
        old = g
    return tuple(np.array(v) for v in (speed, change, light, colour))


def row(s, c, l, k):
    return float(np.median(s[1:])), float(s[1:].mean()), float(l.mean()), float(k.mean()), float(s[1:91].mean())


if __name__ == "__main__":
    line = "{:44s} speed {:.2f} / {:.2f}   light {:4.0f}   colour {:4.0f}   first 3 s {:.1f}"
    for k, v in REFS.items():
        print(line.format("reference " + k, *v))
    for p in sys.argv[1:]:
        m = measure(p)
        print(line.format(p.split("/")[-1][:44], *row(*m)))
        print("   second:speed/light", " ".join(f"{i}:{m[0][i * 30:i * 30 + 30].mean():.1f}/{m[2][i * 30:i * 30 + 30].mean():.0f}" for i in range(len(m[0]) // 30)))
