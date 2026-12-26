"""3D pixel lettering: any line of text becomes real glowing blocks inside a place.

A Slot is a spot in the world where text can stand (position, direction, size). `line_mesh` fits
the words of one line into it, and every cell gets a birth and death time, so the letters build
column by column on the sung word. The text itself always comes from the timing file (timing.py).
"""
import unicodedata
import numpy as np
import blocks as B
from vox import NRM, TAN_U, TAN_V, CORNER, UV01, EPS_UV

# Our own 7-high capitals. Each glyph is 7 rows, '#' = block.
_F = """
A .###. #...# #...# ##### #...# #...# #...#
B ####. #...# #...# ####. #...# #...# ####.
C .#### #.... #.... #.... #.... #.... .####
D ####. #...# #...# #...# #...# #...# ####.
E ##### #.... #.... ####. #.... #.... #####
F ##### #.... #.... ####. #.... #.... #....
G .#### #.... #.... #.### #...# #...# .####
H #...# #...# #...# ##### #...# #...# #...#
I ### .#. .#. .#. .#. .#. ###
J ..### ...#. ...#. ...#. ...#. #..#. .##..
K #...# #..#. #.#.. ##... #.#.. #..#. #...#
L #.... #.... #.... #.... #.... #.... #####
M #...# ##.## #.#.# #.#.# #...# #...# #...#
N #...# ##..# ##..# #.#.# #..## #..## #...#
O .###. #...# #...# #...# #...# #...# .###.
P ####. #...# #...# ####. #.... #.... #....
Q .###. #...# #...# #...# #.#.# #..#. .##.#
R ####. #...# #...# ####. #.#.. #..#. #...#
S .#### #.... #.... .###. ....# ....# ####.
T ##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..
U #...# #...# #...# #...# #...# #...# .###.
V #...# #...# #...# #...# .#.#. .#.#. ..#..
W #...# #...# #...# #.#.# #.#.# ##.## #...#
X #...# #...# .#.#. ..#.. .#.#. #...# #...#
Y #...# #...# .#.#. ..#.. ..#.. ..#.. ..#..
Z ##### ....# ...#. ..#.. .#... #.... #####
0 .###. #...# #..## #.#.# ##..# #...# .###.
1 .#. ##. .#. .#. .#. .#. ###
2 .###. #...# ....# ..##. .#... #.... #####
3 ####. ....# ....# .###. ....# ....# ####.
4 #..#. #..#. #..#. ##### ...#. ...#. ...#.
5 ##### #.... ####. ....# ....# #...# .###.
6 .###. #.... #.... ####. #...# #...# .###.
7 ##### ....# ...#. ...#. ..#.. ..#.. ..#..
8 .###. #...# #...# .###. #...# #...# .###.
9 .###. #...# #...# .#### ....# ....# .###.
' # # . . . . .
. . . . . . . #
, .. .. .. .. .. .# #.
! # # # # # . #
? .###. #...# ....# ..##. ..#.. ..... ..#..
- ... ... ... ### ... ... ...
& .##.. #..#. #.#.. .#... #.#.# #..#. .##.#
: . . # . . # .
( .# #. #. #. #. #. .#
) #. .# .# .# .# .# #.
/ ....# ....# ...#. ..#.. .#... #.... #....
"""
FONT = {}
for _l in _F.strip().splitlines():
    _p = _l.split()
    FONT[_p[0]] = np.array([[c == "#" for c in row] for row in _p[1:8]])


def clean(word):
    """Upper case, straight quotes, accents removed; characters without a glyph are reported."""
    w = word.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", "").replace("\u201d", "").replace('"', "").replace("\u2014", "-").replace("\u2013", "-")
    w = unicodedata.normalize("NFKD", w).encode("ascii", "ignore").decode().upper()
    bad = [c for c in w if c not in FONT]
    if bad:
        print("words: no glyph for", bad)
    return "".join(c for c in w if c in FONT)


