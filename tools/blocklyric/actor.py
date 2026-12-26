"""People who act: block figures with big heads and faces that look, blink, smile and sing. Our own figures, from no game.

    actor.use()                                             first thing in build(): registers hair, knit, cloth and skin
    boy = actor.Person("boy", paints, actor.BOY, at=(x, y, z), yaw=0, tall=1.9)
    boy.play(f0, f1, fn)                                    fn(t) -> pose, made with the functions below

A new couple for a film = two new dicts like BOY and GIRL (colours, hair, clothes). Sizes are pixels of the figure (31 = its height),
front towards -y, its own left hand on +x. A pose is a dict:
    part: (rx, ry, rz) or {"rot", "move", "scale"}          hips, body, head, armL/R, foreL/R, legL/R, shinL/R
    "root": {"loc", "yaw"}                                  where it stands
    "face": {"mouth", "look": (x, z), "shut": n or (L, R), "joy": bool, "brow": (up, worry), "blush": n}
Hair and skirt swing by themselves (a small pendulum is worked out while the pose is baked).
"""
import math

import numpy as np

import blocks as B
import sets as T

both, flip = T.both, T.flip
TALL, HIP, NECK = 31.0, 9.0, 18.4
FACE = -5.6                                                  # plane of the face (y)
EYE = (21.6, 25.15)                                          # foot and top of the eyes
LIP = 20.35                                                  # middle of the mouth


# --- surfaces ----------------------------------------------------------------------------------------------------------
def _r(seed):
    return np.random.default_rng(seed)


def _hair(seed):
    """Strands: soft light and dark columns."""
    r, a = _r(seed), np.zeros((16, 16))
    for x in range(16):
        a[:, x] = .86 + .12 * math.sin(x * 1.9 + seed) + r.uniform(-.05, .05)
    return np.clip(a + r.uniform(-.02, .02, (16, 16)), 0, 1)


def _knit(seed):
    """Small V stitches."""
    y, x = np.mgrid[0:16, 0:16]
    v = (y + np.abs((x % 8) - 3.5).astype(int)) % 4
    return np.where(v == 0, .80, np.where(v == 1, .92, 1.0)) + _r(seed).uniform(-.015, .015, (16, 16))


def _cloth(seed):
    y, x = np.mgrid[0:16, 0:16]
    return .93 + .05 * ((x + y) % 4 < 2) + _r(seed).uniform(-.025, .025, (16, 16))


def _skin(seed):
    return .985 + _r(seed).uniform(-.012, .012, (16, 16))


PATTERN = {"a_hair": lambda: _hair(3), "a_knit": lambda: _knit(5), "a_cloth": lambda: _cloth(7), "a_skin": lambda: _skin(9)}


def use():
    T.use(PATTERN, {f"_{n}": (n, "#FFFFFF", "soft") for n in PATTERN})


# --- two people --------------------------------------------------------------------------------------------------------
BOY = dict(skin="#D08A5C", warm="#E0705A", hair="#1E2150", hair_hi="#30367A", eye="#2B1712", eye_hi="#8A4B2C", style="fringe",
           top="#5B3FE0", top_dk="#4128B4", trim="#F6E9CF", wear="hoodie", badge="#FFD21E", legs="#232A58", legs_dk="#1A1F45",
           brow="#0B0D28", shoes="#F4F1EA", sole="#22C3DD", phones="#FFC814", phones_dk="#2A2342")
GIRL = dict(skin="#D9966A", warm="#F0685F", hair="#231A2E", hair_hi="#3F2C52", eye="#26120F", eye_hi="#7A3B26", style="buns",
            top="#FF5B5B", top_dk="#DB3D49", trim="#FFF1D8", wear="jumper", badge="#FFF1D8", legs="#FFF1D8", legs_dk="#E9D3AE",
            skirt="#18B7C9", skirt_dk="#0E8FA6", shoes="#FFC814", sole="#8A4B1E", ribbon="#FFC814", brow="#4A3158", lash=True)

MOUTHS = ("smile", "grin", "open", "wide", "round", "shut", "oh", "worry", "kiss")


