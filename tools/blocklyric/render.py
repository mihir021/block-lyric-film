"""Render frames of one place. Start it through shot.sh, which queues the graphics card.

    tools/blocklyric/shot.sh b --frames 640,700,760 --size 540 --samples 12 --out <dir>
    tools/blocklyric/shot.sh b --range 640:852 --step 6 --size 360 --samples 6 --out <dir>

    tools/blocklyric/shot.sh b --check              (no pictures: is every word big, still and in the safe square?)

--size is the width; height is 16/9 of it. Frames are global film frames (30 per second).
--sub 2: the numbers count half frames (60 per second), so 101 is film frame 50.5 and its file is 00101.jpg.
Existing files are skipped, so a stopped render carries on where it was. --exr saves scene-linear EXR.
"""
import argparse
import fcntl
import importlib
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
NAME = os.environ.get("BLOCKLYRIC_PROJECT") or "block-lyric"             # which film; the kits of the first one stay importable
sys.path[:0] = [HERE] + [os.path.join(ROOT, "projects", n, "blender") for n in dict.fromkeys((NAME, "block-lyric"))]
LOCKS = os.environ.get("BLOCKLYRIC_LOCKS", "/tmp")

a = argparse.ArgumentParser()
a.add_argument("place")
a.add_argument("--frames")
a.add_argument("--range")
a.add_argument("--step", type=int, default=1)
a.add_argument("--sub", type=int, default=1, help="pictures per film frame; frame numbers then count these")
a.add_argument("--size", type=int, default=540)
a.add_argument("--samples", type=int, default=12)
a.add_argument("--out", default="")
a.add_argument("--check", action="store_true")
a.add_argument("--halves", action="store_true", help="no pictures: do all objects move evenly through the half frames of --range (film frames)?")
a.add_argument("--noray", action="store_true", help="skip reflections (faster drafts)")
a.add_argument("--exr", action="store_true")
a.add_argument("--square", action="store_true")
a.add_argument("--force", action="store_true")
a.add_argument("--nolock", action="store_true")
a.add_argument("--polite", action="store_true", help="long final render: gives way while other places are being worked on")
o = a.parse_args(sys.argv[sys.argv.index("--") + 1:])

import bpy  # noqa: E402
import mats  # noqa: E402

t = time.time()
mats.reset()
place = importlib.import_module("place_" + o.place)
settings = place.build() or {}
mats.render_setup(o.size, o.size if o.square else int(round(o.size * 16 / 9 / 2) * 2), o.samples, settings.pop("raytrace", True) and not o.noray, **settings)
s = bpy.context.scene
quads = sum(len(m.polygons) for m in bpy.data.meshes)
print(f"PLACE {o.place}: built in {time.time() - t:.1f}s, {quads / 1000:.0f}k quads", flush=True)
if o.check:
    import check
    check.words_on_screen()
    sys.exit(0)
if o.halves:
    import check
    check.half_steps(*(int(x) for x in o.range.split(":")))
    sys.exit(0)
if o.frames:
    frames = [int(f) for f in o.frames.split(",")]
else:
    f0, f1 = (int(x) for x in o.range.split(":"))
    frames = list(range(f0, f1 + 1, o.step))
os.makedirs(o.out, exist_ok=True)
ext = "exr" if o.exr else "jpg"
todo = [f for f in frames if o.force or not os.path.exists(f"{o.out}/{f:05d}.{ext}")]
if o.exr:
    s.render.use_compositing = False
lock = open(os.path.join(LOCKS, "blocklyric-gpu.lock"), "w")


want = open(os.path.join(LOCKS, "blocklyric-want.lock"), "a")          # held while a normal render needs the card


def give_way(longest=12.0):
    """A long final render waits here while somebody's short test render needs the card."""
    end = time.time() + longest
    while time.time() < end:
        try:
            fcntl.flock(want, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(want, fcntl.LOCK_UN)
            return
        except OSError:
            time.sleep(.15)


if not o.polite and not o.nolock:
    fcntl.flock(want, fcntl.LOCK_SH)
t = time.time()
for k, f in enumerate(todo):
    if o.polite and not o.force and os.path.exists(f"{o.out}/{f:05d}.{ext}"):
        continue                                                        # a second long render works on the same folder
    if not o.nolock:
        if o.polite:
            give_way()
        fcntl.flock(lock, fcntl.LOCK_EX)
    s.frame_set(f // o.sub, subframe=f % o.sub / o.sub)
    im = s.render.image_settings
    if o.exr:
        im.file_format, im.color_depth, im.exr_codec = "OPEN_EXR", "16", "DWAA"
    else:
        im.file_format, im.quality = "JPEG", 96
    s.render.use_file_extension = False
    part = f"{o.out}/.{f:05d}.part.{ext}"
    s.render.filepath = os.path.abspath(part)
    if k == 0 and s.render.use_motion_blur:                             # the first picture of a run has no movement before it to compare with and smears:
        n = f - 1 if f else f + 1                                       # make its neighbour first, small, and throw it away
        s.frame_set(n // o.sub, subframe=n % o.sub / o.sub)
        s.render.resolution_percentage = 25
        bpy.ops.render.render(write_still=False)
        s.render.resolution_percentage = 100
        s.frame_set(f // o.sub, subframe=f % o.sub / o.sub)
    bpy.ops.render.render(write_still=True)
    os.replace(part, f"{o.out}/{f:05d}.{ext}")
    if not o.nolock:
        fcntl.flock(lock, fcntl.LOCK_UN)
        time.sleep(0.02)
n = len(todo)
print(f"PLACE {o.place}: {n} frames in {time.time() - t:.1f}s ({(time.time() - t) / max(n, 1):.2f} s/frame), {len(frames) - n} already there", flush=True)
