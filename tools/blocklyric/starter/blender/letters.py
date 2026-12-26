"""Words as things: half a line of the song becomes cells, every cell is a small thing of its place (jar, coal, flower, brick, bulb ...).

    P = letters.Phrase(line, a, b, rows=(3, 2, 1), width=8.0)       words a..b of the line (from 1), rows = words per row, each row as wide as `width`
    P.place(at, right, up)                                          middle of the block and its directions -> P.c (n, 3) places, P.size (n,)
    P.crowd(name, model("jar"), material, out=t)                  the cells pop up on the sung word and go at `out`
    P.check(name, ob=None)                                          entry for the word check (needed when the cells are drawn some other way)
    tall=1.35                                                         cells higher than wide (long words); P.tall, crowd() stretches the model
    ws=[{"w": "NAME", "t0": 34.2, "t1": 35.0}, ...]                   own words instead of words of the song (our name at the end)
"""
import math

import numpy as np

import blocks as B
import sets as T
import stage as S
import timing
import words


class Phrase:
    def __init__(self, line, a, b, rows, width, most=1e9, least=0.0, gap=2.0, lead=.13, grow=.20, seed=0, space=3, align=0.0, early=None, ws=None, tall=1.0):
        self.ws = ws or timing.slot(line - 1)["words"][a - 1:b]
        assert sum(rows) == len(self.ws), (line, rows, len(self.ws))
        r = np.random.default_rng(seed + 10 * line + a)
        k, y, cells = 0, 0.0, []
        for n in rows:
            R = [words.raster(w["w"]) for w in self.ws[k:k + n]]
            w = sum(q.shape[1] for q in R) + space * (n - 1)
            c = float(np.clip(width / w, least, most))
            x = -w * c / 2 + align * (width - w * c) / 2
            for j, q in enumerate(R):
                v, u = np.nonzero(q)
                m = self.ws[k + j]
                f = u / max(q.shape[1] - 1, 1)
                birth = m["t0"] - (early or {}).get(a + k + j, lead) + f * min(grow, .8 * (m["t1"] - m["t0"])) + r.uniform(0, .03, len(u))
                cells.append(np.stack([x + (u + .5) * c, y - (v + .5) * c * tall, np.full(len(u), c), np.full(len(u), k + j), birth, f, v, u + x / c], 1))
                x += (q.shape[1] + space) * c
            y -= (7 + gap) * c * tall
            k += n
        q = np.concatenate(cells)
        self.high, self.tall = -(y + gap * c * tall), tall
        self.x, self.y, self.size, self.who, self.birth, self.f, self.row, self.col = q.T
        self.y = self.y + self.high / 2
        self.who = self.who.astype(int)
        self.n, self.width, self.r = len(q), width, r
        self.ph = r.uniform(0, 2 * math.pi, self.n)
        self.out, self.gone = self.ws[-1]["t1"] + .15, (.22, .12)                       # gone = how long one cell takes to go, how far they are apart
        self.t0, self.t1 = self.birth.min(), self.ws[-1]["t1"]

    def place(self, at, right=(1, 0, 0), up=(0, 0, 1)):
        self.r3, self.u3 = S.unit(right), S.unit(up)
        self.n3 = np.cross(self.r3, self.u3)                                            # points at the reader
        self.c = np.asarray(at, float) + self.x[:, None] * self.r3 + self.y[:, None] * self.u3
        self.axes = np.stack([self.r3, -self.n3, self.u3])                              # model front -y looks at the reader, z up
        return self

    def check(self, name, ob=None, centres=None, up=None, out=None):
        words.LINES.append({"name": name, "ob": ob or T.empty(name + "_words"), "words": self.ws, "centres": self.c if centres is None else centres, "word": self.who, "cell": self.size[:, None], "birth0": self.birth, "out": self.out if out is None else out, "up": self.u3 if up is None else up})
        return self

    def grown(self, t, late=0.0, long=.18, over=2.2):
        """0..1 with a small overshoot from the sung moment on."""
        return S.pop((t - self.birth - late) / long, over) * (t > self.birth + late)

    def flash(self, t, decay=5.0):
        return np.exp(-decay * np.maximum(t - self.birth, 0)) * (t > self.birth)

    def fade(self, t, out, long=.22, spread=.12):
        return 1 - S.ease(t - out - self.f * spread, 0, long)

    def crowd(self, name, model, material, out=None, tint=None, move=None, light=(.55, 1.2), span=None, size=.98, shadow=False, check=True):
        """move(t) -> dict(at=(n, 3) shift, size=(n,), axes=(n, 3, 3), power=(n,)) on top of popping up."""
        self.out = self.out if out is None else out

        def pose(t):
            m = move(t) if move else {}
            k = self.grown(t) * self.fade(t, self.out, *self.gone) * m.get("size", 1.0)
            s = self.size * size * k
            return {"at": self.c + m.get("at", 0.0), "size": s if self.tall == 1 else np.stack([s, s, s * self.tall], 1), "axes": np.broadcast_to(m.get("axes", self.axes), (self.n, 3, 3)), "power": (light[0] + light[1] * self.flash(t)) * m.get("power", 1.0)}
        q = S.Crowd(name, model, self.n, pose, material, tint=tint, span=span or (self.t0 - .1, self.out + .6), shadow=shadow)
        if check:
            self.check(name)
        return q