def _mouth(kind, lip="#7A2430", dark="#4A1220", tongue="#EE6A72", teeth="#FFF8EC"):
    z, f = LIP, FACE
    b = lambda x, z0, z1, c, k=.10: [(-x, x, f - k, f, z + z0, z + z1, c)]
    if kind == "smile":
        return b(1.5, -.35, .2, lip) + both([(1.5, 2.15, f - .10, f, z + .1, z + .7, lip)])
    if kind == "grin":
        return b(2.45, .15, 1.05, dark) + b(2.05, -.65, .15, dark) + b(1.3, -1.15, -.65, dark) + b(2.2, .45, 1.05, teeth, .16) + b(1.15, -1.0, -.45, tongue, .16)
    if kind == "open":
        return b(1.85, -.95, 1.0, dark) + b(1.3, -1.35, -.95, dark) + b(1.6, .5, 1.0, teeth, .16) + b(1.2, -1.2, -.5, tongue, .16)
    if kind == "wide":
        return b(2.2, -.35, .75, dark) + b(1.95, .2, .75, teeth, .16) + b(1.4, -.35, -.05, tongue, .16)
    if kind == "round":
        return b(.75, -.95, .85, dark) + b(1.05, -.6, .5, dark) + b(.6, -.8, -.35, tongue, .16)
    if kind == "oh":
        return b(.95, -1.25, .95, dark) + b(1.35, -.85, .55, dark) + b(.8, -1.1, -.5, tongue, .16)
    if kind == "shut":
        return b(1.25, -.2, .3, lip)
    if kind == "worry":
        return b(1.1, -.05, .5, lip) + both([(1.1, 1.8, f - .10, f, z - .5, z + .1, lip)])
    return b(.55, -.45, .5, lip) + b(.85, -.2, .25, lip)     # kiss


BOLT = ["...##", "..##.", ".####", "..##.", ".##..", ".#..."]
HEART = [".#.#.", "#####", "#####", ".###.", "..#.."]


def pixels(rows, x, z, size, y0, y1, *what):
    """A small picture from rows of '#': middle (x, z), size of one cell, as boxes that look along -y."""
    w, h = len(rows[0]), len(rows)
    return [(x + (i - w / 2) * size, x + (i + 1 - w / 2) * size, y0, y1, z + (h / 2 - j - 1) * size, z + (h / 2 - j) * size, *what)
            for j, r in enumerate(rows) for i, c in enumerate(r) if c == "#"]


