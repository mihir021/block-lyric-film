"""Moving things for the block films: a camera that may look straight down, crowds moved by numpy, light.

    Fly      camera flight from keys with place, heading, pitch, roll and field of view
    Crowd    many copies of one small model; a Python function says where each one is at time t
    matter   the block material with a light level that crowds or the music can change
    shaft    soft additive light for beams, rays and glows

Everything is a function of the film time, so any frame can be rendered alone and in any order.
"""
import math
import numpy as np
import bpy
import blocks as B
import cam
import mats
import timing
import vox

F = 30
BEAT = 60.0 / timing.FILM["bpm"]
BEAT0 = float(timing.load().get("beat", timing.CONFIG.get("beat0", 0.0))) % BEAT            # film time of a beat of the song


# --- curves over time ------------------------------------------------------------------------------------
def ease(x, a=0.0, b=1.0):
    """0 before a, 1 after b, soft at both ends. Works on arrays."""
    x = np.clip((np.asarray(x, float) - a) / (b - a if b != a else 1e-9), 0, 1)
    return x * x * (3 - 2 * x)


def out(x, p=3.0):
    """0..1 that starts fast and lands softly."""
    return 1 - (1 - np.clip(x, 0, 1)) ** p


def pop(x, over=1.7):
    """0..1 with a small overshoot at the end."""
    x = np.clip(x, 0, 1) - 1
    return 1 + (over + 1) * x ** 3 + over * x ** 2


def pulse(t, late=0.0, decay=5.5):
    """1 on every beat of the song, dying away until the next one. late: seconds after the beat."""
    x = np.mod(np.asarray(t, float) - BEAT0 - late, BEAT)
    return np.minimum(x / .045, 1) * np.exp(-decay * np.maximum(x - .045, 0))


def heart(t):
    """Heartbeat 0..1: a strong push on the beat and a softer one right after it."""
    x = np.mod(np.asarray(t, float) - BEAT0 + .06, BEAT)
    return np.exp(-((x - .06) / .070) ** 2) + .50 * np.exp(-((x - .30) / .090) ** 2)


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