# --- the small models: one cell is 1 x 1, the front looks towards -y -------------------------------------------------------
def _b(*rows):
    """(x0, x1, y0, y1, z0, z1, colour, light) -> arrays"""
    lo, hi = np.array([[r[0], r[2], r[4]] for r in rows], float), np.array([[r[1], r[3], r[5]] for r in rows], float)
    return T.boxes(lo, hi, "flat", np.array([B.rgb(r[6]) for r in rows]), np.array([r[7] if len(r) > 7 else 0.0 for r in rows]))


KIND = {
    "jar": [(-.40, .40, -.30, .30, -.46, .26, "#FFE08A", .95), (-.44, .44, -.34, .34, .26, .46, "#C46A3A", .25), (-.40, -.28, -.33, -.30, -.40, .20, "#FFFFFF", 1.0)],                       # 1 a glass jar with a light in it
    "ember": [(-.47, .47, -.40, .30, -.47, .47, "#FFFFFF", .55), (-.30, .30, -.50, -.40, -.30, .30, "#FFE9A8", 1.0)],                                                          # 2 glowing coal (tint it)
    "bloom": [(-.50, .50, -.16, .16, -.20, .20, "#FFFFFF", .20), (-.20, .20, -.16, .16, -.50, .50, "#FFFFFF", .20), (-.17, .17, -.26, -.14, -.17, .17, "#FFD54A", .5)],          # 3 a flower (tint it)
    "horn": [(-.48, .48, -.60, .60, -.48, .48, "#FFFFFF", .34), (-.32, .32, -.68, -.60, -.32, .32, "#FFFFFF", .62)],                                                           # 4 thick cushion of sound (tint it)
    "tile": [(-.48, .48, -.08, .08, -.48, .48, "#FFFFFF", .30), (-.38, .38, -.12, -.08, -.38, .38, "#FFFFFF", .42)],                                                           # 5 painted wooden tile
    "stone": [(-.49, .49, -.50, .50, -.49, .49, "#FFFFFF", .26), (-.36, .36, -.56, -.50, -.36, .36, "#FFFFFF", .40)],                                                          # 6 light brick in a wall
    "chalk": [(-.43, .43, -.05, .05, -.43, .43, "#FFFFFF", .75)],                                                                                                                # 7 chalk stroke
    "bulb": [(-.30, .30, -.42, .10, -.30, .30, "#FFF1C4", 1.0), (-.46, .46, -.10, .16, -.46, .46, "#B98A3A", .18)],                                                             # 8 light bulb in a brass socket
    "plank": [(-.49, .49, -.18, .18, -.49, .49, "#FFFFFF", .16), (-.49, .49, -.21, -.18, -.06, .06, "#FFFFFF", .06)],                                                           # 9 piece of a board (tint it)
    "prop": [(-.49, .49, -.10, .10, -.49, .49, "#FFFFFF", .30), (-.34, .34, -.14, -.10, -.34, .34, "#FFFFFF", .46)],                                                           # 10 painted plywood
    "stencil": [(-.47, .47, -.05, .05, -.47, .47, "#2A2140", .02)],                                                                                                              # 11 dark stencil paint on raw canvas
    "spot": [(-.34, .34, -.36, .10, -.34, .34, "#FFF3D0", 1.0), (-.46, .46, -.22, .30, -.46, .46, "#2E2A3C", .02), (-.20, .20, -.42, -.36, -.20, .20, "#FFFFFF", 1.0)],        # 12 stage lamp
}


def model(kind):
    return _b(*KIND[kind])
