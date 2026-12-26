"""The channel's logo on every picture of a finished film, so that a copy always shows whose film it is.

film.json   "mark": {"folder": "mark",             mark_light.png and mark_dark.png in the project (3 x, clear background)
                     "strength": 0.84,             how solid it is
                     "way": [[frame, x, y, size], ...]}  top left corner of the logo in a 1080 x 1920 picture and its size
                                                                 (1 if left out); between two places it glides. [frame, x, y, size, "fade"]:
                                                                 it does not glide there, it fades over from the place before (put these where the
                                                                 picture changes anyway; both together always give one whole logo)
It takes its dark version where the picture behind it is bright, dims a little when the picture goes black, and is never quite still, so
blurring or cutting out one fixed box does not remove it. Put it where the words leave room, but inside the picture: cutting it off must
cut the words too.
check:  BLOCKLYRIC_PROJECT=<film> python mark.py                         does it ever stand on a word, and can it be seen in every frame
look:   BLOCKLYRIC_PROJECT=<film> python mark.py sheet <out.jpg> <a:b:step>  pictures with the logo on them, before the film is joined (does it cover a face?)"""
import json
import math
import os
import sys

import cv2
import numpy as np

EDGE = (30, 26, 410, 92)                                                       # the logo inside its own picture (1 x): left, top, width, height


def swell(x, a, b):
    x = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return x * x * x * (x * (6 * x - 15) + 10)


def calm(v, s):
    k = np.exp(-.5 * (np.arange(-int(4 * s), int(4 * s) + 1) / s) ** 2)
    n = len(k) // 2
    return np.convolve(np.concatenate([v[-n:], v, v[:n]]), k / k.sum(), "valid")   # the film loops, so its end is next to its start


class Mark:
    def __init__(self, project, c, look, frames, width):
        """look(f): a small picture of film frame f. width: of the film that is made."""
        self.k, self.n, self.strength = width / 1080, frames, c.get("strength", .84)
        way = sorted(c["way"], key=lambda w: w[0])
        self.way = [[*w[:4], 1.0][:4] for w in way]
        self.fade = [(a[0], b[0], a[1:], b[1:]) for a, b, w in zip(self.way, self.way[1:], way[1:]) if len(w) > 4]
        self.art = []
        for name in ("light", "dark"):
            im = cv2.imread(os.path.join(project, c["folder"], f"mark_{name}.png"), -1).astype(np.float32)
            im[..., :3] *= im[..., 3:] / 255
            self.art.append(cv2.GaussianBlur(im, (0, 0), .36 * 3 / self.k))
        near, all_ = np.zeros(frames), np.zeros(frames)
        for f in range(frames):
            im = look(f)
            s = im.shape[1] / 1080
            x, y, z = self.at(f)
            near[f] = (im[int(y * s):int((y + EDGE[3] * z) * s) + 1, max(int(x * s), 0):int((x + EDGE[2] * z) * s) + 1] @ (.114, .587, .299)).mean()  # as the eye sees it: crimson is dark
            all_[f] = im.mean()
        self.near = calm(near, 1.6)
        # light or dark, never long in between: it turns dark above 160, light again below 136, within about five frames
        turn, on = np.zeros(frames), self.near[-1] > 145
        for f in list(range(frames)) * 2:                                      # twice round, so that the loop closes
            on = self.near[f] > (136 if on else 160)
            turn[f] = on
        self.dark = calm(turn, 1.3)
        self.power = self.strength * (.5 + .5 * swell(calm(all_, 1.2), 3, 28))

    def at(self, f):
        """Top left corner and size of the logo in frame f (while it fades: of the stronger one)."""
        w = self.way
        for a, b, p, q in self.fade:
            if a < f < b:
                return self.float(f, *(p if 2 * f < a + b else q))
        x, y, z = w[0][1:] if f <= w[0][0] else w[-1][1:]
        for (a, x0, y0, z0), (b, x1, y1, z1) in zip(w, w[1:]):
            if a <= f <= b:
                q = float(swell(f, a, b)) if b > a else 1.0
                x, y, z = x0 + (x1 - x0) * q, y0 + (y1 - y0) * q, z0 + (z1 - z0) * q
        return self.float(f, x, y, z)

    def float(self, f, x, y, z):
        r = 2 * math.pi * f / self.n
        return x + 7 * math.sin(5 * r), y + 5 * math.sin(7 * r + 1), z

    def spots(self, f):
        """[(place, strength, how dark)]: one, or two while it fades over."""
        for a, b, p, q in self.fade:
            if a < f < b:
                k = float(swell(f, a, b))
                return [(self.float(f, *p), 1 - k, float(self.dark[max(a - 2, 0)])), (self.float(f, *q), k, float(self.dark[min(b + 2, self.n - 1)]))]
        return [(self.at(f), 1.0, float(self.dark[f]))]

    def art_at(self, f, spot=None):
        """(left, top, piece): the logo of frame f as a piece of the picture, colour times cover."""
        place, weight, d = spot or max(self.spots(f), key=lambda q: q[1])
        x, y, z = (v * self.k for v in place)
        x, y = x - EDGE[0] * z, y - EDGE[1] * z
        x0, y0 = math.floor(x), math.floor(y)
        size = (math.ceil(470 * z) + 2, math.ceil(150 * z) + 2)
        z /= 3
        m = np.float32([[z, 0, x - x0], [0, z, y - y0]])
        a, b = (cv2.warpAffine(p, m, size, flags=cv2.INTER_LINEAR) for p in self.art)
        return x0, y0, (a * (1 - d) + b * d) * float(self.power[f]) * weight

    def put(self, f, im):
        h, w = im.shape[:2]
        out = im.copy()
        for spot in self.spots(f):
            x0, y0, p = self.art_at(f, spot)
            l, t, r, b = max(x0, 0), max(y0, 0), min(x0 + p.shape[1], w), min(y0 + p.shape[0], h)
            p = p[t - y0:b - y0, l - x0:r - x0]
            out[t:b, l:r] = np.clip(out[t:b, l:r] * (1 - p[..., 3:] / 255) + p[..., :3] + .5, 0, 255).astype(np.uint8)
        return out


