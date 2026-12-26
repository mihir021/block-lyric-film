"""Building kit of Propwick: terraced land, houses, trees, lamp posts, garlands, small things of a village. Whole blocks only.

    t = Town(sx, sy, sz, origin)      t.w is the block grid (vox.World), t.s collects the finer parts (sets.Set)
    t.house(...), t.tree(...), t.post(...), t.garland(...), t.fence(...), t.crate(...), t.barrel(...), t.tufts(...)
    t.build("a", paints)              land with baked lamp light + the finer parts
"""
import math

import numpy as np

import blocks as B
import sets as T
import stage as S
import vox

WARM = "#FFB45C"
BULBS = ("#FFD27A", "#FFD27A", "#FF9A5C", "#8FE0D0", "#FF8FA8")


class Town:
    def __init__(self, sx, sy, sz, origin, seed=0):
        self.w, self.s, self.r, self.taken = vox.World(sx, sy, sz, origin), T.Set(), np.random.default_rng(seed), []

    # --- light ---
    def lamp(self, x, y, z, power=1.5, reach=9, colour=WARM, parts=True):
        self.w.soup.lamp((x, y, z), colour, power, reach)
        if parts:
            self.s.lamp((x, y, z), colour, power * .9, 1.6)
        return self

    def lantern(self, x, y, z, size=1.0, power=1.0, reach=7):
        """Hanging lantern, (x, y, z) = its hook."""
        q = size
        self.s.put([(-.16 * q, .16 * q, -.16 * q, .16 * q, -.52 * q, -.14 * q, "paperlight"), (-.21 * q, .21 * q, -.21 * q, .21 * q, -.14 * q, -.05 * q, "iron"), (-.21 * q, .21 * q, -.21 * q, .21 * q, -.60 * q, -.52 * q, "iron"), (-.03 * q, .03 * q, -.03 * q, .03 * q, -.05 * q, .02, "iron")], (x, y, z))
        return self.lamp(x, y, z - .3 * q, power, reach) if power else self

    def post(self, x, y, z=None, tall=2.4, power=1.5):
        """Lamp post in the middle of block (x, y)."""
        z = self.w.ground(x, y) if z is None else z
        c = (x + .5, y + .5, z)
        self.s.put([(-.1, .1, -.1, .1, 0, tall, "post"), (-.3, .3, -.3, .3, tall, tall + .1, "iron"), (-.24, .24, -.24, .24, tall + .1, tall + .66, "paperlight"), (-.34, .34, -.34, .34, tall + .66, tall + .78, "iron"), (-.18, .18, -.18, .18, tall + .78, tall + .9, "iron")], c)
        return self.lamp(c[0], c[1], z + tall + .4, power)

    def garland(self, a, b, sag=.8, step=.7, size=.11, power=.5, colours=BULBS):
        """Rope with coloured bulbs from a to b."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        n = max(int(np.linalg.norm(b - a) / step), 2)
        q = T.hang(a, b, sag, n)
        self.s.add(T.rods(q[:-1], q[1:], .045, "#4A372C"), "soft")
        k = q[1:-1] - [0, 0, size * 1.3]
        col = np.array([B.rgb(colours[i % len(colours)]) for i in range(len(k))])
        self.s.add(T.boxes(k - size, k + size, "flat", col, .85), "light")
        for p in k[::max(int(3 / step), 1)]:
            self.lamp(*p, power, 5)
        return self

    # --- plants ---
    def tree(self, x, y, kind="pine", tall=8, z=None):
        w, z = self.w, self.w.ground(x, y) if z is None else z
        if kind == "pine":
            w.fill((x, y, z), (x + 1, y + 1, z + tall - 1), "logs")
            for k in range(2, tall + 1):
                r = max(0, int(round((tall - k) * .42 + (.9 if (tall - k) % 2 else 0))))
                for i in range(-r, r + 1):
                    m = r if abs(i) < r or r == 0 else r - 1
                    w.fill((x + i, y - m, z + k), (x + i + 1, y + m + 1, z + k + 1), kind)
            return self
        w.fill((x, y, z), (x + 1, y + 1, z + tall - 2), "logs")                                 # round crown
        R = tall * .42
        for i in range(-4, 5):
            for j in range(-4, 5):
                for k in range(-3, 4):
                    if (i * i + j * j) / R ** 2 + (k / (R * .72)) ** 2 < 1 + self.r.uniform(-.25, .1):
                        w.fill((x + i, y + j, z + tall - 1 + k), (x + i + 1, y + j + 1, z + tall + k), kind)
        return self

    def tufts(self, cells, flowers=.3):
        """Grass and flowers on blocks [(x, y, z), ...]."""
        c = np.asarray(cells, float)
        if not len(c):
            return self
        r, n = self.r, len(c)
        for k in range(3):
            p = c + np.stack([r.uniform(.15, .85, n), r.uniform(.15, .85, n), np.zeros(n)], 1)
            h = r.uniform(.22, .55, n)
            self.s.many(p - [.05, .05, 0], p + np.stack([np.full(n, .05), np.full(n, .05), h], 1), "stem", tint=r.uniform(.8, 1.35, (n, 1)) * [1, 1, .9])
        m = r.random(n) < flowers
        p = c[m] + np.stack([r.uniform(.25, .75, m.sum()), r.uniform(.25, .75, m.sum()), np.zeros(m.sum())], 1)
        tint = np.array([B.rgb(q) for q in ("#FF8FB1", "#FFD75E", "#FFFFFF", "#FF7A5C", "#B79BFF")])[r.integers(0, 5, len(p))]
        self.s.many(p - [.04, .04, 0], p + [.04, .04, .5], "stem")
        self.s.many(p + [-.14, -.14, .46], p + [.14, .14, .66], "white", tint=tint)
        return self

    # --- buildings ---
    def flat(self, x0, x1, y0, y1, z, top="turf", under="loam"):
        """Level ground for a house: everything above goes, the ground is filled up."""
        self.w.fill((x0, y0, z), (x1, y1, z + 40), None)
        self.w.fill((x0, y0, z - 5), (x1, y1, z - 1), under)
        self.w.fill((x0, y0, z - 1), (x1, y1, z), top)

    def house(self, x, y, size=(6, 6), floors=1, roof="thatch", wall="timber", ridge="y", lit=.8, faces=("-y", "+x"), z=None, chimney=True, jut=True, door="-y", snow=False):
        """Corner (x, y) = smallest corner. faces: sides with windows. Two floors: the upper one sticks out over the front."""
        w, r, (sx, sy) = self.w, self.r, size
        z = max(w.ground(x + i, y + j) for i in (0, sx - 1) for j in (0, sy - 1)) if z is None else z
        self.taken.append((x - 2, x + sx + 2, y - 2, y + sy + 2))
        self.flat(x - 1, x + sx + 1, y - 2, y + sy + 1, z)
        w.fill((x, y, z - 4), (x + sx, y + sy, z), "crag")
        h0 = 4
        w.fill((x, y, z), (x + sx, y + sy, z + h0), wall if floors == 1 else "plaster")
        w.fill((x, y, z), (x + sx, y + sy, z + 1), "crag")
        for i in (0, sx - 1):
            for j in (0, sy - 1):
                w.fill((x + i, y + j, z), (x + i + 1, y + j + 1, z + h0), "logs")
        front, top = y, z + h0
        if floors == 2:
            front = y - 1 if jut else y
            w.fill((x, front, z + h0), (x + sx, y + sy, z + h0 + 4), wall)
            w.fill((x, front, z + h0), (x + sx, front + 1, z + h0 + 1), "logs")
            for i in (0, sx - 1):
                w.fill((x + i, front, z + h0), (x + i + 1, front + 1, z + h0 + 4), "logs")
            top = z + h0 + 4
        dy = y + sy - front
        wide = sx if ridge == "y" else dy
        for k in range((wide + 3) // 2):
            a, b = k - 1, wide + 1 - k
            if ridge == "y":
                w.fill((x + max(a, 0), front, top + k), (x + min(b, wide), y + sy, top + k + 1), wall)
                for q in (a, b - 1):
                    w.fill((x + q, front - 1, top + k), (x + q + 1, y + sy + 1, top + k + 1), roof)
            else:
                w.fill((x, front + max(a, 0), top + k), (x + sx, front + min(b, wide), top + k + 1), wall)
                for q in (a, b - 1):
                    w.fill((x - 1, front + q, top + k), (x + sx + 1, front + q + 1, top + k + 1), roof)
        if chimney:
            cx, cy = (x + 1, y + sy - 2)
            w.fill((cx, cy, top), (cx + 1, cy + 1, top + wide // 2 + 3), "claybrick")
        if ridge == "y" and wide >= 6:                                         # round window in the gable
            m = x + wide // 2
            self.pane((m - 1 + wide % 2 * 0, front, top + 1), "-y", (2 - wide % 2, 1), r.random() < lit)
        levels = [(z + 1, y)] + ([(z + h0 + 1, front)] if floors == 2 else [])
        for f in faces:
            n = sx if f[1] == "y" else sy
            for lv, (fz, fy) in enumerate(levels):
                spots = range(1, n - 1, 2) if n % 2 else (1, n - 3) if n < 8 else (1, n // 2 - 1, n - 3)
                for i in spots:
                    wd = 1 if n % 2 else 2
                    if f == door and lv == 0 and i == spots[-1]:
                        self.door(x + i, y, z)
                        continue
                    p = {"-y": (x + i, fy, fz), "+y": (x + i, y + sy - 1, fz), "-x": (x, y + i, fz), "+x": (x + sx - 1, y + i, fz)}[f]
                    self.pane(p, f, (wd, 2 if lv == 0 and floors == 2 else 1), r.random() < lit, box=lv == 1 and r.random() < .7)
        return z

    def pane(self, p, f, size=(1, 1), on=True, box=False):
        """Window: lit panes in the wall with a wooden sill, `box` = flowers under it."""
        w, (n, m), (x, y, z) = self.w, size, p
        dx, dy = (n, 1) if f[1] == "y" else (1, n)
        w.fill((x, y, z), (x + dx, y + dy, z + m), "litpane" if on else "window_off")
        yaw, c = {"-y": (0, (x + n / 2, y, z)), "+y": (180, (x + n / 2, y + 1, z)), "-x": (-90, (x, y + n / 2, z)), "+x": (90, (x + 1, y + n / 2, z))}[f]
        q = [(-n / 2 - .12, n / 2 + .12, -.24, 0, -.14, 0, "post"), (-n / 2 - .12, n / 2 + .12, -.14, 0, m, m + .12, "post")]
        if box:
            q += [(-n / 2, n / 2, -.42, -.1, -.34, -.12, "bag")] + [(-n / 2 + .12 + i * .3, -n / 2 + .32 + i * .3, -.40, -.18, -.12, .06 + .07 * (i % 2), "bud" if i % 3 else "bud2") for i in range(int(n / .3))]
        self.s.put(q, c, yaw)
        if on:
            o = np.array([0, -.9, .4]) @ T.yawed(yaw)
            self.lamp(*(np.array(c) + o), .75, 6)
        return self

    def door(self, x, y, z):
        """Door in the -y wall with a lantern beside it and a step."""
        self.s.put([(.06, .94, -.10, 0, 0, 1.9, "bag"), (.16, .84, -.14, 0, .15, .85, "bag_hi"), (.16, .84, -.14, 0, 1.0, 1.75, "bag_hi"), (.70, .80, -.2, 0, .86, .98, "brass"), (-.02, 1.02, -.06, 0, 1.9, 2.04, "post"), (0, 1, -.6, 0, -.01, .14, "stone_lt"), (-.42, -.30, -.42, 0, 1.92, 2.0, "iron")], (x, y, z))
        return self.lantern(x - .36, y - .36, z + 1.95, 1.0, 1.1, 7)

    def fence(self, pts, z=None):
        """Wooden fence along block middles [(x, y), ...]."""
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            n = int(max(abs(x1 - x0), abs(y1 - y0)))
            for i in range(n + 1):
                x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
                g = self.w.ground(x, y) if z is None else z
                self.s.put([(-.12, .12, -.12, .12, 0, 1.0, "post")], (x + .5, y + .5, g))
                if i < n:
                    d = np.array([(x1 - x0) / n, (y1 - y0) / n])
                    a = np.array([x + .5, y + .5])
                    for h in (.42, .78):
                        self.s.add(T.rods([[*a, g + h]], [[*(a + d), g + h]], .11, B.rgb("#7A5236")), "soft")
        return self

    def crate(self, x, y, z, size=.9, yaw=0):
        q = size
        e = .1 * q
        self.s.put([(-q / 2 + .03, q / 2 - .03, -q / 2 + .03, q / 2 - .03, .03, q - .03, "plank_lt"), *[(sx * q / 2 - (e if sx > 0 else 0), sx * q / 2 + (0 if sx > 0 else e), sy * q / 2 - (e if sy > 0 else 0), sy * q / 2 + (0 if sy > 0 else e), 0, q, "post") for sx in (-1, 1) for sy in (-1, 1)],
                    *[(-q / 2, q / 2, -q / 2, q / 2, a, a + e, "post") for a in (0, q - e)]], (x, y, z), yaw)
        return self

    def barrel(self, x, y, z, size=1.0):
        k = size / 16
        self.s.put([(a * k, b * k, c * k, d * k, e * k, f * k, g) for a, b, c, d, e, f, g in [*T.can(0, 0, 0, 13, 5, "bag_hi"), *T.can(0, 0, 3, 5, 5.6, "iron"), *T.can(0, 0, 9, 11, 5.6, "iron"), *T.can(0, 0, 13, 13.6, 4.4, "plank_lt")]], (x, y, z))
        return self

    def build(self, name, p, ambient=(.03, .035, .06), soft="soft", keep=None):
        w = self.w
        a = w.terrain_arrays()
        a = keep(a) if keep else a
        self.land = vox.add(name + "_land", vox.to_mesh(name + "_land", *a), p[soft])
        self.s.build(name + "_parts", p, ambient)
        print(f"  {name}: {len(a[0]) / 1000:.0f}k land quads, {len(w.soup.lamps)} lamps in the land")
        return self


def mountains(name, p, at, scale=4, seed=1, high=20, size=(90, 26), snow=13, gap=9, tree="pine"):
    """A far chain of peaks in bigger blocks, open in the middle."""
    r = np.random.default_rng(seed)
    n, m = size
    w = vox.World(n, m, high + 6, (-n // 2, 0, 0))
    x, y = np.meshgrid(np.arange(n) - n // 2, np.arange(m), indexing="ij")
    h = np.full((n, m), 1.0)
    for _ in range(26):
        cx, cy, a = r.uniform(-n / 2, n / 2), r.uniform(6, m - 3), r.uniform(.55, 1.0)
        a *= np.clip((abs(cx) - gap) / gap, .10, 1)
        h = np.maximum(h, high * a - 1.0 * (abs(x - cx) + abs(y - cy)) + r.uniform(-.7, .7, (n, m)))
    h = np.maximum(h, 2).astype(int)
    top = np.where(h > snow, B.BLOCK_ID["frost"], np.where(h > snow - 5, B.BLOCK_ID["crag"], B.BLOCK_ID[tree]))
    w.heights(h, top, np.where(h > snow - 5, B.BLOCK_ID["crag"], B.BLOCK_ID[tree]), 3, "crag")
    o = vox.add(name, vox.to_mesh(name, *w.terrain_arrays()), p["soft"])
    o.location, o.scale = at, (scale,) * 3
    return o


def clouds(name, p, places, cell=3.0, seed=0, colour="#FFFFFF", under="#C9D6F2", light=.10):
    """Flat clouds of big blocks: places = [(x, y, z, length), ...]"""
    r, lo, hi, col = np.random.default_rng(seed), [], [], []
    for x, y, z, n in places:
        n = int(n)
        for i in range(n):
            for j in range(-2, 3):
                if abs(j) <= 1.2 + 1.3 * math.sin(math.pi * (i + .5) / n) - (r.random() < .25):
                    lo.append((x + (i - n / 2) * cell, y + j * cell, z + (0 if r.random() < .8 else .3 * cell)))
                    hi.append((lo[-1][0] + cell, lo[-1][1] + cell, z + cell * (.55 + .4 * (r.random() < .35))))
                    col.append(B.rgb(colour))
    return T.thing(name, T.boxes(lo, hi, "flat", np.array(col), light), p["soft"], shadow=False, ambient=tuple(.35 * B.lin(B.rgb(under))))
