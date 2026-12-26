"""People of a film in the build of a block-game player, in the SOFT style the user chose on 2026-12-26: 32 pixels = 2 blocks high, head 8 x 8 x 8,
slim arms, but gentle: thick layered hair, tall quiet eyes (1 pixel wide, 3 high, dark above, warm below, one spark, no white), a tiny mouth, calm skin,
muted clothes with ONE thin trim line, and one long cloth that flows (scarf, ribbon, hair). Never: big white eyes, thick glasses, wide cartoon mouths,
loud pixel noise. Pixels: 16 = 1 block, front towards -y, own left hand on +x. Example people; every film gets its own hair, clothes, colours, names:

    nilo(paints, at, yaw)      dark plum hair, moss jacket with a brass line over a cream shirt, long sunflower scarf
    suri(paints, at, yaw)      long silver-lilac hair that swings, dusk-blue dress with a white hem, coral ribbon
    peep(paints, at, yaw)      small cube creature with one eye (from "Self Aware"; make another one for another film)
Poses are dicts for Doll.act; add them up with merge(...). `still(who, pose)` = one mesh of a figure for crowds.

    face(mouth, eyes, brow, slant, look=(x, z), shut, joy)            look: + = own left / up
    flow(t, wind, wave)                                               scarf and long hair in the wind; put it into EVERY pose
    track, shake, limbs, body                                         rows of numbers over time -> poses
Places on a figure (pixels): shoulders (+-5.5, 0, 22), elbows z 18, hands z 12, neck z 24, face plane y -4, eyes z 27.4..30.2, mouth z 26, top z 34.
"""
import bisect
import math

import numpy as np

import blocks as B
import sets as T
import stage as S
import vox

both, flip = T.both, T.flip
F = -4.0                                                      # plane of the face
MOUTHS = ("smile", "open", "flat", "down", "gasp", "beam", "kiss", "wry")

# colour of every letter in the painted skins; the second one is used for a few pixels, so that nothing looks flat
PAL = {k: tuple(B.rgb(c) for c in v.split()) for k, v in {
    "s": "#B87A50 #AE7049", "n": "#9A5F3C #9A5F3C", "S": "#F6CDA6 #F0C39A", "k": "#EFA88C #EFA88C", "f": "#D99A72 #D99A72",
    "h": "#2F62D6 #2A59C6", "d": "#2148A6 #1D4097", "l": "#4A80EE #4377E2", "w": "#FFF6E4 #F6EAD2", "p": "#5A5470 #524C67", "P": "#443F58 #3E3950", "x": "#F4F1EA #E6E2DA", "o": "#FF8A3C #F27C2E",
    "i": "#2A2236 #241D2F", "I": "#46395A #3E3250", "c": "#FF6F7E #F76373", "C": "#D94F62 #CF4659", "H": "#FF93A0 #FF8996",
    "m": "#5FCFAE #56C3A2", "M": "#349E86 #2F917B", "r": "#E8453C #DC3C34", "R": "#A82A30 #A82A30", "y": "#FFD54A #FFCB36", "e": "#FFF3E2 #F4E6D0",
    "a": "#F3CFB4 #F1CBAF", "A": "#E9B79C #E7B498", "q": "#EFB3A2 #EDB09F",
    "1": "#6A4A5C #644658", "2": "#573A4C #523748", "3": "#46303F #422D3B", "4": "#362531 #33232E",
    "5": "#D9D2EE #D4CCEA", "6": "#C3BAE0 #BEB5DC", "7": "#A79DCB #A298C7", "8": "#8B82B2 #877EAE",
    "g": "#5C7359 #596F56", "G": "#4B6049 #485D47", "j": "#3A4B3B #384839", "t": "#D9B25A #D5AE57", "W": "#F2EADB #EEE5D5", "z": "#4A4652 #47434F", "Z": "#3A3742 #38353F", "B": "#5B4636 #574333",
    "Y": "#F2B733 #EFB22F", "O": "#DB9A22 #D7961F", "T": "#BE7F1A #BA7C18",
    "0": "#5F78A8 #5C74A4", "9": "#4C6291 #4A5F8D", "Q": "#3B4E78 #394B74", "E": "#F4EFF6 #EFEAF2", "K": "#F0776B #EC7267", "J": "#CC584F #C8554C",
    "v": "#A996EE #A08CE6", "V": "#7C68C8 #735FBE", "u": "#D3C7FF #C9BCFA", "b": "#FF9A3C #F58E2F"}.items()}


