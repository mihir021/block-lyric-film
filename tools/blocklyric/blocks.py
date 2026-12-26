"""Emberholm block set: our own palette, 16 px tiles and block table.

Every tile is painted here by code from our own colour ramps. Nothing is loaded from a game.
The atlas is RGBA: RGB is colour, A is how strongly the pixel gives off light (0..1).
"""
import os
import numpy as np

PX = 16          # pixels per block edge
ATLAS_TILES = 8  # tiles per atlas row -> 128 px atlas

# --- palette -----------------------------------------------------------------------------------
PAL = {
    "copper": "#C56A3C", "copper_dk": "#7A3522", "copper_hi": "#EFA067", "patina": "#4E9E93",
    "bronze": "#4A2A25", "plum": "#4B2C45", "plum_hi": "#6E4463", "plum_dk": "#2E1A2C",
    "cream": "#F3E3BF", "cream_dk": "#CDB48A", "amber": "#FFB65A", "ember": "#FF7A33",
    "ink": "#1B1626", "slate": "#565B70", "slate_hi": "#7C8298", "slate_dk": "#353A4C",
    "snow": "#EEF3FF", "snow_sh": "#BFD0F0", "ice": "#7FB9E8", "ice_dk": "#3E79C4",
    "grass": "#3F8A6B", "grass_hi": "#9CBF6A", "soil": "#53374A", "soil_dk": "#35233A",
    "fir": "#24453F", "fir_hi": "#38665A", "maple": "#D9572F", "maple_hi": "#F39A3D",
    "rose": "#E98BA4", "rose_hi": "#FFC0CC", "sand": "#D9BE8C", "road": "#23232F",
    "lilac": "#C9BDE8", "sage": "#7FA184", "coral": "#F0705A", "teal": "#1E7F86",
    "white": "#FFFFFF", "word_warm": "#FFD486", "word_cool": "#CFE8FF",
}