# --- camera ------------------------------------------------------------------------------------------------
class Fly:
    """yaw 0 looks along +y, 90 along +x; pitch -90 looks straight down; roll turns the picture clockwise.
    Angles are interpolated themselves (no look-at points), so whips and straight-down views stay steady."""

    def __init__(self, fov=70.0, soft=.12, tight=False):
        self.k, self.fov, self.soft, self.tight, self._s, self.arcs = [], fov, soft, tight, None, []

    def key(self, t, pos, look=None, yaw=None, pitch=None, roll=0.0, fov=None, dist=None):
        """Either `look` (a point) or yaw and pitch. dist: how far away the things are that matter (for speeds)."""
        last = self.k[-1] if self.k else None
        if look is not None:
            d = np.asarray(look, float) - np.asarray(pos, float)
            yaw = math.degrees(math.atan2(d[0], d[1])) if yaw is None else yaw
            pitch = math.degrees(math.atan2(d[2], math.hypot(d[0], d[1]))) if pitch is None else pitch
            dist = float(np.linalg.norm(d)) if dist is None else dist
            if last is not None:                                 # the short way round
                yaw += 360 * round((last[4] - yaw) / 360)
        self.k.append((float(t), *map(float, pos), float(yaw), float(pitch), float(roll), float(fov or self.fov), float(dist or (last[8] if last else 20.0))))
        self._s = None
        return self

    def arc(self, t0, t1, pivot, a0, a1, lead=.25, tail=.25, up=(0, 0)):
        """While words are read (t0 to t1) the camera swings slowly round `pivot`, best the middle of the words: they keep their place in the
        picture and all that stands behind them travels past. Angles in degrees, positive = seen from the left; `up` the same in height,
        positive = from higher up. About 4 to 6 degrees a second look alive and stay readable. The way in and out (`lead`, `tail` seconds)
        belongs into the fast moves before and after."""
        self.arcs.append((t0, t1, np.asarray(pivot, float), (a0, a1), up, lead, tail))
        self._s = None
        return self

    def _swing(self, t, v):
        for t0, t1, pivot, side, up, lead, tail in self.arcs:
            step = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
            part = lambda a: np.radians(np.where(t < t0, a[0] * step((t - t0 + lead) / max(lead, 1e-6)), np.where(t <= t1, a[0] + (a[1] - a[0]) * (t - t0) / (t1 - t0), a[1] * (1 - step((t - t1) / max(tail, 1e-6))))))
            th, ph = part(side), part(up)
            q = v[:, :3] - pivot
            x, y, z = q[:, 0] * np.cos(th) + q[:, 1] * np.sin(th), q[:, 1] * np.cos(th) - q[:, 0] * np.sin(th), q[:, 2]
            v[:, 3] += np.degrees(th)
            fx, fy = np.sin(np.radians(v[:, 3])), np.cos(np.radians(v[:, 3]))
            on = x * fx + y * fy                                      # along the view, negative = in front of the pivot
            on2, z2 = on * np.cos(ph) + z * np.sin(ph), z * np.cos(ph) - on * np.sin(ph)
            v[:, 0], v[:, 1], v[:, 2] = pivot[0] + x + (on2 - on) * fx, pivot[1] + y + (on2 - on) * fy, pivot[2] + z2
            v[:, 4] -= np.degrees(ph)
        return v

    def sample(self, rate=240):
        if self._s is None:
            k = np.array(sorted(self.k), float)
            t = np.arange(k[0, 0], k[-1, 0] + 1e-9, 1 / rate)
            v = np.concatenate([cam._catmull(k[:, 0], k[:, 1:7], t, self.tight), cam._pchip(k[:, 0], k[:, 7:], t)], 1)
            self._s = t, cam._soft(self._swing(t, v), self.soft, rate)
        return self._s

    def at(self, t):
        """x y z yaw pitch roll fov dist at time t"""
        T, v = self.sample()
        return np.array([np.interp(t, T, v[:, j]) for j in range(v.shape[1])])

    @staticmethod
    def axes(row):
        """right, up, forward of a sampled row, roll included."""
        y, p, k = np.radians(row[3:6])
        f = np.array([math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), math.sin(p)])
        r = np.array([math.cos(y), -math.sin(y), 0.0])
        u = np.cross(r, f)
        return r * math.cos(k) - u * math.sin(k), u * math.cos(k) + r * math.sin(k), f

    def basis(self, t):
        v = self.at(t)
        return (v[:3], *self.axes(v))

    @staticmethod
    def zoom(row):
        """Pixels per block at distance 1 in the 1080 x 1920 picture."""
        return 960 / math.tan(math.radians(row[6]) / 2)

    def point(self, t, px, py, dist):
        """World point seen at (px, py) of 1080 x 1920, `dist` blocks deep, at time t."""
        v = self.at(t)
        r, u, f = self.axes(v)
        z = self.zoom(v)
        return v[:3] + dist * (f + r * (px - 540) / z + u * (960 - py) / z)

    def project(self, t, pts):
        """World points -> (n, 3): picture x, picture y, depth."""
        v = self.at(t)
        r, u, f = self.axes(v)
        q = np.asarray(pts, float) - v[:3]
        z = q @ f
        s = self.zoom(v) / np.where(z > 1e-3, z, np.nan)
        return np.stack([540 + (q @ r) * s, 960 - (q @ u) * s, z], 1)

    def frames(self, f0, f1):
        T, v = self.sample()
        f = np.arange(f0, f1 + 1)
        return f, np.stack([np.interp(f / F, T, v[:, j]) for j in range(v.shape[1])], 1)

    def path(self, f0, f1):
        """The same flight as (frames, rows of position, look-at point, fov, roll): what mats.falling(path=...) needs to leave out pieces
        close to the lens. (frames() has angles in those columns; given to falling() it finds the wrong pieces.)"""
        f, v = self.frames(f0, f1)
        ahead = np.stack([self.axes(row)[2] for row in v])
        return f, np.concatenate([v[:, :3], v[:, :3] + 10 * ahead, v[:, 6:7], v[:, 5:6]], 1)

    def speeds(self, f0, f1, every=10):
        """Prints how fast the picture moves (% of the width per frame) for things `dist` blocks away."""
        fr, v = self.frames(f0, f1)
        out_ = []
        for a, b in zip(v[:-1], v[1:]):
            r, u, f = self.axes(a)
            z = self.zoom(a)
            was = np.array([(x, y) for x in (-300, 0, 300) for y in (-300, 0, 300)], float)
            pts = a[:3] + a[7] * (f + np.outer(was[:, 0], r) / z + np.outer(was[:, 1], u) / z)
            r2, u2, f2 = self.axes(b)
            q = pts - b[:3]
            d = np.maximum(q @ f2, .01)
            p = np.stack([q @ r2, q @ u2], 1) / d[:, None] * self.zoom(b)
            out_.append(np.median(np.linalg.norm(p - was, axis=1)) / 10.8)
        out_ = np.array(out_)
        sp = np.linalg.norm(np.diff(v[:, :3], axis=0), axis=1)
        turn = np.abs(np.diff(v[:, 3:5], axis=0)).max(1)
        print(f"camera {f0}-{f1}: median {np.median(out_):.2f} % of the width a frame, top {out_.max():.1f}; blocks a frame top {sp.max():.2f}; turn top {turn.max():.1f} deg a frame")
        for i in range(0, len(out_), every):
            print(f"  {f0 + i:4d}-{min(f0 + i + every, f1):4d}  {np.mean(out_[i:i + every]):5.2f} %  {np.mean(sp[i:i + every]):5.2f} bl  z {v[i, 2]:6.1f}  yaw {v[i, 3]:6.1f}  pitch {v[i, 4]:6.1f}")
        return out_

    def bake(self, name="cam", f0=0, f1=100, clip=(.02, 1200)):
        from mathutils import Matrix
        d = bpy.data.cameras.new(name)
        o = bpy.data.objects.new(name, d)
        s = bpy.context.scene
        s.collection.objects.link(o)
        s.camera = o
        d.sensor_fit, d.lens_unit, d.clip_start, d.clip_end = "VERTICAL", "FOV", *clip
        o.rotation_mode = "QUATERNION"
        prev = None
        for f, row in zip(*self.frames(f0, f1)):
            r, u, fw = self.axes(row)
            q = Matrix(np.stack([r, u, -fw], 1).tolist()).to_quaternion()
            if prev is not None and q.dot(prev) < 0:
                q.negate()
            prev = q.copy()
            o.location, o.rotation_quaternion, d.angle = row[:3].tolist(), q, math.radians(row[6])
            o.keyframe_insert("location", frame=int(f))
            o.keyframe_insert("rotation_quaternion", frame=int(f))
            d.keyframe_insert("lens", frame=int(f))
        return o


