"""Materials, sky, haze, bloom and render settings for the block world (Blender 5.3, EEVEE).

Everything that changes over the film reads one clock: T = frame / 30, the global film time in
seconds. All places use global frame numbers, so frames from different places line up by themselves.
"""
import math
import os
import bpy
import blocks as B

FPS = 30


class Net:
    """Small helper for writing node trees."""

    def __init__(self, tree):
        self.t, self.n, self.l = tree, tree.nodes, tree.links

    def new(self, kind, props=None, **inputs):
        node = self.n.new(kind)
        for k, v in (props or {}).items():
            setattr(node, k, v)
        for k, v in inputs.items():
            self.set(node.inputs[k.replace("_", " ")], v)
        return node

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.l.new(v, sock)
        elif v is not None:
            if hasattr(sock.default_value, "__len__") and not hasattr(v, "__len__"):
                v = [v] * len(sock.default_value)
            if hasattr(v, "__len__") and not isinstance(v, str) and len(sock.default_value) == 4 and len(v) == 3:
                v = (*v, 1.0)
            sock.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        m = self.new("ShaderNodeMath", {"operation": op, "use_clamp": clamp})
        for s, v in zip(m.inputs, (a, b, c)):
            if v is not None:
                self.set(s, v)
        return m.outputs[0]

    def vec(self, op, a, b=None, scale=None):
        m = self.new("ShaderNodeVectorMath", {"operation": op})
        self.set(m.inputs[0], a)
        if b is not None:
            self.set(m.inputs[1], b)
        if scale is not None:
            self.set(m.inputs["Scale"], scale)
        return m.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else m.outputs["Vector"]

    def attr(self, name, kind="GEOMETRY"):
        return self.new("ShaderNodeAttribute", {"attribute_name": name, "attribute_type": kind})

    def mix(self, f, a, b):
        m = self.new("ShaderNodeMix", {"data_type": "RGBA"})
        self.set(m.inputs[0], f)
        self.set(m.inputs[6], a)
        self.set(m.inputs[7], b)
        return m.outputs[2]

    def value(self, v, label=""):
        n = self.new("ShaderNodeValue", {"label": label, "name": label or "Value"})
        n.outputs[0].default_value = v
        return n.outputs[0]


def clock(net):
    """T in seconds from the frame number."""
    n = net.new("ShaderNodeValue", {"label": "T"})
    d = n.outputs[0].driver_add("default_value").driver
    d.type, d.expression = "SCRIPTED", f"frame / {FPS}"
    return n.outputs[0]


# --- place-wide controls -------------------------------------------------------------------------
def env_group():
    """Shared controls. Change or keyframe them with env_set(name, value, frame)."""
    g = bpy.data.node_groups.get("Env")
    if g:
        return g
    g = bpy.data.node_groups.new("Env", "ShaderNodeTree")
    net = Net(g)
    out = net.new("NodeGroupOutput")
    defaults = {"GlowGain": 0.9, "EmitGain": 5.0, "FogDensity": 0.006, "FogStart": 12.0, "FogMax": 0.92, "SunGlow": 0.6}
    for k, v in defaults.items():
        g.interface.new_socket(k, in_out="OUTPUT", socket_type="NodeSocketFloat")
        net.set(out.inputs[k], net.value(v, k))
    for k, v in {"FogNear": (0.10, 0.13, 0.26), "FogSun": (0.9, 0.35, 0.22)}.items():
        g.interface.new_socket(k, in_out="OUTPUT", socket_type="NodeSocketColor")
        n = net.new("ShaderNodeRGB", {"label": k, "name": k})
        n.outputs[0].default_value = (*v, 1)
        net.l.new(n.outputs[0], out.inputs[k])
    g.interface.new_socket("SunDir", in_out="OUTPUT", socket_type="NodeSocketVector")
    n = net.new("ShaderNodeCombineXYZ", {"label": "SunDir", "name": "SunDir"})
    n.inputs[1].default_value = 1
    net.l.new(n.outputs[0], out.inputs["SunDir"])
    g.interface.new_socket("T", in_out="OUTPUT", socket_type="NodeSocketFloat")
    net.set(out.inputs["T"], clock(net))
    return g


