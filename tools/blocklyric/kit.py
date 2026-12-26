"""Emberholm building kit: houses, trees, lamps, strings of bulbs, boats, piers. All our own designs.

Each function returns a Soup modelled around its own origin (ground level, front towards -y).
Place it with World.place(model, (x, y, z), turn, solid=model.solid).
"""
import numpy as np
from vox import Soup

BULBS = ["#FFC46B", "#FFE2A8", "#FF8C5A"]


def _bulb(s, p, r=0.09, c="#FFD08A", e=1.0):
    s.box((p[0] - r, p[1] - r, p[2] - r), (p[0] + r, p[1] + r, p[2] + r), "flat", c, e)


def lantern(s, p, scale=1.0, power=1.1, reach=8, hang=True, color="amber"):
    """A copper hood over a glowing glass box."""
    x, y, z = p
    k = 0.22 * scale
    s.box((x - k, y - k, z - 2 * k), (x + k, y + k, z + k), "flat", "#FFC873", 1.0)
    for dx in (-k, k):
        for dy in (-k, k):
            s.box((x + dx - .035, y + dy - .035, z - 2 * k), (x + dx + .035, y + dy + .035, z + k), "flat", "bronze")
    s.box((x - k * 1.5, y - k * 1.5, z + k), (x + k * 1.5, y + k * 1.5, z + k * 1.5), "flat", "copper_dk")
    s.box((x - k * .8, y - k * .8, z + k * 1.5), (x + k * .8, y + k * .8, z + k * 2.1), "flat", "copper")
    s.box((x - k * 1.25, y - k * 1.25, z - 2.35 * k), (x + k * 1.25, y + k * 1.25, z - 2 * k), "flat", "bronze")
    if hang:
        s.box((x - .03, y - .03, z + k * 2.1), (x + .03, y + .03, z + k * 3.2), "flat", "bronze")
    s.lamp((x, y, z), color, power, reach)


def lamp_post(h=3.2, arms=1, snow=True, power=1.5, reach=7):
    s = Soup()
    s.box((-.28, -.28, 0), (.28, .28, .35), "flat", "slate_dk")
    s.box((-.11, -.11, .35), (.11, .11, h), "flat", "plum_dk")
    s.box((-.17, -.17, h - .1), (.17, .17, h + .12), "flat", "copper")
    for k in range(arms):
        d = 1 if k == 0 else -1
        s.box((0, -.07, h - .28), (.78 * d, .07, h - .14), "flat", "plum_dk")
        lantern(s, (.68 * d, 0, h - .85), 1.0, power, reach)
    if snow:
        s.box((-.2, -.2, h + .12), (.2, .2, h + .22), "flat", "snow")
    s.solid = ((-.3, -.3, 0), (.3, .3, .3))
    return s


def string_lights(a, b, sag=1.2, gap=0.55, seed=0, power=0.28, every=4, flags=False):
    """Bulbs on a wire from a to b (world points)."""
    r = np.random.default_rng(seed)
    a, b = np.array(a, float), np.array(b, float)
    n = max(3, int(np.linalg.norm(b - a) / gap))
    t = np.linspace(0, 1, n + 1)
    pts = a + (b - a) * t[:, None]
    pts[:, 2] -= sag * 4 * t * (1 - t)
    s = Soup()
    for i in range(n):
        m = (pts[i] + pts[i + 1]) / 2
        h = np.abs(pts[i + 1] - pts[i]) / 2 + 0.018
        s.box(m - h, m + h, "flat", "ink")
        c = BULBS[(i + seed) % 3]
        s.box(pts[i] - (.05, .05, .13), pts[i] + (.05, .05, 0), "flat", "copper_dk", faces="xXyY")
        _bulb(s, pts[i] - (0, 0, .2), .085, c, 1.0)
        if i % every == every // 2:
            s.lamp(pts[i] - (0, 0, .3), "amber", power, 5)
    return s


