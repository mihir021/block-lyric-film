"""The lamp-lit road tunnel between the harbour (place b) and the rain street (place c).

Both places build it from here, so their pictures agree where one flight goes over into the other. Local axes:
the far end is at y = 0, the tunnel lies at y < 0, floor at z = 0, 8 wide and 6.5 high. Its blocks only show the
light of its own lamps, nothing of the place around it, so it looks the same in both.

    tube.build((0, y_end, floor), length, birth=None)     birth(y) -> film seconds at which the lamps there go on;
                                                          around(points) -> lamp light that falls in from outside
    tube.beyond((0, y_end, floor), folder, level)         what lies behind the far end, as a picture (film.py exit)
"""
import glob
import math
import os

import numpy as np

import blocks as B
import kit
import vox

SEAM = 853                      # film frame in the middle of the join
EYE = (-12.533, 2.6)            # the camera in that frame: y and height, looking along +y
FOV = 78
STEP, FIRST = 4.0, -1.0         # distance between the rings of bulbs, place of the last one
DEPTH = 20.0                    # how far behind the far end the picture stands
AMBIENT = (.010, .011, .024)


def ring(s, y):
    """One arch of plum timber with copper plates and 24 warm bulbs on the side that faces the traffic."""
    t = (.80, .70, .84)
    f = y - .3                                                             # front face
    b = [(sg * 3.44, z) for sg in (-1, 1) for z in (.95, 1.75, 2.55, 3.35, 4.15, 4.95)] + [(sg * 3.12, 5.62) for sg in (-1, 1)] + [(sg * 2.62, 5.86) for sg in (-1, 1)]
    b += [(x, 5.93) for x in (-1.9, -1.14, -.38, .38, 1.14, 1.9)]
    for sg in (-1, 1):
        lo, hi = sorted((sg * 3.3, sg * 4.0)); s.box((lo, f, 0), (hi, y + .3, 6.5), "beam", t)
        lo, hi = sorted((sg * 2.75, sg * 3.6)); s.box((lo, f + .02, 5.42), (hi, y + .28, 6.1), "beam", t)
        lo, hi = sorted((sg * 3.33, sg * 3.55)); s.box((lo, f - .03, .5), (hi, f + .01, 5.4), "flat", "copper_dk")
        lo, hi = sorted((sg * 3.22, sg * 4.0)); s.box((lo, f - .05, 0), (hi, y + .34, .42), "flat", "slate")
    s.box((-4, f, 5.78), (4, y + .3, 6.5), "beam", t)
    s.box((-2.3, f - .03, 5.83), (2.3, f + .01, 6.03), "flat", "copper_dk")
    for i, (x, z) in enumerate(b):
        kit._bulb(s, (x, f - .09, z), .085, kit.BULBS[i % 3])
    for x, z, p in ((-2.9, 2.6, 1.15), (2.9, 2.6, 1.15), (0, 5.3, 1.0)):
        s.lamp((x, f - .7, z), "amber", p, 5.5)


def mouth(s):
    """The arch at the far end."""
    t = (.7, .62, .74)
    for sg in (-1, 1):
        lo, hi = sorted((sg * 3.7, sg * 4.3)); s.box((lo, -.35, 0), (hi, .15, 6.6), "beam", t)
    s.box((-4.3, -.35, 6.2), (4.3, .15, 6.9), "beam", t)


def model(length):
    n = int(math.ceil(length)) + 1
    w = vox.World(12, n, 11, origin=(-6, -n, -2))
    w.fill((-6, -n, -2), (6, 0, 9), "stonebrick")
    w.fill((-4, -n, 0), (4, 0, 7), None)
    s = w.soup
    for y in np.arange(FIRST, -length + .5, -STEP):
        ring(s, y)
    mouth(s)
    s.box((-4, -length, 6.5), (4, 0, 6.9), "stonebrick", (.8, .8, .86), faces="z")
    for sg in (-1, 1):
        lo, hi = sorted((sg * 3.0, sg * 4.0)); s.box((lo, -length, 0), (hi, 0, .16), "paver", (.72, .70, .84), faces="xXyZ")
        lo, hi = sorted((sg * 3.80, sg * 3.98)); s.box((lo, -length, 4.55), (hi, 0, 4.75), "flat", "copper")      # pipes along the walls
        lo, hi = sorted((sg * 3.84, sg * 3.98)); s.box((lo, -length, 4.25), (hi, 0, 4.38), "flat", "bronze")
        for y in np.arange(-.5, -length, -1.0):                                                                   # lights along the kerb
            s.box((sg * 3.12 - .05, y - .16, .16), (sg * 3.12 + .05, y + .16, .22), "flat", "#FFC46B", .55)
    s.box((-3, -length, -.2), (3, 0, .01), "stone", (.42, .42, .54), faces="Z")
    for y in np.arange(-1.5, -length, -2.0):                                                                      # dashes on the road
        s.box((-.09, y - .5, .0), (.09, y + .5, .03), "flat", "#D8C9A8", faces="Z")
    return w


