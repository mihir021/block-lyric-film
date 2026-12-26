"""Looks through the camera at every word without rendering: size, position, speed and reading time.

Readable = the whole word stands inside the part of the 9:16 frame that no app button covers (SAFE rows; the
square version follows the words, see film.py), letters at least MIN_PX high (at 1080 px width), moving
slower than MAX_MOVE px per frame (big letters: a fifth of their height, at most 32), and nothing solid stands in front of it (rays from the lens to a dozen points of the word,
every third frame; a quarter covered = hidden). Fine things like snow made in the shader are not seen: look at the pictures too. Words are listed by number, not by text.
A word that is complete but still partly outside for more than MAX_LATE seconds is reported too:
people start to read it at that moment. With BLOCKLYRIC_BOXES=file.json the place of every word in every
frame is written too; film.py join uses it to keep all words inside the square version.
"""
import json
import os
import warnings
import numpy as np
import bpy
from mathutils import Vector
import words

W, H = 1080, 1920
SAFE = 230, 1560
MIN_PX, MAX_MOVE, MIN_HOLD, MAX_LATE = 54, 22, 0.55, 0.10


def covered(cam, ob, pts, size):
    """Share of the points with something solid between them and the lens."""
    s, dg = bpy.context.scene, bpy.context.evaluated_depsgraph_get()
    eye, n, size = Vector(cam.matrix_world.translation), 0, float(np.max(size))
    for p in pts:
        aim = ob.matrix_world @ Vector(p)
        way = aim - eye
        far, d = way.length - .3 - 1.5 * size, way.normalized()
        at, left = eye + d * .05, far - .05
        for _ in range(8):                                                             # goes on through things that are not in the picture or let light through
            if left <= 0:
                break
            hit, place, _, _, o, _ = s.ray_cast(dg, at, d, distance=left)
            if not hit:
                break
            m = [x.material for x in o.material_slots if x.material]
            if not (o.hide_render or not o.visible_camera or (m and all(x.surface_render_method == "BLENDED" for x in m))):
                n += 1
                break
            left -= (place - at).length + .02
            at = place + d * .02
    return n / max(len(pts), 1)


