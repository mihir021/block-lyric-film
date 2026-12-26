"""Building tools for whole sets and figures: turned boxes, cut-out cards, rods, cube shells, baked lamps, dolls on joints.

Film-neutral: every film brings its own surfaces with `use(PATTERN, STUFF)`.

    use(PATTERN, STUFF)       PATTERN name -> function -> grey (16, 16) or (colour, light); STUFF name -> (pattern, colour, finish, light)
    Pen                       draws shapes into a grid of cells (bool), the pattern for a card
    card(mask, cell, ...)     a cut-out of thick paper: front, cut edges in another colour, holes stay open
    Set                       many boxes and arrays, sorted by finish, with baked lamp light -> a few big meshes
    Doll                      a figure from boxes in pixels (16 px = 1 block), front towards -y, parts on joints
All arrays are (co (n, 4, 3), uv (n, 4, 2), col (n, 4, 4)) per quad, like in vox.py.
"""
import math

import bpy
import numpy as np

import blocks as B
import stage
import vox
from vox import CORNER, EPS_UV, NRM, TAN_U, TAN_V, UV01, Soup

PX = B.PX
PATTERN, STUFF = {}, {}


# --- surfaces ------------------------------------------------------------------------------------------------
def use(pattern, stuff):
    """Register the patterns of a film in the atlas. Call it first in build()."""
    PATTERN.update(pattern)
    STUFF.update(stuff)
    for n in sorted({s[0] for s in stuff.values()} | {"flat"}):
        if n in B.tiles() or n not in pattern:
            continue
        t = pattern[n]()
        colour, light = t if isinstance(t, tuple) else (np.repeat(np.clip(np.asarray(t, float), 0, 1)[..., None], 3, 2) if np.ndim(t) == 2 else np.clip(t, 0, 1), None)
        B.add_tile(n, colour, *(() if light is None else (light,)), block=False)


def stuff(name):
    s = STUFF.get(name) or ("flat", name, "soft")
    return (*s, 0.0)[:4]


def finishes(name, fine=True, haze=True, **more):
    """The materials for the finishes a STUFF table may name."""
    k = dict(haze=haze, **more)
    g = 4.0 if fine else 1.0
    return {"fine": fine,
            "soft": stage.matter(name + "_soft", noise=.05, grain=g, **k),
            "glaze": stage.matter(name + "_glaze", gloss=.42, rough=.16, noise=.03, grain=g, **k),
            "wet": stage.matter(name + "_wet", gloss=.9, rough=.07, noise=.02, grain=g, **k),
            "metal": stage.matter(name + "_metal", metal=.42, rough=.30, noise=.05, grain=g, **k),
            "foil": stage.matter(name + "_foil", metal=.60, rough=.20, noise=.06, grain=g, **k),
            "light": stage.matter(name + "_light", noise=.03, grain=g, lit=True, **k)}


# --- quads -----------------------------------------------------------------------------------------------------
def join(*arrays):
    arrays = [a for a in arrays if a is not None and len(a[0])]
    return tuple(np.concatenate(a) for a in zip(*arrays))


def uv_of(tile, n):
    i = np.array([B.tiles() and B.TILE_INDEX[t] for t in ([tile] if isinstance(tile, str) else tile)])
    x0, y0, s = B.tile_uv(i)
    u = np.stack([x0[:, None] + EPS_UV + UV01[None, :, 0] * (s - 2 * EPS_UV), y0[:, None] + EPS_UV + UV01[None, :, 1] * (s - 2 * EPS_UV)], -1)
    return np.broadcast_to(u, (n, 4, 2)).astype(np.float32)


def paint(n, tint=(1, 1, 1), emit=0.0):
    c = np.zeros((n, 4, 4), np.float32)
    t = B.rgb(tint) if isinstance(tint, str) else np.asarray(tint, np.float32)
    c[..., :3] = np.clip(np.broadcast_to(t, (n, 3)), 0, 1)[:, None]
    c[..., 3] = np.broadcast_to(np.asarray(emit, np.float32), (n,))[:, None]
    return c