def seen(fly, arrays, times, margin=1.25, far=1e9):
    """Keep only quads that face the camera and lie in the picture (plus a margin) at one of `times`."""
    co = np.asarray(arrays[0])
    c = co.mean(1)
    n = np.cross(co[:, 1] - co[:, 0], co[:, 2] - co[:, 0])
    size = np.linalg.norm(co[:, 2] - co[:, 0], axis=1)
    keep = np.zeros(len(co), bool)
    for t in times:
        v = fly.at(t)
        q = fly.project(t, c)
        r = size * fly.zoom(v) / np.maximum(q[:, 2], .3)
        with np.errstate(invalid="ignore"):
            keep |= (((v[:3] - c) * n).sum(1) > 0) & (q[:, 2] > -size) & (q[:, 2] < far) & (((abs(q[:, 0] - 540) < 540 * margin + r) & (abs(q[:, 1] - 960) < 960 * margin + r)) | (q[:, 2] < 2.5))
    print(f"  {len(co) / 1000:.0f}k quads, {keep.sum() / 1000:.0f}k can be seen")
    return tuple(np.asarray(a)[keep] for a in arrays)


# --- crowds --------------------------------------------------------------------------------------------------
ACTORS = []


def _tick(scene, *_):
    t = (scene.frame_current + scene.frame_subframe) / F
    for a in ACTORS:
        a.show(t)