def material(name, shine=0.0):
    """Shows baked lamp light only. Attribute `birth` = film second at which the lamps near a block go on,
    `near` = light from outside that is always there."""
    import bpy
    import mats
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    net = mats.Net(m.node_tree)
    env = net.new("ShaderNodeGroup", {"node_tree": mats.env_group()}).outputs
    tex = net.new("ShaderNodeTexImage", {"image": mats.atlas_image(), "interpolation": "Closest"})
    net.set(tex.inputs[0], net.attr("UVMap").outputs["Vector"])
    col, glow = net.attr("col"), net.attr("glow")
    x = net.math("DIVIDE", net.math("SUBTRACT", env["T"], net.attr("birth").outputs["Fac"]), .10, clamp=True)
    base = net.vec("MULTIPLY", tex.outputs["Color"], col.outputs["Color"])
    own = net.math("MULTIPLY", net.math("MULTIPLY", net.math("ADD", tex.outputs["Alpha"], col.outputs["Alpha"]), 5.0), net.math("ADD", .03, net.math("MULTIPLY", x, .97)))
    lamps = net.vec("ADD", net.vec("SCALE", glow.outputs["Color"], scale=net.math("MULTIPLY", x, 3.7)), net.vec("ADD", net.attr("near").outputs["Vector"], AMBIENT))
    em = net.new("ShaderNodeEmission", Color=net.vec("ADD", net.vec("SCALE", base, scale=own), net.vec("MULTIPLY", base, lamps)), Strength=1.0)
    out, surf = net.new("ShaderNodeOutputMaterial"), em.outputs[0]
    if shine:
        mix = net.new("ShaderNodeMixShader")
        net.set(mix.inputs[0], net.new("ShaderNodeFresnel", IOR=1.0 + shine).outputs[0])
        net.l.new(surf, mix.inputs[1])
        net.l.new(net.new("ShaderNodeBsdfGlossy", Color=net.vec("SCALE", (1, 1, 1), scale=net.math("ADD", .06, net.math("MULTIPLY", x, .94))), Roughness=.16).outputs[0], mix.inputs[2])
        surf = mix.outputs[0]
    net.l.new(surf, out.inputs["Surface"])
    m.use_backface_culling = True
    return m


def build(at, length, birth=None, around=None):
    """-> the objects. at = the middle of the road at the far end."""
    w = model(length)
    w.bake()
    at = np.asarray(at, float)
    out = []
    dry, wet = material("tube"), material("tube_road", .9)
    for name, arr in (("tube", w.terrain_arrays()), ("tube_ribs", w.model_arrays())):
        co, uv, col, glow = arr
        mid = co.mean(1)
        on = np.full(len(co), -1e6) if birth is None else np.asarray(birth(mid[:, 1] + at[1]), float)
        if name == "tube":
            col[..., :3] *= (1.0, .84, .93)                                 # amber light on grey-blue brick would look green
        near = np.zeros(co.shape) if around is None else np.asarray(around((co + (mid[:, None] - co) * .15 + at).reshape(-1, 3))).reshape(co.shape) * .92
        road = (abs(mid[:, 2] - .01) < .005) & (abs(mid[:, 0]) < 3)
        for k, m, tag in ((~road, dry, ""), (road, wet, "_road")):
            if k.any():
                o = vox.add(name + tag, vox.to_mesh(name + tag, co[k], uv[k], col[k], glow[k], birth=np.repeat(on[k][:, None], 4, 1), near=near[k]), m)
                o.location, o.visible_shadow = at, False
                out.append(o)
    return out


def light_at(at, length, p):
    """Mean lamp light at world points p, for things that drive through."""
    w = model(length)
    w.bake()
    q = np.asarray(p, float) - np.asarray(at, float)
    k = w.sample(w.L, q).mean(1)
    return np.where((q[:, 1] < 0) & (q[:, 1] > -length), k, 0)


def beyond(at, folder, level):
    """The street as the camera of the join sees it, on a plane behind the far end: exactly right in the frame of the
    join, and a flat backdrop that comes nearer before it. `folder` holds one EXR per film frame, so the rain in it
    falls on. level = [(frame, 0..1), ...]"""
    import bpy
    import mats
    d = DEPTH - EYE[0]                                                     # distance from the camera of the join
    hh = d * math.tan(math.radians(FOV / 2)); hw = hh * 9 / 16
    x, z0, z1 = min(hw, 13.0), max(-hh, -8.5), min(hh, 12.8)               # only the part that can be seen through the mouth
    co = np.array([[[-x, 0, z0], [x, 0, z0], [x, 0, z1], [-x, 0, z1]]], float)
    uv = np.stack([.5 + co[..., 0] / (2 * hw), .5 + co[..., 2] / (2 * hh)], -1)
    m = bpy.data.materials.new("beyond")
    if not m.node_tree:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    net = mats.Net(m.node_tree)
    k = net.value(1.0, "level")
    files = sorted(glob.glob(os.path.join(folder, "*.exr")))
    if files:
        n = [int(os.path.basename(f)[:-4]) for f in files]
        im = bpy.data.images.load(files[0])
        im.source = "SEQUENCE"
        im.colorspace_settings.name = "Linear Rec.709"
        tex = net.new("ShaderNodeTexImage", {"image": im, "interpolation": "Linear", "extension": "EXTEND"})
        u = tex.image_user
        u.frame_start, u.frame_duration, u.use_auto_refresh = 1, 1, True
        for f in range(n[0] - 1, n[-1] + 2):
            u.frame_offset = max([q for q in n if q <= f] or n[:1]) - 1
            u.keyframe_insert("frame_offset", frame=f)
        net.set(tex.inputs[0], net.attr("UVMap").outputs["Vector"])
        c = tex.outputs["Color"]
        print(f"tube: street picture {n[0]} to {n[-1]}")
    else:
        print(f"tube: no picture of the street in {folder}, a plain glow stands in (film.py exit makes it)")
        c = (.30, .20, .22)
    em = net.new("ShaderNodeEmission", Color=net.vec("SCALE", c, scale=k), Strength=1.0)
    net.l.new(em.outputs[0], net.new("ShaderNodeOutputMaterial").inputs["Surface"])
    for f, v in level:
        k.default_value = v
        k.keyframe_insert("default_value", frame=f)
    o = vox.add("beyond", vox.to_mesh("beyond", co, uv, np.ones((1, 4, 4))), m)
    o.location, o.visible_shadow = np.asarray(at, float) + (0, DEPTH, EYE[1]), False
    return o
