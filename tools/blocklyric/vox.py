"""Block grids and box models -> Blender meshes, with baked contact shade and lamp glow.

World units: 1 block = 1 Blender unit, Z up. Everything static in a place ends up in a few big
meshes that share one atlas material, so a place with hundreds of lamps still renders fast.

  World   the place: terrain blocks, placed models, lamps -> build() makes the meshes
  Soup    a pile of textured quads (used for models such as houses, trees, posts)
"""
import numpy as np
import blocks as B

NRM = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], np.int64)
TAN_U = np.array([[0, 1, 0], [0, -1, 0], [-1, 0, 0], [1, 0, 0], [1, 0, 0], [1, 0, 0]], np.int64)
TAN_V = np.array([[0, 0, 1], [0, 0, 1], [0, 0, 1], [0, 0, 1], [0, 1, 0], [0, -1, 0]], np.int64)
CORNER = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], np.int64)
AO_CURVE = np.array([0.42, 0.62, 0.82, 1.0], np.float32)
UV01 = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32)
EPS_UV = 0.02 / (B.PX * B.ATLAS_TILES)


class Soup:
    """Quads with colour, light output and atlas position. All arrays are per quad corner."""

    def __init__(self):
        self.parts = []      # (co, uv, col[rgb+emit])
        self.lamps = []      # (x, y, z, r, g, b, power, reach)

    # -- adding geometry ------------------------------------------------------------------------
    def quads(self, co, uv, col, anchor=None):
        co = np.asarray(co, np.float32)
        anchor = co.mean(1) if anchor is None else np.broadcast_to(np.asarray(anchor, np.float32), (len(co), 3))
        self.parts.append((co, np.asarray(uv, np.float32), np.asarray(col, np.float32), anchor))

    def box(self, lo, hi, tile="flat", tint=(1, 1, 1), emit=0.0, faces="xXyYzZ", split=True, vary=0.0, rng=None):
        """Axis aligned box. `tile` is mapped 1 block = 1 tile and cut at block lines, so any size works.
        faces: x/X = -x/+x side, y/Y, z/Z."""
        lo, hi = np.minimum(lo, hi).astype(float), np.maximum(lo, hi).astype(float)
        tint = B.rgb(tint) if isinstance(tint, str) else np.asarray(tint, float)
        ti = tile if isinstance(tile, dict) else {"all": tile}
        for key, d in zip("XxYyZz", range(6)):
            if key not in faces:
                continue
            name = ti.get(key) or ti.get("side" if d < 4 else "top" if d == 4 else "bottom") or ti.get("all", "flat")
            self._face(lo, hi, d, B.tiles() and B.TILE_INDEX[name], tint, emit, split and name != "flat", vary, rng)
        return self

    def boxes(self, lo, hi, tile="flat", tint=(1, 1, 1), emit=0.0, faces="xXyYzZ", mask=None):
        """Many boxes in one go (no splitting at block lines): lo, hi (n, 3), tint (n, 3) or one colour,
        emit (n,) or one value, mask (n, 6) = which faces to keep in the order x+ x- y+ y- z+ z-."""
        lo, hi = np.asarray(lo, np.float32), np.asarray(hi, np.float32)
        n = len(lo)
        c, h = (lo + hi) / 2, (hi - lo) / 2
        t = np.broadcast_to(B.rgb(tint) if isinstance(tint, str) else np.asarray(tint, np.float32), (n, 3))
        e = np.broadcast_to(np.asarray(emit, np.float32), (n,))
        x0, y0, s = B.tile_uv(B.tiles() and B.TILE_INDEX[tile])
        uv1 = np.stack([x0 + EPS_UV + UV01[:, 0] * (s - 2 * EPS_UV), y0 + EPS_UV + UV01[:, 1] * (s - 2 * EPS_UV)], -1)
        for key, d in zip("XxYyZz", range(6)):
            if key not in faces:
                continue
            k = np.ones(n, bool) if mask is None else np.asarray(mask)[:, d]
            if not k.any():
                continue
            corner = np.stack([NRM[d] + a * TAN_U[d] + b * TAN_V[d] for a, b in CORNER]).astype(np.float32)
            col = np.zeros((int(k.sum()), 4, 4), np.float32)
            col[..., :3], col[..., 3] = np.clip(t[k], 0, 1)[:, None], e[k][:, None]
            self.quads(c[k][:, None] + corner[None] * h[k][:, None], np.broadcast_to(uv1, (len(col), 4, 2)), col, c[k])
        return self

    def _face(self, lo, hi, d, tile, tint, emit, split, vary, rng):
        n, u, v = NRM[d], TAN_U[d], TAN_V[d]
        c, h = (lo + hi) / 2, (hi - lo) / 2
        au, av = int(abs(u).argmax()), int(abs(v).argmax())
        su, sv = u[au], v[av]
        ur = np.array([-h[au], h[au]]) + c[au] * su          # signed range along u
        vr = np.array([-h[av], h[av]]) + c[av] * sv
        cu = self._cuts(ur) if split else ur
        cv = self._cuts(vr) if split else vr
        u0, v0 = np.meshgrid(cu[:-1], cv[:-1], indexing="ij")
        u1, v1 = np.meshgrid(cu[1:], cv[1:], indexing="ij")
        u0, v0, u1, v1 = (a.ravel() for a in (u0, v0, u1, v1))
        k = len(u0)
        us, vs = np.stack([u0, u1, u1, u0], 1), np.stack([v0, v0, v1, v1], 1)
        co = np.zeros((k, 4, 3))
        co += (c + n * h)[None, None] * abs(n)
        co[..., au], co[..., av] = us * su, vs * sv
        fu, fv = us - np.floor(u0 + 1e-6)[:, None], vs - np.floor(v0 + 1e-6)[:, None]
        if not split:
            fu, fv = np.tile(UV01[:, 0], (k, 1)), np.tile(UV01[:, 1], (k, 1))
        x0, y0, s = B.tile_uv(tile)
        uv = np.stack([x0 + np.clip(fu * s, EPS_UV, s - EPS_UV), y0 + np.clip(fv * s, EPS_UV, s - EPS_UV)], -1)
        t = np.ones((k, 1)) * tint
        if vary and rng is not None:
            t = t * (1 + rng.uniform(-vary, vary, (k, 1)))
        col = np.zeros((k, 4, 4))
        col[..., :3], col[..., 3] = np.clip(t, 0, 1)[:, None], emit
        self.quads(co, uv, col, c)

    @staticmethod
    def _cuts(r):
        inner = np.arange(np.floor(r[0] + 1e-6) + 1, np.ceil(r[1] - 1e-6))
        return np.concatenate([[r[0]], inner, [r[1]]])

    def lamp(self, pos, color="amber", power=1.0, reach=8):
        self.lamps.append((*pos, *B.lin(B.rgb(color)), power, reach))
        return self

    # -- using a soup as a model ----------------------------------------------------------------
    def merged(self):
        if not self.parts:
            z = np.zeros
            return z((0, 4, 3), np.float32), z((0, 4, 2), np.float32), z((0, 4, 4), np.float32), z((0, 3), np.float32)
        if len(self.parts) > 1:
            self.parts = [tuple(np.concatenate(a) for a in zip(*self.parts))]
        return self.parts[0]

    def place(self, model, pos, turn=0, scale=1.0, tint=(1, 1, 1), lamps=True, yaw=None, whole=True):
        """Copy `model` (a Soup around its own origin) here. turn = quarter turns, yaw = free angle (radians).
        whole: the model grows as one piece from its foot; False: every box grows by itself."""
        co, uv, col, anc = model.merged()
        a = turn * np.pi / 2 if yaw is None else yaw
        ca, sa = np.cos(a), np.sin(a)
        if yaw is None:
            ca, sa = round(ca), round(sa)
        R = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]], np.float32) * scale
        c2 = col.copy()
        c2[..., :3] = np.clip(c2[..., :3] * np.asarray(tint, np.float32), 0, 1)
        pos = np.asarray(pos, np.float32)
        self.parts.append((co @ R.T + pos, uv, c2, np.broadcast_to(pos, (len(co), 3)) if whole else anc @ R.T + pos))
        if lamps:
            for l in model.lamps:
                p = R @ np.array(l[:3]) + np.asarray(pos)
                self.lamps.append((*p, *l[3:6], l[6], l[7]))
        return self