class Person(T.Doll):
    def __init__(self, name, paints, o, at=(0, 0, 0), yaw=0, tall=1.9):
        super().__init__(name, paints, at, yaw, tall / TALL)
        self.o = o
        for k, pat in (("skin", "a_skin"), ("hair", "a_hair"), ("hair_hi", "a_hair"), ("top", "a_knit"), ("top_dk", "a_knit"), ("legs", "a_cloth"), ("legs_dk", "a_cloth"), ("skirt", "a_cloth"), ("skirt_dk", "a_cloth")):
            if k in o:
                T.STUFF[f"{name}.{k}"] = (pat, o[k], "soft")
        s = {k: f"{name}.{k}" if f"{name}.{k}" in T.STUFF else v for k, v in o.items()}
        s["shade"] = "#%02X%02X%02X" % tuple(int(255 * v) for v in B.rgb(o["skin"]) * (.86, .76, .74))
        self.s, self.shown = s, {}
        self._legs(s)
        self._body(s)
        self._head(s)
        self._face(s)

    # --- body -----------------------------------------------------------------------------------------------------------
    def _legs(self, s):
        skirt = "skirt" in s
        self.part("hips", [(-3.9, 3.9, -2.4, 2.4, 8.2, 10.6, s["skirt_dk"] if skirt else s["legs"])], (0, 0, HIP))
        for side, x in (("L", 1), ("R", -1)):
            m = (lambda b: b) if x > 0 else flip
            self.part("leg" + side, m([(.35, 3.75, -1.9, 1.9, 4.3, 9.4, s["legs"])]), (x * 2.05, 0, HIP), "hips")
            shoe = [(.15, 4.0, -3.1, 2.3, .5, 2.3, s["shoes"]), (.05, 4.1, -3.25, 2.4, 0, .7, s["sole"]), (.9, 3.2, -3.3, -3.0, 1.3, 2.0, s["sole"])]
            if skirt:                                                                # ankle boots
                shoe = [(.2, 3.95, -2.3, 2.2, .6, 4.0, s["shoes"]), (.15, 4.0, -3.2, -2.2, .6, 2.1, s["shoes"]), (.05, 4.1, -3.3, 2.3, 0, .7, s["sole"]), (.1, 4.05, -2.4, 2.3, 3.4, 4.1, s["trim"])]
            self.part("shin" + side, m([(.4, 3.7, -1.85, 1.85, 1.8, 4.7, s["legs"]), *shoe]), (x * 2.05, .1, 4.6), "leg" + side)
        if skirt:
            z = 10.9
            b = [(-4.2, 4.2, -2.8, 2.8, 9.6, 10.9, s["skirt_dk"])]
            for k, (w, d, h) in enumerate(((4.7, 3.3, 1.5), (5.3, 3.9, 1.5), (5.9, 4.5, 1.3))):
                z0 = z - 1.0 - 1.45 * (k + 1)
                b += [(-w, w, -d, d, z0, z0 + h + .1, s["skirt"] if k < 2 else s["skirt_dk"])]
            for i in range(6):                                                       # pleats at the front
                b += [(-5.0 + i * 1.8, -4.4 + i * 1.8, -4.12, -3.9, 5.7, 8.4, s["skirt_dk"])]
            self.part("skirt", b, (0, 0, 10.4), "hips")

    def _body(self, s):
        t, d, trim = s["top"], s["top_dk"], s["trim"]
        b = [(-4.1, 4.1, -2.6, 2.6, 10.0, 18.0, t), (-4.25, 4.25, -2.75, 2.75, 9.5, 10.7, d), (-1.9, 1.9, -1.7, 1.7, 17.8, 18.8, s["skin"])]
        if s["wear"] == "hoodie":
            b += [(-4.5, 4.5, 1.3, 4.3, 15.4, 18.6, d), (-3.7, 3.7, 1.9, 4.8, 14.8, 17.8, t), (-3.6, 3.6, -3.1, -2.5, 16.6, 18.0, d), *both([(3.2, 4.4, -3.0, 2.6, 16.8, 18.3, d), (1.2, 1.75, -3.35, -3.0, 13.9, 16.9, trim)]),
                  (-2.9, 2.9, -2.95, -2.5, 10.7, 12.9, d), *pixels(BOLT, 2.35, 14.6, .5, -2.85, -2.5, s["badge"], .10)]
        else:
            b += [(-2.7, 2.7, -3.0, -2.5, 16.7, 18.0, trim), *both([(2.0, 3.6, -3.0, 2.8, 17.0, 18.3, trim)]), (-2.2, 2.2, 2.4, 3.0, 16.8, 18.2, trim), *pixels(HEART, 0, 13.9, .75, -2.85, -2.5, s["badge"], .06)]
        self.part("body", b, (0, 0, 10.2), "hips")
        for side, x in (("L", 1), ("R", -1)):
            m = (lambda v: v) if x > 0 else flip
            self.part("arm" + side, m([(4.15, 7.0, -1.55, 1.55, 12.5, 17.9, t)]), (x * 5.2, 0, 17.0), "body")
            self.part("fore" + side, m([(4.2, 6.95, -1.5, 1.5, 9.7, 13.0, t), (4.05, 7.1, -1.65, 1.65, 9.1, 10.3, d), (4.4, 6.75, -1.3, 1.3, 7.1, 9.3, s["skin"])]), (x * 5.55, 0, 12.9), "arm" + side)

    def _head(self, s):
        h, hi, k = s["hair"], s["hair_hi"], s["skin"]
        f = FACE
        b = [(-6, 6, f, 5.4, 19.3, 29.8, k), (-5.4, 5.4, f, 5.2, 18.4, 19.3, k), (-.45, .45, f - .3, f, 22.2, 22.9, s["shade"]), *both([(6.0, 6.7, -1.3, .9, 21.7, 24.3, k)])]
        b += [(-6.5, 6.5, -5.3, 6.0, 27.0, 31.0, h), (-5.5, 5.5, -4.6, 5.2, 31.0, 31.9, hi)]
        if s["style"] == "fringe":                                                    # swept to one side, two tufts
            b += [(-6.45, 6.45, 1.0, 6.0, 20.2, 27.2, h), (-5.6, 5.6, 1.4, 6.5, 19.2, 24.0, hi), *both([(5.9, 6.5, -3.4, 1.2, 23.2, 27.2, h)])]
            for x0, x1, z, c in ((-6.6, -4.7, 24.8, h), (-4.7, -2.7, 27.4, hi), (-2.7, -.5, 27.0, h), (-.5, 2.1, 27.9, hi), (2.1, 4.5, 27.2, h), (4.5, 6.6, 25.2, hi)):
                b.append((x0, x1, f - .75, f + .6, z, 30.4, c))
            b += [(1.0, 3.6, -2.4, .8, 31.8, 33.2, h), (-2.8, -.6, .2, 2.8, 31.8, 32.7, h), (3.2, 4.4, -1.0, 1.4, 31.8, 32.4, hi)]
        else:                                                                         # parted in the middle, two buns
            b += [(-6.5, 6.5, 1.0, 6.0, 20.0, 27.2, h), *both([(5.9, 6.5, -3.8, 1.2, 19.8, 27.2, h), (6.3, 6.7, -1.4, 3.6, 20.6, 26.4, hi)])]
            for x0, x1, z, c in ((.25, 2.1, 28.4, hi), (2.1, 4.6, 27.5, h), (4.6, 6.6, 25.7, hi)):
                b += both([(x0, x1, f - .75, f + .6, z, 30.4, c)])
            b += both([(2.7, 7.5, -1.2, 3.8, 30.6, 35.2, h), (3.2, 7.0, -.8, 3.3, 35.2, 35.9, hi), (3.3, 6.9, -1.7, -1.2, 31.4, 34.6, hi), (3.1, 7.2, -1.55, 4.0, 30.4, 31.4, s["ribbon"]), (7.2, 7.9, -.6, 3.0, 31.2, 34.4, h)])
            b += pixels(["...#...", "..###..", "#######", ".#####.", ".##.##."], -4.5, 28.6, .46, f - 1.15, f - .7, "#FFE04A", .18)
        if "phones" in s:
            p, d = s["phones"], s["phones_dk"]
            b += [(-7.0, 7.0, -.9, 1.3, 31.9, 32.9, p), *both([(6.5, 7.4, -.9, 1.3, 25.4, 32.4, p), (6.3, 8.1, -2.3, 2.7, 20.7, 25.7, p), (5.9, 6.6, -2.6, 3.0, 20.4, 26.0, d), (8.1, 8.4, -1.2, 1.6, 21.8, 24.6, d), (8.35, 8.5, -.5, .9, 22.6, 23.8, "#9FF3FF", .5)])]
        self.part("head", b, (0, 0, NECK), "body")
        if s["style"] == "buns":
            self.part("back", [(-6.6, 6.6, 2.2, 6.6, 15.8, 25.4, h), (-5.8, 5.8, 2.6, 7.1, 17.0, 24.0, hi), (-5.6, -2.2, 2.6, 6.2, 14.4, 15.9, h), (-1.2, 2.2, 2.6, 6.2, 13.8, 15.9, h), (3.0, 5.8, 2.6, 6.2, 14.6, 15.9, h)], (0, 4.0, 25.2), "head")
            for side, x in (("L", 1), ("R", -1)):
                b = [(5.5, 7.3, -4.9, -1.6, 16.4, 27.2, h), (5.7, 7.5, -4.5, -2.4, 17.6, 25.0, hi), (5.9, 7.0, -4.3, -2.6, 15.2, 16.5, h)]
                self.part("side" + side, b if x > 0 else flip(b), (x * 6.4, -3.0, 26.8), "head")

    # --- face -----------------------------------------------------------------------------------------------------------
    def _face(self, s):
        f, (z0, z1) = FACE, EYE
        dark, white = "#1A1020", "#FFFDF8"
        self.part("eyes", both([(1.2, 4.4, f - .10, f, z0, z1, white, .05), (1.5, 4.1, f - .10, f, z0 - .3, z0, s["shade"])]), (0, f, z0), "head")
        for side, x in (("L", 1), ("R", -1)):
            m = (lambda b: b) if x > 0 else flip
            c = x * 2.75
            self.part("iris" + side, [(c - 1.15, c + 1.15, f - .19, f - .05, z0 + .2, z1 - .25, s["eye"]), (c - .85, c + .85, f - .23, f - .05, z0 + .35, z0 + 1.35, s["eye_hi"]), (c - .6, c + .6, f - .26, f - .05, z0 + 1.0, z1 - .7, "#0B0610"),
                                      (c - .95, c - .05, f - .32, f - .05, z1 - 1.45, z1 - .5, "#FFFFFF", .35), (c + .45, c + .9, f - .30, f - .05, z0 + .6, z0 + 1.05, "#FFFFFF", .2)], (c, f, (z0 + z1) / 2), "head")
            self.part("lid" + side, m([(1.05, 4.55, f - .35, f - .02, z0 - .4, z1 + .15, s["skin"])]), (x * 2.8, f, z1 + .15), "head")
            lash = [(1.0, 4.65, f - .52, f, z1 - .15, z1 + .5, dark), (4.3, 4.8, f - .50, f, z1 - 1.1, z1, dark)]
            if s.get("lash"):
                lash += [(4.6, 5.5, f - .50, f, z1 + .05, z1 + .6, dark), (4.7, 5.35, f - .48, f, z1 - 1.0, z1 - .5, dark)]
            self.part("lash" + side, m(lash), (x * 2.8, f, z1), "head")
            self.part("line" + side, m([(1.1, 4.6, f - .55, f - .1, z0 + .5, z0 + 1.05, dark), (4.2, 4.95, f - .55, f - .1, z0 + .95, z0 + 1.5, dark)]), (x * 2.8, f, z0), "head")
            self.part("joy" + side, m([(1.0, 1.75, f - .55, f - .1, z0 + .75, z0 + 1.6, dark), (1.55, 2.3, f - .55, f - .1, z0 + 1.4, z0 + 2.2, dark), (2.1, 3.5, f - .55, f - .1, z0 + 1.95, z0 + 2.65, dark), (3.3, 4.05, f - .55, f - .1, z0 + 1.4, z0 + 2.2, dark), (3.85, 4.6, f - .55, f - .1, z0 + .75, z0 + 1.6, dark)]), (x * 2.8, f, z0), "head")
            th = .55 if s.get("lash") else .8
            self.part("brow" + side, m([(1.35, 4.4, f - 1.0, f - .1, 26.05, 26.05 + th, s.get("brow", s["hair"]))]), (x * 2.9, f - .5, 26.4), "head")
        self.part("cheeks", both([(3.6, 5.5, f - .08, f, 20.75, 21.65, s["warm"], .03)]), (0, f, 21.2), "head")
        for k in MOUTHS:
            self.part("m_" + k, _mouth(k), (0, f, LIP), "head")

    # --- baking ---------------------------------------------------------------------------------------------------------
    def _switch(self, part, on, f):
        """Shows or hides a part from frame f on (only written when it changes)."""
        if self.shown.get(part) == bool(on):
            return
        self.shown[part] = bool(on)
        for m in self.skins[part]:
            m.hide_render = not on
            m.keyframe_insert("hide_render", frame=f)

    def _expression(self, face, f):
        mouth = face.get("mouth", "smile")
        for k in MOUTHS:
            self._switch("m_" + k, k == mouth, f)
        shut = face.get("shut", 0.0)
        shut = shut if np.ndim(shut) else (shut, shut)
        joy = face.get("joy", False)
        joy = joy if np.ndim(joy) else (joy, joy)
        lx, lz = face.get("look", (0, 0))
        up, worry = face.get("brow", (0, 0))
        out = {}
        for side, x, c, j in (("L", 1, shut[0], joy[0]), ("R", -1, shut[1], joy[1])):
            c = 1.0 if j else float(np.clip(c, 0, 1))
            out["iris" + side] = {"move": (float(np.clip(lx, -1, 1)) * .50, 0, float(np.clip(lz, -1, 1)) * .36)}
            out["lid" + side] = {"scale": (1, 1, max(c, .002))}
            out["brow" + side] = {"move": (0, 0, up - (.35 * c if not j else 0)), "rot": (0, x * worry, 0)}
            out["lash" + side] = {"move": (0, 0, -(EYE[1] - EYE[0] - .3) * c)}
            self._switch("line" + side, c > .75 and not j, f)
            self._switch("joy" + side, j, f)
            self._switch("lash" + side, not j and c < .75, f)
        b = face.get("blush", .6)
        out["cheeks"] = {"scale": (max(b, .002), 1, max(b, .002))}
        return out

    def play(self, f0, f1, fn, warm=12):
        """Bakes fn(t) on frames f0..f1. Hair and skirt follow the head and hips as pendulums."""
        dt, sub, g = 1 / 30.0, 6, 11.0
        ang, vel, seen, poses = np.zeros((2, 2)), np.zeros((2, 2)), [], {}
        for f in range(int(f0) - warm, int(f1) + 1):
            pose = norm(fn(max(f, f0) / 30.0 if f < f0 else f / 30.0))
            M, at = self.frame("head", pose)
            H, _ = self.frame("hips", pose)
            seen.append((at, M / np.linalg.norm(M, axis=1, keepdims=True), math.atan2(H[0, 1], H[0, 0])))
            a = (seen[-1][0] - 2 * seen[-2][0] + seen[-3][0]) / dt ** 2 if len(seen) > 2 else np.zeros(3)
            a = np.clip(a, -40, 40)
            d = (np.array([0, 0, -g]) - .75 * a) @ seen[-1][1].T / g                        # pull on the hair, in the head's own axes
            turn = ((seen[-1][2] - seen[-2][2] + math.pi) % (2 * math.pi) - math.pi) / dt if len(seen) > 1 else 0.0
            aim = np.array([[d[1], -d[0]], [d[1], -d[0]]])                                   # back hair, side strands: (x, y) angles
            for _ in range(sub):
                acc = 95.0 * (aim - np.sin(ang) * max(-d[2], .15)) - 9.0 * vel
                vel = vel + acc * dt / sub
                ang = np.clip(ang + vel * dt / sub, -.9, .9)
            deg = np.degrees(ang)
            spin = min(abs(turn) * 2.6, 38.0)                                                # strands fly out in a turn
            float_ = max(0.0, (a[2] * -1.0 - 6.0) * .6)
            more = {"back": (max(deg[0, 0], -4.0) + spin * .8 + float_, deg[0, 1] * .7, 0),
                    "sideL": (min(deg[1, 0], 14.0), min(deg[1, 1], 5.0) - spin * .7 - float_, 0), "sideR": (min(deg[1, 0], 14.0), max(deg[1, 1], -5.0) + spin * .7 + float_, 0),
                    "skirt": {"rot": (deg[0, 0] * .25, deg[0, 1] * .3, 0), "scale": (1 + spin / 95 + float_ / 90, 1 + spin / 95 + float_ / 90, 1 - spin / 210)}}
            if f >= f0:
                pose.update({k: v for k, v in more.items() if k in self.parts})
                pose.update(self._expression(pose.pop("face", {}), f))
                poses[f] = pose
        self.act(f0, f1, lambda t: poses[int(round(t * 30))])
        self._linear()
        return self

    def _linear(self):
        """Straight lines between baked frames (no curve overshoot between two frames)."""
        for o in [self.root, *self.parts.values()]:
            a = o.animation_data and o.animation_data.action
            if not a:
                continue
            for layer in a.layers:
                for strip in layer.strips:
                    for bag in strip.channelbags:
                        for c in bag.fcurves:
                            n = len(c.keyframe_points)
                            c.keyframe_points.foreach_set("interpolation", np.ones(n, np.int32))