def env_set(name, value, frame=None):
    n = env_group().nodes[name]
    if name == "SunDir":
        for i in range(3):
            n.inputs[i].default_value = value[i]
            if frame is not None:
                n.inputs[i].keyframe_insert("default_value", frame=frame)
        return
    s = n.outputs[0]
    s.default_value = (*value, 1) if hasattr(value, "__len__") and len(value) == 3 else value
    if frame is not None:
        s.keyframe_insert("default_value", frame=frame)


def atlas_image():
    im = bpy.data.images.get("atlas")
    if im:
        return im
    a = B.atlas_array()
    im = bpy.data.images.new("atlas", a.shape[1], a.shape[0], alpha=True)
    im.colorspace_settings.name = "sRGB"
    im.alpha_mode = "CHANNEL_PACKED"
    im.pixels.foreach_set(a[::-1].astype("f").ravel())
    im.pack()
    return im


def _pop(net, T, birth, dur):
    """0 -> 1 with a small overshoot, starting at `birth`."""
    x = net.math("DIVIDE", net.math("SUBTRACT", T, birth), dur, clamp=True)
    y = net.math("SUBTRACT", x, 1.0)
    y2 = net.math("MULTIPLY", y, y)
    return net.math("ADD", 1.0, net.math("ADD", net.math("MULTIPLY", net.math("MULTIPLY", y2, y), 2.2), net.math("MULTIPLY", y2, 1.2)))


def block_material(name="blocks", anim=False, gloss=0.0, rough=0.35, noise=0.05, pop=0.22, rise=(0, 0, 0), glow_tint=None, emit=1.0):
    """The one material for block geometry.

    anim  : blocks grow in at attribute `birth` (seconds) and shrink away at `death`, around `ctr`.
    gloss : 0 = matte, >0 adds a shiny coat (wet paving, ice, glazed metal).
    emit  : light level of glowing pixels (lamps 1.0, lettering about 0.3 so the cream colour stays).
    rise  : offset the block starts from while growing in (for example (0, 0, -2) = from below).
    """
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    net = Net(m.node_tree)
    env = net.new("ShaderNodeGroup", {"node_tree": env_group()}).outputs
    tex = net.new("ShaderNodeTexImage", {"image": atlas_image(), "interpolation": "Closest"})
    net.set(tex.inputs[0], net.attr("UVMap").outputs["Vector"])
    col, glow = net.attr("col"), net.attr("glow")
    tc = net.new("ShaderNodeTexCoord")
    p = net.vec("SUBTRACT", tc.outputs["Object"], net.vec("SCALE", tc.outputs["Normal"], scale=0.004))
    cell = net.vec("FLOOR", net.vec("SCALE", p, scale=16.0))
    wn = net.new("ShaderNodeTexWhiteNoise", {"noise_dimensions": "3D"})
    net.set(wn.inputs["Vector"], cell)
    grain = net.math("ADD", 1 - noise, net.math("MULTIPLY", wn.outputs["Value"], 2 * noise))
    base = net.vec("MULTIPLY", tex.outputs["Color"], col.outputs["Color"])
    base = net.vec("SCALE", base, scale=grain)
    # light given off: texture mask + per-face light, plus lamp glow lying on the surface
    own = net.math("MULTIPLY", net.math("ADD", tex.outputs["Alpha"], col.outputs["Alpha"]), net.math("MULTIPLY", env["EmitGain"], emit))
    lampglow = net.vec("SCALE", glow.outputs["Color"], scale=net.math("MULTIPLY", env["GlowGain"], 4.0))
    if glow_tint is not None:
        lampglow = net.vec("MULTIPLY", lampglow, glow_tint)
    light = net.vec("ADD", net.vec("SCALE", base, scale=own), net.vec("MULTIPLY", base, lampglow))
    em = net.new("ShaderNodeEmission", Color=light, Strength=1.0)
    bsdf = net.new("ShaderNodeBsdfDiffuse", Color=base)
    surf = bsdf.outputs[0]
    if gloss:
        g = net.new("ShaderNodeBsdfGlossy", Color=(1, 1, 1), Roughness=rough)
        fr = net.new("ShaderNodeFresnel", IOR=1.0 + gloss)
        s = net.new("ShaderNodeMixShader")
        net.set(s.inputs[0], fr.outputs[0])
        net.l.new(surf, s.inputs[1])
        net.l.new(g.outputs[0], s.inputs[2])
        surf = s.outputs[0]
    add = net.new("ShaderNodeAddShader")
    net.l.new(surf, add.inputs[0])
    net.l.new(em.outputs[0], add.inputs[1])
    out = net.new("ShaderNodeOutputMaterial")
    net.l.new(haze(net, env, add.outputs[0]), out.inputs["Surface"])
    if anim:
        birth, death = net.attr("birth").outputs["Fac"], net.attr("death").outputs["Fac"]
        s = net.math("MULTIPLY", _pop(net, env["T"], birth, pop), net.math("SUBTRACT", 1.0, net.math("DIVIDE", net.math("SUBTRACT", env["T"], death), 0.2, clamp=True)))
        back = net.vec("SUBTRACT", net.attr("ctr").outputs["Vector"], tc.outputs["Object"])
        off = net.vec("SCALE", back, scale=net.math("SUBTRACT", 1.0, s))
        if any(rise):
            off = net.vec("ADD", off, net.vec("SCALE", rise, scale=net.math("SUBTRACT", 1.0, net.math("MINIMUM", s, 1.0))))
        d = net.new("ShaderNodeVectorDisplacement", {"space": "OBJECT"}, Vector=off, Midlevel=0.0, Scale=1.0)
        net.l.new(d.outputs[0], out.inputs["Displacement"])
        m.displacement_method = "DISPLACEMENT"
    m.use_backface_culling = True
    m.use_backface_culling_shadow = False
    return m