def _skin(x0, x1, y0, y1, z0, z1, seed=0, light=.015, noise=.012, **faces):
    """A box whose faces are painted pixel by pixel. Every face: one letter, or rows of letters from top to bottom.
    front, back: letters along +x; left (+x side), right (-x side): letters from the front to the back; top: first row = back; bottom."""
    r, out = np.random.default_rng(seed), []
    size = {"front": (x1 - x0, z1 - z0), "back": (x1 - x0, z1 - z0), "left": (y1 - y0, z1 - z0), "right": (y1 - y0, z1 - z0), "top": (x1 - x0, y1 - y0), "bottom": (x1 - x0, y1 - y0)}
    for f, (w, h) in size.items():
        q = faces.get(f, faces.get("all", "s"))
        rows = [q * max(1, round(w))] * max(1, round(h)) if isinstance(q, str) else q
        nh, nw = len(rows), len(rows[0])
        g = np.array([[PAL[c][int(r.random() < .3)] * r.uniform(1 - noise, 1 + noise) for c in row] for row in rows]).reshape(-1, 3)
        b, a = (v.ravel() for v in np.meshgrid(np.arange(nh), np.arange(nw), indexing="ij"))
        a0, a1, b1, b0 = a * w / nw, (a + 1) * w / nw, h - b * h / nh, h - (b + 1) * h / nh
        one = np.ones(len(a))
        lo, hi, side = {"front": ((x0 + a0, y0 * one, z0 + b0), (x0 + a1, y1 * one, z0 + b1), "y"), "back": ((x0 + a0, y0 * one, z0 + b0), (x0 + a1, y1 * one, z0 + b1), "Y"),
                        "left": ((x0 * one, y0 + a0, z0 + b0), (x1 * one, y0 + a1, z0 + b1), "X"), "right": ((x0 * one, y0 + a0, z0 + b0), (x1 * one, y0 + a1, z0 + b1), "x"),
                        "top": ((x0 + a0, y0 + b0, z0 * one), (x0 + a1, y0 + b1, z1 * one), "Z"), "bottom": ((x0 + a0, y0 + b0, z0 * one), (x0 + a1, y0 + b1, z1 * one), "z")}[f]
        out.append(T.boxes(np.stack(lo, 1), np.stack(hi, 1), "flat", np.clip(g, 0, 1), light, faces=side))
    return T.join(*out)


class Player(T.Doll):
    """A Doll that also wears painted skins."""

    def skin(self, name, *arrays, finish="soft", tag="skin"):
        co, uv, col = T.join(*arrays)[:3]
        n = f"{self.name}_{name}_{tag}"
        o = vox.add(n, vox.to_mesh(n, np.asarray(co) - self.rest[name][1], uv, col), self.paint[finish])
        o.parent = self.parts[name]
        o["lit"] = 1.0
        self.skins.setdefault(name, []).append(o)


class _Flat(T.Doll):
    """Collects the boxes of a figure instead of making objects."""

    def __init__(self, name, paints, at=(0, 0, 0), yaw=0, scale=1 / 16):
        self.name, self.parts, self.rest, self.over, self.boxes, self.painted = name, {}, {}, {}, {}, {}
        self.at, self.yaw, self.scale = np.array(at, float), yaw, scale

    def part(self, name, boxes_, pivot=(0, 0, 0), parent=None):
        pv = np.array(pivot, float)
        self.rest[name], self.over[name], self.parts[name], self.boxes[name] = (pv - (self.rest[parent][1] if parent else 0), pv), parent, None, list(boxes_)

    def wear(self, name, boxes_, tag=""):
        self.boxes[name] = self.boxes[name] + list(boxes_)

    def skin(self, name, *arrays, finish="soft", tag="skin"):
        self.painted.setdefault(name, []).append(T.join(*arrays))

    def arrays(self, pose, tint=None, light=1.0):
        out = []
        mix = lambda c: c if tint is None else np.asarray(tint) * (.45 + .75 * (np.asarray(c) @ np.array([.3, .6, .1])))[..., None]
        for name, bs in self.boxes.items():
            v = pose.get(name)
            if isinstance(v, dict) and np.min(v.get("scale", (1, 1, 1))) < .01:
                continue
            M, at = self.frame(name, pose)
            pv = self.rest[name][1]
            for co, uv, col, *_ in self.painted.get(name, []):
                col = np.array(col)
                col[..., :3], col[..., 3] = np.clip(mix(col[..., :3]), 0, 1), col[..., 3] * light
                out.append(T.turned((np.asarray(co) - pv, uv, col), at, M))
            for b in bs:
                tile, colour, _, glow = T.stuff(b[6])
                out.append(T.turned(T.boxes([np.array(b[0:6:2], float) - pv], [np.array(b[1:6:2], float) - pv], tile, np.clip(mix(B.rgb(colour)), 0, 1), glow * light), at, M))
        return T.join(*out)