def raster(word):
    """Word -> bool array (7, width) with one empty column between letters."""
    cols = []
    for k, ch in enumerate(clean(word)):
        if k:
            cols.append(np.zeros((7, 1), bool))
        cols.append(FONT[ch])
    return np.concatenate(cols, 1) if cols else np.zeros((7, 0), bool)


class Slot:
    """Where a line stands. `at` = centre, `right` and `up` = directions of the text plane."""

    def __init__(self, at, right=(1, 0, 0), up=(0, 0, 1), width=10, height=6, depth=1.0, align="center", max_cell=None, style="mixed", row_gap=2.2, rise=0.0, power=1.0):
        self.at = np.array(at, float)
        self.r = np.array(right, float) / np.linalg.norm(right)
        u = np.array(up, float)
        u = u - self.r * u.dot(self.r)
        self.u = u / np.linalg.norm(u)
        self.n = np.cross(self.r, self.u)
        self.width, self.height, self.depth, self.align = width, height, depth, align
        self.max_cell, self.style, self.row_gap, self.power = max_cell, style, row_gap, power


SMALL = 3   # words up to this many letters count as small words (cool white)


def layout(words, slot):
    """Choose row breaks that give the biggest letters. Returns (cell, [(word index, x, y, raster)])."""
    R = [raster(w["w"]) for w in words]
    n = len(R)
    gap = 3
    best = None
    for mask in range(1 << max(0, n - 1)):
        rows, cur = [], [0]
        for i in range(1, n):
            if mask >> (i - 1) & 1:
                rows.append(cur)
                cur = [i]
            else:
                cur.append(i)
        rows.append(cur)
        w = [sum(R[i].shape[1] for i in row) + gap * (len(row) - 1) for row in rows]
        h = 7 * len(rows) + slot.row_gap * (len(rows) - 1)
        cell = min(slot.width / max(max(w), 1), slot.height / h)
        if slot.max_cell:
            cell = min(cell, slot.max_cell)
        score = cell * (1 - 0.02 * len(rows)) * (0.6 + 0.4 * min(w) / max(max(w), 1))
        if best is None or score > best[0]:
            best = (score, cell, rows, w, h)
    _, cell, rows, w, h = best
    out = []
    for k, row in enumerate(rows):
        x = {"center": -w[k] / 2, "left": -max(w) / 2, "right": max(w) / 2 - w[k]}[slot.align]
        y = h / 2 - 7 - k * (7 + slot.row_gap)
        for i in row:
            out.append((i, x, y, R[i]))
            x += R[i].shape[1] + gap
    return cell, out