class World:
    """One place. a[x, y, z] holds block ids; index (0,0,0) sits at `origin`."""

    def __init__(self, sx, sy, sz, origin=(0, 0, 0)):
        self.a = np.zeros((sx, sy, sz), np.uint8)
        self.origin = np.array(origin, np.int64)
        self.solid = np.zeros((sx, sy, sz), bool)      # extra occupancy from placed models
        self.soup = Soup()
        self.tint = None                               # optional (sx, sy, 3) ground tint
        self.L = None

    # -- block editing (world coordinates) ------------------------------------------------------
    def _i(self, p):
        return np.asarray(np.floor(np.asarray(p, float) + 1e-6), np.int64) - self.origin

    def fill(self, lo, hi, block):
        """Fill blocks from corner lo to corner hi (hi not included)."""
        a, b = self._i(lo).clip(0, self.a.shape), self._i(hi).clip(0, self.a.shape)
        self.a[a[0]:b[0], a[1]:b[1], a[2]:b[2]] = B.BLOCK_ID[block] if block else 0

    def heights(self, h, top, under="soil", depth=3, base="stone"):
        """Terrain from a height map (blocks above origin z). top/under: names or id arrays (sx, sy)."""
        h = np.asarray(h).astype(int).clip(1, self.a.shape[2])
        z = np.arange(self.a.shape[2])[None, None]
        def ids(b):
            return (np.full(h.shape, B.BLOCK_ID[b]) if isinstance(b, str) else np.asarray(b))[..., None]
        H = h[..., None]
        self.a = np.where(z < H - depth, B.BLOCK_ID[base], np.where(z < H - 1, ids(under), np.where(z < H, ids(top), 0))).astype(np.uint8)
        self.h = h
        return self

    def ground(self, x, y):
        """World z of the top surface at (x, y)."""
        i, j = int(np.floor(x)) - self.origin[0], int(np.floor(y)) - self.origin[1]
        i, j = np.clip(i, 0, self.a.shape[0] - 1), np.clip(j, 0, self.a.shape[1] - 1)
        col = np.flatnonzero(self.a[i, j])
        return int(self.origin[2] + (col.max() + 1 if len(col) else 0))

    def place(self, model, pos, turn=0, solid=None, **kw):
        """Place a model. solid=(lo, hi) in model space marks blocks that should shade and block light."""
        self.soup.place(model, pos, turn, **kw)
        if solid is not None:
            a = turn * np.pi / 2
            R = np.round(np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]]))
            c = np.array([R @ np.array(solid[0], float), R @ np.array(solid[1], float)]) + np.asarray(pos, float)
            lo, hi = self._i(c.min(0) + 1e-3).clip(0, self.a.shape), (self._i(c.max(0) - 1e-3) + 1).clip(0, self.a.shape)
            self.solid[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]] = True

    # -- light ----------------------------------------------------------------------------------
    def bake(self):
        """Lamp light per block: falls off with distance and cannot pass through solid blocks."""
        occ = (self.a > 0) | self.solid
        L = np.zeros(self.a.shape + (3,), np.float32)
        coarse = None
        for x, y, z, r, g, b, power, reach in self.soup.lamps:
            R = int(np.ceil(reach))
            p = np.array([x, y, z]) - self.origin
            c = np.floor(p).astype(int)
            lo, hi = np.maximum(c - R, 0), np.minimum(c + R + 1, occ.shape)
            if (hi <= lo).any():
                continue
            s = tuple(slice(i, j) for i, j in zip(lo, hi))
            if reach > 14:                                    # wide lamps: find the lit space on a half-size grid
                if coarse is None:
                    q = np.pad(occ, [(0, n % 2) for n in occ.shape], mode="edge").astype(np.uint8)
                    coarse = q[::2, ::2, ::2] + q[1::2, ::2, ::2] + q[::2, 1::2, ::2] + q[::2, ::2, 1::2] + q[1::2, 1::2, ::2] + q[1::2, ::2, 1::2] + q[::2, 1::2, 1::2] + q[1::2, 1::2, 1::2] > 3
                l2, h2 = lo // 2, (hi + 1) // 2
                seen = self._flood(~coarse[tuple(slice(i, j) for i, j in zip(l2, h2))], c // 2 - l2, R // 2 + R // 4)
                off = lo - 2 * l2
                seen = seen.repeat(2, 0).repeat(2, 1).repeat(2, 2)[tuple(slice(o, o + n) for o, n in zip(off, hi - lo))]
            else:
                seen = self._flood(~occ[s], c - lo, R + R // 2)
            ax = [np.arange(i, j) + 0.5 - q for i, j, q in zip(lo, hi, p)]
            d2 = (ax[0][:, None, None] ** 2 + ax[1][None, :, None] ** 2 + ax[2][None, None] ** 2).astype(np.float32)
            f = np.clip(1 - d2 / (reach * reach), 0, 1) ** 2 / (1 + d2 / 5.0) * power * seen
            L[s] += f[..., None].astype(np.float32) * np.array([r, g, b], np.float32)
        self.L = L
        self.occ = occ
        return self

    @staticmethod
    def _flood(free, start, steps):
        """Cells a lamp at `start` can reach through free space within `steps` moves."""
        seen = np.zeros(free.shape, bool)
        k = tuple(np.clip(start, 0, np.array(free.shape) - 1))
        seen[k] = True
        count = 1
        for _ in range(steps):
            g2 = seen.copy()
            g2[1:] |= seen[:-1]; g2[:-1] |= seen[1:]
            g2[:, 1:] |= seen[:, :-1]; g2[:, :-1] |= seen[:, 1:]
            g2[:, :, 1:] |= seen[:, :, :-1]; g2[:, :, :-1] |= seen[:, :, 1:]
            g2 &= free
            g2[k] = True
            seen = g2
            n = int(np.count_nonzero(g2))
            if n == count:
                break
            count = n
        return seen

    @staticmethod
    def _blur(v, r):
        for ax in range(3):
            p = np.concatenate([np.repeat(v.take([0], ax), r + 1, ax), v, np.repeat(v.take([-1], ax), r, ax)], ax)
            c = np.cumsum(p, ax, dtype=np.float32)
            n = v.shape[ax]
            v = (c.take(range(2 * r + 1, 2 * r + 1 + n), ax) - c.take(range(0, n), ax)) / (2 * r + 1)
        return v

    def _wide(self):
        """Soft large-scale shade: how closed-in each block is."""
        if not hasattr(self, "wide"):
            b = self._blur(self.occ.astype(np.float32), 2)
            self.wide = np.clip(1.28 - 0.95 * b, 0.45, 1.0).astype(np.float32)
        return self.wide

    # -- meshing --------------------------------------------------------------------------------
    def terrain_arrays(self, seed=0):
        if self.L is None:
            self.bake()
        tile, rot = B.block_tables()
        pad = np.pad(self.a, 1, mode="edge")
        occ = pad > 0
        occ[:, :, 0] = True                               # nothing to see from below
        shade_occ = np.pad(self.occ, 1, mode="edge")
        L = np.pad(self.L, ((1, 1), (1, 1), (1, 1), (0, 0)))
        W = np.pad(self._wide(), 1, mode="edge")
        rng = np.random.default_rng(seed)
        out = []
        for d in range(6):
            n, u, v = NRM[d], TAN_U[d], TAN_V[d]
            nb = np.roll(occ, -n, (0, 1, 2))
            m = occ & ~nb
            m[0], m[-1], m[:, 0], m[:, -1], m[:, :, 0], m[:, :, -1] = False, False, False, False, False, False
            i = np.argwhere(m)
            if not len(i):
                continue
            q = i + n
            shade, glow, co = [], [], []
            for su, sv in CORNER:
                cells = [q, q + su * u, q + sv * v, q + su * u + sv * v]
                o = [shade_occ[tuple(c.T)] for c in cells]
                a, b, c = o[1], o[2], o[3]
                ao = AO_CURVE[np.where(a & b, 0, 3 - (a.astype(int) + b + c))]
                w = [1.0 - k for k in o]
                w[0] = np.ones(len(i))
                s = sum(w)
                shade.append(ao * W[tuple(q.T)])
                glow.append(sum(L[tuple(c.T)] * k[:, None] for c, k in zip(cells, w)) / s[:, None])
                co.append((i - 1 + 0.5) + n * 0.5 + su * u * 0.5 + sv * v * 0.5)
            ids = pad[tuple(i.T)]
            k = np.where(rot[ids, d], rng.integers(0, 4, len(i)), 0)
            uv = UV01[(np.arange(4)[None] + k[:, None]) % 4]
            x0, y0, sz = B.tile_uv(tile[ids, d])
            uv = np.stack([x0[:, None] + EPS_UV + uv[..., 0] * (sz - 2 * EPS_UV), y0[:, None] + EPS_UV + uv[..., 1] * (sz - 2 * EPS_UV)], -1)
            col = np.zeros((len(i), 4, 4), np.float32)
            col[..., :3] = np.stack(shade, 1)[..., None] * (1 + rng.uniform(-0.05, 0.05, len(i)))[:, None, None]
            if self.tint is not None:
                col[..., :3] *= self.tint[i[:, 0] - 1, i[:, 1] - 1][:, None]
            co = np.stack(co, 1).astype(np.float32) + self.origin
            glow = np.stack(glow, 1)
            flip = (shade[0] + shade[2]) < (shade[1] + shade[3])   # keeps corner shade smooth
            for arr in (co, uv, col, glow):
                arr[flip] = np.roll(arr[flip], 1, 1)
            out.append((co, uv, np.clip(col, 0, 1), glow, (i - 1 + 0.5 + self.origin).astype(np.float32)))
        *arrays, self.block_anchor = (np.concatenate(z) for z in zip(*out))
        return tuple(arrays)

    def sample(self, vol, p):
        """Trilinear lookup of a block volume at world points."""
        q = p - self.origin - 0.5
        i = np.floor(q).astype(int)
        f = (q - i).astype(np.float32)
        r = 0
        top = np.array(vol.shape[:3]) - 1
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    j = np.clip(i + [dx, dy, dz], 0, top)
                    w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                    s = vol[j[:, 0], j[:, 1], j[:, 2]]
                    r = r + (s * w[:, None] if s.ndim == 2 else s * w)
        return r

    def model_arrays(self):
        co, uv, col, self.model_anchor = self.soup.merged()
        if self.L is None:
            self.bake()
        n = np.cross(co[:, 1] - co[:, 0], co[:, 3] - co[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        c = co.mean(1, keepdims=True)
        p = (co + (c - co) * 0.15 + n[:, None] * 0.55).reshape(-1, 3)
        glow = self.sample(self.L, p).reshape(len(co), 4, 3)
        wide = self.sample(self._wide(), p).reshape(len(co), 4, 1)
        col = col.copy()
        col[..., :3] *= wide
        return co, uv, col, glow


# --- Blender side ------------------------------------------------------------------------------
GLOW_RANGE = 4.0     # glow is stored / GLOW_RANGE so it fits a byte colour


def to_mesh(name, co, uv, col, glow=None, **point):
    """Quads -> bpy mesh. `point` adds per-corner-vertex attributes (float or vector), e.g. birth, ctr."""
    import bpy
    n = len(co)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n * 4)
    me.vertices.foreach_set("co", np.ascontiguousarray(co, np.float32).ravel())
    me.loops.add(n * 4)
    me.loops.foreach_set("vertex_index", np.arange(n * 4, dtype=np.int32))
    me.polygons.add(n)
    me.polygons.foreach_set("loop_start", np.arange(0, n * 4, 4, dtype=np.int32))
    me.update(calc_edges=True)
    me.attributes.new("UVMap", "FLOAT2", "CORNER").data.foreach_set("vector", np.ascontiguousarray(uv, np.float32).ravel())
    me.attributes.new("col", "BYTE_COLOR", "CORNER").data.foreach_set("color", _lin_rgba(col))
    g = np.zeros((n, 4, 4), np.float32) if glow is None else np.concatenate([np.clip(glow / GLOW_RANGE, 0, 1), np.ones((n, 4, 1))], -1).astype(np.float32)
    me.attributes.new("glow", "BYTE_COLOR", "CORNER").data.foreach_set("color", g.ravel())
    for key, val in point.items():
        val = np.ascontiguousarray(val, np.float32)
        kind, field = ("FLOAT_VECTOR", "vector") if val.ndim == 3 else ("FLOAT", "value")
        me.attributes.new(key, kind, "POINT").data.foreach_set(field, val.ravel())
    return me


def grow(anchor, birth, death=1e6):
    """Extra attributes for block_material(anim=True): per-quad birth/death seconds and anchors -> per corner."""
    n = len(anchor)
    r = lambda v: np.repeat(np.broadcast_to(np.asarray(v, np.float32), (n,))[:, None], 4, 1)
    return {"birth": r(birth), "death": r(death), "ctr": np.repeat(np.asarray(anchor, np.float32)[:, None], 4, 1)}


def wave(anchor, centre, t0, speed, jitter=0.15, seed=0, flat=True):
    """Seconds at which a ring spreading from `centre` at `speed` blocks/s reaches each anchor."""
    d = np.asarray(anchor)[:, :2 if flat else 3] - np.asarray(centre)[:2 if flat else 3]
    key = (np.round(np.asarray(anchor) * 2).astype(np.int64) * [73856093, 19349663, 83492791]).sum(1) + seed
    return t0 + np.linalg.norm(d, axis=1) / speed + ((key % 1000) / 1000.0) * jitter   # same block -> same time


def _lin_rgba(col):
    c = np.ascontiguousarray(col, np.float32).copy()
    c[..., :3] = B.lin(c[..., :3])
    return c.ravel()


def add(name, mesh, material, collection=None):
    import bpy
    ob = bpy.data.objects.new(name, mesh)
    mesh.materials.append(material)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob
