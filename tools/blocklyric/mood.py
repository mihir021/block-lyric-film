"""Sky, light and haze that change with the song: one sky for the whole scene, every value can be keyed.

    m = mood.Moods(dict(mood.DAY, middle="#FF9A5A", ...))      the first mood
    m.to(2.4, NIGHT, over=.25)                                  from 2.4 s on it turns into NIGHT within .25 s
    m.bake()                                                    once, when all moods are set

A mood: zenith, middle, horizon; dir (towards the square sun or moon), disc, halo, size (0 = no disc), glare, halo_power, stars, strength;
key = (from, colour, power) main light with shadows, rim = the same for a second light from behind, fog = (colour, colour towards the
sun, density).
"""
import math

import bpy
import numpy as np

import blocks as B
import mats

DAY = dict(zenith="#2F74D8", middle="#7FC0F5", horizon="#E8F4FF", dir=(.3, 1, .5), disc="#FFF6D8", halo="#FFE9B0", size=.06, glare=6.0, halo_power=.4, stars=0.0, strength=1.0,
           key=((-.55, -.75, .85), "#FFF0D8", 3.4), rim=((.5, .8, .5), "#FFFFFF", .8), fog=("#CFE6FF", "#FFF0D0", .004))
_COL, _NUM = ("zenith", "middle", "horizon", "disc", "halo"), ("size", "glare", "halo_power", "stars", "strength")


def _lin(c):
    return np.asarray(B.lin(B.rgb(c)), float)