KIND = [Player]


def still(who, pose, extra=None, tint=None, light=1.0, **kw):
    """Arrays of a figure in one pose, feet at the origin. extra: {part: more boxes}"""
    KIND.append(_Flat)
    try:
        d = who({"fine": True}, **kw)
    finally:
        KIND.pop()
    for k, b in (extra or {}).items():
        d.boxes[k] = d.boxes[k] + b
    return d.arrays(pose, tint, light)


def _mouth(k):
    """Small and quiet; feeling comes from eyes, brows and the whole body."""
    q = lambda x0, x1, z0, z1, c="lip_soft", d=.10: (x0, x1, F - d, F, z0, z1, c)
    return {"smile": [q(-.7, .7, 25.8, 26.1), *both([q(.7, 1.1, 26.05, 26.35)])],
            "open": [q(-.6, .6, 25.4, 26.3, "lip"), q(-.4, .4, 25.4, 25.7, "tongue", .16)],
            "flat": [q(-.6, .6, 25.9, 26.2)],
            "down": [q(-.6, .6, 26.0, 26.3), *both([q(.6, .95, 25.75, 26.05)])],
            "gasp": [q(-.45, .45, 25.3, 26.3, "lip")],
            "beam": [q(-1.1, 1.1, 25.3, 26.35, "lip"), q(-.9, .9, 26.05, 26.35, "white", .16), q(-.6, .6, 25.3, 25.6, "tongue", .16)],
            "kiss": [q(-.35, .35, 25.7, 26.2, "lip_soft", .35)],
            "wry": [q(-.7, .3, 25.8, 26.1), q(.3, .9, 26.05, 26.35)]}[k]


def _mop(shades, front, back, left, right, seed=0, out=1.0, high=33.0):
    """Thick soft hair in layers: a rounded top of small cubes and strands of one pixel that stand out most in the middle and get thin and dark at the tips.
    front, back: 10 lengths along x from -5 to 5; left (+x), right: 10 lengths from the front to the back. 0 = no strand. shades: 4 letters, light to dark."""
    r, res = np.random.default_rng(seed), []
    tone = lambda u, i: shades[int(np.clip(round(3 * u ** 1.2 + (.55 if i % 3 == 1 else -.25 if i % 4 == 0 else 0) + r.normal(0, .22)), 0, 3))]
    for i, x in enumerate(np.arange(-5, 5, 2.0)):                                                      # the top: higher in the middle, a little untidy
        for j, y in enumerate(np.arange(-5, 5, 2.0)):
            e = max(abs(x + 1), abs(y + 1)) / 4
            corner = abs(x + 1) == 4 and abs(y + 1) == 4
            h = high + 1.25 * (1 - e ** 2) + r.uniform(-.22, .3) - (.75 if corner else 0)
            c = [tone(.12 + .2 * e, i + j + k) for k in range(4)]
            res.append(_skin(x, x + 2, y, y + 2, 31.0, h, int(r.integers(1e6)), all=c[0], top=[c[0] + c[1], c[2] + c[3]], front=[c[0] + c[1], tone(.4, i) * 2], back=[c[1] + c[2], tone(.4, i) * 2], left=[c[0] + c[1], tone(.4, j) * 2], right=[c[1] + c[2], tone(.4, j) * 2]))
    for side, lengths in (("front", front), ("back", back), ("left", left), ("right", right)):
        for i, n in enumerate(lengths):
            if not n:
                continue
            a, z = -5.0 + i, high - .3
            k = out * r.uniform(.85, 1.12) * (.8 if side == "front" else 1)
            cuts = [(0, .30, .92), (.30, .74, 1.18 if n > 4 else 1.0), (.74, 1, .66)]                        # part of the length, how far it stands out
            for u0, u1, w in cuts:
                t = k * w
                z1, z0 = z - n * u0, z - n * u1
                box = {"front": (a, a + 1, F - t, F, z0, z1), "back": (a, a + 1, 4, 4 + t, z0, z1), "left": (4, 4 + t, a, a + 1, z0, z1), "right": (-4 - t, -4, a, a + 1, z0, z1)}[side]
                m = max(1, round(z1 - z0))
                rows = [tone(u0 + (u1 - u0) * (q + .5) / m, i) for q in range(m)]
                res.append(_skin(*box, seed=int(r.integers(1e6)), front=rows, back=rows, left=rows, right=rows, top=rows[0], bottom=shades[3]))
    return res