class Crowd:
    """n copies of `model` (a Soup or (co, uv, col) arrays round its own origin) in one mesh.

    pose(t) returns a dict with
        at     (n, 3) places
        size   (n,) or (n, 3) scale, 0 hides a copy             (default 1)
        axes   (n, 3, 3), rows = where the model's x, y, z point (default upright)
        power  (n,) light level, needs a material with power=True (default 1)
    span = (first second, last second) in which it is needed; it rests outside.
    """

    def __init__(self, name, model, n, pose, material, tint=None, span=(-1e9, 1e9), shadow=False, glow=None):
        co, uv, col = (model.merged() if isinstance(model, vox.Soup) else model)[:3]
        self.co, self.n, self.m, self.pose, self.span = np.asarray(co, np.float32), n, len(co), pose, span
        c = np.broadcast_to(np.asarray(col, np.float32), (n, *np.shape(col))).copy()
        if tint is not None:
            c[..., :3] = np.clip(c[..., :3] * np.asarray(tint, np.float32)[:, None, None], 0, 1)
        g = None if glow is None else np.broadcast_to(np.asarray(glow, np.float32).reshape(-1, 1, 1, 3), (n, self.m, 4, 3)).reshape(-1, 4, 3)
        zero = np.zeros((n * self.m, 4, 3), np.float32)
        me = vox.to_mesh(name, zero, np.tile(uv, (n, 1, 1)), c.reshape(-1, 4, 4), g, power=np.ones((n * self.m, 4), np.float32))
        self.ob = vox.add(name, me, material)
        self.ob.visible_shadow = shadow
        self.asleep = True
        ACTORS.append(self)
        if _tick not in bpy.app.handlers.frame_change_pre:
            bpy.app.handlers.frame_change_pre.append(_tick)

    def place(self, t):
        """(n * m * 4, 3) corner places and (n,) light at time t."""
        p = self.pose(t)
        size = np.asarray(p.get("size", 1.0), np.float32)
        size = np.broadcast_to(size, (self.n,))[:, None] if size.ndim < 2 else size
        co = self.co[None] * size[:, None, None]
        if p.get("axes") is not None:
            co = np.einsum("nqck,nkj->nqcj", co, np.asarray(p["axes"], np.float32))
        return (co + np.asarray(p["at"], np.float32)[:, None, None]).reshape(-1, 3), p.get("power")

    def show(self, t):
        me = self.ob.data
        if not self.span[0] <= t <= self.span[1]:
            if not self.asleep:
                me.vertices.foreach_set("co", np.zeros(self.n * self.m * 12, np.float32))
                me.update()
                self.asleep = True
            return
        co, power = self.place(t)
        me.vertices.foreach_set("co", np.ascontiguousarray(co, np.float32).ravel())
        if power is not None:
            w = np.repeat(np.broadcast_to(np.asarray(power, np.float32), (self.n,)), self.m * 4)
            me.attributes["power"].data.foreach_set("value", np.ascontiguousarray(w))
        me.update()
        self.asleep = False


def frame_axes(forward, up=(0, 0, 1)):
    """Rows x, y, z for models that look along -y: y points against `forward`. (n, 3) -> (n, 3, 3)"""
    y = -unit(forward)
    x = unit(np.cross(y, np.broadcast_to(np.asarray(up, float), y.shape)))
    return np.stack([x, y, np.cross(x, y)], -2)


def turn_axes(angle, axis=2):
    """Rows of a turn by `angle` (n,) radians round x (0), y (1) or z (2)."""
    a = np.asarray(angle, float)
    c, s, o, i = np.cos(a), np.sin(a), np.zeros_like(a), np.ones_like(a)
    rows = {2: [(c, s, o), (-s, c, o), (o, o, i)], 0: [(i, o, o), (o, c, s), (o, -s, c)], 1: [(c, o, -s), (o, i, o), (s, o, c)]}[axis]
    return np.stack([np.stack(r, -1) for r in rows], -2)