class Moods:
    def __init__(self, first):
        self.list = [(-1e9, 0.0, {**DAY, **first})]
        self.lights = {n: mats.sun_lamp((0, 0, 1), "#FFFFFF", 1.0, a, shadows=True, name="mood_" + n) for n, a in (("key", 1.6), ("rim", 1.2))}
        self._sky()

    def to(self, t, mood, over=.25):
        self.list.append((float(t), float(over), {**DAY, **mood}))
        return self

    @staticmethod
    def _flat(m):
        """Everything as numbers, so moods can be mixed."""
        out = {k: _lin(m[k]) for k in _COL}
        out.update({k: float(m[k]) for k in _NUM})
        out["dir"] = np.asarray(m["dir"], float) / np.linalg.norm(m["dir"])
        for n in ("key", "rim"):
            d, c, p = m[n]
            out[n + "_dir"], out[n + "_col"], out[n + "_pow"] = np.asarray(d, float) / np.linalg.norm(d), _lin(c), float(p)
        out["fog_a"], out["fog_b"], out["fog_d"] = _lin(m["fog"][0]), _lin(m["fog"][1]), float(m["fog"][2])
        return out

    def at(self, t):
        v = self._flat(self.list[0][2])
        for t0, over, m in sorted(self.list[1:], key=lambda e: e[0]):
            x = np.clip((t - t0) / max(over, 1e-6), 0, 1)
            if x > 0:
                x, w = x * x * (3 - 2 * x), self._flat(m)
                v = {k: v[k] + (w[k] - v[k]) * x for k in v}
        for k in ("dir", "key_dir", "rim_dir"):
            v[k] = v[k] / max(np.linalg.norm(v[k]), 1e-6)
        return v

    def bake(self, f0=0, f1=None):
        """Keys only the frames in which something changes."""
        ts = {0}
        for t0, over, _ in self.list[1:]:
            a, b = int(math.floor(t0 * 30)), int(math.ceil((t0 + over) * 30))
            ts |= set(range(a, b + 1))
        for f in sorted(ts):
            self._key(self.at(f / 30.0), f)
        return self

    def _key(self, v, f):
        from mathutils import Vector
        for k in _COL:
            s = self.n[k].outputs[0]
            s.default_value = (*v[k], 1)
            s.keyframe_insert("default_value", frame=f)
        for k in _NUM:
            s = self.n[k].outputs[0]
            s.default_value = max(v[k], 0.0)
            s.keyframe_insert("default_value", frame=f)
        for i in range(3):
            self.n["dir"].inputs[i].default_value = v["dir"][i]
            self.n["dir"].inputs[i].keyframe_insert("default_value", frame=f)
        for n, o in self.lights.items():
            o.rotation_quaternion = Vector(v[n + "_dir"].tolist()).to_track_quat("Z", "Y")
            o.keyframe_insert("rotation_quaternion", frame=f)
            o.data.color, o.data.energy = v[n + "_col"].tolist(), v[n + "_pow"]
            o.data.keyframe_insert("color", frame=f)
            o.data.keyframe_insert("energy", frame=f)
        mats.env_set("SunDir", v["dir"].tolist(), f)
        e = mats.env_group().nodes
        for name, c in (("FogNear", v["fog_a"]), ("FogSun", v["fog_b"])):
            s = e[name].outputs[0]
            s.default_value = (*c, 1)
            s.keyframe_insert("default_value", frame=f)
        mats.env_set("FogDensity", v["fog_d"], f)

    def _sky(self):
        w = bpy.context.scene.world or bpy.data.worlds.new("sky")
        bpy.context.scene.world = w
        if not w.node_tree:
            w.use_nodes = True
        w.node_tree.nodes.clear()
        net = mats.Net(w.node_tree)
        M, V = net.math, net.vec
        n = self.n = {}
        for k in _COL:
            n[k] = net.new("ShaderNodeRGB", {"label": k})
        for k in _NUM:
            n[k] = net.new("ShaderNodeValue", {"label": k})
        n["dir"] = net.new("ShaderNodeCombineXYZ", {"label": "dir"})
        c = {k: n[k].outputs[0] for k in n}
        D = V("NORMALIZE", net.new("ShaderNodeTexCoord").outputs["Generated"])
        z = net.new("ShaderNodeSeparateXYZ", Vector=D).outputs
        up = M("MAXIMUM", z[2], 0.0)
        a = M("MULTIPLY", up, 1 / .26, clamp=True)
        b = M("DIVIDE", M("SUBTRACT", up, .20), .55, clamp=True)
        col = net.mix(b, net.mix(a, c["horizon"], c["middle"]), c["zenith"])
        dm = V("DOT_PRODUCT", D, c["dir"])
        U = V("NORMALIZE", V("CROSS_PRODUCT", c["dir"], (0, 0, 1.0)))
        W = V("CROSS_PRODUCT", U, c["dir"])
        px, py = M("DIVIDE", V("DOT_PRODUCT", D, U), dm), M("DIVIDE", V("DOT_PRODUCT", D, W), dm)
        far = M("MAXIMUM", M("ABSOLUTE", px), M("ABSOLUTE", py))
        inside = M("MULTIPLY", M("LESS_THAN", far, c["size"]), M("GREATER_THAN", dm, 0.0))
        disc = net.mix(M("MULTIPLY", M("GREATER_THAN", far, M("MULTIPLY", c["size"], .76)), .55), c["disc"], c["halo"])         # a darker frame round the square
        front = M("MAXIMUM", dm, 0.0)
        halo = M("MULTIPLY", c["halo_power"], M("ADD", M("MULTIPLY", M("POWER", front, 14.0), .55), M("POWER", front, 160.0)))
        col = V("ADD", col, V("SCALE", c["halo"], scale=halo))
        az, el = M("MULTIPLY", M("ARCTAN2", z[0], z[1]), 34.0), M("MULTIPLY", M("ARCSINE", z[2]), 34.0)
        sc = net.new("ShaderNodeCombineXYZ")
        net.set(sc.inputs[0], M("FLOOR", az))
        net.set(sc.inputs[1], M("FLOOR", el))
        s = net.new("ShaderNodeTexWhiteNoise", {"noise_dimensions": "2D"}, Vector=sc.outputs[0])
        fx, fy = M("ABSOLUTE", M("SUBTRACT", M("FRACT", az), .5)), M("ABSOLUTE", M("SUBTRACT", M("FRACT", el), .5))
        dot = M("LESS_THAN", M("MAXIMUM", fx, fy), M("MULTIPLY", s.outputs["Value"], .075))
        on = M("MULTIPLY", dot, M("GREATER_THAN", net.new("ShaderNodeSeparateColor", Color=s.outputs["Color"]).outputs[1], .62))
        col = V("ADD", col, V("SCALE", (.85, .92, 1.0), scale=M("MULTIPLY", on, c["stars"])))
        col = V("ADD", V("SCALE", col, scale=M("SUBTRACT", 1.0, inside)), V("SCALE", disc, scale=M("MULTIPLY", inside, c["glare"])))
        bg = net.new("ShaderNodeBackground", Color=col, Strength=c["strength"])
        net.l.new(bg.outputs[0], net.new("ShaderNodeOutputWorld").inputs[0])