def falling_material(name, lo, hi, velocity, color="#F4F7FF", light=0.35, sway=0.4, t0=-1e6, t1=1e6):
    """Material for `falling()`: small pieces drift with `velocity` and wrap inside the box lo..hi."""
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    net = Net(m.node_tree)
    env = net.new("ShaderNodeGroup", {"node_tree": env_group()}).outputs
    size = tuple(b - a for a, b in zip(lo, hi))
    c = net.attr("ctr").outputs["Vector"]
    T = env["T"]
    ph = net.new("ShaderNodeSeparateXYZ", Vector=c).outputs
    sx = net.math("MULTIPLY", net.math("SINE", net.math("ADD", net.math("MULTIPLY", T, 1.3), net.math("MULTIPLY", ph[1], 2.1))), sway)
    sy = net.math("MULTIPLY", net.math("COSINE", net.math("ADD", net.math("MULTIPLY", T, 1.1), net.math("MULTIPLY", ph[0], 1.7))), sway)
    sw = net.new("ShaderNodeCombineXYZ", X=sx, Y=sy)
    q = net.vec("ADD", net.vec("SUBTRACT", c, lo), net.vec("ADD", net.vec("SCALE", velocity, scale=T), sw.outputs[0]))
    q = net.vec("MULTIPLY", net.vec("FRACTION", net.vec("DIVIDE", q, size)), size)
    off = net.vec("SUBTRACT", net.vec("ADD", q, lo), c)
    on = net.math("MULTIPLY", net.math("DIVIDE", net.math("SUBTRACT", T, t0), 0.8, clamp=True), net.math("SUBTRACT", 1.0, net.math("DIVIDE", net.math("SUBTRACT", T, t1), 0.8, clamp=True)))
    keep = net.math("GREATER_THAN", on, net.new("ShaderNodeTexWhiteNoise", {"noise_dimensions": "3D"}, Vector=c).outputs["Value"])
    tc = net.new("ShaderNodeTexCoord")
    off = net.vec("ADD", off, net.vec("SCALE", net.vec("SUBTRACT", c, tc.outputs["Object"]), scale=net.math("SUBTRACT", 1.0, keep)))
    d = net.new("ShaderNodeVectorDisplacement", {"space": "OBJECT"}, Vector=off, Midlevel=0.0, Scale=1.0)
    base = tuple(B.lin(B.rgb(color)))
    add = net.new("ShaderNodeAddShader")
    net.l.new(net.new("ShaderNodeBsdfDiffuse", Color=base).outputs[0], add.inputs[0])
    net.l.new(net.new("ShaderNodeEmission", Color=base, Strength=light).outputs[0], add.inputs[1])
    out = net.new("ShaderNodeOutputMaterial")
    net.l.new(haze(net, env, add.outputs[0]), out.inputs["Surface"])
    net.l.new(d.outputs[0], out.inputs["Displacement"])
    m.displacement_method = "DISPLACEMENT"
    return m


