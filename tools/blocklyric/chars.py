"""Tock and Wren, our two characters. Built in pixels (16 px = 1 block), front towards -y.

Tock : a small copper stove robot. Glowing chest window, two upright light-bar eyes, a stub chimney
       on his back, one antenna with a bulb, mitten hands, patches of green patina.
Wren : silver-lilac bob with a copper leaf clip, sage duffel coat with cream toggles, long striped
       coral scarf, plum boots.

    r = tock(material, at=(x, y, z), yaw=degrees)
    r.act(f0, f1, fn)      # fn(t) -> {"head": (rx, ry, rz), "armL": ..., "root": {"loc": .., "yaw": ..}}
"""
import math
import numpy as np
import bpy
from vox import Soup, to_mesh, add

P = 1 / 16


class Rig:
    def __init__(self, name, material, at, yaw, scale):
        self.name, self.mat, self.parts, self.rest = name, material, {}, {}
        self.root = bpy.data.objects.new(name, None)
        self.root.empty_display_size = .2
        bpy.context.scene.collection.objects.link(self.root)
        self.root.location, self.root.rotation_euler, self.root.scale = at, (0, 0, math.radians(yaw)), (scale,) * 3
        self.at, self.yaw = np.array(at, float), yaw

    def part(self, name, boxes, pivot=(0, 0, 0), parent=None, material=None):
        """boxes: list of (x0, x1, y0, y1, z0, z1, colour[, light]) in pixels, relative to the rig origin."""
        s = Soup()
        pv = np.array(pivot, float)
        for b in boxes:
            lo, hi = np.array(b[0:6:2], float) - pv, np.array(b[1:6:2], float) - pv
            s.box(lo * P, hi * P, "flat", b[6], b[7] if len(b) > 7 else 0.0)
        co, uv, col, _ = s.merged()
        z = co[..., 2:3]
        k = (z - z.min()) / max(float(np.ptp(z)), 1e-6)
        dark = col[..., 3:4] == 0
        col = col.copy()
        col[..., :3] *= np.where(dark, 0.80 + 0.20 * k, 1.0)           # slightly darker towards the bottom
        o = add(f"{self.name}_{name}", to_mesh(f"{self.name}_{name}", co, uv, col), material or self.mat)
        par = self.parts[parent] if parent else self.root
        base = self.rest[parent][1] if parent else np.zeros(3)
        o.parent = par
        o.location = (pv - base) * P
        self.parts[name], self.rest[name] = o, ((pv - base) * P, pv)
        return o

    def act(self, f0, f1, fn, step=1):
        """Bake fn over frames f0..f1. Angles in degrees. Values not given stay at rest."""
        for f in range(int(f0), int(f1) + 1, step):
            pose = fn(f / 30.0)
            r = pose.get("root", {})
            if "loc" in r:
                self.root.location = r["loc"]
                self.root.keyframe_insert("location", frame=f)
            if "yaw" in r or "tilt" in r:
                tx, ty = r.get("tilt", (0, 0))
                self.root.rotation_euler = (math.radians(tx), math.radians(ty), math.radians(r.get("yaw", self.yaw)))
                self.root.keyframe_insert("rotation_euler", frame=f)
            for k, v in pose.items():
                if k == "root" or k not in self.parts:
                    continue
                o = self.parts[k]
                if isinstance(v, dict):
                    if "scale" in v:
                        o.scale = v["scale"]
                        o.keyframe_insert("scale", frame=f)
                    if "move" in v:
                        o.location = self.rest[k][0] + np.array(v["move"]) * P
                        o.keyframe_insert("location", frame=f)
                    v = v.get("rot")
                if v is not None:
                    o.rotation_euler = [math.radians(a) for a in v]
                    o.keyframe_insert("rotation_euler", frame=f)
        return self

    def hide(self, frame, hidden=True):
        for o in self.parts.values():
            o.hide_render = hidden
            o.keyframe_insert("hide_render", frame=frame)


def both(b):
    """Mirror boxes to the other side (x -> -x)."""
    return b + [(-x1, -x0, *r) for x0, x1, *r in b]