def obox(c, ax, half, tile="flat", tint=(1, 1, 1), emit=0.0, faces="XxYyZz"):
    """Turned boxes. c (n, 3) centres, ax (n, 3, 3) or (3, 3) rows = where x, y, z of the box point, half (n, 3), (3,) or one number."""
    c = np.atleast_2d(np.asarray(c, float))
    n = len(c)
    ax, half = np.broadcast_to(np.asarray(ax, float), (n, 3, 3)), np.broadcast_to(np.asarray(half, float), (n, 3))
    out = []
    for key, d in zip("XxYyZz", range(6)):
        if key in faces:
            corner = np.stack([NRM[d] + a * TAN_U[d] + b * TAN_V[d] for a, b in CORNER]).astype(float)
            co = c[:, None] + np.einsum("nqk,nkj->nqj", corner[None] * half[:, None], ax)
            out.append((co.astype(np.float32), uv_of(tile, n), paint(n, tint, emit)))
    return join(*out)


def boxes(lo, hi, tile="flat", tint=(1, 1, 1), emit=0.0, faces="xXyYzZ", mask=None):
    s = Soup()
    s.boxes(lo, hi, tile, tint, emit, faces, mask)
    return s.merged()[:3]


def turned(a, at=(0, 0, 0), ax=np.eye(3), scale=1.0):
    """Arrays moved and turned: ax rows = where x, y, z point."""
    return ((a[0] * scale) @ np.asarray(ax, np.float32) + np.asarray(at, np.float32)).astype(np.float32), a[1], a[2]


def yawed(deg):
    """Rows for a turn to the left by deg."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, s, 0], [-s, c, 0], [0, 0, 1.0]])


def rods(a, b, w=.05, tint="#D9B27C", light=0.0, tile="flat", ends=False):
    """Thin square rods from points a to points b (n, 3)."""
    a, b = np.atleast_2d(np.asarray(a, float)), np.atleast_2d(np.asarray(b, float))
    d = b - a
    long = np.linalg.norm(d, axis=1, keepdims=True)
    z = d / np.maximum(long, 1e-9)
    ref = np.where(abs(z[:, 2:]) < .9, np.array([[0, 0, 1.0]]), np.array([[1.0, 0, 0]]))
    x = stage.unit(np.cross(ref, z))
    w = np.broadcast_to(np.asarray(w, float), (len(a),))[:, None]
    half = np.concatenate([w / 2, w / 2, long / 2 + w * .3], 1)
    return obox((a + b) / 2, np.stack([x, np.cross(z, x), z], 1), half, tile=tile, tint=tint, emit=light, faces="XxYyZz" if ends else "XxYy")


def hang(a, b, sag, n):
    """n + 1 points of a rope between a and b."""
    u = np.linspace(0, 1, n + 1)[:, None]
    p = np.asarray(a, float) + (np.asarray(b, float) - np.asarray(a, float)) * u
    p[:, 2] -= 4 * sag * (u * (1 - u))[:, 0]
    return p


def shell(solid, origin, cell):
    """Surface cubes of a block volume -> lo, hi (n, 3), visible faces (n, 6), index (n, 3)."""
    pad = np.pad(solid, 1)
    c = np.argwhere(solid)
    m = np.stack([~pad[tuple((c + 1 + d).T)] for d in NRM], 1)
    k = m.any(1)
    c, m = c[k], m[k]
    lo = np.asarray(origin, float) + c * cell
    return lo, lo + cell, m, c


def blobs(lo, hi, cell, balls, rng=None, rough=.12):
    """Grid of cubes that lie inside one of the balls (x, y, z, rx, ry, rz)."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    n = np.ceil((hi - lo) / cell).astype(int)
    g = np.stack(np.meshgrid(*[lo[i] + (np.arange(n[i]) + .5) * cell for i in range(3)], indexing="ij"), -1)
    out = np.zeros(n, bool)
    edge = 1.0 if rng is None else 1 + rng.uniform(-rough, rough, n)
    for x, y, z, rx, ry, rz in balls:
        out |= (((g - [x, y, z]) / [rx, ry, rz]) ** 2).sum(-1) < edge
    return out