def fir(h=9, r=3, seed=0, snow=1.0, detail=True, lights=0):
    """Dark fir built from stacked cross-shaped shelves, each with its own snow slab."""
    g = np.random.default_rng(seed)
    s = Soup()
    s.box((-.4, -.4, 0), (.4, .4, 2), "bark")
    z, n = 1.2, max(4, int(h * 0.9))
    dz = (h - 1.2) / n
    for i in range(n):
        f = 1 - i / n
        q = max(.5, round((r * f + (.35 if i % 2 else -.15)) * 2) / 2)
        c = max(.5, q - (1 if q > 1.5 else .5))
        t = 1 + g.uniform(-.10, .08)
        for hx, hy in ((q, c), (c, q)):
            s.box((-hx, -hy, z), (hx, hy, z + dz * .86), "fir", (t, t, t), split=detail)
            if snow and g.random() < snow:
                k = .06
                s.box((-hx + k, -hy + k, z + dz * .86), (hx - k, hy - k, z + dz * .86 + .15), "snow" if detail else "flat", (1, 1, 1) if detail else "snow", split=detail, faces="xXyYZ")
        if lights and i < n - 1:
            for a in np.linspace(0, 2 * np.pi, max(4, int(q * lights)), endpoint=False) + i * .7:
                m = max(abs(np.cos(a)), abs(np.sin(a)))
                _bulb(s, (np.cos(a) / m * q * .96, np.sin(a) / m * c * 1.02, z + dz * .4 + .1 * np.sin(5 * a)), .09, BULBS[int(a * 3) % 3])
            if i % 3 == 0:
                for dx, dy in ((q + .6, 0), (-q - .6, 0), (0, q + .6), (0, -q - .6)):
                    s.lamp((dx, dy, z + .4), "amber", .35, 5)
        z += dz
    s.solid = ((-1, -1, 0), (1, 1, h * .75))
    return s


def maple(h=6, r=2.6, seed=0, tile="maple", snow=0.0, lamps=0, tint=(1, 1, 1)):
    """Round-headed tree made from overlapping leaf blocks, with a forked trunk."""
    g = np.random.default_rng(seed)
    s = Soup()
    s.box((-.45, -.45, 0), (.45, .45, h * .55), "bark")
    s.box((-.45, -.3, h * .38), (1.3, .3, h * .5), "bark")
    s.box((1.0, -.3, h * .45), (1.5, .3, h * .72), "bark")
    lumps = [(0, 0, h * .78, r, r * .72)] + [(g.uniform(-1, 1) * r * .75, g.uniform(-1, 1) * r * .75, h * g.uniform(.62, .98), r * g.uniform(.45, .7), r * g.uniform(.35, .5)) for _ in range(6)]
    for x, y, z, a, b in lumps:
        x, y, z, a, b = (round(v * 2) / 2 for v in (x, y, z, a, b))
        t = np.array(tint) * (1 + g.uniform(-.12, .08))
        s.box((x - a, y - a + .5, z - b), (x + a, y + a - .5, z + b), tile, t)
        s.box((x - a + .5, y - a, z - b + .25), (x + a - .5, y + a, z + b - .25), tile, t)
        s.box((x - a + .5, y - a + .5, z + b), (x + a - .5, y + a - .5, z + b + .5), tile, t * 1.05)
        if snow and g.random() < snow:
            s.box((x - a + .6, y - a + .6, z + b + .5), (x + a - .6, y + a - .6, z + b + .66), "snow", faces="xXyYZ")
    for i in range(lamps):
        a = g.uniform(0, 6.28)
        lantern(s, (np.cos(a) * r * .8, np.sin(a) * r * .8, h * .45 + g.uniform(-.4, .5)), .9, .8, 7)
    s.solid = ((-1.5, -1.5, h * .5), (1.5, 1.5, h))
    return s