# --- poses ----------------------------------------------------------------------------------------------------------------
def norm(p):
    """Every part as {"rot", "move", "scale"}."""
    out = {}
    for k, v in p.items():
        if k in ("root", "face"):
            out[k] = dict(v)
        else:
            v = v if isinstance(v, dict) else {"rot": v}
            out[k] = {"rot": np.array(v.get("rot", (0, 0, 0)), float), "move": np.array(v.get("move", (0, 0, 0)), float), "scale": np.array(v.get("scale", (1, 1, 1)), float)}
    return out


def plus(*poses):
    """Poses on top of each other: turns and moves add up, sizes multiply, face and root values of later ones win."""
    out = {}
    for p in poses:
        for k, v in norm(p or {}).items():
            if k not in out:
                out[k] = v
            elif k in ("root", "face"):
                out[k] = {**out[k], **v}
            else:
                o = out[k]
                out[k] = {"rot": o["rot"] + v["rot"], "move": o["move"] + v["move"], "scale": o["scale"] * v["scale"]}
    return out


def mix(a, b, w):
    """a at w = 0, b at w = 1."""
    a, b, w = norm(a), norm(b), float(np.clip(w, 0, 1))
    if w <= 0 or w >= 1:
        return b if w >= 1 else a
    out = {}
    for k in {*a, *b}:
        if k in ("root", "face"):
            x, y = a.get(k, {}), b.get(k, {})
            out[k] = {}
            for n in {*x, *y}:
                p, q = x.get(n, y.get(n)), y.get(n, x.get(n))
                soft = n in ("loc", "yaw", "look", "brow", "blush", "shut") and np.shape(p) == np.shape(q)
                v = np.asarray(p, float) * (1 - w) + np.asarray(q, float) * w if soft else (q if w > .5 else p)
                out[k][n] = float(v) if soft and np.ndim(v) == 0 else v
        else:
            z = {"rot": np.zeros(3), "move": np.zeros(3), "scale": np.ones(3)}
            x, y = a.get(k, z), b.get(k, z)
            out[k] = {n: x[n] * (1 - w) + y[n] * w for n in z}
    return out