# --- light ---------------------------------------------------------------------------------------------------------
def lit(arrays, lamps, ambient=(.05, .055, .08), wrap=.25):
    """Adds the baked light of `lamps` [(place, colour, power, size)] -> (co, uv, col, glow). It falls off softly from `size`
    blocks on; surfaces that look away stay dark."""
    co, uv, col = arrays[:3]
    n = np.cross(co[:, 1] - co[:, 0], co[:, 3] - co[:, 0])
    n = (n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9))[:, None]
    g = np.tile(np.asarray(ambient, np.float32), (len(co), 4, 1))
    mid = co.mean(1)
    for p, c, power, size in lamps:
        near = np.flatnonzero(((mid - np.asarray(p, np.float32)) ** 2).sum(1) < (9 * size) ** 2)
        if not len(near):
            continue
        d = np.asarray(p, np.float32) - co[near]
        far = np.linalg.norm(d, axis=2, keepdims=True) + 1e-6
        face = np.clip(((d / far * n[near]).sum(2, keepdims=True) + wrap) / (1 + wrap), 0, 1)
        g[near] += (power * face / (1 + (far / size) ** 2) ** 1.5) * B.lin(B.rgb(c)).astype(np.float32)
    return co, uv, col, g


# --- cut-outs -------------------------------------------------------------------------------------------------------
class Pen:
    """A grid of w x h cells to draw shapes in; x to the right, y up, units = cells. m[x, y] is True where there is paper."""

    def __init__(self, w, h, full=False):
        self.w, self.h = int(w), int(h)
        self.m = np.full((self.w, self.h), full)
        self.x, self.y = np.meshgrid(np.arange(self.w) + .5, np.arange(self.h) + .5, indexing="ij")

    def put(self, shape, on=True):
        self.m[shape] = on
        return self

    def rect(self, x0, x1, y0, y1, on=True):
        return self.put((self.x > x0) & (self.x < x1) & (self.y > y0) & (self.y < y1), on)

    def disc(self, x, y, rx, ry=None, on=True):
        return self.put(((self.x - x) / rx) ** 2 + ((self.y - y) / (ry or rx)) ** 2 < 1, on)

    def inside(self, pts):
        """Cells whose middle lies inside the polygon."""
        p = np.asarray(pts, float)
        out = np.zeros_like(self.m)
        for (x0, y0), (x1, y1) in zip(p, np.roll(p, -1, 0)):
            if y0 != y1:
                out ^= ((self.y > y0) != (self.y > y1)) & (self.x < (x1 - x0) * (self.y - y0) / (y1 - y0) + x0)
        return out

    def poly(self, pts, on=True):
        return self.put(self.inside(pts), on)

    def near(self, p, q):
        """Distance of every cell to the line from p to q, and how far along it is (0..1)."""
        p, q = np.asarray(p, float), np.asarray(q, float)
        d = q - p
        t = np.clip(((self.x - p[0]) * d[0] + (self.y - p[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
        return np.hypot(self.x - p[0] - t * d[0], self.y - p[1] - t * d[1]), t

    def line(self, pts, w0, w1=None, on=True):
        """Stroke through points, half width w0 at the start and w1 at the end."""
        pts = np.asarray(pts, float)
        w1 = w0 if w1 is None else w1
        n = len(pts) - 1
        for i in range(n):
            r, t = self.near(pts[i], pts[i + 1])
            self.put(r < w0 + (w1 - w0) * (i + t) / n, on)
        return self

    def under(self, height, on=True):
        """Everything below a line of heights (function of x or array)."""
        h = height(self.x[:, 0]) if callable(height) else np.asarray(height)
        return self.put(self.y < h[:, None], on)

    def stamp(self, raster, x, y, on=True):
        """A letter raster (rows from the top) with its lower left corner at cell (x, y)."""
        v, u = np.nonzero(raster)
        i, j = (np.round(x).astype(int) + u), (np.round(y).astype(int) + raster.shape[0] - 1 - v)
        k = (i >= 0) & (i < self.w) & (j >= 0) & (j < self.h)
        self.m[i[k], j[k]] = on
        return self


def card(mask, cell, thick=.3, front="#FFFFFF", edge="#F3E7CC", tile="flat", edge_tile="flat", at=(0, 0, 0), light=0.0, vary=.05, seed=0, back=None, edge_light=0.0, only=None):
    """Cut-out card standing in the x-z plane, looking towards -y. mask (w, h) as in Pen; `at` = middle of its foot, front side.
    front: one colour or (w, h, 3). edge: colour of the cut. back: colour of the rear side (None: left out). only: subset of cells to build."""
    m = np.asarray(mask, bool)
    w, h = m.shape
    use_ = m if only is None else m & only
    i, j = np.nonzero(use_)
    r = np.random.default_rng(seed)
    x0, z0 = at[0] + (i - w / 2) * cell, at[2] + j * cell
    x1, z1, y0, y1 = x0 + cell, z0 + cell, np.full(len(i), float(at[1])), np.full(len(i), at[1] + float(thick))
    col = np.asarray(B.rgb(front) if isinstance(front, str) else front, float)
    col = (np.broadcast_to(col, (len(i), 3)) if col.ndim == 1 else col[i, j]) * (1 + r.uniform(-vary, vary, (len(i), 1)))
    e = np.asarray(light)
    e = e[i, j] if e.ndim == 2 else e
    q = lambda *c: np.stack([np.stack(p, -1) for p in c], 1).astype(np.float32)
    out = [(q((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)), uv_of(tile, len(i)), paint(len(i), col, e))]
    if back is not None:
        out.append((q((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)), uv_of(tile, len(i)), paint(len(i), back)))
    p = np.pad(m, 1)
    side = ((1, 0, (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)), (-1, 0, (x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),
            (0, 1, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)), (0, -1, (x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)))
    for dx, dy, *c in side:
        k = ~p[i + 1 + dx, j + 1 + dy]
        if k.any():
            out.append((q(*c)[k], uv_of(edge_tile, int(k.sum())), paint(int(k.sum()), edge, edge_light)))
    return join(*out)


# --- a set -----------------------------------------------------------------------------------------------------------
class Set:
    """Collects boxes and arrays by finish, bakes the lamps, makes one mesh per finish."""

    def __init__(self):
        self.by, self.lamps, self.objects = {}, [], {}

    def add(self, arrays, finish="soft"):
        if arrays is not None and len(arrays[0]):
            self.by.setdefault(finish, []).append(arrays[:3])
        return self

    def put(self, boxes_, at=(0, 0, 0), yaw=0.0, scale=1.0, tint=None):
        """boxes_: (x0, x1, y0, y1, z0, z1, stuff[, light]), any turn."""
        by = {}
        for b in boxes_:
            tile, colour, finish, glow = stuff(b[6])
            by.setdefault((tile, finish), []).append((b[0:6:2], b[1:6:2], B.rgb(colour) * (1 if tint is None else tint), b[7] if len(b) > 7 else glow))
        for (tile, finish), v in by.items():
            lo, hi, c, e = (np.array(a, float) for a in zip(*v))
            self.add(turned(boxes(np.minimum(lo, hi), np.maximum(lo, hi), tile, np.clip(c, 0, 1), e), at, yawed(yaw), scale), finish)
        return self

    def many(self, lo, hi, what, tint=None, light=None, mask=None):
        """Many boxes of one kind: lo, hi (n, 3), tint (n, 3) factors."""
        tile, colour, finish, glow = stuff(what)
        col = np.clip(B.rgb(colour)[None] * (np.ones((len(lo), 3)) if tint is None else np.asarray(tint)), 0, 1)
        return self.add(boxes(lo, hi, tile, col, glow if light is None else light, mask=mask), finish)

    def lamp(self, at, colour="#FFC070", power=1.0, size=2.0):
        self.lamps.append((np.asarray(at, float), colour, power, size))
        return self

    def build(self, name, paints, ambient=(.05, .055, .08), keep=None, wrap=.25, extra=(), shadow=True):
        n = 0
        for finish, parts in self.by.items():
            a = lit(join(*parts), [*self.lamps, *extra], ambient, wrap)
            a = keep(a) if keep else a
            n += len(a[0])
            o = vox.add(f"{name}_{finish}", vox.to_mesh(f"{name}_{finish}", *a), paints[finish])
            o["lit"] = 1.0
            o.visible_shadow = shadow and finish != "light"
            self.objects[finish] = o
        print(f"  {name}: {n / 1000:.0f}k quads, {len(self.lamps) + len(extra)} baked lamps")
        return self


def thing(name, arrays, material, at=(0, 0, 0), lamps=(), ambient=(.05, .055, .08), parent=None, shadow=True, wrap=.25):
    """One object of its own (it can be keyed and turned). Its origin is the origin of the arrays."""
    a = lit(arrays, lamps, ambient, wrap)
    o = vox.add(name, vox.to_mesh(name, *a), material)
    o.location = tuple(map(float, at))
    o["lit"] = 1.0
    o.visible_shadow = shadow
    if parent is not None:
        o.parent = parent
    return o


def empty(name, at=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    o.empty_display_size = .2
    o.location = tuple(map(float, at))
    bpy.context.scene.collection.objects.link(o)
    if parent is not None:
        o.parent = parent
    return o


def keyed(o, f0, f1, fn, step=1):
    """fn(t) -> {"loc", "rot" (degrees), "scale", "lit", "hide"} for an object, baked on every frame."""
    for f in range(int(f0), int(f1) + 1, step):
        p = fn(f / 30.0)
        if "loc" in p:
            o.location = [float(v) for v in p["loc"]]
            o.keyframe_insert("location", frame=f)
        if "rot" in p:
            o.rotation_euler = [math.radians(v) for v in p["rot"]]
            o.keyframe_insert("rotation_euler", frame=f)
        if "scale" in p:
            s = p["scale"]
            o.scale = (s, s, s) if np.ndim(s) == 0 else [float(v) for v in s]
            o.keyframe_insert("scale", frame=f)
        if "lit" in p:
            o["lit"] = float(p["lit"])
            o.keyframe_insert('["lit"]', frame=f)
        if "hide" in p:
            o.hide_render = bool(p["hide"])
            o.keyframe_insert("hide_render", frame=f)
    return o


def visible(objects, f0, f1):
    """Seen only in frames f0..f1."""
    for o in objects:
        for f, off in ((-9, f0 > -9), (f0, False), (f1 + 1, True)):
            o.hide_render = off
            o.keyframe_insert("hide_render", frame=f)


# --- round things from boxes (pixels) -----------------------------------------------------------------------------------
def rows(r):
    """Disc of radius r as rows: (from, to, half width), equal rows joined."""
    n = int(math.ceil(r - 1e-6))
    out = []
    for j in range(-n, n):
        y = j + .5
        if abs(y) >= r:
            continue
        w = round(math.sqrt(r * r - y * y) * 2) / 2
        if w <= 0:
            continue
        if out and out[-1][2] == w:
            out[-1] = (out[-1][0], j + 1, w)
        else:
            out.append((j, j + 1, w))
    return out


def can(cx, cy, z0, z1, r, *what):
    """Standing cylinder."""
    return [(cx - w, cx + w, cy + a, cy + b, z0, z1, *what) for a, b, w in rows(r)]


def dial(cx, cz, r, y0, y1, *what):
    """Round plate that looks along -y."""
    return [(cx - w, cx + w, y0, y1, cz + a, cz + b, *what) for a, b, w in rows(r)]


def both(b):
    """Mirror to the other side (x -> -x) as well."""
    return b + flip(b)


def flip(b):
    return [(-x1, -x0, *r) for x0, x1, *r in b]


def euler(x, y, z):
    """Blender's XYZ angles in degrees -> rows (a row vector times this is turned)."""
    a, b, c = (math.radians(float(v)) for v in (x, y, z))
    X = np.array([[1, 0, 0], [0, math.cos(a), math.sin(a)], [0, -math.sin(a), math.cos(a)]])
    Y = np.array([[math.cos(b), 0, -math.sin(b)], [0, 1, 0], [math.sin(b), 0, math.cos(b)]])
    Z = np.array([[math.cos(c), math.sin(c), 0], [-math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return X @ Y @ Z


def degrees(M):
    """Rows -> Blender's XYZ angles in degrees."""
    R = np.asarray(M).T
    return tuple(math.degrees(v) for v in (math.atan2(R[2, 1], R[2, 2]), -math.asin(np.clip(R[2, 0], -1, 1)), math.atan2(R[1, 0], R[0, 0])))


def swing(a, b):
    """Rows of the shortest turn that takes direction a to b."""
    a, b = np.asarray(a, float) / np.linalg.norm(a), np.asarray(b, float) / np.linalg.norm(b)
    v, c = np.cross(a, b), float(a @ b)
    if c < -.9999:
        v = np.cross(a, (1.0, 0, 0) if abs(a[0]) < .9 else (0, 1.0, 0))
        v /= np.linalg.norm(v)
        return (2 * np.outer(v, v) - np.eye(3)).T
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return (np.eye(3) + K + K @ K / (1 + c)).T


# --- figures ----------------------------------------------------------------------------------------------------------------
class Doll:
    """Parts on joints. Boxes are in pixels: (x0, x1, y0, y1, z0, z1, stuff[, light]); front towards -y."""

    def __init__(self, name, paints, at=(0, 0, 0), yaw=0, scale=1 / 16):
        self.name, self.paint, self.parts, self.rest, self.skins, self.over = name, paints, {}, {}, {}, {}
        self.root = empty(name)
        self.root.location, self.root.rotation_euler, self.root.scale = at, (0, 0, math.radians(yaw)), (scale,) * 3
        self.at, self.yaw, self.scale = np.array(at, float), yaw, scale

    def part(self, name, boxes_, pivot=(0, 0, 0), parent=None):
        pv = np.array(pivot, float)
        base = self.rest[parent][1] if parent else np.zeros(3)
        j = empty(f"{self.name}_{name}", pv - base, self.parts[parent] if parent else self.root)
        self.parts[name], self.rest[name], self.over[name] = j, (pv - base, pv), parent
        self.wear(name, boxes_)
        return j

    def wear(self, name, boxes_, tag=""):
        """Meshes of a part, one per finish."""
        pv, by = self.rest[name][1], {}
        for b in boxes_:
            tile, colour, finish, glow = stuff(b[6])
            s = by.setdefault(finish, Soup())
            s.box(np.array(b[0:6:2], float) - pv, np.array(b[1:6:2], float) - pv, tile if self.paint["fine"] else "flat", B.rgb(colour) * (1.0 if self.paint["fine"] else .92), b[7] if len(b) > 7 else glow)
        for finish, s in by.items():
            co, uv, col, _ = s.merged()
            n = f"{self.name}_{name}{tag}_{finish}"
            o = vox.add(n, vox.to_mesh(n, co, uv, col), self.paint[finish])
            o.parent = self.parts[name]
            o["lit"] = 1.0
            o.visible_shadow = finish != "light"
            self.skins.setdefault(name, []).append(o)

    def act(self, f0, f1, fn, step=1):
        """Bake fn over frames f0..f1. fn(t) -> {part: (rx, ry, rz) or {"rot", "move" (pixels), "scale", "lit"}, "root": {"loc", "yaw", "tilt", "scale"}}"""
        rad = math.radians
        for f in range(int(f0), int(f1) + 1, step):
            pose = fn(f / 30.0)
            r = pose.get("root", {})
            if "loc" in r:
                self.root.location = [float(v) for v in r["loc"]]
                self.root.keyframe_insert("location", frame=f)
            if "axes" in r:                                       # rows right, back, up of the figure in the world
                from mathutils import Matrix
                self.root.rotation_mode = "QUATERNION"
                q = Matrix(np.asarray(r["axes"], float).T.tolist()).to_quaternion()
                if getattr(self, "_q", None) is not None and q.dot(self._q) < 0:
                    q.negate()
                self._q = q.copy()
                self.root.rotation_quaternion = q
                self.root.keyframe_insert("rotation_quaternion", frame=f)
            elif "yaw" in r or "tilt" in r:
                tx, ty = r.get("tilt", (0, 0))
                self.root.rotation_euler = (rad(tx), rad(ty), rad(r.get("yaw", self.yaw)))
                self.root.keyframe_insert("rotation_euler", frame=f)
            if "scale" in r:
                self.root.scale = (float(r["scale"]) * self.scale,) * 3
                self.root.keyframe_insert("scale", frame=f)
            for k, v in pose.items():
                if k == "root" or k not in self.parts:
                    continue
                o = self.parts[k]
                if isinstance(v, dict):
                    if "scale" in v:
                        o.scale = v["scale"]
                        o.keyframe_insert("scale", frame=f)
                    if "move" in v:
                        o.location = self.rest[k][0] + np.array(v["move"], float)
                        o.keyframe_insert("location", frame=f)
                    if "lit" in v:
                        for m in self.skins[k]:
                            m["lit"] = float(v["lit"])
                            m.keyframe_insert('["lit"]', frame=f)
                    v = v.get("rot")
                if v is not None:
                    o.rotation_euler = [rad(a) for a in v]
                    o.keyframe_insert("rotation_euler", frame=f)
        return self

    # --- where things are in a pose, and arms that reach for a point ---
    def frame(self, part, pose):
        """(3x3 rows..., place): world = place + local @ M, local in pixels from the joint of `part` (part None: the root)."""
        r = pose.get("root", {})
        if "axes" in r:
            M = np.asarray(r["axes"], float)
        else:
            tx, ty = r.get("tilt", (0, 0))
            M = euler(tx, ty, r.get("yaw", self.yaw))
        M = M * float(r.get("scale", 1.0)) * self.scale
        at = np.asarray(r.get("loc", self.at), float)
        chain = []
        while part:
            chain.append(part)
            part = self.over[part]
        for k in reversed(chain):
            v = pose.get(k)
            v = v if isinstance(v, dict) else {"rot": v}
            at = at + (self.rest[k][0] + np.asarray(v.get("move", (0, 0, 0)), float)) @ M
            M = (np.asarray(v.get("scale", (1, 1, 1)), float)[:, None] * euler(*(0, 0, 0) if v.get("rot") is None else v["rot"])) @ M
        return M, at

    def spot(self, part, local, pose):
        """World place of a point given in resting figure pixels that moves with `part`."""
        M, at = self.frame(part, pose)
        return at + (np.asarray(local, float) - self.rest[part][1]) @ M

    def reach(self, side, target, pose, bend=(0, .5, -1.0), upper="arm", lower="fore", hand=None, world=True):
        """Angles so that the end of the lower part gets to `target` (world, or figure pixels that move with the parent).
        bend: which way the elbow points (figure directions). Returns {upper: rot, lower: rot}."""
        a, b = upper + side, lower + side
        M, at = self.frame(self.over[a], pose)
        base = self.rest[self.over[a]][1]
        p = (np.asarray(target, float) - at) @ np.linalg.inv(M) + base if world else np.asarray(target, float)
        s, e = self.rest[a][1], self.rest[b][1]
        h = np.asarray(hand, float) if hand is not None else e + np.array([0, 0, -5.2])
        l1, l2 = np.linalg.norm(e - s), np.linalg.norm(h - e)
        d = p - s
        n = np.clip(np.linalg.norm(d), abs(l1 - l2) + .05, l1 + l2 - .02)
        d = d / max(np.linalg.norm(d), 1e-9)
        w = np.asarray(bend, float)
        w = w - d * (w @ d)
        w = w / max(np.linalg.norm(w), 1e-9)
        c = (l1 * l1 + n * n - l2 * l2) / (2 * l1 * n)
        u1 = d * c + w * math.sqrt(max(0.0, 1 - c * c))
        u2 = (d * n - u1 * l1) / l2
        R1 = swing((e - s) / l1, u1)
        R2 = swing((h - e) / l2, u2 @ np.linalg.inv(R1))
        return {a: degrees(R1), b: degrees(R2)}

    def meshes(self):
        return [m for s in self.skins.values() for m in s]

    def show(self, f0, f1):
        visible(self.meshes(), f0, f1)
        return self


def blink(t, every=2.7, late=0.0, long=.16):
    """0 open .. 1 shut."""
    x = (t - late) % every
    return float(np.clip(1 - abs(x - long / 2) / (long / 2), 0, 1)) if x < long else 0.0