def line_arrays(line, slot, seed=0, t_out=None, lead=0.12, colors=None, reveal=0.30, clear=0.22):
    """One timed line in a slot -> quad arrays plus birth/death/ctr per corner.

    line = {"words": [{"w": text, "t0": s, "t1": s}, ...], "t1": end}; t_out = when it dissolves.
    colors: None = warm for main words and cool white for small ones, or a list of tile names per word.
    """
    words = [w for w in line["words"] if raster(w["w"]).shape[1]]
    if not words:
        return None
    rng = np.random.default_rng(seed)
    cell, items = layout(words, slot)
    t_out = line["t1"] if t_out is None else t_out
    ctr, birth, death, tile = [], [], [], []
    for i, x, y, R in items:
        w = words[i]
        small = len(clean(w["w"]).strip("'.,!?")) <= SMALL and len(words) > 1
        name = colors[i % len(colors)] if colors else {"mixed": "cell_cool" if small else "cell_warm", "warm": "cell_warm", "cool": "cell_cool", "white": "cell"}[slot.style]
        rows, cols = np.nonzero(R)
        f = cols / max(R.shape[1] - 1, 1)
        dur = min(reveal, max(0.12, 0.8 * (w["t1"] - w["t0"])))
        birth.append(w["t0"] - lead + f * dur + rng.uniform(0, 0.035, len(f)))
        death.append(t_out + f * clear + rng.uniform(0, 0.05, len(f)))
        ctr.append(np.stack([(x + cols + 0.5) * cell, (y + 6 - rows + 0.5) * cell], 1))
        tile.append(np.full(len(f), B.tiles() and B.TILE_INDEX[name]))
    c2, birth, death, tile = (np.concatenate(a) for a in (ctr, birth, death, tile))
    c3 = slot.at + c2[:, :1] * slot.r + c2[:, 1:] * slot.u
    n = len(c3)
    basis = np.stack([slot.r, slot.u, slot.n])                         # local x, y, z(depth)
    half = np.array([cell * .485, cell * .485, cell * slot.depth * .5])
    co, uv, bi, de, ce = [], [], [], [], []
    x0, y0, s = B.tile_uv(tile)
    for d in range(6):
        nn, uu, vv = NRM[d], TAN_U[d], TAN_V[d]
        quad = np.stack([(nn + su * uu + sv * vv) * half for su, sv in CORNER])   # (4, 3) local
        co.append(c3[:, None] + quad @ basis)
        u = np.zeros((n, 4, 2))
        u[..., 0] = x0[:, None] + EPS_UV + UV01[None, :, 0] * (s - 2 * EPS_UV)
        u[..., 1] = y0[:, None] + EPS_UV + UV01[None, :, 1] * (s - 2 * EPS_UV)
        uv.append(u)
        bi.append(np.repeat(birth[:, None], 4, 1)); de.append(np.repeat(death[:, None], 4, 1))
        ce.append(np.repeat(c3[:, None], 4, 1))
    co, uv, bi, de, ce = (np.concatenate(a) for a in (co, uv, bi, de, ce))
    col = np.ones((len(co), 4, 4))
    side = np.repeat([.62, .62, .74, .5, 1.0, .5], n)                  # front bright, sides darker
    col[..., :3] *= side[:, None, None]
    col[..., 3] = 0.0
    who = np.concatenate([np.full(int(R.sum()), i) for i, _, _, R in items])
    return {"co": co, "uv": uv, "col": col, "birth": bi, "death": de, "ctr": ce, "cell": cell, "n": n, "centres": c3, "word": who, "birth0": birth, "out": t_out}


LINES = []   # every line put into the scene; render.py --check reads it


def add_line(name, line, slot, material, light=None, **kw):
    """Put a line into the current Blender scene. light = energy of a soft lamp that follows the words."""
    import bpy
    from vox import to_mesh, add
    a = line_arrays(line, slot, **kw)
    if a is None:
        return None
    ob = add(name, to_mesh(name, a["co"], a["uv"], a["col"], None, birth=a["birth"], death=a["death"], ctr=a["ctr"]), material)
    LINES.append({"name": name, "ob": ob, "words": [w for w in line["words"] if raster(w["w"]).shape[1]], **{k: a[k] for k in ("centres", "word", "cell", "birth0", "out")}, "up": slot.u})
    if light:
        d = bpy.data.lights.new(name + "_light", "AREA")
        d.shape, d.size, d.size_y = "RECTANGLE", slot.width * .9, slot.height * .6
        d.color, d.use_shadow = (1.0, .78, .48), False
        o = bpy.data.objects.new(name + "_light", d)
        o.matrix_world = _facing(slot, a["cell"])
        bpy.context.scene.collection.objects.link(o)
        t0, t1 = line["words"][0]["t0"], kw.get("t_out") or line["t1"]
        for t, e in ((t0 - .05, 0), (t0 + .5, light), (t1, light), (t1 + .3, 0)):
            d.energy = e
            d.keyframe_insert("energy", frame=t * 30)
    return ob


def _facing(slot, cell):
    """Matrix of an area light that sits just in front of the text and shines along its normal."""
    from mathutils import Matrix, Vector
    z = Vector(-slot.n)                                                # area lights shine along -Z
    x = Vector(slot.r)
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(slot.at + slot.n * cell * 1.5)
    return m


if __name__ == "__main__":     # quick look at the font in the terminal
    import sys
    for w in sys.argv[1:] or ["EMBERHOLM"]:
        for row in raster(w):
            print("".join("\u2588\u2588" if c else "  " for c in row))
        print()