# --- materials -------------------------------------------------------------------------------------------------
def matter(name, gloss=0.0, rough=.30, emit=1.0, noise=.04, power=False, beat=0.0, run=None, metal=0.0, grain=16.0, haze=True, lit=False, skin=1.0):
    """The block material (atlas tile x colour, baked lamp glow, light of its own) with a changing light level.

    power : light x attribute `power` (crowds set it)
    beat  : light x (1 - beat + 2 * beat * pulse) on the beat of the song; run = blocks per second: attribute
            `far` (blocks from the heart) delays the pulse, so light travels
    metal : 0..1 share of a coloured mirror (copper, brass)
    lit   : light x the object's own property "lit" (keyframed per object: eyes, lanterns, windows)
    skin  : how much light from outside it takes (coals and flames: little, so they keep their colour)
    """
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    net = mats.Net(m.node_tree)
    M = net.math
    env = net.new("ShaderNodeGroup", {"node_tree": mats.env_group()}).outputs
    tex = net.new("ShaderNodeTexImage", {"image": mats.atlas_image(), "interpolation": "Closest"})
    net.set(tex.inputs[0], net.attr("UVMap").outputs["Vector"])
    col, glow = net.attr("col"), net.attr("glow")
    base = net.vec("MULTIPLY", tex.outputs["Color"], col.outputs["Color"])
    if noise:
        tc = net.new("ShaderNodeTexCoord")
        p = net.vec("SUBTRACT", tc.outputs["Object"], net.vec("SCALE", tc.outputs["Normal"], scale=.004))
        wn = net.new("ShaderNodeTexWhiteNoise", {"noise_dimensions": "3D"}, Vector=net.vec("FLOOR", net.vec("SCALE", p, scale=grain)))
        base = net.vec("SCALE", base, scale=M("ADD", 1 - noise, M("MULTIPLY", wn.outputs["Value"], 2 * noise)))
    own = M("MULTIPLY", M("ADD", tex.outputs["Alpha"], col.outputs["Alpha"]), M("MULTIPLY", env["EmitGain"], emit))
    if power:
        own = M("MULTIPLY", own, net.attr("power").outputs["Fac"])
    if lit:
        own = M("MULTIPLY", own, net.attr("lit", "OBJECT").outputs["Fac"])
    if beat:
        T = M("SUBTRACT", env["T"], BEAT0)
        if run:
            T = M("SUBTRACT", T, M("DIVIDE", net.attr("far").outputs["Fac"], run))
        x = M("FLOORED_MODULO", T, BEAT)
        x = M("MULTIPLY", M("DIVIDE", x, .05, clamp=True), M("EXPONENT", M("MULTIPLY", x, -5.0)))
        own = M("MULTIPLY", own, M("ADD", 1 - beat, M("MULTIPLY", x, 2.4 * beat)))
    light = net.vec("ADD", net.vec("SCALE", base, scale=own), net.vec("MULTIPLY", base, net.vec("SCALE", glow.outputs["Color"], scale=M("MULTIPLY", env["GlowGain"], 4.0))))
    em = net.new("ShaderNodeEmission", Color=light, Strength=1.0)
    surf = net.new("ShaderNodeBsdfDiffuse", Color=base if skin == 1 else net.vec("SCALE", base, scale=skin)).outputs[0]

    def over(share, color):
        g = net.new("ShaderNodeBsdfGlossy", Color=color, Roughness=rough)
        s = net.new("ShaderNodeMixShader")
        net.set(s.inputs[0], share)
        net.l.new(surf, s.inputs[1])
        net.l.new(g.outputs[0], s.inputs[2])
        return s.outputs[0]
    if metal:
        surf = over(metal, net.vec("SCALE", base, scale=1.35))
    if gloss:
        surf = over(net.new("ShaderNodeFresnel", IOR=1.0 + gloss).outputs[0], (1, 1, 1))
    add = net.new("ShaderNodeAddShader")
    net.l.new(surf, add.inputs[0])
    net.l.new(em.outputs[0], add.inputs[1])
    net.l.new(mats.haze(net, env, add.outputs[0]) if haze else add.outputs[0], net.new("ShaderNodeOutputMaterial").inputs["Surface"])
    m.use_backface_culling = True
    m.use_backface_culling_shadow = False
    return m


def shaft(name, color="#FFC070", gain=1.0):
    """Light in the air: adds colour x `col` alpha x attribute `power`, no surface of its own. Seen from both sides."""
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    net = mats.Net(m.node_tree)
    c = net.vec("MULTIPLY", net.attr("col").outputs["Color"], tuple(B.lin(B.rgb(color))))
    e = net.new("ShaderNodeEmission", Color=c, Strength=net.math("MULTIPLY", net.math("MULTIPLY", net.attr("col").outputs["Alpha"], net.attr("power").outputs["Fac"]), gain))
    add = net.new("ShaderNodeAddShader")
    net.l.new(e.outputs[0], add.inputs[0])
    net.l.new(net.new("ShaderNodeBsdfTransparent").outputs[0], add.inputs[1])
    net.l.new(add.outputs[0], net.new("ShaderNodeOutputMaterial").inputs["Surface"])
    m.surface_render_method = "BLENDED"
    m.use_backface_culling = False
    return m


def lamp(name, pos, color, power, radius=.5, shadow=False, keys=None, reach=None):
    """A real point light. keys = [(second, watts), ...]"""
    d = bpy.data.lights.new(name, "POINT")
    d.color, d.energy, d.shadow_soft_size, d.use_shadow = tuple(B.lin(B.rgb(color))), power, radius, shadow
    if reach:
        d.use_custom_distance, d.cutoff_distance = True, reach
    o = bpy.data.objects.new(name, d)
    o.location = tuple(map(float, pos))
    bpy.context.scene.collection.objects.link(o)
    for t, e in keys or []:
        d.energy = e
        d.keyframe_insert("energy", frame=t * F)
    return o
