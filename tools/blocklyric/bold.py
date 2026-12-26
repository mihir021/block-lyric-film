"""Thick letters with a dark rim, speech bubbles, letter cubes, and the ways a word can come in. Our own letter shapes.

    w = bold.Word("snow", "SNOW", paints["soft"], at=(x, y, z), wide=3.4, colour="#FFFFFF", low="#A9D2FF")     at = middle of its foot
    w.come(f0, f1, lambda k, t: bold.drop(t, 2.8 + .08 * k, 4))       k = number of the letter; moves are in blocks, relative to its place
    b = bold.Bubble("ready", "READY?", paints["soft"], tip=(x, y, z), wide=1.5, lean=1)
    b.come(f0, f1, t_in, t_out)

A word faces -y; turn it with yaw. Every letter is an object of its own with its origin in the middle of its foot.
"""
import math

import numpy as np

import blocks as B
import sets as T

HIGH = 8
_F = """
A .####. ###### ##..## ##..## ###### ###### ##..## ##..##
B #####. ###### ##..## #####. #####. ##..## ###### #####.
C .##### ###### ##.... ##.... ##.... ##.... ###### .#####
D #####. ###### ##..## ##..## ##..## ##..## ###### #####.
E ###### ###### ##.... #####. #####. ##.... ###### ######
F ###### ###### ##.... #####. #####. ##.... ##.... ##....
G .##### ###### ##.... ##.### ##.### ##..## ###### .#####
H ##..## ##..## ##..## ###### ###### ##..## ##..## ##..##
I ## ## ## ## ## ## ## ##
J ....## ....## ....## ....## ....## ##..## ###### .####.
K ##..## ##.### #####. ####.. ####.. #####. ##.### ##..##
L ##.... ##.... ##.... ##.... ##.... ##.... ###### ######
M ##....## ###..### ######## ######## ##.##.## ##....## ##....## ##....##
N ##...## ###..## ####.## ####### ##.#### ##..### ##...## ##...##
O .####. ###### ##..## ##..## ##..## ##..## ###### .####.
P #####. ###### ##..## ##..## ###### #####. ##.... ##....
Q .####.. ######. ##..##. ##..##. ##..##. ##.###. ######. .###.##
R #####. ###### ##..## ##..## #####. ####.. ##.### ##..##
S .##### ###### ##.... #####. .##### ....## ###### #####.
T ###### ###### ..##.. ..##.. ..##.. ..##.. ..##.. ..##..
U ##..## ##..## ##..## ##..## ##..## ##..## ###### .####.
V ##..## ##..## ##..## ##..## ##..## .####. .####. ..##..
W ##....## ##....## ##....## ##.##.## ######## ######## ###..### ##....##
X ##..## ##..## .####. ..##.. ..##.. .####. ##..## ##..##
Y ##..## ##..## ##..## .####. ..##.. ..##.. ..##.. ..##..
Z ###### ###### ...##. ..##.. ..##.. .##... ###### ######
0 .####. ###### ##..## ##..## ##..## ##..## ###### .####.
1 .### #### .### .### .### .### .### .###
2 #####. ###### ....## ..#### .####. ##.... ###### ######
3 #####. ###### ....## .####. .####. ....## ###### #####.
4 ##..## ##..## ##..## ###### ###### ....## ....## ....##
5 ###### ###### ##.... #####. ....## ##..## ###### .####.
6 .####. #####. ##.... #####. ###### ##..## ###### .####.
7 ###### ###### ....## ...##. ..##.. ..##.. ..##.. ..##..
8 .####. ###### ##..## .####. .####. ##..## ###### .####.
9 .####. ###### ##..## ###### .##### ....## .##### .####.
! ## ## ## ## ## .. ## ##
? #####. ###### ....## ..#### ..##.. ...... ..##.. ..##..
' ## ## .# .. .. .. .. ..
, .. .. .. .. .. ## ## .#
. .. .. .. .. .. .. ## ##
- .... .... .... #### #### .... .... ....
& .###.. ##.##. ##.##. .###.. ####.# ##.### ##.### .###.#
"""
FONT = {}
for _l in _F.strip().splitlines():
    _p = _l.split()
    FONT[_p[0]] = np.array([[c == "#" for c in row] for row in _p[1:9]])[::-1].T            # [column, row from the foot]
RIM = "#17103A"


def _grow(m, n=1):
    """Shape with a rim of n cells all round; the grid gets n cells bigger on every side. Outer corners stay cut."""
    p = np.pad(m, n)
    out = p.copy()
    for _ in range(n):
        q = np.pad(out, 1)
        out = q[1:-1, 1:-1] | q[:-2, 1:-1] | q[2:, 1:-1] | q[1:-1, :-2] | q[1:-1, 2:]
    q = np.pad(p, 1)                                                                          # fill the diagonal steps
    return out | q[:-2, :-2] & q[1:-1, 1:-1]


def shades(m, colour, low=None, top=1.0):
    """Colour per cell: `low` at the foot to `colour` at the top, the uppermost cell of every stroke a little lighter."""
    a, b = B.rgb(low or colour), B.rgb(colour)
    u = np.linspace(0, 1, m.shape[1])[None, :, None] ** .8
    c = np.broadcast_to(a + (b - a) * u, (*m.shape, 3)).copy()
    edge = m & ~np.pad(m, ((0, 0), (0, 1)))[:, 1:]
    c[edge] = c[edge] + (1 - c[edge]) * .45 * top
    foot = m & ~np.pad(m, ((0, 0), (1, 0)))[:, :-1]
    c[foot] *= .86
    return c


def solid(m, cell, colour, low=None, rim=RIM, deep=1.5, light=.10, side=None, rim_width=1):
    """A shape in thick coloured cells in front of a dark rim plate; middle of the foot = origin, front towards -y."""
    w = m.shape[0]
    side = side or "#%02X%02X%02X" % tuple(int(255 * v) for v in B.rgb(low or colour) * .55)
    face = T.card(m, cell, deep * cell, front=shades(m, colour, low), edge=side, at=(0, -deep * cell, 0), light=light, vary=.02)
    if not rim:
        return face
    r = _grow(m, rim_width)
    back = T.card(r, cell, 1.5 * cell, front=rim, edge=rim, at=(0, -.55 * deep * cell, -rim_width * cell), vary=0, back=rim)
    return T.join(face, back)


class Word:
    """Letters of one word (or a few) side by side. wide: width in blocks without the rim, or cell: size of one cell."""

    def __init__(self, name, text, material, at=(0, 0, 0), yaw=0.0, tilt=0.0, wide=None, cell=None, colour="#FFFFFF", low=None, rim=RIM, deep=1.5, light=.10, gap=2, parent=None, colours=None, cube=None):
        """cube: {} or settings of lettercube(): every letter stands on the front of its own block."""
        self.text = text
        chars, x, spots = [c for c in text.upper()], 0, []
        for c in chars:
            if c == " ":
                x += 4
                continue
            m = FONT[c]
            n = m.shape[0] if cube is None else (cube or {}).get("wide", 10.0)
            spots.append((c, m, x + n / 2))
            x += n + gap
        total = x - gap
        self.cell = cell or wide / total
        self.root = T.empty(name, at, parent)
        self.root.rotation_euler = (math.radians(tilt), 0, math.radians(yaw))
        self.letters, self.rest = [], []
        for k, (c, m, mid) in enumerate(spots):
            col = colours[k % len(colours)] if colours else (colour, low)
            a = solid(m, self.cell, col[0], col[1], rim, deep, light) if cube is None else lettercube(m, self.cell, **cube)
            o = T.thing(f"{name}_{k}", a, material, parent=self.root, ambient=(0, 0, 0))
            p = np.array([(mid - total / 2) * self.cell, 0, 0])
            o.location = p.tolist()
            self.letters.append(o)
            self.rest.append(p)
        self.wide, self.high = total * self.cell, HIGH * self.cell

    def come(self, f0, f1, fn, hide=True):
        """fn(k, t) -> {"loc": offset, "rot": degrees, "scale": n or (x, y, z)} for letter k."""
        for k, (o, p) in enumerate(zip(self.letters, self.rest)):
            T.keyed(o, f0, f1, lambda t, k=k, p=p: _place(fn(k, t), p))
        if hide:
            T.visible(self.letters, f0, f1)
        return self


def _place(v, p):
    s = v.get("scale", 1.0)
    s = (s, s, s) if np.ndim(s) == 0 else s
    return {"loc": p + np.asarray(v.get("loc", (0, 0, 0)), float), "rot": v.get("rot", (0, 0, 0)), "scale": [max(float(x), .001) for x in s]}


def lettercube(m, cell, wide=10.0, face="#E9C27C", rim="#B98645", ink="#5B2A18", deep=10.0, light=.05):
    """A block with a letter on its front; `wide` cells wide, 10 high."""
    w, h, c = wide / 2 * cell, 10 * cell, cell
    lo = [(-w, 0, 0), (-w, -.5 * c, 0), (-w, -.5 * c, h - c), (-w, -.5 * c, c), (w - c, -.5 * c, c)]
    hi = [(w, deep * c, h), (w, 0, c), (w, 0, h), (-w + c, 0, h - c), (w, 0, h - c)]
    body = T.boxes(np.array(lo), np.array(hi), "flat", np.array([B.rgb(v) for v in (face, rim, rim, rim, rim)]), 0.0)
    return T.join(body, T.card(m, c, .7 * c, front=ink, edge=ink, at=(0, -.7 * c, c), light=light, vary=.02))


# --- ways to come in ----------------------------------------------------------------------------------------------------
def _over(x, k=2.2):
    x = float(np.clip(x, 0, 1)) - 1
    return 1 + (k + 1) * x ** 3 + k * x ** 2


def pop(t, t0, t1=1e9, over=.17):
    """Grows from nothing with a small overshoot, shrinks away at t1."""
    s = _over((t - t0) / over) if t >= t0 else 0.0
    return {"scale": s * (1 - np.clip((t - t1) / .10, 0, 1))}


def drop(t, land, high=5.0, pull=26.0):
    """Falls from `high` blocks, lands at `land` and squashes."""
    x = t - land
    if x < 0:
        z = .5 * pull * x * x
        return {"loc": (0, 0, min(z, 60)), "scale": 1.0 if z < high * 1.6 else 0.0}
    k = math.exp(-x * 11) * math.cos(x * 24)
    return {"scale": (1 + .22 * k, 1 + .22 * k, 1 - .34 * k)}


def push(t, t0, high, long=.10):
    """Pushed up out of the ground by a piston: `high` blocks in three frames, with a small knock at the end."""
    x = (t - t0) / long
    z = -high * (1 - float(np.clip(x, 0, 1)))
    if x > 1:
        z += .05 * high * math.exp(-(x - 1) * 1.1) * math.sin((x - 1) * 3.4)
    return {"loc": (0, 0, z)}


def turn(t, t0, over=.2):
    """Swings open round its foot."""
    return {"rot": (-92 * (1 - _over((t - t0) / over, 1.4)) if t >= t0 else -92, 0, 0), "scale": 1.0 if t >= t0 else 0.0}


def beat(t, t0, big=.08):
    """A short push outwards at t0 (multiply it into the size)."""
    x = t - t0
    return 1 + big * math.exp(-x * 9) if x >= 0 else 1.0


# --- speech bubble ------------------------------------------------------------------------------------------------------
class Bubble:
    """White pixel bubble with dark text. tip: point of its tail (world). lean: +1 the bubble lies to the right of the tip, -1 to the left."""

    def __init__(self, name, text, material, tip, wide=1.5, lean=1, yaw=0.0, colour="#FFFFFF", ink="#17103A", rim=RIM, heart=None, shift=.30):
        spots, x = [], 0
        for c in text.upper():
            if c == " ":
                x += 4
                continue
            spots.append((FONT[c], x))
            x += FONT[c].shape[0] + 1
        w = x - 1
        extra = 9 if heart else 0
        W, H, foot = w + 8 + extra, HIGH + 7, 6
        m = np.zeros((W, H + foot), bool)
        m[1:-1, foot:] = m[:, foot + 1:-1] = True
        m[:2, foot] = m[-2:, foot] = m[:2, -1] = m[-2:, -1] = False
        m[0, foot:foot + 2] = m[-1, foot:foot + 2] = m[0, -2:] = m[-1, -2:] = False
        at = int(round((shift if lean > 0 else 1 - shift) * W))                                # tail: steps towards the tip
        for j in range(foot):
            k = 1 + (j + 1) // 2 + j // 3
            a = at - k // 2 if lean > 0 else at - (k - k // 2)
            m[max(a, 1):a + k, j] = True
        c = self.cell = wide / W
        front = np.broadcast_to(B.rgb(colour), (*m.shape, 3)).copy()
        front[:, foot:foot + 2] *= (.86, .88, .95)
        dx = (W / 2 - at) * c
        plate = T.card(m, c, 1.0 * c, front=front, edge="#C9CDE6", at=(dx, -1.0 * c, 0), light=.26, vary=.0)
        back = T.card(_grow(m), c, 1.4 * c, front=rim, edge=rim, at=(dx, -.45 * c, -c), vary=0, back=rim)
        parts = [plate, back]
        ink_at = lambda i, mw: dx + (i + mw / 2 - W / 2) * c
        for g, i in spots:
            parts.append(T.card(g, c, .7 * c, front=ink, edge=ink, at=(ink_at(4 + i, g.shape[0]), -1.7 * c, (foot + 3.5) * c), light=.02, vary=0))
        if heart:
            g = np.array([[ch == "#" for ch in r] for r in (".##.##.", "#######", "#######", "#######", ".#####.", "..###..", "...#...")])[::-1].T
            parts.append(T.card(g, c, .9 * c, front=shades(g, heart), edge=heart, at=(ink_at(4 + w + 2, 7), -1.9 * c, (foot + 4) * c), light=.12, vary=0))
        self.ob = T.thing(name, T.join(*parts), material, at=tip, ambient=(0, 0, 0), shadow=False)
        self.ob.rotation_euler = (0, 0, math.radians(yaw))
        self.tip, self.yaw, self.lean = np.asarray(tip, float), yaw, lean

    def come(self, f0, f1, t0, t1, follow=None, face=None):
        """Pops out of its tip at t0, goes back into it at t1. follow(t) -> tip, face(t) -> yaw (for moving mouths and cameras)."""
        def at(t):
            s = pop(t, t0, t1, .19)["scale"]
            x = max(t - t0, 0)
            r = self.lean * 9 * math.exp(-x * 7) * math.cos(x * 15)
            return {"loc": self.tip if follow is None else follow(t), "rot": (0, r, self.yaw if face is None else face(t)), "scale": max(float(s), .001)}
        T.keyed(self.ob, f0, f1, at)
        T.visible([self.ob], int(t0 * 30), int(t1 * 30) + 4)
        return self


if __name__ == "__main__":     # quick look at the letters: python bold.py WORD
    import sys
    for s in sys.argv[1:] or ["ABCDEFG", "HIJKLMN", "OPQRSTU", "VWXYZ!?"]:
        for j in range(HIGH - 1, -1, -1):
            print("  ".join("".join("\u2588\u2588" if v else "  " for v in FONT[c][:, j]) for c in s))
        print()