def in_the_lens(c, k, lo, hi, velocity, sway, size, path, big):
    """Which pieces of falling() ever look wider than `big` pixels (of 1080). path = (frames, rows) of the camera."""
    import numpy as np
    lo, box = np.array(lo, float), np.array(hi, float) - lo
    bad = np.zeros(len(c), bool)
    for f, row in zip(*path):
        T = f / FPS
        q = (c - lo + np.array(velocity) * T + np.stack([np.sin(1.3 * T + 2.1 * c[:, 1]) * sway, np.cos(1.1 * T + 1.7 * c[:, 0]) * sway, 0 * c[:, 0]], 1)) / box
        e = (q - np.floor(q)) * box + lo - row[:3]
        z = (row[3:6] - row[:3]) / np.linalg.norm(row[3:6] - row[:3])
        x = np.cross(z, (0, 0, 1.0)); x /= np.linalg.norm(x)
        d, t = e @ z, math.tan(math.radians(row[6]) / 2)
        safe = np.maximum(d, .05)
        bad |= (d > .05) & (abs(e @ x) / safe / t < .60) & (abs(e @ np.cross(x, z)) / safe / t < 1.04) & (size * k / safe / t * 960 > big)
    return bad


def falling(name, lo, hi, n, size=(.07, .07, .07), velocity=(0.3, 0, -1.6), seed=0, path=None, big=40, **kw):
    """Snow, rain, petals or sparks: n small boxes that fall for ever inside the box lo..hi.
    Snow: defaults. Rain: size (.02, .02, .5), velocity (1, 0, -22), sway 0. Sparks: upward velocity, light 6.
    path: (frames, rows) of the camera; pieces that would pass right in front of its lens are left out."""
    import numpy as np
    import vox
    r = np.random.default_rng(seed)
    c = r.uniform(lo, hi, (n, 3))
    k = r.uniform(.6, 1.4, (n, 1, 1))
    if path is not None:
        ok = ~in_the_lens(c, k[:, 0, 0], lo, hi, velocity, kw.get("sway", .4), max(size), path, big)
        print(f"{name}: {n - ok.sum()} of {n} pieces left out, too close to the lens")
        c, k = c[ok], k[ok]
    h = np.array(size) / 2
    co = np.concatenate([c[:, None] + np.stack([(vox.NRM[d] + a * vox.TAN_U[d] + b * vox.TAN_V[d]) * h for a, b in vox.CORNER])[None] * k for d in range(6)])
    ctr = np.repeat(np.tile(c, (6, 1))[:, None], 4, 1)
    me = vox.to_mesh(name, co, np.zeros((len(co), 4, 2)), np.ones((len(co), 4, 4)), None, ctr=ctr)
    o = vox.add(name, me, falling_material(name, lo, hi, velocity, **kw))
    o.visible_shadow = False
    return o