def _chain(d, name, parent, x0, x1, y, z, n, long, letters, seed=0, thick=.55, grow=0.0):
    """A long soft cloth or hair: n short pieces, each hangs on the one before; flow() moves them like a wave. letters: rows from top to bottom of all pieces."""
    for i in range(n):
        g = grow * i / max(n - 1, 1)
        top = z - i * long
        row = letters[min(i * len(letters) // n, len(letters) - 1)]
        d.part(f"{name}{i}", [], ((x0 + x1) / 2, y, top), parent if i == 0 else f"{name}{i - 1}")
        w = round(x1 - x0)
        d.skin(f"{name}{i}", _skin(x0 - g, x1 + g, y - thick / 2, y + thick / 2, top - long - .22, top + .05, seed + i, all=row[0], front=[(row * 8)[:w]] * 2, back=[(row * 8)[:w]] * 2))


def _person(name, paints, at, yaw, skin, legs, sleeve, front, back, side, hair, iris, brow, seed=1, lash=0.0):
    """legs, sleeve: 12 letters from top to bottom."""
    d = KIND[-1](name, paints, at, yaw, 1 / 16)
    d.part("hips", [], (0, 0, 12))
    for n, s in (("L", 1), ("R", -1)):
        d.part("leg" + n, [], (2.0 * s, 0, 12), "hips")
        x0, x1 = (0.06, 3.7) if s > 0 else (-3.7, -.06)
        rows = [q * 4 for q in legs]
        d.skin("leg" + n, _skin(x0, x1, -1.9, 1.9, 0, 12, seed + 3 + s, front=rows, back=rows, left=rows, right=rows, top=legs[0], bottom=legs[-1]))
    d.part("body", [], (0, 0, 12.0), "hips")
    d.skin("body", _skin(-3.8, 3.8, -2, 2, 12, 24, seed, front=front, back=back, left=side, right=side, top=side[0][0], bottom=side[-1][0]))
    for n, s in (("L", 1), ("R", -1)):
        x0, x1 = (3.8, 6.8) if s > 0 else (-6.8, -3.8)
        up, lo = [q * 3 for q in sleeve[:6]], [q * 3 for q in sleeve[6:]]
        d.part("arm" + n, [], (5.3 * s, 0, 22), "body")
        d.skin("arm" + n, _skin(x0, x1, -1.7, 1.7, 18, 24, seed + 7 + s, front=up, back=up, left=up, right=up, top=sleeve[0], bottom=sleeve[5]))
        d.part("fore" + n, [], (5.3 * s, 0, 18), "arm" + n)
        d.skin("fore" + n, _skin(x0 + .03, x1 - .03, -1.67, 1.67, 12, 19.0, seed + 11 + s, front=lo, back=lo, left=lo, right=lo, top=sleeve[6], bottom=sleeve[11]))
    d.part("head", [], (0, 0, 24), "body")
    plain, chin = skin[0] * 8, skin[1] * 8
    cheek = skin[0] + skin[2] + skin[0] * 4 + skin[2] + skin[0]
    d.skin("head", _skin(-4, 4, -4, 4, 24, 32, seed + 20, noise=.006, front=[plain] * 5 + [cheek, plain, plain], back=[plain] * 8, left=[plain] * 7 + [chin], right=[plain] * 7 + [chin], top=skin[0], bottom=skin[1]))
    d.skin("head", *hair, tag="hair")
    e0, e1, z0, z1 = 1.2, 2.35, 27.5, 30.2                                                           # an eye: 1.15 wide, 2.7 high
    d.part("eyes", [], (0, F, 27.6), "head")
    d.part("pupils", both([(e0, e1, F - .06, F, z0 + .3, z1, "eye_dark"), (e0, e1, F - .09, F, z0, z0 + 1.15, iris), (e0 + .15, e1 - .15, F - .10, F, z0, z0 + .35, "eye_warm")])
           + [(e1 - .52, e1 - .08, F - .14, F, z1 - .66, z1 - .22, "spark"), (-e0 - .52, -e0 - .08, F - .14, F, z1 - .66, z1 - .22, "spark")], (0, F, 27.6), "head")                      # the spark sits on the same side in both eyes
    d.part("lash", both([(e0 - .1, e1 + .15 + lash, F - .16, F, 30.04, 30.36, brow)] + ([(e1 + .1, e1 + .15 + lash, F - .16, F, 29.65, 30.3, brow)] if lash else [])), (0, F, 30.2), "head")
    d.part("joy", both([(1.0, 1.4, F - .10, F, 28.0, 28.4, "eye_dark"), (1.4, 2.2, F - .10, F, 28.4, 28.8, "eye_dark"), (2.2, 2.6, F - .10, F, 28.0, 28.4, "eye_dark")]), (0, F, 28.2), "head")
    for n, s in (("L", 1), ("R", -1)):
        d.part("brow" + n, [(1.8 * s - .85, 1.8 * s + .85, F - .22, F, 30.75, 31.1, brow)], (1.8 * s, F, 30.9), "head")
    for k in MOUTHS:
        d.part("m_" + k, _mouth(k), (0, F, 26.0), "head")
    return d


def nilo(paints, at=(0, 0, 0), yaw=0, name="nilo"):
    front = ["ggGWWGgg", "ggGWWGgg", "gGgWWgGg", "gGgWWgGg", "gGGWWGGg", "gGGWWGGg", "GGGWWGGG", "GGGWWGGG", "GjGWWGjG", "jjjBBjjj", "ZZZzzZZZ", "zzzzzzzz"]
    back = ["gggggggg"] * 3 + ["gGggggGg"] * 3 + ["GGGGGGGG"] * 2 + ["GGjGGjGG", "jjjjjjjj", "ZZZZZZZZ", "zzzzzzzz"]
    side = ["gggg"] * 4 + ["GGGG"] * 4 + ["GjjG", "jjjj", "ZZZZ", "zzzz"]
    hair = _mop("1234", (5.4, 4.3, 2.9, 2.0, 1.5, 2.3, 1.6, 2.1, 3.6, 5.0), (8.0, 8.6, 8.2, 9.0, 8.5, 9.1, 8.3, 8.8, 8.1, 7.6), (5.0, 5.3, 4.6, 5.0, 6.0, 6.8, 7.3, 7.9, 8.2, 8.0), (5.2, 4.9, 4.7, 5.3, 5.9, 6.6, 7.6, 7.7, 8.4, 7.9), 11)
    d = _person(name, paints, at, yaw, "aAq", "zzzzZZZZZBBB", "ggggGGGGGjaa", front, back, side, hair, "iris_n", "brow_n", 5)
    d.skin("body", _skin(-3.95, 3.95, -2.2, 2.2, 12.6, 14.6, 31, all="j", front=["jjjWWjjj"] * 2), *[_skin(*b, seed=36, all="t") for b in both([(1.0, 1.32, -2.32, -1.9, 12.6, 23.2)])], *[_skin(*b, seed=37, all="W") for b in [(-1.0, 1.0, -2.26, -2.0, 12.6, 14.6)]], tag="coat")                                             # the jacket ends a little wider
    for q, s in (("L", 1), ("R", -1)):
        d.skin("fore" + q, _skin(*sorted((3.76 * s, 6.84 * s)), -1.74, 1.74, 14.0, 14.35, 38, all="t"), tag="cuff")
    wrap = ["YYOYYYOYYY", "OYYYOYYYOY"]
    d.skin("body", _skin(-4.5, 4.5, -3.3, 3.2, 22.5, 24.35, 32, all="Y", front=wrap, back=wrap, left=["YYOYYY", "OYYYYO"], right=["YOYYYY", "YYYOYY"], bottom="T"), _skin(-3.0, .6, -3.9, -3.1, 21.7, 23.6, 33, all="O", front=["YYOY", "OYYO"]), tag="scarf")
    _chain(d, "sc", "body", .4, 3.8, 3.3, 23.4, 9, 2.1, ["YOY", "YYO", "YYY", "OYY", "YYY", "YOY", "OOO", "YYY", "TOT"], 40, grow=.45)
    return d


def suri(paints, at=(0, 0, 0), yaw=0, name="suri"):
    front = ["aaEEEEaa", "0EEEEEE0", "00EKKE00", "000KK000", "00099000", "90000009", "99QQQQ99", "00000000", "00000000", "00000000", "90000009", "99999999"]
    back = ["0EEEEEE0", "00EEEE00"] + ["00000000"] * 3 + ["90000009", "99QQQQ99"] + ["00000000"] * 3 + ["90000009", "99999999"]
    side = ["EEEE", "0000", "0000", "0000", "0990", "9999", "QQQQ", "0000", "0000", "0000", "9009", "9999"]
    hair = _mop("5678", (8.6, 6.2, 3.4, 2.2, 1.7, 1.5, 2.0, 2.9, 5.6, 9.0), (9.0,) * 10, (9.4, 9.8, 8.8, 9.2, 9.6, 9.0, 9.4, 9.0, 9.6, 9.2), (9.0, 9.6, 9.2, 8.9, 9.5, 9.3, 9.0, 9.5, 9.1, 9.4), 23)
    d = _person(name, paints, at, yaw, "aAq", "aaaaaaaEEJJJ", "00EEaaaaaaaa", front, back, side, hair, "iris_s", "brow_s", 105, lash=.28)
    for i, (x0, x1, n) in enumerate(((-4.6, -1.6, 5), (-1.6, 1.5, 6), (1.5, 4.6, 5))):                                                                                            # three long locks swing on the back
        _chain(d, f"hr{i}_", "head", x0, x1, 4.6, 25.2, n, 2.0, ["566", "667", "676", "777", "778", "788"][:n], 150 + 10 * i, .95, grow=-.45)
    d.skin("head", _skin(5.0, 5.9, -.5, .5, 30.4, 31.4, 141, all="J"), _skin(4.9, 5.7, -2.7, -.4, 30.2, 32.0, 142, all="K", left=["KJ", "KK"]), _skin(4.9, 5.7, .4, 2.7, 30.2, 32.0, 143, all="K", left=["JK", "KK"]),
           _skin(4.9, 5.4, -1.6, -.5, 28.2, 30.5, 144, all="K", left=["K", "J"]), _skin(4.9, 5.4, .5, 1.6, 27.6, 30.5, 145, all="K", left=["K", "J"]), tag="ribbon")                                # a bow on her left side
    d.part("hem", [], (0, 0, 14.4), "hips")
    r = lambda w, top, low: [(top * 12)[:w], (low * 12)[:w]]
    d.skin("hem", _skin(-4.2, 4.2, -2.6, 2.6, 11.2, 14.6, 131, all="0", front=r(8, "0", "90"), back=r(8, "0", "90"), left=r(5, "0", "90"), right=r(5, "0", "90")),
           _skin(-4.8, 4.8, -3.2, 3.2, 8.6, 11.6, 132, all="0", front=r(10, "090", "0"), back=r(10, "090", "0"), left=r(6, "090", "0"), right=r(6, "090", "0")),
           _skin(-5.3, 5.3, -3.7, 3.7, 6.9, 8.9, 133, all="9", front=r(10, "0", "9"), back=r(10, "0", "9"), left=r(7, "0", "9"), right=r(7, "0", "9")), _skin(-5.4, 5.4, -3.8, 3.8, 6.4, 7.1, 134, all="E"))
    return d


def peep(paints, at=(0, 0, 0), yaw=0, name="peep", scale=1 / 14):
    d = KIND[-1](name, paints, at, yaw, scale)
    front = ["vvvuvvvvvv", "vuVVVVVVvv", "vVVVVVVVVv", "vVVVVVVVVv", "vVVVVVVVVv", "vVVVVVVVVv", "vVVVVVVVVv", "uVVVVVVVVv", "vvVVVVVVuv", "vvuuuuuuvv"]
    side = ["vvvuvvvvv", "vuvvvvvvv", "vvvvvvuvv", "vvvVvvvvv", "vvvvvvvVv", "vuvvvvvvv", "vvvvVvvvv", "vVvvvvvuv", "VvVvvVvvV", "VVvVVVvVV"]
    d.part("body", [], (0, 0, 2))
    d.skin("body", _skin(-5, 5, -4.5, 4.5, 2, 12, 301, front=front, back=side_back(side), left=side, right=side, top=["vvuvvvvvvv", "vvvvvvuvvv", "vvvvvvvvvv", "vuvvvvvvvv", "vvvvvvvuvv", "vvvvvvvvvv", "vvvuvvvvvv", "vvvvvvvvvv", "vvvvvvvvuv"], bottom="V"),
           *[_skin(*b, seed=310 + i, all="v", top="u") for i, b in enumerate(((2.4, 4.4, -.8, 1.2, 12, 14.4), (-4.4, -2.4, -.8, 1.2, 12, 14.4)))], _skin(-1, 1, 4.4, 6.0, 3, 5, 320, all="V"))
    d.wear("body", [(-3.5, 3.5, -4.85, -4.4, 3.7, 10.7, "white")])
    d.part("pupil", [(-2.2, 2.2, -5.1, -4.7, 5.0, 9.4, "iris_e"), (-1.2, 1.2, -5.25, -4.8, 6.0, 8.4, "ink"), (.3, 1.4, -5.4, -4.9, 7.6, 8.7, "glint")], (0, -4.8, 7.2), "body")
    d.part("lid", [], (0, -4.8, 11.0), "body")
    d.skin("lid", _skin(-3.8, 3.8, -5.6, -4.4, 3.4, 11.0, 330, all="v", front=["uuuuuuuu"] + ["vvvvvvvv"] * 6 + ["VVVVVVVV"]))
    for s, n in ((1, "L"), (-1, "R")):
        x0, x1 = (5, 6.2) if s > 0 else (-6.2, -5)
        d.part("wing" + n, [], (5.2 * s, 0, 9.4), "body")
        d.skin("wing" + n, _skin(x0, x1, -2, 2, 3.4, 9.4, 340 + s, all="u", bottom="V"))
        d.part("foot" + n, [], (2.3 * s, 0, 2))
        d.skin("foot" + n, _skin(*((1, 4) if s > 0 else (-4, -1)), -3.2, 1.0, 0, 1.2, 350 + s, all="b"), _skin(*((1.6, 3.4) if s > 0 else (-3.4, -1.6)), -1, .8, 1.0, 2.2, 352 + s, all="b"))
    return d


def side_back(rows):
    return [q + q[-1] for q in rows]


# --- poses ----------------------------------------------------------------------------------------------------------------
def merge(*poses):
    """Turns and moves add up, sizes multiply, `root` values of later ones win."""
    out = {}
    for p in poses:
        for k, v in p.items():
            if k == "root":
                out[k] = {**out.get(k, {}), **v}
                continue
            v = v if isinstance(v, dict) else {"rot": v}
            o = out.setdefault(k, {"rot": np.zeros(3), "move": np.zeros(3), "scale": np.ones(3)})
            o["rot"], o["move"], o["scale"] = o["rot"] + np.array(v.get("rot", (0, 0, 0)), float), o["move"] + np.array(v.get("move", (0, 0, 0)), float), o["scale"] * np.array(v.get("scale", (1, 1, 1)), float)
    return out


def blend(a, b, w):
    """From pose a (w 0) to pose b (w 1). Parts missing in one of them count as resting."""
    a, b, out = merge(a), merge(b), {}
    none = {"rot": np.zeros(3), "move": np.zeros(3), "scale": np.ones(3)}
    for k in {**a, **b}:
        if k == "root":
            continue
        u, v = a.get(k, none), b.get(k, none)
        out[k] = {q: u[q] * (1 - w) + v[q] * w for q in none}
    return out


def face(mouth="smile", eyes=1.0, brow=0.0, slant=0.0, look=(0, 0), shut=0.0, joy=False, glare=0.0):
    """Small changes are enough: eyes .85 to 1.15, brow -.5 to .6, slant -12 to 14 (+ = the inner ends go up, sad). look: -1..1, own left / up. glare: unused."""
    on = lambda q: {"scale": (1, 1, 1) if q else (.001,) * 3}
    open_ = max(1 - shut, .06)
    lid = 27.6 + 2.6 * eyes * open_                                                                      # the upper lid goes down with the eye
    side = (.42 * look[0], 0, .25 * look[1])
    return {**{"m_" + k: on(k == mouth) for k in MOUTHS}, "joy": on(joy), "pupils": {"scale": (.001,) * 3 if joy else (.5 + .5 * eyes, 1, eyes * open_), "move": side},
            "lash": {"scale": (.001,) * 3 if joy else (1, 1, 1), "move": (side[0], 0, lid - 30.2 + side[2])},
            "browL": {"rot": (0, slant, 0), "move": (0, 0, brow)}, "browR": {"rot": (0, -slant, 0), "move": (0, 0, brow)}}


def flow(t, wind=18.0, wave=7.0, speed=.9, side=6.0, twist=38.0):
    """Scarf and long hair: wind = how far it is blown back (0 hangs, 70 = runs or falls fast), wave = how much it ripples,
    twist = how far the scarf turns its broad side to somebody who looks from the side (+ his right, - his left)."""
    w, out = 2 * math.pi, {}
    for i in range(9):
        k = .5 + .5 * i / 8
        out[f"sc{i}"] = ((wind * .55 if i == 0 else wind * .055) + .55 * wave * k * math.sin(w * (speed * t - .115 * i)), side * k * .5 * math.sin(w * (.71 * speed * t - .09 * i + .3)), twist * (.7 if i == 0 else .05))
    for j in range(3):
        for i in range(6):
            out[f"hr{j}_{i}"] = ((wind * .40 if i == 0 else wind * .06) + .4 * wave * math.sin(w * (speed * t - .12 * i + .07 * j)), side * .35 * math.sin(w * (.6 * speed * t - .1 * i + .2 * j)), 0)
    return out


def peep_eye(look=(0, 0), shut=0.0, wide=1.0):
    return {"pupil": {"move": (1.2 * look[0], 0, 1.2 * look[1]), "scale": (wide, 1, wide)}, "lid": {"scale": (1, 1, max(shut, .001))}}


def stand(t, late=0.0):
    b, w = math.sin(2 * math.pi * (t / 2.3 + late)), math.sin(2 * math.pi * (t / 3.7 + late))
    return {"body": (1.0 * b, 1.2 * w, 0), "head": (-.8 * b, -1.4 * w, 0), "armL": (2 * w, -6 - b, 0), "armR": (-2 * w, 6 + b, 0), "foreL": (-8, 0, 0), "foreR": (-8, 0, 0), **flow(t + late)}


def walk(t, step=.5, big=1.0):
    s = math.sin(math.pi * t / step)
    return {"legL": (-30 * s * big, 0, 0), "legR": (30 * s * big, 0, 0), "armL": (28 * s * big, -4, 0), "armR": (-28 * s * big, 4, 0), "foreL": (-22, 0, 0), "foreR": (-22, 0, 0), "body": (3, 0, -4 * s), "hem": (0, 0, 5 * s), "hips": {"move": (0, 0, .7 * abs(math.cos(math.pi * t / step)) - .5)}, **flow(t, 34 * big, 9, 1.3)}


def arm(side, forward=0.0, out=0.0, bend=0.0):
    s = -1 if side == "L" else 1
    return {"arm" + side: (-forward, s * out, 0), "fore" + side: (-bend, 0, 0)}


def hop(t, step=.37, high=2.4):
    """The creature on its two feet: one hop per step."""
    u = (t / step) % 1
    z = high * 4 * u * (1 - u)
    q = .10 * math.cos(2 * math.pi * u)
    return {"body": {"move": (0, 0, z), "scale": (1 + q, 1 + q, 1 - q)}, "footL": {"move": (0, 0, z * .8)}, "footR": {"move": (0, 0, z * .8)}, "wingL": (0, -28 * (z / high), 0), "wingR": (0, 28 * (z / high), 0)}


# --- numbers over time ------------------------------------------------------------------------------------------------------
def track(t, *keys):
    """Value at t between keys (time, value): soft steps, equal neighbours = rest."""
    j = bisect.bisect_right([k[0] for k in keys], t)
    a, b = keys[max(j - 1, 0)], keys[min(j, len(keys) - 1)]
    u, v = np.asarray(a[1], float), np.asarray(b[1], float)
    return u + (v - u) * float(S.ease(t, a[0], b[0])) if b[0] > a[0] else u


def shake(v, long=.07, turn=.15):
    """Damped wobble v seconds after a hit."""
    return math.exp(-v / long) * math.sin(2 * math.pi * v / turn) if v > 0 else 0.0


def limbs(d, side, t, *keys):
    """Pose of one arm from keys (time, seconds it takes, goal): goal = (forward, out, bend) or a function that returns the turned parts
    (for example lambda: d.reach("L", point, pose))."""
    turn = lambda g: arm(side, *g) if isinstance(g, tuple) else g()
    p = turn(keys[0][2])
    for t0, over, g in keys[1:]:
        if t > t0:
            p = blend(p, turn(g), float(S.ease(t, t0, t0 + over)))
    return p


def body(v, scale=2.0):
    """Row of ten numbers -> pose: place, heading, body (lean, side, twist), head (nod, tilt, turn)."""
    return {"root": {"loc": tuple(v[:3]), "yaw": v[3], "scale": scale}, "body": tuple(v[4:7]), "head": tuple(v[7:10])}
