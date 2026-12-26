"""Surfaces of Propwick, a block town that is also a stage. Every 16 x 16 tile is painted here by code, nothing is loaded.

    look.use(**more)        first thing in build(): registers tiles, blocks and the colours of the figures (more = own STUFF of a scene)
    look.paints("a")        -> materials by finish (soft glaze wet metal foil light power), for sets.Set.build, Doll, Crowds
Own tiles of a scene: B.add_tile(name, rgb16[, light16][, sides=(top, side, bottom)]) right after use(), before paints().
Blocks for vox.World: turf loam crag crag_moss timber(birch boards) timber_dk(walnut) logs(birch trunk) thatch tileroof pine(mint leaves)
blossom amberleaf frost cobbleway litpane greypane greywall greystone greyturf furnace furnace_lit sootbrick glacier quay velvet canvas
rawboard stageboard moonrock paperwall trail
"""
import numpy as np

import blocks as B
import sets
import stage as S

PX = B.PX


def _r(seed):
    return np.random.default_rng(seed)


def _mix(seed, cols, w=None, clump=1):
    return B.speckle(seed, np.array([B.rgb(c) for c in cols]), w, clump)


def _loam():
    t = _mix(141, ["#5A3A3A", "#704845", "#855750", "#97665A"], [1, 3, 3, 1])
    for y, x in _r(142).integers(0, PX - 1, (3, 2)):
        t[y:y + 2, x:x + 2] = B.rgb("#C7A79A")
    return t


def _turf():
    t = _mix(143, ["#4FA05A", "#62B762", "#7BCB6A", "#9ADB78"], [1, 3, 3, 1])
    for y, x in _r(144).integers(0, PX, (4, 2)):
        t[y, x] = B.rgb("#E4F09A")
    return t