def haze(net, env, shader):
    """Distance haze that turns warmer towards the sun or moon."""
    cam = net.new("ShaderNodeCameraData")
    d = net.math("MAXIMUM", net.math("SUBTRACT", cam.outputs["View Distance"], env["FogStart"]), 0.0)
    f = net.math("SUBTRACT", 1.0, net.math("EXPONENT", net.math("MULTIPLY", net.math("MULTIPLY", d, env["FogDensity"]), -1.0)))
    f = net.math("MULTIPLY", f, env["FogMax"])
    geo = net.new("ShaderNodeNewGeometry")
    toward = net.math("MAXIMUM", net.math("MULTIPLY", net.vec("DOT_PRODUCT", geo.outputs["Incoming"], env["SunDir"]), -1.0), 0.0)
    sun = net.math("MULTIPLY", net.math("POWER", toward, 5.0), env["SunGlow"])
    e = net.new("ShaderNodeEmission", Color=net.mix(sun, env["FogNear"], env["FogSun"]), Strength=1.0)
    mix = net.new("ShaderNodeMixShader")
    net.set(mix.inputs[0], f)
    net.l.new(shader, mix.inputs[1])
    net.l.new(e.outputs[0], mix.inputs[2])
    return mix.outputs[0]


def water_material(name="water", deep="#0B4654", shallow="#1F8C93", rough=0.06, wave=0.10, scale=0.8, speed=0.35, ior=1.33):
    """Glossy block-world water: clear colour from below, soft moving ripples cut into small squares."""
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    net = Net(m.node_tree)
    env = net.new("ShaderNodeGroup", {"node_tree": env_group()}).outputs
    geo = net.new("ShaderNodeNewGeometry")
    q = net.vec("SCALE", net.vec("FLOOR", net.vec("SCALE", geo.outputs["Position"], scale=2.0)), scale=0.5)
    n1 = net.new("ShaderNodeTexNoise", {"noise_dimensions": "4D"}, Vector=q, Scale=scale * 0.55, Detail=2.0)
    net.set(n1.inputs["W"], net.math("MULTIPLY", env["T"], speed * 0.5))
    n2 = net.new("ShaderNodeTexNoise", {"noise_dimensions": "4D"}, Vector=geo.outputs["Position"], Scale=scale, Detail=2.0)
    net.set(n2.inputs["W"], net.math("MULTIPLY", env["T"], speed))
    bump = net.new("ShaderNodeBump", Strength=wave, Distance=0.6, Height=n2.outputs["Fac"])
    tone = net.math("MULTIPLY", net.math("SUBTRACT", n1.outputs["Fac"], 0.46, clamp=True), 2.0, clamp=True)
    colr = net.mix(tone, tuple(B.lin(B.rgb(deep))), tuple(B.lin(B.rgb(shallow))))
    glow = net.attr("glow")
    base = net.new("ShaderNodeEmission", Color=net.vec("ADD", net.vec("SCALE", colr, scale=0.55),
                   net.vec("MULTIPLY", colr, net.vec("SCALE", glow.outputs["Color"], scale=net.math("MULTIPLY", env["GlowGain"], 6.0)))), Strength=1.0)
    gl = net.new("ShaderNodeBsdfGlossy", Color=(1, 1, 1), Roughness=rough, Normal=bump.outputs[0])
    fr = net.new("ShaderNodeFresnel", IOR=ior, Normal=bump.outputs[0])
    mix = net.new("ShaderNodeMixShader")
    net.set(mix.inputs[0], fr.outputs[0])
    net.l.new(base.outputs[0], mix.inputs[1])
    net.l.new(gl.outputs[0], mix.inputs[2])
    out = net.new("ShaderNodeOutputMaterial")
    net.l.new(haze(net, env, mix.outputs[0]), out.inputs["Surface"])
    return m