def tock(mat, at=(0, 0, 0), yaw=0, scale=0.82, name="tock"):
    r = Rig(name, mat, at, yaw, scale)
    for side, s in (("legL", -1), ("legR", 1)):
        b = [(1.4, 6.2, -5.4, 3.4, 0, 2.2, "copper_dk"), (1.2, 6.4, -5.7, -4.6, 0, 1.2, "bronze"), (2.4, 5.2, -1.6, 1.6, 2.2, 6.2, "bronze")]
        r.part(side, b if s > 0 else [(-x1, -x0, *q) for x0, x1, *q in b], (3.8 * s, 0, 6))
    glow = [(-3.7, 3.7, -6.0, -5.5, 7.6 + i * 1.85, 9.45 + i * 1.85, c, e) for i, (c, e) in enumerate((("#FF8A3C", 1.0), ("#FFA84E", 1.0), ("#FFC46B", .95), ("#FFD98F", .8)))]
    r.part("body", [
        (-8, 8, -6, 6, 5.2, 6.8, "bronze"), (-7.5, 7.5, -5.5, 5.5, 6.8, 15.4, "copper"), (-8, 8, -6, 6, 15.4, 17, "copper_hi"),
        (-6.6, 6.6, -4.6, 4.6, 17, 17.6, "copper_dk"),
        (-4.6, 4.6, -6.35, -5.4, 6.7, 7.6, "bronze"), (-4.6, 4.6, -6.35, -5.4, 15.0, 15.9, "bronze"),
        (-4.6, -3.7, -6.35, -5.4, 7.6, 15.0, "bronze"), (3.7, 4.6, -6.35, -5.4, 7.6, 15.0, "bronze"),
        (-7.62, -5.4, -5.62, -3.0, 6.8, 9.4, "patina"), (5.8, 7.62, -5.62, -1.6, 12.6, 15.4, "patina"), (4.6, 7.62, 2.0, 5.62, 6.8, 10.4, "patina"),
        (7.4, 7.7, -2.6, 2.6, 11.4, 12.2, "ink"), (7.4, 7.7, -2.6, 2.6, 9.6, 10.4, "ink"), (-7.7, -7.4, -2.6, 2.6, 11.4, 12.2, "ink"), (-7.7, -7.4, -2.6, 2.6, 9.6, 10.4, "ink"),
        (2.4, 5.2, 5.4, 8.2, 8, 23, "bronze"), (1.9, 5.7, 4.9, 8.7, 23, 24.4, "copper_dk"), (2.9, 4.7, 5.9, 7.7, 24.4, 24.7, "#FF8A3C", .8),
        (-5.5, -1, 5.4, 5.9, 8, 14, "copper_dk"),
    ], (0, 0, 6))
    r.part("glow", glow, (0, -5.75, 11.3), "body")          # the light in the chest window (square, 7.4 px)
    r.part("bars", [(-1.55, -1.05, -6.5, -6.2, 7.6, 15.0, "bronze"), (1.05, 1.55, -6.5, -6.2, 7.6, 15.0, "bronze")], (0, -6.3, 11.3), "body")
    r.part("head", [
        (-2.2, 2.2, -2.2, 2.2, 17, 19, "ink"), (-7, 7, -5.5, 5.5, 18.8, 27.6, "copper"), (-7.3, 7.3, -5.8, 5.8, 18.6, 19.6, "copper_hi"),
        (-5.8, 5.8, -4.4, 4.4, 27.6, 28.8, "copper_dk"), (-3.4, 3.4, -2.6, 2.6, 28.8, 29.6, "copper"),
        (-5.8, 5.8, -5.85, -5.4, 20.4, 26.6, "ink"), (-8.2, -7, -1.7, 1.7, 21.6, 24.8, "patina"), (7, 8.2, -1.7, 1.7, 21.6, 24.8, "patina"),
        (-7.12, -5.0, -5.62, -1, 25.4, 27.62, "patina"),
        (-5.3, -4.1, -6.0, -5.8, 21.0, 21.9, "coral", .25), (4.1, 5.3, -6.0, -5.8, 21.0, 21.9, "coral", .25),
    ], (0, 0, 18))
    r.part("eyes", both([(1.7, 3.5, -6.15, -5.8, 21.9, 25.5, "#E9FBFF", 1.0)]), (0, -6, 23.7), "head")
    r.part("antenna", [(-.35, .35, -.35, .35, 29.4, 33.4, "bronze"), (-1.15, 1.15, -1.15, 1.15, 33.4, 35.7, "#FFC873", 1.0), (-.7, .7, -.7, .7, 35.7, 36.2, "copper")], (0, 0, 29.4), "head")
    for side, s in (("armL", -1), ("armR", 1)):
        b = [(7.6, 10.4, -1.5, 1.5, 8.6, 15.6, "bronze"), (7.3, 10.7, -1.9, 1.9, 13.6, 15.9, "copper_dk"), (7.0, 11.0, -2.3, 2.3, 4.6, 8.8, "copper_hi"), (7.4, 9.0, -3.5, -2.3, 5.6, 8.0, "copper_hi")]
        r.part(side, b if s > 0 else [(-x1, -x0, *q) for x0, x1, *q in b], (9 * s, 0, 15), "body")
    return r


