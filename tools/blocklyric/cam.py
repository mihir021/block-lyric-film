"""The camera: one smooth flight from a short list of keys.

    c = Flight(fov=78)
    c.key(t, pos, look, fov=None, roll=0)      # film seconds, world points, degrees
    c.bake(name="cam")                          # one key per frame in the scene

The path goes through the keys without overshooting, then a small time blur (soft) rounds off every
speed change, so nothing jerks. `report()` prints speeds to catch jumps before rendering.
"""
import numpy as np

FPS = 30


def _pchip(x, y, q):
    """Shape-preserving cubic through (x, y) at q; y may have several columns."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if y.ndim == 1:
        y = y[:, None]
    h = np.diff(x)[:, None]
    d = np.diff(y, axis=0) / h
    m = np.zeros_like(y)
    if len(x) > 2:
        a, b = d[:-1], d[1:]
        w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
        with np.errstate(divide="ignore", invalid="ignore"):
            mm = (w1 + w2) / (w1 / a + w2 / b)
        m[1:-1] = np.where(a * b > 0, mm, 0)
        m[0], m[-1] = d[0], d[-1]
    else:
        m[:] = d
    i = np.clip(np.searchsorted(x, q, side="right") - 1, 0, len(x) - 2)
    t = ((q - x[i]) / (x[i + 1] - x[i]))[:, None].clip(0, 1)
    hh = h[i]
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * y[i] + (t ** 3 - 2 * t ** 2 + t) * hh * m[i]
            + (-2 * t ** 3 + 3 * t ** 2) * y[i + 1] + (t ** 3 - t ** 2) * hh * m[i + 1])


def _catmull(x, y, q, tight=False):
    """Smooth cubic through the keys (keeps moving through them); used for positions.
    tight: never swings past a key (no wind-up before a move)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    m = np.zeros_like(y)
    m[1:-1] = ((y[1:-1] - y[:-2]) / (x[1:-1] - x[:-2])[:, None] * (x[2:] - x[1:-1])[:, None]
               + (y[2:] - y[1:-1]) / (x[2:] - x[1:-1])[:, None] * (x[1:-1] - x[:-2])[:, None]) / (x[2:] - x[:-2])[:, None]
    m[0], m[-1] = (y[1] - y[0]) / (x[1] - x[0]), (y[-1] - y[-2]) / (x[-1] - x[-2])
    if tight and len(x) > 2:
        d = np.diff(y, axis=0) / np.diff(x)[:, None]
        lim = 3 * np.minimum(abs(d[:-1]), abs(d[1:]))
        m[1:-1] = np.where(d[:-1] * d[1:] > 0, np.clip(m[1:-1], -lim, lim), 0)
    i = np.clip(np.searchsorted(x, q, side="right") - 1, 0, len(x) - 2)
    h = (x[i + 1] - x[i])[:, None]
    t = ((q - x[i])[:, None] / h).clip(0, 1)
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * y[i] + (t ** 3 - 2 * t ** 2 + t) * h * m[i]
            + (-2 * t ** 3 + 3 * t ** 2) * y[i + 1] + (t ** 3 - t ** 2) * h * m[i + 1])


def _soft(v, sigma, rate):
    """Gaussian blur in time; ends are mirrored so the first and last pose stay put."""
    if sigma <= 0:
        return v
    r = int(4 * sigma * rate) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / (sigma * rate)) ** 2)
    k /= k.sum()
    p = np.concatenate([2 * v[:1] - v[r:0:-1], v, 2 * v[-1:] - v[-2:-r - 2:-1]])
    return np.stack([np.convolve(p[:, j], k, "valid") for j in range(v.shape[1])], 1)