# --- sky -------------------------------------------------------------------------------------------
def sky(zenith, middle, horizon, light_dir, disc="#FFF3D6", halo="#FF9A5A", disc_size=0.055, disc_power=9.0, halo_power=0.9, stars=0.0, strength=1.0, craters=0.16):
    """Gradient sky with a big square moon or sun and small square stars. light_dir points at the disc."""
    w = bpy.context.scene.world or bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    if not w.node_tree:
        w.use_nodes = True
    w.node_tree.nodes.clear()
    net = Net(w.node_tree)
    L = lambda c: tuple(B.lin(B.rgb(c)))
    D = net.vec("NORMALIZE", net.new("ShaderNodeTexCoord").outputs["Generated"])
    z = net.new("ShaderNodeSeparateXYZ", Vector=D).outputs
    rampn = net.new("ShaderNodeValToRGB")
    net.set(rampn.inputs[0], net.math("ADD", net.math("MULTIPLY", z[2], 0.8), 0.2, clamp=True))
    cr = rampn.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.20, (*L(horizon), 1)
    cr.elements[1].position, cr.elements[1].color = 0.80, (*L(zenith), 1)
    e = cr.elements.new(0.40)
    e.color = (*L(middle), 1)
    k = 1 / math.sqrt(sum(c * c for c in light_dir))
    M = tuple(c * k for c in light_dir)
    h = math.hypot(M[0], M[1]) or 1e-6
    U = (M[1] / h, -M[0] / h, 0.0)
    V = (U[1] * M[2] - U[2] * M[1], U[2] * M[0] - U[0] * M[2], U[0] * M[1] - U[1] * M[0])
    V = tuple(c * (1 if V[2] > 0 else -1) for c in V)
    dm = net.vec("DOT_PRODUCT", D, M)
    px = net.math("DIVIDE", net.vec("DOT_PRODUCT", D, U), dm)
    py = net.math("DIVIDE", net.vec("DOT_PRODUCT", D, V), dm)
    inside = net.math("MULTIPLY", net.math("LESS_THAN", net.math("MAXIMUM", net.math("ABSOLUTE", px), net.math("ABSOLUTE", py)), disc_size), net.math("GREATER_THAN", dm, 0.0))
    cell = net.new("ShaderNodeCombineXYZ")
    net.set(cell.inputs[0], net.math("FLOOR", net.math("DIVIDE", px, disc_size / 4)))
    net.set(cell.inputs[1], net.math("FLOOR", net.math("DIVIDE", py, disc_size / 4)))
    wn = net.new("ShaderNodeTexWhiteNoise", {"noise_dimensions": "2D"}, Vector=cell.outputs[0])
    face = net.math("SUBTRACT", 1.0, net.math("MULTIPLY", net.math("GREATER_THAN", wn.outputs["Value"], 0.72), craters))
    halo_f = net.math("ADD", net.math("MULTIPLY", net.math("POWER", net.math("MAXIMUM", dm, 0.0), 14.0), 0.55 * halo_power),
                      net.math("MULTIPLY", net.math("POWER", net.math("MAXIMUM", dm, 0.0), 160.0), halo_power))
    c = net.vec("ADD", rampn.outputs[0], net.vec("SCALE", L(halo), scale=halo_f))
    if stars:
        az = net.math("MULTIPLY", net.math("ARCTAN2", z[0], z[1]), 34.0)
        el = net.math("MULTIPLY", net.math("ARCSINE", z[2]), 34.0)
        sc = net.new("ShaderNodeCombineXYZ")
        net.set(sc.inputs[0], net.math("FLOOR", az))
        net.set(sc.inputs[1], net.math("FLOOR", el))
        s = net.new("ShaderNodeTexWhiteNoise", {"noise_dimensions": "2D"}, Vector=sc.outputs[0])
        fx = net.math("ABSOLUTE", net.math("SUBTRACT", net.math("FRACT", az), 0.5))
        fy = net.math("ABSOLUTE", net.math("SUBTRACT", net.math("FRACT", el), 0.5))
        dot = net.math("LESS_THAN", net.math("MAXIMUM", fx, fy), net.math("MULTIPLY", s.outputs["Value"], 0.055))
        on = net.math("MULTIPLY", dot, net.math("GREATER_THAN", net.new("ShaderNodeSeparateColor", Color=s.outputs["Color"]).outputs[1], 0.70))
        up = net.math("MULTIPLY", net.math("SUBTRACT", z[2], 0.04, clamp=True), 5.0, clamp=True)
        c = net.vec("ADD", c, net.vec("SCALE", (0.85, 0.92, 1.0), scale=net.math("MULTIPLY", net.math("MULTIPLY", on, up), stars)))
    c = net.vec("ADD", net.vec("SCALE", c, scale=net.math("SUBTRACT", 1.0, inside)), net.vec("SCALE", L(disc), scale=net.math("MULTIPLY", net.math("MULTIPLY", inside, face), disc_power)))
    bg = net.new("ShaderNodeBackground", Color=c, Strength=strength)
    net.l.new(bg.outputs[0], net.new("ShaderNodeOutputWorld").inputs[0])
    env_set("SunDir", M)
    return w