def smooth(x):
    x = float(np.clip(x, 0, 1))
    return x * x * (3 - 2 * x)


def glide(t, keys, over=.2, late=0.0):
    """Value that jumps softly to the next key: [(time, value), ...]; it leaves at the key time and needs `over` seconds."""
    v = np.asarray(keys[0][1], float)
    for t0, x in keys[1:]:
        v = v + (np.asarray(x, float) - v) * smooth((t - t0 - late) / over)
    return v


def within(t, t0, t1, soft=.12):
    """0..1..0: on from t0 to t1 with soft ends."""
    return smooth((t - t0) / soft + .5) * (1 - smooth((t - t1) / soft + .5))


def look(t, keys, over=.17):
    """Where it looks: [(time, turn, up)] in degrees (turn + = to its left). The eyes go first, the head follows 4 frames later."""
    e = glide(t, [(a, (y, p)) for a, y, p in keys], .09)
    h = glide(t, [(a, (y, p)) for a, y, p in keys], over, .10)
    d = e - h
    return {"head": (-h[1] * .85, 0, h[0] * .85), "face": {"look": (float(np.clip(d[0] / 22 + h[0] / 70, -1, 1)), float(np.clip(d[1] / 16 + h[1] / 60, -1, 1)))}}


def stand(t, late=0.0, wide=7):
    """Breathing, a slow shift of weight, loose arms."""
    b, w = math.sin(2 * math.pi * (t / 2.2 + late)), math.sin(2 * math.pi * (t / 3.5 + late))
    return {"hips": {"move": (.25 * w, 0, .06 * b)}, "body": (1.2 * b, 1.4 * w, 0), "head": (-1.0 * b, -1.6 * w, 0),
            "armL": (2 * w - 3, -wide - 1.5 * b, 0), "armR": (-2 * w - 3, wide + 1.5 * b, 0), "foreL": (-14 - 2 * b, 0, 0), "foreR": (-14 + 2 * b, 0, 0),
            "legL": (0, -1.6 - .8 * w, 0), "legR": (0, 1.6 - .8 * w, 0)}


