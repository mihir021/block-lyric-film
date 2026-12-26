"""Save one place as a .blend that anybody can open and play (space bar), with the film's camera, light and movement.

    BLOCKLYRIC_PROJECT=<film> blender -b -t 2 --factory-startup --python tools/blocklyric/save_blend.py -- <place> <file.blend> [first last] [song.wav] [crowd=35.95:36.2,39.3]

The last one is for a crowd that also changes its colours by script: the colours of second 35.95 until 36.2, then those of 39.3.
"""
import importlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
NAME = os.environ.get("BLOCKLYRIC_PROJECT") or "block-lyric"
sys.path[:0] = [HERE] + [os.path.join(ROOT, "projects", n, "blender") for n in dict.fromkeys((NAME, "block-lyric"))]
place, out, *rest = sys.argv[sys.argv.index("--") + 1:]

import bpy  # noqa: E402
import mats  # noqa: E402
import numpy as np  # noqa: E402
import stage  # noqa: E402

mats.reset()
settings = importlib.import_module("place_" + place).build() or {}
mats.render_setup(1080, 1920, 14, settings.pop("raytrace", True), **settings)
s = bpy.context.scene
s.render.fps = 30
if len(rest) >= 2:
    s.frame_start, s.frame_end = int(rest[0]), int(rest[1])
s.frame_set(s.frame_start)
if len(rest) >= 3:                                                      # the mix under the picture, so it plays with sound
    ed = s.sequence_editor_create()
    ed.strips.new_sound("mix", os.path.abspath(rest[2]), 1, 0)
    s.sync_mode = "AUDIO_SYNC"
    s.render.use_sequencer = False
for screen in bpy.data.screens:                                         # every 3D window looks through the film's camera
    for area in screen.areas:
        for space in area.spaces:
            if space.type == "VIEW_3D":
                space.region_3d.view_perspective = "CAMERA"
                space.shading.type = "MATERIAL"
                space.shading.use_scene_lights = space.shading.use_scene_world = True
                space.overlay.show_overlays = False
                space.clip_end = 5000
name = os.path.splitext(os.path.basename(out))[0]
folder = os.path.join(os.path.dirname(os.path.abspath(out)), "movement", name)
os.makedirs(folder, exist_ok=True)


def moods(c):
    """A crowd with changing colours becomes one object per state; the others are hidden."""
    if len(rest) < 4 or not rest[3].startswith(c.ob.name + "="):
        return [c.ob]
    parts = [[float(x) for x in q.split(":")] for q in rest[3].split("=")[1].split(",")]
    obs, since = [], -1
    for seen, *until in parts:
        ob = c.ob.copy()
        c.show(seen)
        ob.data = c.ob.data.copy()
        bpy.context.scene.collection.objects.link(ob)
        end = int(until[0] * stage.F) if until else 10 ** 6
        for f, hide in ((since, True), (since + 1, False), (end + 1, True)):
            if 0 <= f < 10 ** 6:
                ob.hide_render = ob.hide_viewport = hide
                ob.keyframe_insert("hide_render", frame=f), ob.keyframe_insert("hide_viewport", frame=f)
        since = end
        obs.append(ob)
    bpy.data.objects.remove(c.ob)
    c.ob = obs[0]
    return obs


def bake_crowds():
    """Crowds of small blocks are moved by a script in our renderer; here their movement goes into .pc2 files, so the scene plays without scripts."""
    first, last = s.frame_start, s.frame_end
    crowds = list(stage.ACTORS)
    files, light = [], []
    for k, c in enumerate(crowds):
        path = os.path.join(folder, f"{k:02d}.pc2")
        f = open(path, "wb")
        f.write(struct.pack("<12siiffi", b"POINTCACHE2", 1, len(c.ob.data.vertices), first, 1, last - first + 1))
        files.append(f)
        light.append(None)
    for n in range(first, last + 1):
        t = n / stage.F
        for k, c in enumerate(crowds):
            co, power = np.zeros((c.n * c.m * 4, 3), np.float32), None
            if c.span[0] <= t <= c.span[1]:
                co, power = c.place(t)
            files[k].write(np.ascontiguousarray(co, "<f4").tobytes())
            if power is not None:
                w = np.broadcast_to(np.asarray(power, np.float32), (c.n,))
                light[k] = w.copy() if light[k] is None else np.maximum(light[k], w)
    for k, c in enumerate(crowds):
        files[k].close()
        for ob in moods(c):
            if light[k] is not None:                                    # every small block keeps its brightest light
                ob.data.attributes["power"].data.foreach_set("value", np.repeat(light[k], c.m * 4))
            m = ob.modifiers.new("movement", "MESH_CACHE")
            m.cache_format, m.filepath = "PC2", f"//movement/{name}/{k:02d}.pc2"
            m.time_mode, m.play_mode, m.frame_start, m.interpolation = "FRAME", "SCENE", first, "LINEAR"
    if stage._tick in bpy.app.handlers.frame_change_pre:
        bpy.app.handlers.frame_change_pre.remove(stage._tick)
    return len(crowds)


crowds = bake_crowds()
bpy.ops.file.pack_all()
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(out), compress=True)
moving = sum(bool(x.animation_data and x.animation_data.action) for x in bpy.data.objects)
print(f"SAVED {out}: frames {s.frame_start}-{s.frame_end}, {len(bpy.data.objects)} objects, {moving} moving, {crowds} crowds, {os.path.getsize(out) / 1e6:.1f} MB")