def sun_lamp(direction, color="#FFD0A0", power=2.0, angle=1.0, shadows=True, name="sun"):
    """Directional light that comes from `direction` (a vector pointing at the light)."""
    from mathutils import Vector
    d = bpy.data.lights.new(name, "SUN")
    d.color, d.energy, d.angle, d.use_shadow = tuple(B.lin(B.rgb(color))), power, math.radians(angle), shadows
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector(direction).normalized().to_track_quat("Z", "Y")
    return o


# --- render ------------------------------------------------------------------------------------------
def render_setup(width=1080, height=1920, samples=24, raytrace=False, bloom=0.55, bloom_size=0.55, threshold=1.0, exposure=0.0, look="AgX - Medium High Contrast", shadow_scale=0.5, shutter=0.35):
    s = bpy.context.scene
    r, e = s.render, s.eevee
    r.engine = "BLENDER_EEVEE"
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    r.fps = FPS
    e.taa_render_samples = samples
    e.use_raytracing = raytrace
    if raytrace:
        o = e.ray_tracing_options
        o.resolution_scale, o.trace_max_roughness = "2", 0.25
        o.screen_trace_quality, o.screen_trace_thickness = 0.25, 1.0
        e.use_fast_gi = False
    e.shadow_pool_size = "512"
    e.shadow_resolution_scale = shadow_scale
    e.shadow_ray_count, e.shadow_step_count = 1, 3
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = look
    s.view_settings.exposure = exposure
    r.film_transparent = False
    r.use_motion_blur = shutter > 0
    r.motion_blur_shutter = shutter
    e.motion_blur_steps = 1
    r.use_persistent_data = True
    if bloom:
        g = bpy.data.node_groups.new("finish", "CompositorNodeTree")
        g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        rl, gl, out = g.nodes.new("CompositorNodeRLayers"), g.nodes.new("CompositorNodeGlare"), g.nodes.new("NodeGroupOutput")
        i = gl.inputs
        i["Type"].default_value, i["Quality"].default_value = "Bloom", "Medium"
        i["Threshold"].default_value, i["Smoothness"].default_value = threshold, 0.3
        i["Strength"].default_value, i["Size"].default_value = bloom, bloom_size
        g.links.new(rl.outputs["Image"], i["Image"])
        g.links.new(gl.outputs[0], out.inputs[0])
        s.compositing_node_group = g
        r.use_compositing = True
        r.compositor_device = "GPU"
    return s


def reset():
    """Empty scene, no default cube, camera or light."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def still(path, frame=None):
    s = bpy.context.scene
    if frame is not None:
        s.frame_set(frame)
    s.render.image_settings.file_format = "JPEG" if path.endswith("jpg") else "PNG"
    if path.endswith("jpg"):
        s.render.image_settings.quality = 95
    s.render.use_file_extension = False
    s.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)
