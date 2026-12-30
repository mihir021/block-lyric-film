"""How much does the picture move? For every 8 frames of every scene, without rendering (1 to 2 seconds for a film):

    BLOCKLYRIC_PROJECT=<film> blender -b --factory-startup --python tools/blocklyric/flow.py [-- scene ...] | grep FLOW

near / words / behind / far: movement in % of the picture width per frame of things at half the distance of the words, at the words, at 2.2 times
that distance and very far away. Goal while words are read: words about .1 to .3 (readable), behind and far .5 to 1.0. Below .3 everywhere the
picture looks frozen: give that moment a slow swing with Fly.arc() (stage.py). Every scene needs a flight() that returns its Fly."""
import importlib
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FILM = os.path.join(HERE, "..", "..", "projects", os.environ["BLOCKLYRIC_PROJECT"])
sys.path[:0] = [HERE, os.path.join(FILM, "blender")]
scenes = json.load(open(os.path.join(FILM, "film.json"), encoding="utf-8"))["scenes"]
last = json.load(open(os.path.join(FILM, "film.json"), encoding="utf-8"))["frames"] - 1


def moved(c, f, d):
    """Median way of nine points in the picture, d blocks away, from frame f to the next one."""
    v, w = c.at(f / 30), c.at((f + 1) / 30)
    (r, u, n), (r2, u2, n2), z, z2 = c.axes(v), c.axes(w), c.zoom(v), c.zoom(w)
    g = np.array([(x, y) for x in (-350, 0, 350) for y in (-600, 0, 600)], float)
    q = v[:3] + d * (n + np.outer(g[:, 0], r) / z + np.outer(g[:, 1], u) / z) - w[:3]
    p = np.stack([q @ r2, q @ u2], 1) / np.maximum(q @ n2, .01)[:, None] * z2
    return np.median(np.linalg.norm(p - g, axis=1)) / 10.8


calm = []
for s in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or scenes:
    try:
        c = importlib.import_module("place_" + s).flight()
    except (TypeError, AttributeError) as e:                                        # a flight() that needs something from build()
        print(f"FLOW {s} left out: {e}")
        continue
    for a, b in scenes[s]:
        print(f"FLOW {s} {a}-{b}   near  words behind far")
        rows = np.array([[moved(c, f, d) for d in (.5 * c.at(f / 30)[7], c.at(f / 30)[7], 2.2 * c.at(f / 30)[7], 300)] for f in range(a, min(b, last))])
        for i in range(0, len(rows), 8):
            x, v = rows[i:i + 8].mean(0), c.at((a + i) / 30)
            still = x.max() < .3
            calm += [round((a + i) / 30, 1)] * bool(still)
            print(f"FLOW   {a + i:4d} {(a + i) / 30:5.2f}s  " + "  ".join(f"{q:5.2f}" for q in x) + f"   at {v[0]:6.2f} {v[1]:6.2f} {v[2]:6.2f}  yaw {v[3]:6.1f}  pitch {v[4]:6.1f}" + ("  <-- STILL" if still else ""))
print("FLOW nearly still at (s):", calm or "nowhere")
