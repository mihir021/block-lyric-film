"""Second choice for a change of scene (first choice: a door in one unbroken world, see references/cuts.md of the skill block-lyric-film). In both scenes the same wall of 10 x 18 blocks stands right in front of the lens at the joint, so the two
pictures are equal there, whatever each scene does. It is made of something that belongs to the scene (earth, fire, blossom ...).

    joints.cover(cam, "ab", "out", spot=(x, y, z))      in the scene that ends:   the wall comes  (cam = the Fly, after all its keys and arcs)
    joints.cover(cam, "ab", "in", at=(540, 700))        in the scene that begins: the wall goes
spot: world point the wall grows out of or shrinks into (follows the camera); at: the same as a place in the 1080 x 1920 picture.
The wall covers the whole picture from 2 frames before to 2 frames after the joint; coming and going take `long` seconds more.
Ways: push (grows out of / shrinks into the spot), blocks (cells pop up one by one / vanish), burst (cells fly past the lens),
      drop (cells fall down), slide (from the right to the left), fall (a sheet falls from above / on downwards)
"""
import math

import numpy as np

import blocks as B
import sets as T
import stage as S
import timing

#     frame comes from film.json; tile, tint, light, way out, way in, seconds out, seconds in
WALL = {k: tuple(v) for k, v in timing.CONFIG.get("joints", {}).items()}          # film.json: "joints": {"ab": ["loam", "#C9A79C", 0.30, "push", "burst", 0.16, 0.26]}
NX, NY, D = 10, 18, .30


def middle(key):
    return next(m for a, b, m, _ in timing.CONFIG["seams"] if a + b == key) / 30


def cover(cam, key, side, spot=None, at=None, long=None):
    tile, tint, light, way_out, way_in, lo, li = WALL[key]
    mid, coming = middle(key), side == "out"
    way, long = (way_out if coming else way_in), long or (lo if coming else li)
    hold = 2.6 / 30
    t0, t1 = (mid - hold - long, mid + 1) if coming else (mid - 1, mid + hold + long)
    r = np.random.default_rng(sum(map(ord, key)))
    i, j = (v.ravel() for v in np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij"))
    n = NX * NY
    c = 2 * 9 / 16 / (NX - .7)                                              # cell size; picture height = 2, width = 1.125
    x, y = (i - (NX - 1) / 2) * c, (j - (NY - 1) / 2) * c
    order = .6 * np.hypot(x, y) / 1.2 + .4 * r.random(n) if "blocks" in (way_out, way_in) or "push" in (way_out, way_in) else r.random(n)
    dirs = np.stack([x, y], 1) / np.maximum(np.hypot(x, y), .12)[:, None]
    spin = r.uniform(-1, 1, n)
    tone = r.uniform(.84, 1.06, (n, 1)) * np.ones(3)
    box = T.boxes([(-.5, -.5, -.5)], [(.5, .5, .5)], tile, B.rgb(tint), light)
    mat = S.matter(f"joint_{key}_{side}", power=True, skin=.02, noise=.03, grain=0.0 or 40.0, haze=False)

    def pose(t):
        row = cam.at(t)
        a, b, f = cam.axes(row)
        k = math.tan(math.radians(row[6]) / 2)
        u = float(np.clip((t - t0) / long, 0, 1)) if coming else float(np.clip((mid + hold + long - t) / long, 0, 1))        # 1 = covers all
        v = 1 - u
        px, py, s, near, turn = x.copy(), y.copy(), np.ones(n), np.ones(n), np.zeros(n)
        if way == "push" and u < 1:
            q = at
            if spot is not None:
                w = cam.project(t, np.atleast_2d(np.asarray(spot, float)))[0]
                q = (w[0], w[1]) if np.isfinite(w[0]) else (540, 960)
            q = q or (540, 960)
            cx, cy = (q[0] - 540) / 960, (960 - q[1]) / 960
            w = np.clip(u * 1.55 - .55 * order, 0, 1)                     # a swarm: every block starts at another moment, the middle ones first
            z = np.exp(-3.4 * (1 - w) ** 1.1) * (w > 0)
            px, py = cx * (1 - w) + px * z * (1 + .5 * (1 - w)) + .10 * spin * z * (1 - w), cy * (1 - w) + py * z * (1 + .5 * (1 - w)) + .10 * np.roll(spin, 7) * z * (1 - w)
            s, turn, near = z * (1 + .35 * (1 - w)), 1.5 * spin * (1 - w), 1 - .25 * (1 - w) * order
        elif way == "blocks":
            q = np.clip((u * 1.45 - order * 1.0) / .42, 0, 1)
            s = S.pop(q, 1.4) * (q > 0)
            turn = (1 - q) * 1.4 * spin
        elif way == "burst" and u < 1:
            e = v ** 1.25
            px, py = px + dirs[:, 0] * e * (1.1 + .7 * order), py + dirs[:, 1] * e * (1.1 + .7 * order)
            near = 1 - .62 * e * (.5 + .5 * order)
            s, turn = 1 - .45 * v, 2.2 * v * spin
        elif way == "drop" and u < 1:
            q = np.clip(v * 1.35 - order * .35, 0, 1)
            py, px = py - 3.4 * q ** 2, px + .25 * q * spin
            turn = 3 * q * spin
            s = 1 - .25 * q
        elif way == "slide":
            px = px + (1.35 * v ** 1.2 if coming else -1.35 * v ** 1.2)
        elif way == "fall":
            py = py + (2.4 * v ** .8 if coming else -2.4 * v ** 1.4)
        P = row[:3] + (D * near)[:, None] * (f + k * (px[:, None] * a + py[:, None] * b))
        ca, sa = np.cos(turn)[:, None], np.sin(turn)[:, None]
        ax = np.stack([a * ca + b * sa, np.broadcast_to(f, (n, 3)), b * ca - a * sa], 1)
        big = D * near * k * c * s * (1.004 if u >= 1 else .985)
        return {"at": P, "size": np.stack([big, big * .5, big], 1), "axes": ax, "power": np.ones(n)}
    return S.Crowd(f"joint_{key}_{side}", box, n, pose, mat, tint=tone, span=(t0 + 1e-4, t1))