def wren(mat, at=(0, 0, 0), yaw=0, scale=0.86, name="wren", smile=False):
    r = Rig(name, mat, at, yaw, scale)
    lips = [(s0, s1, -4.42, -4.25, 24.1, 24.55, "#9A4A4E") for s0, s1 in ((-1.25, -.7), (.7, 1.25))] if smile else []
    skin, hair, hair2 = "#EDBE98", "lilac", "#AE9FD2"
    for side, s in (("legL", -1), ("legR", 1)):
        b = [(.7, 4.4, -3.3, 2.3, 0, 1.1, "plum_dk"), (.8, 4.3, -3.1, 2.1, 1.1, 5.2, "#7A3E6E"), (.6, 4.5, -2.3, 2.3, 4.6, 5.8, "#93527F"), (1.2, 3.8, -1.4, 1.4, 5.8, 9, "ink")]
        r.part(side, b if s > 0 else [(-x1, -x0, *q) for x0, x1, *q in b], (2.5 * s, 0, 8.5))
    r.part("body", [
        (-6.2, 6.2, -4.3, 4.3, 7.2, 8.4, "#5F8266"), (-6, 6, -4.1, 4.1, 8.4, 14, "sage"), (-5.3, 5.3, -3.6, 3.6, 14, 20.4, "sage"),
        (-.25, .25, -4.25, -3.4, 8.4, 20, "#5F8266"),
        (-1.9, 1.9, -4.5, -4.1, 11.2, 11.9, "cream"), (-1.9, 1.9, -3.95, -3.5, 15.0, 15.7, "cream"), (-1.9, 1.9, -3.95, -3.5, 18.0, 18.7, "cream"),
        (-5.2, -2.6, -4.35, -4.0, 8.8, 11.4, "#719577"), (2.6, 5.2, -4.35, -4.0, 8.8, 11.4, "#719577"),
        (-3.2, 3.2, 3.4, 4.4, 14, 20, "#719577"),
    ], (0, 0, 8.5))
    r.part("scarf", [(-5.0, 5.0, -4.3, 4.3, 19.9, 21.4, "coral"), (-5.1, 5.1, -4.4, 4.4, 21.4, 22.0, "cream"), (-4.8, 4.8, -4.2, 4.2, 22.0, 23.0, "coral")], (0, 0, 20), "body")
    for i in range(3):
        z = 21.6 - i * 4.4
        r.part(f"tail{i}", [(1.6, 4.6, 4.0, 5.0, z - 4.4, z - 1.3, "coral"), (1.6, 4.6, 4.0, 5.0, z - 1.3, z, "cream")] + ([(1.8 + k * .9, 2.2 + k * .9, 4.2, 4.8, z - 5.4, z - 4.4, "cream") for k in range(3)] if i == 2 else []), (3.1, 4.4, z), "scarf" if i == 0 else f"tail{i - 1}")
    r.part("head", [
        (-4.6, 4.6, -4.3, 4.3, 22.6, 31.4, skin), (-5.5, 5.5, -4.9, 5.4, 29.6, 33.0, hair), (-4.6, 4.6, -4.0, 4.6, 33.0, 33.8, hair),
        (-5.5, 5.5, 2.4, 5.6, 21.8, 29.6, hair), (-5.6, -4.4, -3.6, 2.6, 23.0, 29.6, hair), (4.4, 5.6, -3.6, 2.6, 23.0, 29.6, hair),
        (-5.4, 5.4, -5.2, -4.2, 28.6, 31.2, hair), (-5.4, -2.6, -5.15, -4.2, 27.4, 28.6, hair), (.6, 5.4, -5.15, -4.2, 27.8, 28.6, hair), (3.8, 5.4, -5.1, -4.2, 26.4, 27.8, hair),
        (-5.62, -4.6, -3.2, 5.62, 21.8, 23.0, hair2), (4.6, 5.62, -3.2, 5.62, 21.8, 23.0, hair2), (-5.0, 5.0, 5.0, 5.65, 21.6, 23.2, hair2),
        (4.9, 6.1, -4.2, -2.2, 29.4, 31.4, "copper"), (5.1, 6.0, -5.0, -3.6, 30.6, 32.2, "copper_hi"),
        (-4.0, -2.9, -4.42, -4.25, 23.9, 24.8, "#F0907E"), (2.9, 4.0, -4.42, -4.25, 23.9, 24.8, "#F0907E"),
        (-.7, .7, -4.42, -4.25, 23.7, 24.1, "#9A4A4E"),
    ] + lips, (0, 0, 22.4))
    r.part("eyes", both([(1.5, 3.0, -4.48, -4.25, 25.0, 27.5, "#3A2140")]) + [(-2.9, -2.3, -4.56, -4.4, 26.5, 27.2, "white", .3), (1.7, 2.3, -4.56, -4.4, 26.5, 27.2, "white", .3)], (0, -4.4, 26.2), "head")
    for side, s in (("armL", -1), ("armR", 1)):
        b = [(5.3, 8.5, -1.8, 1.8, 12, 20, "sage"), (5.1, 8.7, -2.0, 2.0, 11.2, 12.6, "cream"), (5.4, 8.4, -1.7, 1.7, 8.4, 11.2, "coral")]
        r.part(side, b if s > 0 else [(-x1, -x0, *q) for x0, x1, *q in b], (6.8 * s, 0, 19.4), "body")
    return r


