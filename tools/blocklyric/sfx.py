"""Sound effects of the flight: every word pops, every place has its own air, every big move is heard.

All synthesised here (sines, noise, filters), nothing sampled. Pitched sounds use the notes of the chord
that music.py plays at that moment, so the effects belong to the music.

    .venv/bin/python -I tools/blocklyric/sfx.py [--stems FOLDER]       -> projects/block-lyric/audio/sfx.wav

sfx.wav has the level it needs next to backing.wav. For a song in another key, mix.py calls render(key=...).
A project with its own sound.py (see music.py) makes its effects there.
"""
import os
import re
import sys
import time

import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import music as M                                                                      # noqa: E402
import timing                                                                          # noqa: E402
from music import N, SR, Track, curve, db, eq, hz, loud, modes, noise, rise, spread_pan  # noqa: E402
from timing import bar                                                                 # noqa: E402

STEP = bar(1) / 16

# === the table: shift things here ======================================================================
# from bar, place, sound of the word blocks, their loudness (LUFS; the music is at -16), room and hall
PLACES = [
    (0, "harbour", "stone", -30.0, .10, .30),
    (2, "hall", "wood", -30.0, .40, .06),
    (4, "cup", "cream", -31.0, .22, .04),
    (6, "road", "tyre", -29.0, .12, .10),
    (8, "rain", "neon", -31.0, .25, .16),
    (10, "ice", "ice", -32.5, .05, .55),
    (11, "thaw", "bud", -31.0, .20, .25),
    (12, "chest", "bulb", -29.5, .30, .15),
    (14, "roofs", "paper", -28.0, .12, .28),
]


def leave(line, hold, tail, lo, hi):
    """The camera leaves a line `hold` s after its last word starts and `tail` s after it ends, inside limits.
    Same rule as moments() in blender/place_a.py, so the sound follows the picture when the words change."""
    def rule(L):
        ws = [x["words"][-1] for x in L[line]]
        return float(np.clip(max([max(w["t0"] + hold, w["t1"] + tail) for w in ws] or [lo]), lo, hi))
    return rule


def sung(line, after, lo, hi):
    """`after` s after the last word of a line has been sung, inside limits (blender/kit_c.py, Beats)."""
    return lambda L: float(np.clip(max([x["words"][-1]["t1"] for x in L[line]] or [bar(line) + 1.9]) + after, lo, hi))


# film seconds. A rule follows the words; write a plain number instead to pin a move by hand.
MOVES = {
    "letters": lambda L: leave(0, .68, .10, 2.65, 3.30)(L) + .38,                       # through the giant letters
    "bridge": lambda L: leave(0, .68, .10, 2.65, 3.30)(L) + .80,                        # under the arch
    "window": lambda L: leave(1, .82, .10, 6.05, 6.92)(L) + .58,                        # in at the window
    "sweep": 7.00, "sweep_end": 10.70, "sweep_speed": 7.0,                              # Tock's broom: sin(speed * t)
    "table": lambda L: leave(3, .80, .40, 13.0, 13.95)(L) + .80,                        # up to the huge table
    "rim": lambda L: leave(4, .76, .30, 16.6, 17.55)(L) + .65,                          # over the rim of the cup
    "fall": lambda L: leave(5, .66, .40, 20.0, 20.82)(L),                               # the camera starts to sink
    "coffee": 21.16,                                                                    # the surface closes over us
    "lamps": 21.30,                                                                     # headlamps on, engine heard
    "tunnel": 28.05, "tunnel_end": 28.92,
    "umbrella": lambda L: max(sung(8, .48, bar(8) + 1.95, bar(9) - .28)(L) + 1.15, bar(9) + .05),
    "ring": lambda L: float(np.clip(sung(9, .50, bar(9) + 2.20, bar(10) - .36)(L) + .06, bar(10) - .78, bar(10) - .30)),
    "ring_time": 1.25,                                                                  # block wave: rain becomes snow
    "thaw": lambda L: float(np.clip(sung(10, .50, bar(10) + 2.30, bar(11) - .12)(L) - .12, bar(11) - 1.0, bar(11) - .28)),
    "thaw_time": 2.5,
    "warm": bar(11),                                                                    # the bloom opens with the music
    "rise": bar(11.5),                                                                  # air that lifts us to the reveal
    "reveal": bar(12),
    "lanterns": bar(13.4), "lanterns_end": bar(16.15),
    "settle": bar(16),
    "title": bar(16) + .10,                                                             # closing words, as in place_d.py
}
# loudness of each sound while it is heard (LUFS, before its share of reverb)
LEVELS = {
    "letters": -25.0, "bridge": -28.5, "window": -28.0, "broom": -35.0, "table": -33.5, "rim": -34.0, "fall": -32.0, "coffee": -27.5, "lamps": -36.0,
    "car": -34.5, "tunnel": -29.0, "rings": -34.0, "exit": -30.0, "rain": -33.0, "umbrella": -34.0, "ring": -32.5, "wind": -37.0, "thaw": -33.0, "circle": -34.5, "rise": -31.0,
    "reveal": -30.0, "ember": -42.0, "lanterns": -35.0, "settle": -32.0, "water": -39.0, "outside": -43.0, "hearth": -41.0, "steam": -46.0, "night": -43.0,
}
LOW = {"coffee": 42, "tunnel": 42, "reveal": 42, "letters": 48, "thaw": 90, "fall": 70, "car": 75}      # high-pass per sound, others 110 Hz
FIRST_WORD_STANDS = True                                                                # it is already there on frame 1