def house(w=7, d=6, floors=2, seed=0, roof="roof", snow=1.0, bulbs=True, lit=0.8, chimney=True, wall="plaster", steep=0.75, open_window=None):
    """Emberholm house: stone foot, plum timber frame, upper floor that juts out, steep copper roof
    with a green ridge. w along x (the gable side is the front, towards -y), d along y.
    open_window=(x, z, w, h) leaves a hole in the front wall for the camera."""
    g = np.random.default_rng(seed)
    s = Soup()
    H = 3.0
    out = 0.0
    hw, hd = w / 2, d / 2
    s.box((-hw - .15, -hd - .15, -1), (hw + .15, hd + .15, .5), "stonebrick")
    for f in range(floors):
        z0, z1 = .5 + f * H, .5 + (f + 1) * H
        out = .45 if f else 0
        a, b = hw + out, hd + out
        if f:
            s.box((-a - .1, -b - .1, z0 - .3), (a + .1, b + .1, z0), "beam")
            for x in np.arange(-a + .4, a, 1.2):
                s.box((x - .15, -b - .05, z0 - .65), (x + .15, -b + .45, z0 - .3), "flat", "plum_dk")
        if open_window and f == open_window[4]:
            ox, oz, ow, oh = open_window[:4]
            s.box((-a, -b, z0), (ox - ow / 2, -b + .3, z1), wall)
            s.box((ox + ow / 2, -b, z0), (a, -b + .3, z1), wall)
            s.box((ox - ow / 2, -b, z0), (ox + ow / 2, -b + .3, oz - oh / 2), wall)
            s.box((ox - ow / 2, -b, oz + oh / 2), (ox + ow / 2, -b + .3, z1), wall)
            s.box((-a, -b + .3, z0), (-a + .3, b, z1), wall)
            s.box((a - .3, -b + .3, z0), (a, b, z1), wall)
            s.box((-a, b - .3, z0), (a, b, z1), wall)
        else:
            s.box((-a, -b, z0), (a, b, z1), wall, faces="xXyY")
        for x in (-a, a):
            for y in (-b, b):
                s.box((x - .2, y - .2, z0), (x + .2, y + .2, z1), "beam", faces="xXyY")
        for y, dy in ((-b, -1), (b, 1)):
            s.box((-a, y - .08, z1 - .25), (a, y + .08, z1), "flat", "plum_dk")
            n = max(1, int((2 * a - 1) // 2.2))
            for i in range(n):
                x = (i - (n - 1) / 2) * 2.2
                if f == 0 and dy < 0 and i == n // 2:
                    s.box((x - .6, y - .12, .5), (x + .6, y, 2.6), "plank_v", (1.2, .8, .7))
                    s.box((x - .75, y - .16, 2.6), (x + .75, y, 2.8), "flat", "plum_dk")
                    s.box((x + .32, y - .2, 1.4), (x + .42, y - .12, 1.6), "flat", "copper_hi")
                    lantern(s, (x + 1.05, y - .42, 2.5), .8, .9, 7)
                    continue
                if open_window and f == open_window[4] and dy < 0 and abs(x - open_window[0]) < open_window[2] / 2 + .7:
                    continue
                self_window(s, (x, y, (z0 + z1) / 2 - .05), dy, 0, g.random() < lit)
        for x, dx in ((-a, -1), (a, 1)):
            s.box((x - .08, -b, z1 - .25), (x + .08, b, z1), "flat", "plum_dk")
            n = max(1, int((2 * b - 1) // 2.4))
            for i in range(n):
                self_window(s, (x, (i - (n - 1) / 2) * 2.4, (z0 + z1) / 2 - .05), dx, 1, g.random() < lit)
    z = .5 + floors * H
    a, b = hw + out, hd + out
    s.box((-a - .05, -b - .05, z - .1), (a + .05, b + .05, z + .1), "beam")
    k, x = 0, a + .75
    step = .5
    while x > .25:
        zz = z + k * steep - .25
        for sg in (-1, 1):
            lo, hi = sorted((sg * x, sg * (x - step - .25)))
            s.box((lo, -b - .8, zz), (hi, b + .8, zz + steep), roof)
            if snow and g.random() < snow:
                e = g.uniform(-.12, .1, 2)
                lo2, hi2 = sorted((sg * (x + .06), sg * (x - step - .02)))
                s.box((lo2, -b - .84 + max(e[0], 0), zz + steep), (hi2, b + .84 + min(e[1], 0), zz + steep + .17), "snow", faces="xXyYZ")
            if bulbs:
                for y in (-b - .86,):
                    _bulb(s, (sg * (x - .1), y, zz + .12), .085, BULBS[k % 3])
        if x - step > .3:
            s.box((-(x - step), -b - .02, zz), (x - step, b + .02, zz + steep), "plank", faces="yY")
        x -= step
        k += 1
    top = z + k * steep - .25
    s.box((-.32, -b - .9, top - .15), (.32, b + .9, top + .25), "roof_patina")
    s.box((-.2, -b - 1.0, top - .2), (.2, -b - .8, top + .7), "flat", "patina")
    if snow:
        s.box((-.34, -b - .92, top + .25), (.34, b + .92, top + .42), "snow", faces="xXyYZ")
    self_window(s, (0, -b - .02, z + 1.2), -1, 0, True, .9)
    if bulbs:
        for xx in np.arange(-a - .5, a + .6, .5):
            _bulb(s, (xx, -b - .9, z - .32 + .06 * np.sin(xx * 5)), .08, BULBS[int(xx * 2) % 3])
        for xx in np.arange(-a, a + .1, 2.5):
            s.lamp((xx, -b - 1.5, z - .4), "amber", .3, 4)
    if chimney:
        cx, cy = a * .5, b * .35
        s.box((cx - .55, cy - .55, z), (cx + .55, cy + .55, top + .6), "claybrick")
        s.box((cx - .7, cy - .7, top + .6), (cx + .7, cy + .7, top + .85), "flat", "bronze")
        if snow:
            s.box((cx - .68, cy - .68, top + .85), (cx + .68, cy + .68, top + 1.0), "flat", "snow", faces="xXyYZ")
        s.smoke = (cx, cy, top + 1.1)
    s.solid = ((-a, -b, 0), (a, b, z + 1))
    s.top = top
    return s


def self_window(s, p, side, axis, lit=True, size=1.15):
    """A framed window on a wall. axis 0: wall faces y, axis 1: wall faces x."""
    x, y, z = p
    k = size / 2
    t = .07 * side
    if axis == 0:
        s.box((x - k, y, z - k), (x + k, y + t, z + k), "window" if lit else "window_off", split=False, faces="yY")
        s.box((x - k - .12, y, z - k - .16), (x + k + .12, y + 3.2 * t, z - k), "flat", "plum_dk")
        s.box((x - k - .3, y, z - k), (x - k - .05, y + 1.4 * t, z + k), "flat", "patina")
        s.box((x + k + .05, y, z - k), (x + k + .3, y + 1.4 * t, z + k), "flat", "patina")
        if lit:
            s.lamp((x, y + side * 1.0, z), "amber", .34, 4)
    else:
        s.box((x, y - k, z - k), (x + t, y + k, z + k), "window" if lit else "window_off", split=False, faces="xX")
        s.box((x, y - k - .12, z - k - .16), (x + 3.2 * t, y + k + .12, z - k), "flat", "plum_dk")
        s.box((x, y - k - .3, z - k), (x + 1.4 * t, y - k - .05, z + k), "flat", "patina")
        s.box((x, y + k + .05, z - k), (x + 1.4 * t, y + k + .3, z + k), "flat", "patina")
        if lit:
            s.lamp((x + side * 1.0, y, z), "amber", .34, 4)


def boat(seed=0, sail="coral", lamp=True):
    """Small copper-keeled sailing boat, floats at z = 0 and points along +x."""
    s = Soup()
    for i, (l, w) in enumerate(((1.1, .45), (1.5, .62), (1.75, .74))):
        s.box((-l, -w, -.25 + i * .25), (l + i * .2, w, i * .25), "plank", (1.1, .8, .7), split=False)
    s.box((-1.5, -.55, .45), (1.6, .55, .52), "flat", "copper_hi")
    s.box((-.06, -.06, .5), (.06, .06, 3.3), "flat", "plum_dk")
    for i in range(5):
        s.box((-.15 - 1.15 * (1 - i / 5), -.03, .9 + i * .45), (-.12, .03, 1.35 + i * .45), "flat", sail)
        s.box((.12, -.03, .9 + i * .45), (.12 + .8 * (1 - i / 5), .03, 1.35 + i * .45), "flat", "cream")
    if lamp:
        lantern(s, (1.55, 0, 1.0), .7, .7, 6, hang=False)
    s.solid = ((-1.5, -.6, -.2), (1.5, .6, .4))
    return s


def pier(l=8, w=2, posts=True, lamps=True):
    """Wooden pier along +x from the origin, deck top at z = 0.3."""
    s = Soup()
    for i in range(int(l * 2)):
        s.box((i * .5 + .03, -w / 2, .12), (i * .5 + .47, w / 2, .3), "flat", ("#8A5A4E", "#7A4C48", "#93654F")[i % 3])
    if posts:
        for x in np.arange(.4, l, 2.4):
            for y in (-w / 2, w / 2):
                s.box((x - .14, y - .14, -2), (x + .14, y + .14, .75), "flat", "plum_dk")
                s.box((x - .16, y - .16, .75), (x + .16, y + .16, .85), "flat", "snow")
    if lamps:
        s.place(lamp_post(2.6, 1, True), (l - .5, w / 2 - .1, .3), 2)
    return s


def crate(k=.9, seed=0):
    s = Soup()
    s.box((-k / 2, -k / 2, 0), (k / 2, k / 2, k), "plank", (1.25, .95, .75), split=False)
    e = .07
    for x in (-k / 2, k / 2 - e):
        for y in (-k / 2, k / 2 - e):
            s.box((x - .02, y - .02, 0), (x + e + .02, y + e + .02, k + .02), "flat", "copper_dk")
    return s


def hedge_row(n, tile="fir", snow=True, h=1.0):
    s = Soup()
    s.box((0, -.4, 0), (n, .4, h), tile)
    if snow:
        s.box((0, -.44, h), (n, .44, h + .16), "snow", faces="xXyYZ")
    return s