# --- ready-made motion ---------------------------------------------------------------------------
def blink(t, seed=0, every=2.9):
    """Eye height: 1 open, about 0.1 shut."""
    p = (t + seed * .77) % every
    return 1 - .9 * max(0, 1 - abs(p - .08) / .07)


def idle(t, seed=0, wind=1.0):
    """Breathing, blinking and a scarf in the wind. Merge with your own pose: {**idle(t), "armL": ...}."""
    b = math.sin(t * 2.1 + seed)
    return {"head": (1.5 * b, 0, 3 * math.sin(t * .9 + seed)), "eyes": {"scale": (1, 1, blink(t, seed))},
            "armL": (3 * b, -4, 0), "armR": (-3 * b, 4, 0), "antenna": (6 * math.sin(t * 3.1), 5 * math.sin(t * 2.3), 0),
            "tail0": (28 * wind + 9 * math.sin(t * 3.0 + seed), 0, 6 * math.sin(t * 1.7)), "tail1": (16 * wind + 12 * math.sin(t * 3.0 - .8), 0, 0), "tail2": (10 * wind + 15 * math.sin(t * 3.0 - 1.6), 0, 0)}


def walk(t, pace=1.9, size=26):
    """Leg and arm swing. pace = steps per second."""
    a = math.sin(t * pace * math.pi)
    return {"legL": (size * a, 0, 0), "legR": (-size * a, 0, 0), "armL": (-size * .8 * a, -4, 0), "armR": (size * .8 * a, 4, 0)}