def moments(data):
    L = [timing.in_window(i, i + 1, data) for i in range(timing.FILM["bars"])]
    return {**{k: float(v(L)) if callable(v) else float(v) for k, v in MOVES.items()}, **tunnel_times(data)}


def tunnel_times(data):
    """The car speeds up (go), the rings of lamps in the tunnel go on (rings_on) and fly past us (rings_by).
    Read from the plan the picture is made with, so both always agree."""
    path = os.path.join(timing.PROJECT, "blender")
    if path not in sys.path:
        sys.path.append(path)
    import kit_b
    import tube
    p = kit_b.plan(data)
    y = p["end"] + np.arange(tube.FIRST, kit_b.P0 - p["end"] + .5, -tube.STEP)[::-1]
    f = np.arange(800, 900, .25)
    return {"go": (p["dive"] - 6) / 30, "rings_on": [float(p["when"](q)) - .05 for q in y], "rings_by": [float(np.interp(q, p["s_cam"](f), f)) / 30 for q in y]}


# --- notes that fit --------------------------------------------------------------------------------------
class Notes:
    """Which notes fit at time t: the chord of our own music, or five safe notes of a song's key."""

    def __init__(self, key=None):
        self.five = None
        if key:
            root, minor = re.match(r"\s*([A-Ga-g][#b]?)\s*(m\b|min|minor)?", key).groups()
            tonic = M.midi(root[0].upper() + root[1:] + "4") % 12
            self.five = sorted((tonic + i) % 12 for i in ((0, 3, 5, 7, 10) if minor else (0, 2, 4, 7, 9)))
            self.tonic = tonic

    def pcs(self, t):
        return self.five or M.chord_at(t / bar(1))[1]

    def ladder(self, t, lo, hi):
        pcs = self.pcs(t)
        return [m for m in range(lo, hi + 1) if m % 12 in pcs]

    def bass(self, t, lo=36):
        """Root of the moment in the octave above lo."""
        pc = self.tonic if self.five else M.chord_at(t / bar(1))[2] % 12
        return lo + (pc - lo) % 12


def beat(t):
    """The step of our music's swung 16ths nearest to t, or the 32nd between two of them if that is clearly nearer.
    It is at most about 65 ms away: too little to see, but it puts the ticks into the groove."""
    step = np.array([M.at(b, k) for b in range(-1, 18) for k in range(16)])
    half = (step[1:] + step[:-1]) / 2
    a, b = step[np.argmin(np.abs(step - t))], half[np.argmin(np.abs(half - t))]
    return float(a if abs(a - t) < abs(b - t) + .025 else b)


# --- one block lands: a dozen kinds of tiny knock --------------------------------------------------------
def pop(style, m, v, rng, last=False):
    f, n = hz(m + rng.normal(0, .05)), int((.75 if style == "ice" else .42) * SR)
    t = np.arange(n) / SR
    hiss = lambda tau, lo, hi: eq(rng.normal(size=n), ("hp", lo), ("lp", hi)) * np.exp(-t / tau)
    ring = 1.7 if last else 1.0
    if style == "stone":                                                                # pebble and lamp glass
        y = modes(f * np.array([1, 2.71, 5.15]), [.8, .30, .12], 1 / (np.array([.085, .045, .02]) * ring), n)
        y += modes([430, 790, 1460], [.5, .45, .3], [150, 170, 220], n) * .8 + hiss(.0022, 1500, 6500) * .35
    elif style == "wood":
        y = modes(f * np.array([1, 2.76, 5.4]), [1, .34, .12], 1 / (np.array([.050, .020, .010]) * ring), n) + hiss(.0018, 600, 4500) * .30
        y += modes([255, 410], [.25, .2], [70, 90], n)
    elif style == "cream":                                                              # a drop: the pitch jumps up as it closes
        g = f * (.70 + .30 * (1 - np.exp(-t / .016)))
        p = 2 * np.pi * np.cumsum(g) / SR
        y = (np.sin(p) + .12 * np.sin(2 * p)) * np.exp(-t / (.052 * ring)) * rise(n, .003) + hiss(.007, 250, 1400) * .10
    elif style == "tyre":                                                               # soft thump, and a glint of road paint
        g = hz(m - 24) * (1 + .30 * np.exp(-t / .012))
        y = np.sin(2 * np.pi * np.cumsum(g) / SR) * np.exp(-t / .050) * 1.1 + hiss(.013, 280, 1300) * .55
        y += modes(f * np.array([1, 2.32]), [.34, .08], 1 / (np.array([.075, .03]) * ring), n)
    elif style == "neon":                                                               # starter tick on thin glass
        y = modes(f * np.array([1, 2.02, 3.9]), [.75, .22, .10], 1 / (np.array([.070, .035, .015]) * ring), n)
        y += modes([3150, 4720, 7100], [.24, .18, .10], [330, 380, 450], n) + hiss(.0012, 2500, 9000) * .30
    elif style == "ice":
        y = modes(f * np.array([1, 1.003, 2.93, 4.21, 5.43]), [.7, .4, .20, .09, .05], 1 / (np.array([.30, .36, .16, .08, .05]) * ring), n)
    elif style == "bud":                                                                # small and round, like a seed box
        y = modes(f * np.array([1, 2.01, 3.9]), [1, .14, .07], 1 / (np.array([.105, .05, .015]) * ring), n) * rise(n, .0022) + hiss(.012, 1800, 6000) * .06
    elif style == "bulb":                                                               # thin warm glass, a copper contact
        y = modes(f * np.array([1, 1.004, 2.32, 4.25]), [.7, .4, .15, .06], 1 / (np.array([.15, .19, .06, .03]) * ring), n) * rise(n, .0016)
        y += modes([238, 545], [.30, .16], [85, 120], n)
    else:                                                                               # paper: two quick flaps and a soft tone
        flap = np.exp(-((t - .004) / .0035) ** 2) + .7 * np.exp(-((t - .026) / .006) ** 2) + .35 * np.exp(-((t - .052) / .008) ** 2)
        y = eq(rng.normal(size=n), ("hp", 750), ("lp", 4200)) * flap * .75
        y += modes(f * np.array([1, 2.0, 3.01]), [.8, .13, .05], 1 / (np.array([.12, .06, .03]) * ring), n) * rise(n, .003)
    y *= np.minimum(1, (n - np.arange(n)) / 480)
    return y * rise(n, .0006) * v