def walk(t, step=.5, big=1.0, late=0.0):
    """step: seconds for one step (one beat). Two steps make a cycle."""
    p = math.pi * (t / step + late)
    s, c = math.sin(p), math.cos(p)
    return {"hips": {"move": (.35 * s, 0, .95 * abs(c) * big - .55 * big), "rot": (0, 1.5 * s, 4 * s * big)}, "body": (3, -2.5 * s, -9 * s * big), "head": (-2 + 1.6 * abs(c), 1.8 * s, 4 * s * big),
            "legL": (-31 * s * big, 0, 0), "legR": (31 * s * big, 0, 0), "shinL": (max(0, 46 * c * big) + 4, 0, 0), "shinR": (max(0, -46 * c * big) + 4, 0, 0),
            "armL": (30 * s * big, -6, 0), "armR": (-30 * s * big, 6, 0), "foreL": (-30 - 14 * max(0, -s), 0, 0), "foreR": (-30 - 14 * max(0, s), 0, 0)}


def groove(t, beat=.5, big=1.0, late=0.0):
    """Small dance on the spot: knees on every beat, shoulders to one side and the other."""
    x = ((t / beat + late) % 1.0)
    dip = math.exp(-((x - .12) / .16) ** 2) + math.exp(-((x - 1.12) / .16) ** 2)
    s = math.sin(math.pi * (t / beat + late))
    k = 24 * dip * big
    drop = 9.0 * (1 - math.cos(math.radians(k)))
    return {"hips": {"move": (.7 * s * big, 0, -drop), "rot": (0, 2.5 * s * big, 5 * s * big)}, "body": (3 * dip, -5 * s * big, -10 * s * big), "head": (5 * dip * big, 7 * s * big, 4 * s * big),
            "legL": (-k, -3, 0), "legR": (-k, 3, 0), "shinL": (2 * k, 0, 0), "shinR": (2 * k, 0, 0),
            "armL": (-24 + 16 * s, -16 - 5 * dip, 0), "armR": (-24 - 16 * s, 16 + 5 * dip, 0), "foreL": (-74 - 10 * s, 0, 0), "foreR": (-74 + 10 * s, 0, 0)}