class Flight:
    def __init__(self, fov=78.0, soft=0.14, through=True, tight=False):
        self.k, self.fov, self.soft, self.through, self.tight = [], fov, soft, through, tight

    def key(self, t, pos, look, fov=None, roll=0.0):
        self.k.append((t, *pos, *look, fov or self.fov, roll))
        return self

    def sample(self, rate=240):
        k = np.array(sorted(self.k), float)
        t = np.arange(k[0, 0], k[-1, 0] + 1e-9, 1 / rate)
        f = (lambda x, y, q: _catmull(x, y, q, self.tight)) if self.through else _pchip
        v = np.concatenate([f(k[:, 0], k[:, 1:7], t), _pchip(k[:, 0], k[:, 7:], t)], 1)
        return t, _soft(v, self.soft, rate)

    def at(self, t):
        T, v = self.sample()
        return np.array([np.interp(t, T, v[:, j]) for j in range(v.shape[1])])

    def frames(self, f0=None, f1=None):
        T, v = self.sample()
        f0 = int(np.ceil(T[0] * FPS - 1e-6)) if f0 is None else f0
        f1 = int(np.floor(T[-1] * FPS + 1e-6)) if f1 is None else f1
        f = np.arange(f0, f1 + 1)
        return f, np.stack([np.interp(f / FPS, T, v[:, j]) for j in range(v.shape[1])], 1)

    def report(self):
        f, v = self.frames()
        d = v[:, 3:6] - v[:, :3]
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        turn = np.degrees(np.arccos(np.clip((d[1:] * d[:-1]).sum(1), -1, 1)))
        sp = np.linalg.norm(np.diff(v[:, :3], axis=0), axis=1) * FPS
        jerk = np.abs(np.diff(sp, 2)).max() if len(sp) > 2 else 0
        print(f"camera {f[0]}-{f[-1]}: speed median {np.median(sp):.1f} max {sp.max():.1f} blocks/s, turn max {turn.max():.2f} deg/frame, worst speed kink {jerk:.2f}")

    def apparent(self, frames=None):
        """How fast the picture moves, in % of frame width per frame, for things at the distance the
        camera looks at. Pure numbers, no rendering: a quick way to find jerks."""
        f, v = self.frames() if frames is None else self.frames(*frames)
        out = []
        for a, b in zip(v[:-1], v[1:]):
            P = []
            for r in (a, b):
                z = r[:3] - r[3:6]
                z /= np.linalg.norm(z)
                x = np.cross((0, 0, 1.0), z); x /= np.linalg.norm(x)
                y = np.cross(z, x)
                k = np.radians(r[7])
                P.append((r[:3], x * np.cos(k) + y * np.sin(k), y * np.cos(k) - x * np.sin(k), z, np.tan(np.radians(r[6]) / 2)))
            p, x, y, z, t = P[0]
            d = np.linalg.norm(a[3:6] - a[:3])
            w = t * d * 9 / 16
            pts = np.array([a[3:6] + x * w * i + y * w * j for i in (-.6, 0, .6) for j in (-.6, 0, .6)])
            q = []
            for p, x, y, z, t in P:
                e = pts - p
                dz = np.maximum(-e @ z, 1e-3)
                q.append(np.stack([e @ x / dz / t, e @ y / dz / t], 1) * 16 / 9 * 50)
            out.append(np.median(np.linalg.norm(q[1] - q[0], axis=1)))
        return f[1:], np.array(out)

    def bake(self, name="cam", f0=None, f1=None, clip=(0.02, 1200)):
        import bpy
        from mathutils import Vector, Quaternion
        d = bpy.data.cameras.new(name)
        o = bpy.data.objects.new(name, d)
        s = bpy.context.scene
        s.collection.objects.link(o)
        s.camera = o
        d.sensor_fit, d.lens_unit, d.clip_start, d.clip_end = "VERTICAL", "FOV", *clip
        o.rotation_mode = "QUATERNION"
        prev = None
        for f, row in zip(*self.frames(f0, f1)):
            p, l = Vector(row[:3]), Vector(row[3:6])
            q = (l - p).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), np.radians(row[7]))
            if prev is not None and q.dot(prev) < 0:
                q.negate()
            prev = q.copy()
            o.location, o.rotation_quaternion, d.angle = p, q, np.radians(row[6])
            o.keyframe_insert("location", frame=int(f))
            o.keyframe_insert("rotation_quaternion", frame=int(f))
            d.keyframe_insert("lens", frame=int(f))
        return o