def small(film, draft):
    """look() for Mark: the frames of a film as film.py joins them, an eighth of the size."""
    last = [np.zeros((240, 135, 3), np.float32)]

    def look(f):
        parts = [(cv2.imread(p, cv2.IMREAD_REDUCED_COLOR_8), k) for p, k in film.picture(f, draft) if os.path.exists(p)]
        if parts:                                                              # a frame that is not rendered yet: the one before it
            last[0] = sum(im.astype(np.float32) * k for im, k in parts) / sum(k for _, k in parts)
        return last[0]
    return look


def check(film):
    c, n = film.CONFIG["mark"], film.LAST + 1
    m = Mark(film.PROJECT, c, small(film, False), n, 1080)
    hits, tight = {}, 9e9
    for p in film.RANGE:
        for i, w in enumerate(json.load(open(film.word_file(p)))):
            for f, b in enumerate(w["box"], w["first"]):
                if not 0 <= f < n or None in b[:4] or p not in [os.path.basename(os.path.dirname(q)) for q, _ in film.picture(f, False)]:
                    continue
                gap = min(max(b[0] - x - EDGE[2] * z, x - b[1], b[2] - y - EDGE[3] * z, y - b[3]) for (x, y, z), k, _ in m.spots(f) if k > .08)
                if gap < 0:
                    hits.setdefault((p, w["line"], i + 1), []).append(f)
                else:
                    tight = min(tight, gap)
    for (p, l, i), f in hits.items():
        print(f"scene {p}, {l}, word {i}: the logo touches it in frames {f[0]}-{f[-1]} ({len(f)} frames)")
    print("the logo never touches a word" if not hits else f"{len(hits)} words are touched", f"(smallest distance elsewhere {tight:.0f} px)")
    seen = []
    for f in range(0, n, 3):
        im = cv2.imread(film.picture(f, False)[-1][0]) if os.path.exists(film.picture(f, False)[-1][0]) else None
        if im is None:
            seen.append(99)
            continue
        im = im.astype(np.float32)
        x0, y0, a = m.art_at(f)
        q = im[max(y0, 0):y0 + a.shape[0], max(x0, 0):x0 + a.shape[1]]
        a = a[:q.shape[0], -q.shape[1]:] if x0 < 0 else a[:q.shape[0], :q.shape[1]]
        ink = a[..., 3] > .9 * a[..., 3].max()
        seen.append(np.abs((a[..., :3] - q * a[..., 3:] / 255)[ink].mean(1)).mean())
    seen = np.array(seen)
    print(f"how much the logo changes the picture under it: middle {np.median(seen):.0f}, least {seen.min():.0f} of 255 (frame {3 * seen.argmin()}); under 40 in {int((seen < 40).sum())} of {len(seen)} looks")
    print("dark version in frames:", [int(f) for f in np.flatnonzero(np.diff((m.dark > .5).astype(int)))])


def sheet(film, out, span, wide=230, columns=10):
    """A sheet of small pictures with the logo as it will stand on them."""
    n = film.LAST + 1
    m = Mark(film.PROJECT, film.CONFIG["mark"], small(film, False), n, wide)
    tiles = []
    for f in range(*(int(v) for v in span.split(":"))):
        parts = [(cv2.imread(p), k) for p, k in film.picture(f, False) if os.path.exists(p)]
        if not parts:
            continue
        im = sum(i.astype(np.float32) * k for i, k in parts) / sum(k for _, k in parts)
        im = m.put(f, cv2.resize(im, (wide, wide * 16 // 9), interpolation=cv2.INTER_AREA).clip(0, 255).astype(np.uint8))
        cv2.putText(im, f"{f}", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, .45, (0, 255, 255), 1, cv2.LINE_AA)
        tiles.append(im)
    tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % columns)
    cv2.imwrite(out, np.vstack([np.hstack(tiles[i:i + columns]) for i in range(0, len(tiles), columns)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(out, len(tiles), "pictures")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import film
    sheet(film, *sys.argv[2:4]) if sys.argv[1:2] == ["sheet"] else check(film)