def squash(k):
    """k < 1 flat and wide, k > 1 long and thin; the feet stay where they are."""
    w = 1 / math.sqrt(k)
    return {"hips": {"scale": (w, w, k), "move": (0, 0, -HIP * (1 - k))}}


def hop(t, land, high=8.0, air=.42):
    """Jump that lands at `land` (seconds) from `high` pixels: crouch, stretch, land with a squash."""
    x = (t - (land - air)) / air
    if -.36 < x < 0:                                                                 # crouch
        k = math.sin(math.pi * (x + .36) / .36)
        return plus(_bend(26 * k), {"armL": (26 * k, 0, 0), "armR": (26 * k, 0, 0)})
    if 0 <= x < 1:
        z = 4 * high * x * (1 - x)
        up = 1 - smooth(x * 1.6)
        return plus({"hips": {"move": (0, 0, z)}, "armL": (0, -50 * math.sin(math.pi * x), 0), "armR": (0, 50 * math.sin(math.pi * x), 0), "legL": (-12 * math.sin(math.pi * x), 0, 0), "shinL": (30 * math.sin(math.pi * x), 0, 0), "legR": (6 * math.sin(math.pi * x), 0, 0), "shinR": (22 * math.sin(math.pi * x), 0, 0)}, squash(1 + .10 * up))
    if 1 <= x < 1.9:
        k = math.exp(-(x - 1) * 4.5) * math.cos((x - 1) * 7.0)
        return plus(squash(1 - .13 * k), _bend(max(0.0, 16 * k)))
    return {}