def words_on_screen():
    warnings.simplefilter("ignore")
    s = bpy.context.scene
    bad, boxes = 0, []
    for l in words.LINES:
        f0, f1 = int(l["birth0"].min() * 30) - 1, int(l["out"] * 30) + 1
        P, cover, part = [], [], np.zeros(len(l["words"]))
        some = [np.flatnonzero(l["word"] == i)[::max(1, int((l["word"] == i).sum() // 12))] for i in range(len(l["words"]))]
        full = [l["birth0"][l["word"] == i].max() * 30 for i in range(len(l["words"]))]
        for f in range(f0, f1 + 1):
            s.frame_set(f)
            cam = s.camera
            vm = np.array(cam.matrix_world.inverted())
            pm = np.array(cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=W, y=H))
            mw = np.array(l["ob"].matrix_world)
            up = l["up"] * l["cell"] * 3.5
            pts = np.concatenate([l["centres"], l["centres"] + up, l["centres"] - up])
            q = np.c_[pts, np.ones(len(pts))] @ (pm @ vm @ mw).T
            xy = q[:, :2] / np.where(q[:, 3:] > 1e-6, q[:, 3:], np.nan)
            xy = (xy * .5 + .5) * [W, H]
            n = len(l["centres"])
            if (f - f0) % 3 == 0:
                part = np.array([covered(cam, l["ob"], l["centres"][q], l["cell"]) if f >= full[i] - 2 else 0 for i, q in enumerate(some)])
            cover.append(part)
            P.append((xy[:n], np.linalg.norm(xy[n:2 * n] - xy[2 * n:], axis=1)))
        for i, w in enumerate(l["words"]):
            m = l["word"] == i
            grown = int(np.ceil((l["birth0"][m].max() + .06) * 30)) - f0
            ok, px, mv, whole, box, hid = [], [], [], [], [], 0
            for k in range(max(grown, 1), len(P)):
                xy, h = P[k][0][m], P[k][1][m]
                step = np.nanmedian(np.linalg.norm(xy - P[k - 1][0][m], axis=1))
                y = H - xy[:, 1]
                inside = np.isfinite(xy).all() and (xy[:, 0] > 14).all() and (xy[:, 0] < W - 14).all() and (y > SAFE[0]).all() and (y < SAFE[1]).all()
                if inside and cover[k][i] > .25:
                    inside, hid = False, hid + 1
                px.append(np.nanmedian(h)); mv.append(step); whole.append(bool(inside))
                c = np.nanmedian(h) / 14                                            # half a letter cell
                box.append([round(float(v), 1) if np.isfinite(v) else None for v in (xy[:, 0].min() - c, xy[:, 0].max() + c, H - xy[:, 1].max() - c, H - xy[:, 1].min() + c, step)])
                ok.append(inside and px[-1] >= MIN_PX and step <= min(max(MAX_MOVE, .2 * px[-1]), 32))                    # a big word may move faster: a fifth of a letter a frame, never over 32
            boxes.append({"line": l["name"], "word": i + 1, "first": f0 + max(grown, 1), "box": box})
            hold = sum(ok) / 30
            late = (whole.index(True) if True in whole else len(whole)) / 30
            good = hold >= MIN_HOLD and late <= MAX_LATE
            bad += not good
            g = [p for p, y in zip(px, ok) if y]
            print(f"{l['name']:>10} word {i + 1:2d}: sung {w['t0']:6.2f}s, readable {hold:4.2f}s, letters {np.median(g) if g else np.nanmedian(px):4.0f} px, moves {np.median([a for a, y in zip(mv, ok) if y] or mv):4.1f} px/frame  {'ok' if good else '<-- CHECK' + (f', partly outside or covered for the first {late:.2f}s' if late > MAX_LATE else '') + (f', something stands in front for {hid / 30:.2f}s' if hid else '')}")
    if os.environ.get("BLOCKLYRIC_BOXES"):
        os.makedirs(os.path.dirname(os.environ["BLOCKLYRIC_BOXES"]), exist_ok=True)
        json.dump(boxes, open(os.environ["BLOCKLYRIC_BOXES"], "w"))
    print(f"words to check: {bad}" if bad else "all words readable")


def half_steps(f0, f1, least=.012):
    """For films with 60 pictures a second: at a half frame every object has to be about in the middle between its two
    neighbours. Tells objects that jump there (a turn past 360 degrees, a stepped key). A few seconds, no pictures."""
    s = bpy.context.scene
    obs = [o for o in s.objects if o.type in ("MESH", "EMPTY", "CAMERA", "LIGHT")]

    def now(f, half=0.0):
        s.frame_set(f, subframe=half)
        return np.array([np.array(o.matrix_world) for o in obs])[:, :3, :], np.array([o.hide_render for o in obs])
    told = {}
    a, _ = now(f0)
    for f in range(f0, f1):
        m, hid = now(f, .5)
        b, _ = now(f + 1)
        step = np.abs(b - a).max((1, 2))
        off = np.abs(m - (a + b) / 2).max((1, 2))
        for i in np.flatnonzero((off > np.maximum(.35 * step, least)) & ~hid & (step < 3)):       # a jump of 3 blocks is a hidden change of place
            told.setdefault(obs[i].name, []).append((f, round(float(off[i]), 3), round(float(step[i]), 3)))
        a = b
    for name, x in list(told.items())[:40]:
        print(f"HALF {name}: {len(x)} half frames beside the way, first at {x[0][0]}.5 (off {x[0][1]}, step {x[0][2]}), worst {max(x, key=lambda q: q[1])}")
    print(f"half frames checked: {f0} to {f1}, {len(obs)} objects, {len(told)} with a jump")