RANGE = {"stone": (79, 95), "wood": (74, 91), "cream": (67, 84), "tyre": (76, 91), "neon": (79, 95), "ice": (86, 102), "bud": (74, 91), "bulb": (76, 93), "paper": (71, 89)}


def buzz(t0, dur, notes, rng):
    """A neon tube wakes up: hum on the chord's root, two flickers, then it stays on for a moment."""
    n = int((dur + .30) * SR)
    t = np.arange(n) / SR
    f = hz(notes.bass(t0, 43))
    y = sum(np.sin(2 * np.pi * f * k * t + k * k) / k ** .55 * np.exp(-((np.log2(f * k / 1500) / 1.3) ** 2)) for k in range(2, 42))
    on = np.interp(t, [0, .01, .035, .05, .075, .085, .11, dur, dur + .28], [0, 1, .8, .12, .15, 1, .55, .42, 0])
    return y * on * (1 + .12 * np.sin(2 * np.pi * 27 * t))


def words(data, mv, notes, rng):
    """Every word: a run of 4 to 7 ticks while its cells appear (they start 50 ms before the word is sung, as in
    words.line_arrays). The first tick is a grace note, the second falls on the word itself, the last one rings."""
    out = {p[1]: Track() for p in PLACES}
    where = lambda t: [p for p in PLACES if bar(p[0]) <= t + .2][-1] if t + .2 >= 0 else PLACES[0]
    lines = [(where(l["t0"])[1], l["words"]) for l in data["lines"]]
    big, small = timing.title()
    step = min(.56, 1.72 / max(1, len(big.split())))
    lines.append((PLACES[-1][1], [{"w": w, "t0": mv["title"] + i * step, "t1": mv["title"] + (i + 1) * step} for i, w in enumerate(big.split())]))
    lines.append((PLACES[-1][1], [{"w": "".join(small.split()), "t0": mv["title"] + len(big.split()) * step - .35, "t1": mv["title"] + len(big.split()) * step - .05}]))
    count = ticks = 0
    for li, (place, ws) in enumerate(lines):
        style = next(p[2] for p in PLACES if p[1] == place)
        lo, hi = RANGE[style]
        for i, w in enumerate(ws):
            t0, letters = w["t0"], len(re.sub(r"\W", "", w["w"]))
            if t0 > timing.FILM["length"] - .3 or not letters:
                continue
            dur = min(.30, max(.12, .8 * (w["t1"] - w["t0"])))
            room = (ws[i + 1]["t0"] - w["t0"]) if i + 1 < len(ws) else 1.0
            k = int(np.clip(round(2.4 + .55 * letters), 4, 7 if room > .30 else 5))
            v = (1.0 if i == 0 else .82) * (1.0 if room > .25 else .8)
            if FIRST_WORD_STANDS and li == 0 and i == 0:                                # already lit: only a soft shimmer
                k, dur, v, t0 = 4, .30, .55, .12
            t0 = t0 if notes.five else beat(t0)                                         # in a song the words lead, not our beat
            gap = STEP / 4 if dur > .2 else STEP / 6                                    # 64ths, or triplets of them for short words
            stair = notes.ladder(max(t0, 0), lo, hi)
            a = int((i * 2 + li) % max(1, len(stair) - k + 1))
            order = list(range(a, a + k)) if i < len(ws) - 1 or k < 5 else list(range(a, a + k - 1)) + [a + k - 3]
            side = (i / max(1, len(ws) - 1) * 2 - 1) * .38 if len(ws) > 1 else 0
            for j, q in enumerate(order):
                end = j == k - 1
                x = v * (.50 if j == 0 else .86 if j == 1 else 1.0 if end else .56) * (1 + rng.normal(0, .08))
                at = t0 + gap * (j - 1) + float(np.clip(rng.normal(0, .003), -.006, .006))
                out[place].put(max(at, .002), pop(style, stair[min(q, len(stair) - 1)], x, rng, end), pan=side + .16 * (j / (k - 1) - .5))
            if style == "neon":
                out[place].put(t0 - gap, buzz(t0, dur, notes, rng) * .040 * v, pan=side)
            count, ticks = count + 1, ticks + k
    return out, f"{count} word runs, {ticks} ticks"