def fringe(cap, body, seed):
    """Side of a block: the cover hangs over the edge like short curtains, two pixels wide each."""
    t, r = body.copy(), _r(seed)
    d = np.repeat(r.integers(3, 7, PX // 2), 2)
    for x in range(PX):
        t[:d[x], x] = cap[:d[x], x]
        t[d[x] - 1, x] = cap[d[x] - 1, x] * .74
        t[min(d[x], 15), x] = t[min(d[x], 15), x] * .66
    return t


def _crag(c="#8A86A0", moss=False):
    """Big square chips with light upper edges."""
    r, t = _r(145), np.zeros((PX, PX, 3))
    for y0 in range(0, PX, 4):
        x = -int(r.integers(0, 4))
        while x < PX:
            w, f = int(r.integers(3, 7)), r.uniform(.80, 1.10)
            for y in range(4):
                for q in range(max(x, 0), min(x + w, PX)):
                    t[y0 + y, q] = B.rgb(c) * f * (1.13 if y == 0 else .72 if y == 3 or q == x + w - 1 else 1) * (1 + r.uniform(-.03, .03))
            x += w
    if moss:
        k = B._noise(_r(146), 2) > .60
        t[k] = _mix(147, ["#57A060", "#74BE6C"])[k]
    return np.clip(t, 0, 1)


def _boards(seed, c, nails="#5A4636", n=4):
    t = B.planks(seed, c, n)
    for y in range(1, PX, PX // n * 2):
        for x in (1, 14):
            t[y, x] = B.rgb(nails)
    return t


def _birch():
    r = _r(159)
    t = np.array([[B.rgb("#EDE4D3") * (1 + r.uniform(-.05, .03)) for _ in range(PX)] for _ in range(PX)])
    for _ in range(11):
        y, x, n = r.integers(0, PX), r.integers(0, PX), r.integers(2, 6)
        t[y, np.arange(x, x + n) % PX] = B.rgb("#4B3F45")
    t[:, 0] *= .85
    return np.clip(t, 0, 1)


def _thatch():
    r, t = _r(148), np.zeros((PX, PX, 3))
    for x in range(PX):
        c = B.rgb(["#E3A64B", "#F0BC62", "#CF9140", "#F7CE7E"][r.integers(0, 4)])
        for y in range(PX):
            t[y, x] = c * (.62 if y % 8 == 7 else 1.05 if y % 8 == 0 else 1.0) * (1 + r.uniform(-.05, .05))
    return np.clip(t, 0, 1)


def _pane(lit=True, frame="#7A4B36"):
    """Window of four panes with a cross, warm light behind it."""
    t, a, r = np.zeros((PX, PX, 3)), np.zeros((PX, PX)), _r(149)
    for y in range(PX):
        for x in range(PX):
            if x in (0, 1, 14, 15) or y in (0, 1, 14, 15) or x in (7, 8) or y in (7, 8):
                t[y, x] = B.rgb(frame) * (1.15 if y < 2 else .95)
            elif lit:
                t[y, x], a[y, x] = np.clip(np.array([1.0, .78, .44]) * (1.05 - y / 30 + r.uniform(-.05, .05)), 0, 1), .85
            else:
                t[y, x] = B.rgb("#5C6070") * (1.0 + .25 * ((x + y) % 6 == 0) + r.uniform(-.04, .04))
    return np.clip(t, 0, 1), a


def _furnace(lit):
    """Front of an oven: brick frame, square mouth, grate."""
    t, a, r = B.bricks(150, "#6E6478", "#3F384A", 4, 2), np.zeros((PX, PX)), _r(151)
    t[6:15, 2:14] = B.rgb("#2A2430")
    for y in range(7, 14):
        for x in range(3, 13):
            if lit:
                f = np.clip((y - 7 + 3 * np.sin(x * 1.7)) / 7, 0, 1)
                t[y, x], a[y, x] = np.array([1.0, .34 + .5 * f, .10 + .35 * f * f]), .75 + .25 * f
            else:
                t[y, x] = B.rgb("#17131D") * (1.4 if y > 11 and r.random() < .5 else 1)
    t[9:14, 4:13:3] = t[9:14, 4:13:3] * .35
    t[3, 4:12] = B.rgb("#9A90A6")
    return np.clip(t, 0, 1), a


def _glacier():
    r, t = _r(174), np.zeros((PX, PX, 3))
    for y in range(PX):
        for x in range(PX):
            t[y, x] = B.rgb("#8FD0EA") * (1 + r.uniform(-.05, .05) - .10 * (x in (0, 15) or y in (0, 15)))
    for x0, y0, n in ((2, 12, 7), (8, 6, 5), (11, 14, 4), (1, 5, 4)):
        for k in range(n):
            t[(y0 - k) % PX, (x0 + k) % PX] = B.rgb("#EAFBFF")
    return np.clip(t, 0, 1)


def _velvet(c="#B3243F"):
    """Curtain: folds that run down."""
    x = np.arange(PX)
    f = .80 + .30 * np.sin(2 * np.pi * x / 8) + .06 * np.sin(2 * np.pi * x / 4 + 1)
    r = _r(175)
    return np.clip(B.rgb(c)[None, None] * f[None, :, None] * (1 + r.uniform(-.03, .03, (PX, PX, 1))), 0, 1)


def _canvas():
    y, x = np.mgrid[0:PX, 0:PX]
    return np.clip(B.rgb("#CDB58A")[None, None] * (.94 + .06 * ((x + y) % 2) + .03 * (y % 4 == 0) + _r(176).uniform(-.03, .03, (PX, PX)))[..., None], 0, 1)


def _moonrock():
    """Paper moon: warm cream with pressed dents and fine fibres."""
    t = _mix(177, ["#F3DFA6", "#FBEBB9", "#FFF3CC"], [1, 3, 3], 2)
    for y, x, n in ((3, 4, 3), (10, 10, 4), (12, 3, 2)):
        t[y:y + n, x:x + n] *= .93
        t[y, x:x + n] *= .94
    return t


def _paperwall():
    """Wallpaper of the workshop: small eyes that look at you, very pale."""
    t = np.tile(B.rgb("#3E6E78"), (PX, PX, 1)) * (1 + _r(178).uniform(-.02, .02, (PX, PX, 1)))
    for y0, x0 in ((3, 1), (11, 9)):
        t[y0, x0 + 1:x0 + 5] = t[y0 + 3, x0 + 1:x0 + 5] = t[y0 + 1:y0 + 3, x0] = t[y0 + 1:y0 + 3, x0 + 5] = B.rgb("#5A8C93")
        t[y0 + 1:y0 + 3, x0 + 2:x0 + 4] = B.rgb("#7FB0B2")
    return t


def _cloth():
    y, x = np.mgrid[0:PX, 0:PX]
    return .95 + .05 * ((x + y) % 4 < 2) + _r(151).uniform(-.02, .02, (PX, PX))


def _knit():
    y, x = np.mgrid[0:PX, 0:PX]
    return .93 + .07 * ((y + abs(x % 4 - 2)) % 3 > 0) + _r(152).uniform(-.02, .02, (PX, PX))


def _fur():
    n = B._noise(_r(153), 1)
    return np.where(n > .74, 1.10, np.where(n > .28, 1.0, .88))


PATTERN = {"cloth": _cloth, "knit": _knit, "fur": _fur}


def world_tiles():
    loam, turf, snow = _loam(), _turf(), _mix(153, ["#DCE8FA", "#EDF4FF", "#FFFFFF"], [1, 3, 3], 2)
    gturf, gloam = _mix(143, ["#6E6E73", "#7E7E83", "#8D8D92", "#9C9CA0"], [1, 3, 3, 1]), _mix(141, ["#4E4B4F", "#5E5A5F", "#6D696E", "#7B777B"], [1, 3, 3, 1])
    add = B.add_tile
    add("loam", loam)
    add("turf_side", fringe(turf, loam, 154), block=False)
    add("turf", turf, sides=("turf", "turf_side", "loam"))
    add("frost_side", fringe(snow, loam, 155), block=False)
    add("frost", snow, sides=("frost", "frost_side", "loam"))
    add("crag", _crag())
    add("crag_moss", _crag(moss=True))
    add("timber", _boards(156, "#DDB98A"))
    add("timber_dk", _boards(157, "#6E4638"))
    add("logs_end", B.rings(158, "#E0C39A"), block=False)
    add("logs", _birch(), sides=("logs_end", "logs", "logs_end"))
    add("thatch", _thatch())
    add("tileroof", B.shingles(160, "#D8604C"))
    add("pine", B.leaves(161, np.array([B.rgb(c) for c in ("#2F8F7A", "#42AB8E", "#5FC6A2", "#8ADFBB")]), "#1C5A50"))
    add("blossom", B.leaves(162, np.array([B.rgb(c) for c in ("#EE7FA8", "#F79CBB", "#FFB9CD", "#FFDCE6")]), "#B8507A"))
    add("amberleaf", B.leaves(163, np.array([B.rgb(c) for c in ("#E08A2E", "#F2A63C", "#FFC257", "#FFDF8A")]), "#8E4A1E"))
    add("cobbleway", B.cobble(164, "#C2AFA2", "#75635F", 8))
    add("litpane", *_pane(), sides=("timber_dk", "litpane", "timber_dk"))
    add("greywall", B.bricks(165, "#8A878E", "#5F5C64", 4, 2))
    add("greypane", _pane(False, "#55525A")[0], sides=("greywall", "greypane", "greywall"))
    add("greystone", B.cobble(166, "#8F8C92", "#5B585F", 8))
    add("greyturf_side", fringe(gturf, gloam, 154), block=False)
    add("greyturf", gturf, sides=("greyturf", "greyturf_side", "greywall"))
    add("sootbrick", B.bricks(167, "#5B5266", "#352F40", 4, 2))
    add("furnace", _furnace(False)[0], sides=("sootbrick", "furnace", "sootbrick"))
    add("furnace_lit", *_furnace(True), sides=("sootbrick", "furnace_lit", "sootbrick"))
    add("glacier", _glacier())
    add("quay", B.bricks(172, "#A39CB4", "#6A6380", 4, 2))
    add("velvet", _velvet())
    add("canvas", _canvas())
    add("rawboard", _boards(173, "#B98F62", "#5A4636", 2))
    add("stageboard", B.planks(174, "#A8703F", 4))
    add("moonrock", _moonrock())
    add("paperwall", _paperwall())
    add("trail", _mix(171, ["#C9A06C", "#D8B27C", "#E5C48E", "#B58E5E"], [2, 3, 2, 1]), sides=("trail", "loam", "loam"))


STUFF = {
    "eye_dark": ("flat", "#2B2026", "soft", 0.0), "eye_warm": ("flat", "#B98563", "soft", .03), "iris_n": ("flat", "#5C4133", "soft", .02), "iris_s": ("flat", "#5A6FA6", "soft", .03), "lip_soft": ("flat", "#C77B70", "soft", 0.0),
    "spark": ("flat", "#FFFFFF", "soft", .10), "brow_n": ("flat", "#4A3240", "soft", 0.0), "brow_s": ("flat", "#8077A6", "soft", 0.0),
    "ink": ("flat", "#1A1622", "glaze", 0.0), "white": ("flat", "#FFFFFF", "soft", .14), "glint": ("flat", "#FFFFFF", "light", .8), "lip": ("flat", "#7E2F38", "soft", 0.0), "tongue": ("flat", "#F07F86", "soft", .04), "cheek": ("flat", "#F58F86", "soft", .05), "freckle": ("flat", "#C98A62", "soft", 0.0),
    # Odo
    "o_skin": ("flat", "#B87A50", "soft", .01), "o_nose": ("flat", "#9E6440", "soft", 0.0), "hood": ("knit", "#2F62D6", "soft", .02), "hood_dk": ("knit", "#2148A6", "soft", 0.0), "hood_hi": ("knit", "#4A80EE", "soft", .02), "string": ("flat", "#FFF4DC", "soft", .04), "o_leg": ("cloth", "#8E8A98", "soft", 0.0), "o_shoe": ("cloth", "#F4F0E6", "soft", .02), "o_sole": ("flat", "#FF8A3C", "soft", .02),
    "hair_ink": ("flat", "#2A2236", "soft", 0.0), "hair_hi": ("flat", "#46395A", "soft", 0.0), "belt": ("cloth", "#7A4A32", "soft", 0.0), "birchstuff": ("flat", "#E9CFA2", "soft", 0.0), "brass": ("flat", "#F6C95C", "metal", .07), "glareglass": ("flat", "#F2FBFF", "light", 1.0), "iris_o": ("flat", "#7A4A22", "soft", .05),
    # Pim
    "p_skin": ("flat", "#F6CDA6", "soft", .01), "p_nose": ("flat", "#EBB287", "soft", 0.0), "mint": ("cloth", "#5FCFAE", "soft", .02), "mint_dk": ("cloth", "#349E86", "soft", 0.0), "blouse": ("cloth", "#FFF6E4", "soft", .02), "coral": ("flat", "#FF6F7E", "soft", .02), "coral_hi": ("flat", "#FF93A0", "soft", .03), "coral_dk": ("flat", "#DE4F66", "soft", 0.0), "brow_c": ("flat", "#C2455A", "soft", 0.0),
    "stocking": ("cloth", "#FFF3E2", "soft", .02), "hero_red": ("flat", "#E8453C", "glaze", .02), "red_dk": ("flat", "#A82A30", "soft", 0.0), "starry": ("flat", "#FFD54A", "soft", .22), "iris_p": ("flat", "#2F9E72", "soft", .05),
    # Peep
    "lilac": ("fur", "#A996EE", "soft", .02), "lilac_dk": ("fur", "#7C68C8", "soft", 0.0), "lilac_hi": ("fur", "#D3C7FF", "soft", .03), "beak": ("flat", "#FF9A3C", "soft", .02), "iris_e": ("flat", "#F58A1F", "soft", .22),
    # things (names town.py uses)
    "paperlight": ("flat", "#FFC96B", "light", .85), "iron": ("flat", "#3B3546", "metal", 0.0), "post": ("cloth", "#6E4638", "soft", 0.0), "stem": ("flat", "#4B9C50", "soft", 0.0), "bud": ("flat", "#FF9DB9", "soft", .10), "bud2": ("flat", "#FFE27A", "soft", .10), "bag": ("cloth", "#8A4B36", "soft", 0.0), "bag_hi": ("cloth", "#B96A4A", "soft", 0.0), "stone_lt": ("flat", "#A9A4B8", "soft", 0.0), "plank_lt": ("cloth", "#DDB98A", "soft", 0.0),
    "raw": ("cloth", "#C79C6C", "soft", 0.0), "raw_dk": ("cloth", "#96704A", "soft", 0.0), "gold": ("flat", "#FFCB4A", "foil", .10), "curtain": ("cloth", "#B3243F", "soft", .01), "curtain_dk": ("cloth", "#7E1730", "soft", 0.0)}


def use(**more):
    if B.TILES is None:
        B.ATLAS_TILES = 16                                                # room for 256 surfaces instead of 64
    world_tiles()
    sets.use(PATTERN, {**STUFF, **more})


def paints(name, haze=True):
    p = sets.finishes(name, haze=haze)
    p["power"] = S.matter(name + "_power", power=True, noise=.02, grain=4.0, haze=haze)
    return p