def _bend(k):
    """Both knees by k degrees, feet stay on the ground."""
    return {"hips": {"move": (0, 0, -9.0 * (1 - math.cos(math.radians(k))))}, "legL": (-k, 0, 0), "legR": (-k, 0, 0), "shinL": (2 * k, 0, 0), "shinR": (2 * k, 0, 0)}


def arm(side, forward=0.0, out=0.0, bend=0.0, twist=0.0):
    """One arm: degrees forward and up from hanging, degrees out to its side, elbow."""
    x = -1 if side == "L" else 1
    return {"arm" + side: (-forward, x * out, twist * x), "fore" + side: (-bend, 0, 0)}


def wave(t, side="L", speed=7.5, w=1.0):
    s = math.sin(speed * t)
    x = -1 if side == "L" else 1
    return {"arm" + side: (-12 * w, x * (138 + 8 * s) * w, 0), "fore" + side: (0, x * (16 + 24 * s) * w, 0)}


def blink(t, every=2.3, late=0.0, long=.15):
    return T.blink(t, every, late, long)


VOWEL = {"A": "open", "I": "wide", "E": "wide", "Y": "wide", "O": "round", "U": "round"}


def sing(t, words, rest="smile", lead=.03):
    """Mouth for the words [(text, start, end)] at time t: open, wide or round for the vowels, shut for M, B and P."""
    for text, a, b in words:
        if not a - lead <= t < b:
            continue
        w = "".join(c for c in text.upper() if c.isalpha())
        parts = []
        for k, c in enumerate(w):
            v = VOWEL.get(c) if not (c == "Y" and k == 0) and not (c == "E" and k == len(w) - 1 and len(w) > 2) else None
            if v and not (parts and parts[-1] == v and k and w[k - 1] in VOWEL):
                parts.append(v)
            elif c in "MBP":
                parts.append("shut")
        parts = parts or ["wide"]
        u = (t - a + lead) / max(b - a + lead, 1e-6)
        k = min(int(u * len(parts)), len(parts) - 1)
        inner = u * len(parts) - k
        return "shut" if inner > .9 and k < len(parts) - 1 else parts[k]
    return rest