# --- moves -----------------------------------------------------------------------------------------------
def whoosh(before, after, f, seed, octaves=1.1, tail=.22, pan=(0, 0), width=.9, power=2.4):
    """Air that rushes past: louder and brighter up to the pass (at `before` s), then it falls away.
    f = colour in Hz at the start, at the pass, at the end."""
    n = int((before + after) * SR)

    def shape(fr, t):
        c = np.exp(np.interp(t[0], [0, before, before + after], np.log(f)))[None]
        return np.exp(-.5 * (np.log2(fr / c) / octaves) ** 2)

    y = noise(n, shape, seed, width)
    t = np.arange(n) / SR
    env = np.where(t < before, (t / before) ** power, np.exp(-np.maximum(t - before, 0) / tail)) * np.clip((before + after - t) / .12, 0, 1)
    k = int(.012 * SR)
    env = np.convolve(np.pad(env, k, mode="edge"), np.hanning(2 * k + 1) / k, "valid")
    p = np.interp(t, [0, before, before + after], [pan[0], (pan[0] + pan[1]) / 2, pan[1]])
    return y * env[:, None] * spread_pan(p).T


def bubble(f, v, rng, tau=.05, up=.45):
    n = int(6 * tau * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * np.cumsum(f * (1 + up * (1 - np.exp(-t / (tau * .5))))) / SR) * np.exp(-t / tau) * rise(n, .002) * v