def rgb(c):
    """Hex or palette name -> float sRGB triple 0..1."""
    if isinstance(c, (tuple, list, np.ndarray)):
        return np.asarray(c, float)[:3]
    c = PAL.get(c, c).lstrip("#")
    return np.array([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def lin(c):
    """sRGB triple/array 0..1 -> linear."""
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def ramp(*cols):
    return np.array([rgb(c) for c in cols])


def shade(c, f):
    """Darken (f<1) or lighten (f>1) a colour, sliding dark tones to violet and light ones to cream."""
    c = rgb(c)
    if f <= 1:
        return np.clip(c * f + (1 - f) * 0.10 * np.array([0.35, 0.22, 0.55]), 0, 1)
    return np.clip(c + (np.array([1.0, 0.96, 0.86]) - c) * (f - 1), 0, 1)


def steps(c, *fs):
    return np.array([shade(c, f) for f in fs])


# --- tile painters -----------------------------------------------------------------------------
def _noise(r, clump):
    """Tileable noise 0..1 (rank normalised), larger clump = bigger patches."""
    n = r.random((PX, PX))
    for _ in range(clump):
        n = (n + np.roll(n, 1, 0) + np.roll(n, -1, 0) + np.roll(n, 1, 1) + np.roll(n, -1, 1)) / 5
    n = n + 0.05 * r.random((PX, PX))
    order = n.ravel().argsort().argsort().reshape(PX, PX)
    return order / (PX * PX - 1)


def speckle(seed, cols, weights=None, clump=1):
    r = np.random.default_rng(seed)
    cols = np.asarray(cols)
    w = np.ones(len(cols)) if weights is None else np.asarray(weights, float)
    edges = np.cumsum(w / w.sum())
    idx = np.searchsorted(edges, _noise(r, clump), side="left").clip(0, len(cols) - 1)
    return cols[idx]


def planks(seed, c, boards=4, vertical=False):
    r = np.random.default_rng(seed)
    t = np.zeros((PX, PX, 3))
    h = PX // boards
    for b in range(boards):
        base = 1.0 + r.uniform(-0.10, 0.08)
        joint = r.integers(0, PX)
        streak = r.uniform(-0.07, 0.07, PX)
        for y in range(h):
            for x in range(PX):
                f = base + streak[(x // 3 + y * 5) % PX] * 0.8 + r.uniform(-0.025, 0.025)
                if y == h - 1:
                    f *= 0.66
                elif y == 0:
                    f *= 1.07
                if x == joint and y < h - 1:
                    f *= 0.72
                t[b * h + y, x] = shade(c, f)
    return t.transpose(1, 0, 2) if vertical else t


def bricks(seed, c, mortar, rows=4, per=2):
    r = np.random.default_rng(seed)
    t = np.tile(rgb(mortar), (PX, PX, 1))
    h, w = PX // rows, PX // per
    for row in range(rows):
        off = (row % 2) * w // 2
        for k in range(per + 1):
            f = 1 + r.uniform(-0.14, 0.12)
            for y in range(h - 1):
                for x in range(w - 1):
                    g = f * (1.08 if y == 0 else 1.0) * (0.92 if y == h - 2 else 1.0) + r.uniform(-0.03, 0.03)
                    t[row * h + y, (k * w + x - off) % PX] = shade(c, g)
    return t


def cobble(seed, c, gap, n=9):
    r = np.random.default_rng(seed)
    pts = r.random((n, 2)) * PX
    yy, xx = np.mgrid[0:PX, 0:PX] + 0.5
    d = np.stack([np.hypot(np.minimum(abs(xx - px), PX - abs(xx - px)),
                           np.minimum(abs(yy - py), PX - abs(yy - py))) for px, py in pts])
    o = np.sort(d, 0)
    who = d.argmin(0)
    f = r.uniform(0.80, 1.16, n)[who] + r.uniform(-0.03, 0.03, (PX, PX))
    hi = np.roll(who, 1, 0) != who
    t = np.zeros((PX, PX, 3))
    for y in range(PX):
        for x in range(PX):
            t[y, x] = shade(c, f[y, x] * (1.10 if hi[y, x] else 1)) if o[1, y, x] - o[0, y, x] > 1.0 else rgb(gap)
    return t


def shingles(seed, c, rows=4):
    r = np.random.default_rng(seed)
    t = np.zeros((PX, PX, 3))
    h = PX // rows
    for row in range(rows):
        for x in range(PX):
            s = (x + (row % 2) * 2) // 4
            f0 = 1 + 0.12 * np.sin(s * 2.4 + row * 1.7) + r.uniform(-0.04, 0.04)
            for y in range(h):
                f = f0 * (1.14 if y == 0 else 0.62 if y == h - 1 else 0.94)
                if (x + (row % 2) * 2) % 4 == 3:
                    f *= 0.80
                t[row * h + y, x] = shade(c, f)
    return t


def bark(seed, c):
    r = np.random.default_rng(seed)
    col = np.repeat(r.uniform(0.74, 1.12, PX // 2), 2)
    return np.array([[shade(c, col[x] + r.uniform(-0.08, 0.05)) for x in range(PX)] for _ in range(PX)])


def rings(seed, c):
    t = np.zeros((PX, PX, 3))
    r = np.random.default_rng(seed)
    for y in range(PX):
        for x in range(PX):
            m = max(abs(x - 7.5), abs(y - 7.5))
            t[y, x] = shade(c, (0.70 if m > 7 else 1.16 if int(m) % 3 else 0.94) + r.uniform(-0.03, 0.03))
    return t


def leaves(seed, cols, hole):
    t = speckle(seed, cols, [2, 3, 3, 1.4], 1)
    r = np.random.default_rng(seed + 7)
    n = _noise(r, 1)
    t[n < 0.11] = rgb(hole)
    return t


def side_cap(seed, cap_cols, body, depth=5):
    """Block side whose top is covered like cloth: the cap hangs down in even scallops with a pale hem."""
    r = np.random.default_rng(seed)
    t = body.copy()
    cap = speckle(seed + 1, cap_cols, None, 1)
    drop = [1, 2, 3, 3, 3, 3, 2, 1]                      # one scallop, 8 px wide, two per block
    for x in range(PX):
        d = depth + drop[x % 8] - 1
        t[:d, x] = cap[:d, x]
        t[d - 1, x] = np.clip(cap[d - 1, x] * 0.6 + rgb("cream") * 0.4, 0, 1)
        t[d, x] = t[d, x] * 0.62
    for y, x in r.integers([9, 0], [PX, PX], (7, 2)):    # small lilac pebbles in the soil
        t[y, x] = shade("lilac", 0.62)
    return t


def window(seed, lit=True, frame="plum_dk"):
    r = np.random.default_rng(seed)
    t = np.tile(rgb(frame), (PX, PX, 1))
    a = np.zeros((PX, PX))
    for y in range(PX):
        for x in range(PX):
            pane = 2 <= x <= 13 and 2 <= y <= 13 and x not in (7, 8) and y != 7
            if not pane:
                t[y, x] = shade(frame, 1.12 if (x < 2 or y < 2) else 0.95)
                continue
            if lit:
                g = 1 - y / 26 + r.uniform(-0.05, 0.05)
                t[y, x] = np.clip(np.array([1.0, 0.72, 0.36]) * g + np.array([0, 0.10, 0.10]) * (y < 6), 0, 1)
                a[y, x] = 0.85 + r.uniform(-0.1, 0.1)
            else:
                t[y, x] = shade("#2B3557", 1.05 + 0.25 * ((x + y) % 7 == 0))
    return t, a


def paper_lamp(seed):
    r = np.random.default_rng(seed)
    t = np.zeros((PX, PX, 3))
    a = np.zeros((PX, PX))
    for y in range(PX):
        for x in range(PX):
            rib = y % 4 == 3
            g = 1.05 - 0.018 * ((x - 7.5) ** 2 + (y - 8.5) ** 2) ** 0.85 + r.uniform(-0.03, 0.03)
            t[y, x] = np.clip(np.array([1.0, 0.80, 0.47]) * g * (0.80 if rib else 1), 0, 1)
            a[y, x] = 0.55 if rib else 1.0
    return t, a


def word_cell(c):
    """One letter cell: bright face with a thin darker seam, so letters read as built from blocks."""
    t = np.tile(rgb(c), (PX, PX, 1))
    a = np.ones((PX, PX))
    edge = np.zeros((PX, PX), bool)
    edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
    t[edge] = shade(c, 0.80)
    a[edge] = 0.45
    return t, a


# --- tile registry -----------------------------------------------------------------------------
def build_tiles():
    soil = speckle(11, steps("soil", 0.72, 0.88, 1.0, 1.12), [1, 2, 3, 1], 1)
    T = {}

    def add(name, tile):
        T[name] = tile if isinstance(tile, tuple) else (tile, np.zeros((PX, PX)))

    add("flat", np.ones((PX, PX, 3)))
    add("snow", speckle(1, steps("snow", 0.93, 0.97, 1.0, 1.0), [1, 2, 4, 3], 2))
    add("snow_side", side_cap(2, steps("snow", 0.92, 0.98, 1.0), soil, 6))
    add("grass", speckle(3, np.vstack([steps("grass", 0.78, 0.92, 1.04), steps("grass_hi", 1.0, 1.10)]), [1, 2, 3, 2, 1], 1))
    add("grass_side", side_cap(4, steps("grass", 0.85, 1.0, 1.1), soil, 4))
    add("soil", soil)
    add("path", speckle(5, steps("cream_dk", 0.62, 0.74, 0.86, 0.98), [1, 3, 3, 1], 1))
    add("sand", speckle(6, steps("sand", 0.88, 0.96, 1.0, 1.06), [1, 3, 3, 1], 1))
    add("stone", speckle(7, steps("slate", 0.80, 0.92, 1.02, 1.12), [1, 3, 3, 1], 2))
    add("cobble", cobble(8, "slate_hi", "slate_dk"))
    add("paver", bricks(9, "slate", "ink", 4, 2))
    add("stonebrick", bricks(10, "slate_hi", "slate_dk", 4, 2))
    add("claybrick", bricks(12, "copper_dk", "bronze", 4, 2))
    add("plank", planks(13, "plum_hi"))
    add("plank_v", planks(14, "plum", 4, True))
    add("floor", planks(15, "copper_hi", 4))
    add("beam", bark(16, "plum_dk"))
    add("bark", bark(17, "bronze"))
    add("rings", rings(18, "cream_dk"))
    add("plaster", speckle(19, steps("cream", 0.86, 0.94, 1.0, 1.02), [1, 2, 4, 1], 2))
    add("roof", shingles(20, "copper"))
    add("roof_patina", shingles(21, "patina"))
    add("fir", leaves(22, np.vstack([steps("fir", 0.75, 1.0), steps("fir_hi", 0.9, 1.1)]), "#142A28"))
    add("maple", leaves(23, np.vstack([steps("maple", 0.80, 1.0), steps("maple_hi", 0.9, 1.1)]), "#6E2418"))
    add("rose", leaves(24, np.vstack([steps("rose", 0.84, 1.0), steps("rose_hi", 0.9, 1.0)]), "#A24E6B"))
    add("ice", speckle(25, np.vstack([steps("ice_dk", 1.0, 1.15), steps("ice", 0.92, 1.05)]), [2, 3, 3, 1], 2))
    add("road", speckle(26, steps("road", 0.80, 0.95, 1.05, 1.22), [1, 3, 3, 1], 1))
    add("dust", speckle(27, steps("#9A94A6", 0.86, 0.95, 1.02, 1.1), [1, 3, 3, 1], 1))
    add("window", window(28, True))
    add("window_off", window(29, False))
    add("lamp", paper_lamp(30))
    add("cell_warm", word_cell("word_warm"))
    add("cell_cool", word_cell("word_cool"))
    add("cell", word_cell("white"))
    add("coffee", speckle(31, steps("#3A2018", 0.80, 0.94, 1.05, 1.18), [1, 3, 3, 1], 3))
    add("metal", speckle(32, steps("copper", 0.92, 0.98, 1.02, 1.10), [1, 3, 3, 1], 3))
    add("tilewall", bricks(33, "sage", "#4F6B5A", 4, 4))
    paving = cobble(8, "slate_hi", "slate_dk")
    frost = speckle(1, steps("snow", 0.80, 0.88, 0.94, 1.0), None, 2)
    n = _noise(np.random.default_rng(34), 5)[..., None]
    add("snow_cobble", np.where(n > 0.62, frost, np.where(n > 0.45, frost * 0.55 + paving * 0.45, paving)))
    return T


TILES = None
TILE_INDEX = {}


def tiles():
    global TILES
    if TILES is None:
        TILES = build_tiles()
        TILE_INDEX.update({n: i for i, n in enumerate(TILES)})
        assert len(TILES) <= ATLAS_TILES ** 2
    return TILES


def add_tile(name, rgb16, light16=None, block=True, sides=None):
    """Register an extra 16x16 tile (float sRGB 0..1, optional light mask) for the place being built.
    Call it before any material or world is made. block=True also makes a block of that name."""
    assert name not in tiles() and bpy_free(), f"tile {name}: add it at the top of build()"
    TILES[name] = (np.asarray(rgb16, float), np.zeros((PX, PX)) if light16 is None else np.asarray(light16, float))
    TILE_INDEX[name] = len(TILES) - 1
    assert len(TILES) <= ATLAS_TILES ** 2, "atlas is full"
    if block:
        top, side, bottom = sides or (name, name, name)
        BLOCK_DEFS[name] = (top, side, bottom, False)
        BLOCK_ID[name] = len(BLOCK_DEFS)


def bpy_free():
    """True until the atlas image exists in Blender."""
    try:
        import bpy
        return bpy.data.images.get("atlas") is None
    except ImportError:
        return True


def atlas_array():
    """RGBA float array (top row first) with every tile in place."""
    n = ATLAS_TILES * PX
    img = np.zeros((n, n, 4))
    for i, (name, (c, a)) in enumerate(tiles().items()):
        y, x = divmod(i, ATLAS_TILES)
        img[y * PX:(y + 1) * PX, x * PX:(x + 1) * PX, :3] = c
        img[y * PX:(y + 1) * PX, x * PX:(x + 1) * PX, 3] = a
    return img


def tile_uv(index):
    """(u0, v0, size) of a tile, v measured from the bottom as Blender does."""
    index = np.asarray(index)
    y, x = np.divmod(index, ATLAS_TILES)
    s = 1.0 / ATLAS_TILES
    return x * s, 1.0 - (y + 1) * s, s


# --- block table -------------------------------------------------------------------------------
# name: (top, side, bottom, random_rotate_top, light_colour or None)
BLOCK_DEFS = {
    "snow": ("snow", "snow_side", "soil", True), "snowfull": ("snow", "snow", "snow", True),
    "grass": ("grass", "grass_side", "soil", True), "soil": ("soil", "soil", "soil", True),
    "path": ("path", "path", "soil", True), "sand": ("sand", "sand", "sand", True),
    "stone": ("stone", "stone", "stone", True), "cobble": ("cobble", "cobble", "cobble", True),
    "snow_cobble": ("snow_cobble", "cobble", "cobble", True),
    "paver": ("paver", "paver", "paver", False), "stonebrick": ("stonebrick", "stonebrick", "stonebrick", False),
    "claybrick": ("claybrick", "claybrick", "claybrick", False), "plank": ("plank", "plank", "plank", False),
    "plank_v": ("plank_v", "plank_v", "plank_v", False), "floor": ("floor", "floor", "floor", False),
    "beam": ("beam", "beam", "beam", False), "bark": ("rings", "bark", "rings", False),
    "plaster": ("plaster", "plaster", "plaster", True), "roof": ("roof", "roof", "roof", False),
    "roof_patina": ("roof_patina", "roof_patina", "roof_patina", False),
    "fir": ("fir", "fir", "fir", True), "maple": ("maple", "maple", "maple", True),
    "rose": ("rose", "rose", "rose", True), "ice": ("ice", "ice", "ice", True),
    "road": ("road", "road", "road", True), "dust": ("dust", "dust", "dust", True),
    "window": ("plank", "window", "plank", False), "window_off": ("plank", "window_off", "plank", False),
    "lamp": ("lamp", "lamp", "lamp", False), "tilewall": ("tilewall", "tilewall", "tilewall", False),
    "metal": ("metal", "metal", "metal", True),
}
BLOCK_ID = {n: i + 1 for i, n in enumerate(BLOCK_DEFS)}  # 0 is air


def block_tables():
    """tile[id, dir] with dir order +x -x +y -y +z -z, and rotate[id, dir]."""
    tiles()
    n = len(BLOCK_DEFS) + 1
    tile = np.zeros((n, 6), np.int32)
    rot = np.zeros((n, 6), bool)
    for name, (top, side, bottom, r) in BLOCK_DEFS.items():
        i = BLOCK_ID[name]
        tile[i, :4] = TILE_INDEX[side]
        tile[i, 4], tile[i, 5] = TILE_INDEX[top], TILE_INDEX[bottom]
        rot[i, 4] = rot[i, 5] = r
        if r and side == top:
            rot[i, :4] = True
    return tile, rot


if __name__ == "__main__":  # python blocks.py out.png  -> atlas preview (needs Pillow)
    import sys
    from PIL import Image
    a = atlas_array()
    k = 6
    rgbimg = (np.clip(a[..., :3], 0, 1) * 255).astype(np.uint8)
    Image.fromarray(rgbimg).resize((a.shape[1] * k, a.shape[0] * k), 0).save(sys.argv[1])
    print(len(tiles()), "tiles")