def tone(ms, seconds, attack, rng, bright=.15):
    """Soft cluster of pure tones that opens and dies away."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    y = np.zeros((n, 2))
    for i, m in enumerate(ms):
        for c in (-.04, .05):
            p = 2 * np.pi * hz(m + c) * t + rng.uniform(0, 6)
            y += ((np.sin(p) + bright * np.sin(2 * p)) * (1 + .15 * np.sin(2 * np.pi * rng.uniform(.5, 1.4) * t + rng.uniform(0, 6))))[:, None] * spread_pan(rng.uniform(-.6, .6))
    return y * (np.sin(np.pi / 2 * np.clip(t / attack, 0, 1)) ** 2 * np.exp(-np.maximum(t - attack, 0) / (seconds / 5)) * np.clip((seconds - t) / .2, 0, 1))[:, None]


def moves(mv, notes, rng):
    """name -> (track, send to the near room, send to the far hall)"""
    out = {}

    def new(name, near=.1, far=.2):
        out[name] = (Track(), near, far)
        return out[name][0]

    # harbour: through the letters, under the bridge, in at the window
    t = mv["letters"]
    tr = new("letters", .05, .25)
    tr.put(t - .60, whoosh(.60, .75, (240, 1350, 380), 11, 1.15, .20))
    tr.put(t - .30, whoosh(.32, .50, (70, 120, 70), 12, .7, .17, width=.2) * 1.5)
    for i in range(8):                                                                  # the letter blocks go by, left and right
        side = (-1) ** i
        tr.put(t - .15 + i * .038, whoosh(.045, .10, (700, 2300 - 120 * i, 900), 20 + i, .8, .028, (side * .5, side * .95), .2, 1.4) * .75)
    t = mv["bridge"]
    y = whoosh(.36, .55, (170, 480, 190), 31, .95, .13)
    back = np.roll(y, int(.011 * SR), axis=0)
    back[:int(.011 * SR)] = 0
    new("bridge", .55, .20).put(t - .36, y + .55 * back)
    t = mv["window"]
    new("window", .35, .10).put(t - .75, whoosh(.75, .45, (260, 1500, 480), 41, 1.05, .10)).put(t + .02, M.wood(62, .16, rng), pan=-.4).put(t + .10, M.wood(57, .12, rng), pan=.4)

    # hall: the broom follows Tock's arm
    a, z, w = mv["sweep"], mv["sweep_end"], mv["sweep_speed"]
    a = max(a, mv["window"] - .15)
    n = int((z - a) * SR)
    t = np.arange(n) / SR + a
    arm = np.cos(w * t)                                                                 # speed of the broom head; its sign is the direction
    y = noise(n, lambda f, s: np.exp(-.5 * (np.log2(f / 2700) / .95) ** 2) + .5 * np.exp(-.5 * (np.log2(f / 520) / .6) ** 2), 51, .5, 512)
    grain = .55 + .45 * np.clip(eq(rng.normal(size=n), ("lp", 85)) * 9, -1, 1)
    go = np.clip((z - t) / .45, 0, 1) * np.clip((t - a) / .15, 0, 1)
    env = np.abs(arm) ** 1.7 * np.where(arm > 0, 1, .62) * grain * go
    new("broom", .40, .05).put(a, y * env[:, None] * spread_pan(.42 * np.sin(w * t)).T)

    # cup: up to the table, over the rim, down into the coffee
    t = mv["table"]
    tr = new("table", .25, .08).put(t - .55, whoosh(.55, .55, (230, 820, 300), 61, 1.0, .18) * .8)
    for d, m, v in ((.10, 1, .050), (.235, 2, .030)):                                   # a spoon is put down
        stair = notes.ladder(t, 88, 100)
        tr.put(t + d, modes(hz(stair[min(m, len(stair) - 1)]) * np.array([1, 2.31, 3.86, 5.1]), [1, .5, .3, .15], [7, 14, 26, 40], int(.8 * SR)) * rise(int(.8 * SR), .0008) * v, pan=.35)
    t = mv["rim"]
    tr = new("rim", .20, .12).put(t - .50, whoosh(.50, .60, (300, 1000, 330), 62, 1.0, .20))
    stair = notes.ladder(t, 81, 93)
    tr.put(t - .02, tone([stair[1], stair[-2]], 1.5, .16, rng, .05) * .10)                    # the porcelain sings softly
    t, f = mv["coffee"], mv["fall"]
    new("fall", .10, .10).put(f, whoosh(max(.35, t - f - .04), .30, (1500, 300, 110), 71, .95, .07, power=1.5))
    tr = new("coffee", .12, .05)
    n = int(.5 * SR)
    s = np.arange(n) / SR
    gulp = np.sin(2 * np.pi * np.cumsum(150 + 240 * (1 - np.exp(-np.maximum(s - .03, 0) / .05))) / SR) * np.exp(-s / .085) * rise(n, .005)
    tr.put(t, gulp * .8).put(t - .01, eq(rng.normal(size=n), ("bp", 620, .7)) * np.exp(-s / .055) * .55).put(t, np.sin(2 * np.pi * (58 * s + 1.6 * (1 - np.exp(-s / .04)))) * np.exp(-s / .13) * rise(n, .006) * .9)
    for i in range(15):
        d = .08 + 1.0 * (i / 15) ** 1.4 + rng.uniform(0, .04)
        tr.put(t + d, bubble(rng.uniform(260, 900), .20 * (1 - d / 1.4), rng, rng.uniform(.025, .055)), pan=rng.uniform(-.7, .7))
    n = int(.75 * SR)
    tr.put(t, noise(n, lambda f, s: 1 / (1 + (f / 170) ** 4) / (1 + (55 / f) ** 3), 72, .3, 2048) * (np.sin(np.pi * np.linspace(0, 1, n)) ** 1.2)[:, None] * 1.4)

    # road: headlamps, tunnel
    t = mv["lamps"]
    tr = new("lamps", .15, .05)
    for d, p in ((0, -.3), (.055, .3)):
        tr.put(t + d, modes([1900, 3300, 640], [.5, .3, .6], [260, 330, 160], int(.05 * SR)) * rise(int(.05 * SR), .0005), pan=p)
    a, z = mv["tunnel"], mv["tunnel_end"]
    n = int((z - a + .75) * SR)
    s = np.arange(n) / SR
    by = mv["rings_by"]
    ribs = 1 + .45 * np.cos(2 * np.pi * 6.5 * (s - (by[-1] - a + .05)))                 # a ring every 4 blocks at 26 blocks a second
    env = np.interp(s, [0, .16, z - a, z - a + .35, z - a + .75], [0, 1, 1, .22, 0])
    y = noise(n, lambda f, q: 1 / (1 + (f / 230) ** 3) / (1 + (48 / f) ** 4) + .10 * np.exp(-.5 * (np.log2(f / 700) / .7) ** 2), 81, .5, 2048)
    new("tunnel", .9, .15).put(a - .05, y * (env * ribs)[:, None]).put(a - .32, whoosh(.32, .4, (150, 420, 160), 82, .9, .10) * .8)
    tr = new("rings", .45, .12)
    stair = notes.ladder(by[0], 69, 88)
    for i, t in enumerate(mv["rings_on"]):                                              # each ring of bulbs goes on: a relay and a warm note, one step higher
        m = stair[min(i * 2, len(stair) - 1)]
        y = modes(hz(m) * np.array([1, 1.004, 2.01, 3.9]), [.7, .4, .20, .05], [6.5, 6, 11, 24], int(.7 * SR)) * rise(int(.7 * SR), .002) * .5
        k = int(.03 * SR)
        y[:k] += modes([1700, 2900, 520], [.5, .3, .5], [260, 330, 160], k) * rise(k, .0005) * .5
        tr.put(t, y, pan=(-1) ** i * .25)
    for i, t in enumerate(by):                                                          # and flies past on both sides
        for side in (-1, 1):
            tr.put(t - .055, whoosh(.055, .12, (600, 1900 + 90 * i, 700), 90 + 2 * i + (side > 0), .8, .035, (side * .35, side * .95), .3, 1.5) * .5)
    new("exit", .10, .25).put(z - .45, whoosh(.45, .8, (280, 1500, 900), 83, 1.1, .30, power=1.8))

    # rain to snow: the block wave
    t, T = mv["ring"], mv["ring_time"]
    tr = new("ring", .05, .55)
    k = 58
    for i in range(k):
        x = (i / k) ** (1 / 1.45)                                                       # the ring runs faster and faster
        at, r = t + x * T + rng.uniform(-.012, .012), i / k
        stair = notes.ladder(at, 79, 103)
        q = int(np.clip(r * (len(stair) - 1) + rng.normal(0, 1.6), 0, len(stair) - 1))
        f = hz(stair[q])
        v = (.35 + .65 * np.sin(np.pi * min(1, r * .85 + .12))) * rng.uniform(.6, 1)
        y = modes(f * np.array([1, 2.76, 5.2]), [1, .16, .05], [4.5, 11, 24], int(.7 * SR)) * rise(int(.7 * SR), .0009)
        tr.put(at, y * v * .10 * (1000 / f) ** .3, pan=(-1) ** i * (.12 + .85 * r))
    n = int((T + .5) * SR)
    s = np.arange(n) / SR
    tr.put(t, noise(n, lambda f, q: np.exp(-.5 * (np.log2(f / np.exp(np.interp(q, [0, T], np.log([2600, 8200])))) / .55) ** 2), 91, 1.0, 512) * (np.sin(np.pi * np.clip(s / (T + .5), 0, 1)) ** 1.6 * .16)[:, None])
    for i in range(150):                                                                # frost: tiny cracks
        x = rng.random() ** .7
        m = int(.012 * SR)
        tr.put(t + x * T * 1.1, modes([rng.uniform(2400, 7400)], [1], [rng.uniform(350, 800)], m) * rng.uniform(.01, .045), pan=rng.uniform(-1, 1) * x)

    # thaw: warmth spreads, water drips, then the air lifts
    t, w = mv["thaw"], mv["warm"]
    tr = new("thaw", .05, .35)
    tr.put(t - .1, whoosh(max(.4, w - t + .1), 1.9, (170, 430, 260), 101, .95, .60, power=1.6))
    tr.put(w, tone(notes.ladder(w, 55, 79)[::2][:5], 2.6, .30, rng) * .16)
    tr = new("circle", .10, .30)
    k, T = 34, mv["thaw_time"]
    for i in range(k):
        r = (i + .5) / k
        at = t + T * (1 - np.sqrt(1 - r) * .9 - .1 * (1 - r)) + rng.uniform(-.01, .02)
        stair = notes.ladder(at, 67, 91)
        tr.put(at, pop("bud", stair[int(np.clip(r * len(stair) + rng.normal(0, 1.5), 0, len(stair) - 1))], rng.uniform(.4, .9), rng), pan=(-1) ** i * (.1 + .8 * r))
    for i in range(9):
        at = t + .5 + i * .36 + rng.uniform(0, .25)
        tr.put(at, bubble(hz(notes.ladder(at, 79, 91)[int(rng.integers(3))]), .35, rng, .035, .30), pan=rng.uniform(-.8, .8))
    t, a = mv["reveal"], mv["rise"]
    new("rise", 0, .22).put(a, whoosh(t - a, .35, (320, 2300, 900), 111, 1.0, .08, power=2.1))

    # reveal: the glade was the light in his chest
    tr = new("reveal", .10, .30)
    root = notes.bass(t, 38)
    tr.put(t, tone([root, root + 7, root + 12], 3.2, .10, rng, .25) * .34)
    n = int(1.6 * SR)
    s = np.arange(n) / SR
    tr.put(t, noise(n, lambda f, q: 1 / (1 + (f / 260) ** 2.5) / (1 + (60 / f) ** 3), 121, .5, 2048) * (rise(n, .03) * np.exp(-s / .34))[:, None] * 1.1)
    for i, m in enumerate(notes.ladder(t, 86, 100)[:5]):
        tr.put(t + .05 + i * .075, pop("bulb", m, .15, rng, True), pan=-.6 + .3 * i)

    # roofs: paper lanterns let go, more and more of them; then everything comes to rest
    a, z = mv["lanterns"], mv["lanterns_end"]
    tr = new("lanterns", .05, .45)
    for i in range(26):
        at = a + (z - a) * ((i + rng.uniform(0, .7)) / 26) ** .72
        p, v = rng.uniform(-.9, .9), rng.uniform(.5, 1)
        n = int(.9 * SR)
        s = np.arange(n) / SR
        beat = np.clip(np.sin(2 * np.pi * (15 * s + 5 * s ** 2) + rng.uniform(0, 6)), 0, 1) ** 2
        tr.put(at, eq(rng.normal(size=n), ("hp", 700), ("lp", 3600)) * beat * np.exp(-s / .20) * rise(n, .02) * v * .32, pan=p)
        stair = notes.ladder(at, 74, 90)
        m = stair[int(rng.integers(len(stair) - 1))]
        g = hz(m + .9 * (1 - np.exp(-s / .35)) - .9)                                    # settles upwards into the note
        tr.put(at, np.sin(2 * np.pi * np.cumsum(g) / SR) * np.sin(np.pi * np.clip(s / .9, 0, 1)) ** 1.5 * v * .11, pan=p)
        tr.put(at, eq(rng.normal(size=n), ("bp", 330, .8)) * np.exp(-s / .07) * rise(n, .012) * v * .35, pan=p)
    t = mv["settle"]
    tr = new("settle", .05, .5)
    stair = notes.ladder(t, 81, 98)[::-1]
    for i, d in enumerate((.0, .07, .16, .28, .44, .66)):
        tr.put(t + d, pop("ice", stair[min(i, len(stair) - 1)], .5 * .86 ** i, rng, True), pan=(-1) ** i * (.6 - .1 * i))
    return out


# --- beds ------------------------------------------------------------------------------------------------
def bed(a, z, shape, seed, fade=(.4, .4), width=.9, move=.25, win=1024):
    """Noise bed from a to z with soft ends; it breathes slowly."""
    n = int((z - a) * SR)
    s, rng = np.arange(n) / SR, np.random.default_rng(seed + 7)
    ends = np.sin(np.pi / 2 * np.clip(np.minimum(s / fade[0], (n / SR - s) / fade[1]), 0, 1)) ** 2
    ends *= 1 + move * np.sin(2 * np.pi * rng.uniform(.10, .22) * s + rng.uniform(0, 6)) + .6 * move * np.sin(2 * np.pi * rng.uniform(.33, .6) * s + rng.uniform(0, 6))
    return Track().put(a, noise(n, shape, seed, width, win) * ends[:, None])


def crackle(tr, a, z, rate, rng, soft=1.0):
    """Hearth: dry little snaps, a few bigger ones."""
    for at in np.sort(rng.uniform(a, z, int(rate * (z - a)))):
        n, big = int(.05 * SR), rng.random() < .12
        y = modes(rng.uniform(500, 3800 * soft, 3), rng.uniform(.3, 1, 3), rng.uniform(150, 420, 3) * (.6 if big else 1), n) * rise(n, .0004)
        tr.put(at, y * rng.uniform(.04, .16) * (2.4 if big else 1), pan=rng.uniform(-.55, .25))
    return tr


def car(mv, notes, rng):
    """A tiny copper car: the purr follows the bass of the music like a gearbox, tyres hiss on wet road."""
    a, z = mv["lamps"] - .10, mv["tunnel_end"] + .35
    n = int((z - a) * SR)
    t = np.arange(n) / SR + a
    m = np.array([notes.bass(x, 28) for x in t[::240]], float)
    f = hz(np.interp(np.arange(n), np.arange(0, n, 240), signal.savgol_filter(m, 61, 2))) * (1 + .012 * np.sin(2 * np.pi * .37 * t) + .006 * np.sin(2 * np.pi * 1.9 * t))
    up = np.clip((t - mv["go"]) / 1.0, 0, 1.3)                                          # it speeds away into the tunnel
    f = f * (1 + 1.15 * up ** 1.5)
    p = 2 * np.pi * np.cumsum(f) / SR
    body = lambda x: np.interp(x, [30, 70, 120, 180, 240, 330, 480, 700, 1100, 2000], [.15, .5, 1, .55, .9, .45, .40, .16, .07, .02])
    y = sum(np.sin(k * p + k * 1.7) * body(k * f) * (1 + .2 * np.sin(p / 2 + k)) for k in range(1, 24)) * .10
    y *= 1 + .16 * np.sin(p / 2) + .08 * eq(rng.normal(size=n), ("lp", 14)) * 30
    tick = np.maximum(np.sin(p / 2), 0) ** 24 * eq(rng.normal(size=n), ("bp", 2300, 1.2)) * .16           # valve gear
    road = noise(n, lambda f, s: np.exp(-.5 * (np.log2(f / 640) / .9) ** 2) + .25 * np.exp(-.5 * (np.log2(f / 2600) / .7) ** 2), 131, .8)
    road *= (1 + .3 * np.sin(2 * np.pi * .43 * t + 1) + .25 * np.sin(2 * np.pi * 1.13 * t))[:, None] * .45
    y = (y + tick)[:, None] * spread_pan(.18 * np.sin(2 * np.pi * .21 * t)).T + road
    go = mv["go"]
    env = np.interp(t, [a, a + .5, go, go + .35, go + .95, max(go + 1.3, mv["tunnel_end"] - .35), mv["tunnel_end"], z], [0, 1, 1, 1.7, 1.0, .45, .15, 0])
    return Track().put(a, y * env[:, None])


def rain(mv, rng):
    """Street rain and umbrella. Before the winter ring the drops come slower and deeper and then hang still."""
    a, hush = mv["tunnel_end"] - .25, mv["ring"] - .36
    slow = lambda t: 1 + 1.9 * np.clip((t - hush + 1.15) / 1.15, 0, 1) ** 1.6             # 1 = real time, 2.9 = nearly frozen
    left = lambda t: np.clip((hush - t) / 1.15, 0, 1) ** .8                             # how much rain is left
    street = bed(a, hush + .15, lambda f, s: (np.exp(-.5 * (np.log2(f * slow(s + a) / 3600) / 1.25) ** 2) + .55 * np.exp(-.5 * (np.log2(f * slow(s + a) / 850) / .8) ** 2)) * (.12 + .88 * left(s + a)), 141, (.55, .2), 1.0, .10)
    street.x *= .16
    n = int(.06 * SR)
    for at in rng.uniform(a, hush, int(95 * (hush - a))):                               # drops on stone
        if rng.random() < left(at):
            s = slow(at)
            tau = rng.uniform(.0025, .006) * s
            tr_y = modes(rng.uniform(1500, 5400, 2) / s, [1, .5], 1 / np.array([tau, tau * .7]), n) * rise(n, .0003)
            street.put(at, tr_y * rng.uniform(.01, .07) * min(1, (at - a) / .5), pan=rng.uniform(-1, 1))
    for at in rng.uniform(a + .6, hush + .05, 14):                                      # puddles
        street.put(at, bubble(rng.uniform(700, 1500) / slow(at), rng.uniform(.04, .10), rng, rng.uniform(.025, .05) * slow(at), .4), pan=rng.uniform(-.9, .9))
    umbrella = Track()
    b = mv["umbrella"] - .45
    n = int(.12 * SR)
    for at in rng.uniform(b, hush, int(34 * max(.1, hush - b))):                        # dull taps over our heads
        if rng.random() < left(at) * min(1, (at - b) / .5 + .1):
            s = slow(at)
            y = modes(np.array([rng.uniform(230, 420), rng.uniform(480, 760), rng.uniform(1100, 1900)]) / s, [1, .5, .25], np.array([75, 100, 210]) / s, n) * rise(n, .0006)
            umbrella.put(at, y * rng.uniform(.2, 1) ** 1.5 * .5, pan=rng.uniform(-.55, .55))
    return street, umbrella


def beds(mv, notes, rng):
    out = {}
    wn, cf = mv["window"], mv["coffee"]
    out["water"] = bed(0, wn + .05, lambda f, t: (1 / (1 + (170 / f) ** 2) / (1 + (f / 520) ** 2) * (1 + .55 * np.sin(2 * np.pi * .42 * t + 1) + .3 * np.sin(2 * np.pi * .73 * t)) + .10 * np.exp(-.5 * (np.log2(f / 2300) / .7) ** 2) * (1 + .7 * np.sin(2 * np.pi * .42 * t + 2.2))), 151, (.02, .16), 1.0, .10)
    for at in rng.uniform(.3, wn - .3, 9):                                              # ripples against stone
        out["water"].put(at, bubble(rng.uniform(330, 800), rng.uniform(.03, .07), rng, .06, .35), pan=rng.uniform(-.8, .8))
    out["outside"] = bed(0, wn + .05, lambda f, t: 1 / (1 + (260 / f) ** 2) / (1 + (f / 900) ** 1.8), 152, (.02, .14), 1.0, .30)
    fire = bed(wn - .1, cf, lambda f, t: 1 / (1 + (90 / f) ** 2) / (1 + (f / 330) ** 2.2), 153, (.25, .10), .6, .30)
    fire.x *= .22
    out["hearth"] = crackle(fire, wn, mv["rim"] + .4, 9, rng)
    out["steam"] = bed(mv["table"] - .2, mv["fall"] + .4, lambda f, t: np.exp(-.5 * (np.log2(f / 5200) / .8) ** 2), 154, (.6, .5), .7, .35)
    out["car"] = car(mv, notes, rng)
    out["rain"], out["umbrella"] = rain(mv, rng)
    a, z = mv["ring"] + .15, mv["thaw"] + 1.7

    def whistle(f, t):                                                                  # wind in frozen branches
        c1, c2 = 560 * 2 ** (.30 * np.sin(1.3 * t + .5) + .12 * np.sin(3.1 * t)), 1240 * 2 ** (.22 * np.sin(1.05 * t + 2))
        gust = .55 + .45 * np.sin(1.5 * t + 4.3)
        return gust * (np.exp(-.5 * (np.log2(f / c1) / .10) ** 2) * 1.6 + np.exp(-.5 * (np.log2(f / c2) / .08) ** 2) * .8) + .5 / (1 + (240 / f) ** 2) / (1 + (f / 800) ** 2)
    out["wind"] = bed(a, z, whistle, 155, (.9, 1.3), .8, .15, 2048)
    out["ember"] = crackle(Track(), mv["reveal"], mv["reveal"] + bar(1.1), 7, rng, .7)
    out["night"] = bed(mv["reveal"] + bar(.7), 60.75, lambda f, t: 1 / (1 + (230 / f) ** 2) / (1 + (f / 700) ** 1.7) + .06 * np.exp(-.5 * (np.log2(f / 5000) / .6) ** 2), 156, (2.5, 3.6), 1.0, .30)
    return out


# --- all together ----------------------------------------------------------------------------------------
def render(key=None, data=None, stems=None, report=True):
    """The whole effects track. key: None = notes of our own music, or e.g. "C minor" for a song."""
    data = data or timing.load()
    own = timing.own("sound")
    if own:
        return own.effects(key, data, stems, report)
    mv, notes, rng = moments(data), Notes(key), np.random.default_rng(29)
    dry, near, far = (np.zeros((N, 2), np.float32) for _ in range(3))

    def add(name, tr, lufs, a, b, cut=110):
        """Filter, set the loudness, send a share to the near room and to the far hall."""
        u = tr.used()
        if u.start == u.stop:
            return
        x = eq(tr.x[u], ("hp", cut))
        x *= np.float32(db(lufs - loud(x)))
        for bus, send in ((dry, 1), (near, a), (far, b)):
            if send:
                bus[u] += np.float32(send) * x
        if stems:
            tr.x[u] = x
            M.write(os.path.join(stems, name + ".wav"), tr.x)

    pops, counted = words(data, mv, notes, rng)
    for name, tr in pops.items():
        _, _, _, lufs, a, b = next(p for p in PLACES if p[1] == name)
        add("pops_" + name, tr, lufs, a, b, 95)
    for name, (tr, a, b) in moves(mv, notes, rng).items():
        add(name, tr, LEVELS[name], a, b, LOW.get(name, 110))
    for name, tr in beds(mv, notes, rng).items():
        add("bed_" + name, tr, LEVELS[name], {"hearth": .3, "ember": .3}.get(name, 0), {"wind": .4, "umbrella": .1}.get(name, 0), LOW.get(name, 110))
    x = dry + eq(M.reverb(near, M.space(.6, 201, .9, .55, .004, .7, 7000, .5)), ("hp", 170)) + eq(M.reverb(far, M.space(2.4, 202, 1.0, .4, .02, .4, 6500, 1.3)), ("hp", 220))
    side = eq(((x[:, 0] - x[:, 1]) / 2)[:, None], ("hp", 130, .6))[:, 0]
    x = np.stack([x.mean(1) + side, x.mean(1) - side], 1)
    x = eq(x, ("bell", 3300, -1.5, .7), ("high", 8500, -2.0))                           # nothing sharp
    x *= curve([(0, 1), (60.2 / bar(1), 1), (60.85 / bar(1), 0), (17.2, 0)])[:, None]
    x[:96] *= np.linspace(0, 1, 96)[:, None]
    if report:
        print(f"effects: {counted}; moves at", ", ".join(f"{k} {' '.join(f'{x:.2f}' for x in np.atleast_1d(v))}" for k, v in mv.items() if k not in ("sweep_speed", "ring_time", "thaw_time")))
    return x.astype(np.float32)


def main(argv):
    t0 = time.time()
    stems = argv[argv.index("--stems") + 1] if "--stems" in argv else None
    key = argv[argv.index("--key") + 1] if "--key" in argv else None
    x = render(key, stems=stems)
    M.write(os.path.join(M.AUDIO, "sfx.wav"), x)
    print(f"sfx.wav: {len(x) / SR:.3f} s, {loud(x):.1f} LUFS, sample peak {20 * np.log10(np.abs(x).max()):.1f} dBFS, {time.time() - t0:.0f} s to make")


if __name__ == "__main__":
    main(sys.argv[1:])
