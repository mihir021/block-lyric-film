"""PATTERN, not a finished sound: the effects of one earlier film ("Self Aware"). Copy to projects/<film>/sound.py and write an own table, own sounds.
Line and word numbers and all seconds below belong to that film."""
"""Sound of this film: small effects that decorate the song. All synthesised here, nothing sampled.

    ./sound.sh       song cut, song + effects, numbers and pictures -> audio/final_mix.wav

mix.py asks effects() for the whole track (it lays it under lyrics/song_cut.wav, 9 dB under the voice). Pitched sounds use the
notes of the chord that is playing; the song is tuned .24 of a semitone higher than usual (TUNE). Every word has the sound of the
thing it is made of; the moves follow the picture (AT, in film seconds; STORYBOARD.md and the lists of the scene builders).
"""
import os
import re
import zlib

import numpy as np

import music as M
import sfx as S
import timing
from music import N, SR, Track, db, eq, hz, loud, modes, noise, rise

BEAT = 60 / timing.FILM["bpm"]
BAR = 4 * BEAT
FIRST = timing.CONFIG.get("beat0", 0.0)
END = timing.FILM["length"]
TUNE = .24
beat_at = lambda n: FIRST + n * BEAT                                                    # beat n of the song in film seconds

# === the table: shift things here ======================================================================
# (line, first word, last word): sound, loudness while heard (LUFS, the song is at -16), near room, far hall
WORDS = {
    (1, 1, 7): ("jar", -27.0, .10, .30), (2, 1, 3): ("coal", -26.0, .15, .45), (2, 4, 4): ("fire", -25.0, .15, .35),
    (3, 1, 5): ("bloom", -27.0, .10, .35), (4, 1, 8): ("horn", -25.5, .05, .55), (5, 1, 6): ("tile", -26.0, .30, .08),
    (6, 1, 7): ("stone", -25.0, .20, .10), (7, 1, 6): ("chalk", -28.0, .25, .08), (8, 1, 4): ("bulb", -26.0, .10, .50),
    (9, 1, 6): ("plank", -26.0, .08, .45), (10, 1, 6): ("prop", -26.5, .20, .20), (11, 1, 6): ("stencil", -28.0, .20, .20),
    (12, 1, 5): ("spot", -24.5, .12, .40),
}
SOONER = {(5, 6): .22, (7, 6): .36}                                                                              # seconds: words that stand in the picture before they are sung
AT = {
    # a. the coat stand
    "lift": .22,                                 # she takes the first jars out of the crate
    "sink": (1.38, 1.73, 2.07, 2.72, 3.24),      # with every word he goes deeper into the ground
    "runs_a": (2.25, 2.31, 2.42, 2.53, 2.64, 3.40), "crack": 3.46, "drop": (3.52, 3.92),         # the ground gives way
    # b. the empty oven
    "land": 4.03, "jars_down": (4.07, 4.12, 4.16, 4.20, 4.24), "strikes": (4.07, 4.31, 4.83), "blow": (5.26, 5.48),
    "rings": (5.60, 5.70, 5.80, 5.90),           # the furnaces behind him light up
    "into": (6.12, 6.40),
    # c. she turns round
    "turn": 6.74, "ring": (6.95, 7.56), "burst": 7.20, "hops_c": (7.384, 7.754), "reach": 7.58, "rustle": 8.16, "petals": (8.33, 8.60),
    # d. the big horn
    "breath": (8.64, 8.85), "back_step": (9.90, 10.05), "whistle": (10.75, 10.90), "blow_down": 10.91, "sit": 11.09, "boing": 11.16,
    "bridge": (11.458, 11.551, 11.643), "run": (11.643, 11.828, 12.013), "brush": (11.75, 11.81, 11.87, 11.93), "glare": (12.20, 12.50),
    # e. the smiling mask
    "sigh": 13.10, "take": 13.71, "on": 14.25, "pose": 14.74, "claps": (14.79, 14.97, 15.16),
    "nose": (15.03, 15.10, 15.17, 15.24, 15.31), "ping": 15.46, "bits": 15.55, "logs": (15.72, 16.08),
    # f. the wall, the slate
    "eyes": 16.18, "main_stone": 16.83, "last_stone": 18.50,
    "high": (16.40, 16.45, 16.49, 16.54, 16.68, 16.74, 16.88, 17.12, 17.18, 17.62, 17.97, 18.03, 18.20, 18.26),
    "low": (17.01, 17.06, 17.20, 17.24, 17.30, 17.38, 17.42, 17.48, 17.57, 17.61, 17.66, 17.75, 17.80, 17.85, 17.94, 18.02, 18.12, 18.31),
    "knocks": (18.60, 18.73), "puffs": (18.80, 18.88, 18.96, 19.03), "sit_f": 19.14, "push": (20.80, 20.99), "duck": 21.45, "cloud": (21.68, 21.98),
    "drawing": ((19.62, 19.96), (20.10, 20.34), (20.46, 20.60), (20.62, 20.70), (21.07, 21.23)),
    # h. the mirrors
    "alone": 21.98, "mirrors": (22.20, 22.71), "turns": (22.97, 23.17, 23.38), "peeps": (23.12, 24.05), "arms": 23.50, "lean_in": 23.49, "crack_run": (24.21, 24.31), "smash": 24.37,
    # i. two islands
    "wide": 24.59, "trickle": (24.80, 25.55), "split": 25.67, "jerks": (25.90, 26.27, 26.64, 27.01), "knees": 26.80, "board": 27.01, "through": (27.36, 27.74),
    # j. the play
    "back": 27.84, "dance": (28.87, 29.24, 29.61, 29.98, 30.35, 30.72, 31.09, 31.46), "twirl": 29.82, "pops": (29.98, 30.35), "light": (30.48, 30.72), "panels": (30.73, 30.93, 30.97, 31.00, 31.04, 31.08, 31.12),
    "string": (31.08, 31.45), "mask_on": 32.02, "mask_off": 32.53, "dominoes": (33.25, 33.34, 33.39, 33.44), "strings_off": (33.12, 33.28), "canvas": (33.46, 33.72),
    # l. he sees us
    "drape": (33.85, 34.09), "steps": (34.30, 34.54, 34.77), "hops_l": (34.30, 34.48, 34.66, 34.80), "tap": 35.16, "clack": (35.86, 36.00), "hand": 35.75, "off": (36.05, 36.25), "swing": (36.09, 36.60), "asleep": 36.62,
    "letters": (36.27, 36.33, 36.39, 36.46, 36.52, 36.58, 36.95, 37.13, 37.32), "name": (36.64, 37.50), "bolt": 38.00, "lean": 38.62,
    "fade": (38.80, 39.36),
}
LEVELS = {"lift": -32.0, "sink": -23.0, "runs_a": -31.0, "jars_down": -31.0, "crack": -22.0, "drop": -23.0,
          "land": -22.0, "strikes": -25.0, "blow": -31.0, "rings": -22.5, "into": -24.0,
          "turn": -28.0, "ring": -26.0, "burst": -25.0, "reach": -27.0, "petals": -25.0, "hops_c": -29.0, "rustle": -30.0,
          "breath": -28.0, "back_step": -29.0, "whistle": -30.0, "sit": -24.0, "boing": -27.0, "brush": -32.0, "blow_down": -20.0, "bridge": -25.0, "run": -26.0, "glare": -26.0,
          "sigh": -31.0, "take": -28.0, "on": -24.0, "claps": -29.0, "nose": -24.0, "ping": -23.0, "bits": -28.0, "logs": -24.0,
          "eyes": -27.0, "main_stone": -20.0, "wall": -24.0, "last_stone": -21.0, "knocks": -26.0, "puffs": -26.0, "sit_f": -31.0, "drawing": -31.0, "push": -26.0, "duck": -29.0, "cloud": -26.0,
          "alone": -26.0, "mirrors": -24.0, "peeps": -26.0, "turns": -28.0, "arms": -28.0, "lean_in": -24.0, "crack_run": -23.0, "smash": -18.5,
          "wide": -25.0, "trickle": -31.0, "knees": -29.0, "split": -19.5, "jerks": -23.0, "board": -24.0, "through": -25.0,
          "back": -27.0, "dance": -26.0, "twirl": -28.0, "pops": -26.0, "light": -23.0, "panels": -25.0, "string": -29.0, "mask_on": -26.0, "mask_off": -27.0, "dominoes": -22.0, "strings_off": -28.0, "canvas": -22.0,
          "drape": -29.0, "steps": -27.0, "hops_l": -30.0, "tap": -19.0, "clack": -22.0, "letters": -27.0, "hand": -29.0, "off": -27.0, "swing": -27.0, "asleep": -31.0, "name1": -21.5, "name2": -20.5, "bolt": -27.0, "lean": -34.0,
          # places
          "hill": -42.0, "cave": -39.0, "street": -42.0, "canyon": -38.0, "workshop": -43.0, "meadow": -41.0, "hall": -41.0, "sky": -35.0, "stage": -42.0, "studio": -43.0}
CUT = {"sink": 42, "crack": 45, "drop": 42, "land": 42, "rings": 45, "into": 60, "blow_down": 40, "logs": 45, "wall": 60, "main_stone": 42, "last_stone": 42, "push": 60, "smash": 45, "split": 36, "jerks": 40, "light": 50, "dominoes": 50, "canvas": 50, "clack": 60, "tap": 60, "name1": 60, "name2": 50, "bridge": 60}
# =======================================================================================================


def dice(name):
    """Random numbers for one part of the film: every part has a row of its own, so a change in one never moves another."""
    return np.random.default_rng(zlib.crc32(name.encode()))


class Chords:
    """The notes that fit: the chord of the song at time t (a sound that starts a moment early belongs to the next bar)."""
    FIRST_PART = ((9, (9, 0, 4)), (9, (9, 4)), (0, (0, 4, 7)), (0, (0, 2, 7)), (5, (5, 9, 0)), (0, (0, 4)), (0, (0, 2, 7)), (0, (0, 4, 7)))      # A minor, C, F, C
    CHORUS = ((5, (5, 9, 0)), (2, (2, 5, 9)), (9, (9, 0, 4)), (7, (7, 11, 2)))                                                                  # F, D minor, A minor, G
    LAST = (9, (9, 0, 4))

    def at(self, t):
        b = int(max(0, (t - FIRST + .09) // BAR))
        return self.FIRST_PART[b] if b < 8 else self.LAST if b >= 24 else self.CHORUS[b % 4]

    def pcs(self, t):
        return self.at(t)[1]

    def ladder(self, t, lo, hi):
        return [m + TUNE for m in range(lo, hi + 1) if m % 12 in self.pcs(t)]

    def bass(self, t, lo=36):
        return lo + (self.at(t)[0] - lo) % 12 + TUNE


def ticks(n, seconds=None):
    return np.arange(int(seconds * SR)) / SR if n is None else np.arange(n) / SR


def burst(rng, seconds, tau, lo, hi, start=.0008):
    """A puff of filtered noise that dies away."""
    t = ticks(None, seconds)
    return eq(rng.normal(size=len(t)), ("hp", lo), ("lp", hi)) * np.exp(-t / tau) * rise(len(t), start)


def knock(f, tau, seconds=.3, amp=None):
    """Something small and hard is hit: a few decaying tones."""
    f, tau = np.asarray(f, float), np.asarray(tau, float)
    n = int(seconds * SR)
    return modes(f, np.ones(len(f)) if amp is None else np.asarray(amp, float), 1 / tau, n) * rise(n, .0005)


def bell(m, v=1.0, long=1.0, seconds=1.4):
    """A small clear bell on note m."""
    f = hz(m)
    return knock(f * np.array([1, 2.0, 2.76, 5.4]), np.array([.34, .15, .09, .03]) * long, seconds, [.55, .14, .10, .04]) * v


def string(m, v=1.0, long=1.0, seconds=1.5, bright=1.0):
    """A plucked string: overtones that die the faster the higher they are."""
    f, k = hz(m), np.arange(1, 9)
    return knock(f * k * np.sqrt(1 + .00025 * k * k), .62 * long / k ** .85, seconds, .6 / k ** (1.55 / bright) * np.abs(np.sin(np.pi * k * .23)) * 1.4) * v


def creak(rng, seconds, f0, f1, v=1.0, rough=46):
    """Wood or a stem that bends: a slow stick and slip."""
    t = ticks(None, seconds)
    rate = rough * (1 + .5 * np.sin(2 * np.pi * 1.7 * t + rng.uniform(0, 6))) * (1 + .3 * rng.random())
    saw = 1 - (np.cumsum(rate) / SR) % 1
    f = np.interp(t, [0, seconds], [f0, f1])
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) + .5 * np.sin(2 * np.pi * np.cumsum(2.37 * f) / SR) + .3 * rng.normal(size=len(t))
    return eq(y * saw ** 3, ("hp", 220), ("lp", 3600)) * np.sin(np.pi * np.clip(t / seconds, 0, 1)) ** .8 * v


def thump(f0, f1, tau, seconds=.6, drop=.03):
    t = ticks(None, seconds)
    f = f1 + (f0 - f1) * np.exp(-t / drop)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / tau) * rise(len(t), .002)


def flap(rng, seconds, rate, lo, hi, v=1.0):
    """Something thin in the air: noise that beats, slower and slower."""
    t = ticks(None, seconds)
    ph = np.cumsum(rate * (1.25 - .5 * t / seconds)) / SR
    return eq(rng.normal(size=len(t)), ("hp", lo), ("lp", hi)) * (.12 + np.abs(np.sin(np.pi * ph)) ** 3) * np.sin(np.pi * np.clip(t / seconds, 0, 1)) ** .8 * v


def splash(rng, big=1.0, seconds=1.6):
    """Water that is hit: a deep gulp, a crown of spray, drops that fall back."""
    t = ticks(None, seconds)
    y = np.zeros((len(t), 2))
    y += (thump(130, 48, .13, seconds, .05) * 1.0 * big)[:, None]
    for c in range(2):
        spray = eq(rng.normal(size=len(t)), ("hp", 420), ("lp", 7200)) * rise(len(t), .012) * (np.exp(-t / .16) + .30 * np.exp(-t / .55))
        low = eq(rng.normal(size=len(t)), ("hp", 130), ("lp", 900)) * rise(len(t), .008) * np.exp(-t / .12)
        y[:, c] += spray * .55 + low * .9 * big
    tr = np.zeros_like(y)
    for _ in range(int(46 * big)):
        a = int((.10 + rng.beta(1.3, 2.6) * (seconds - .4)) * SR)
        q = S.bubble(rng.uniform(500, 2400), rng.uniform(.10, .45), rng, rng.uniform(.010, .030), rng.uniform(.2, .7))[: len(t) - a]
        p = rng.uniform(.15, .85)
        tr[a:a + len(q)] += q[:, None] * np.array([1 - p, p])
    return y + tr


def muffled(y, top=520):
    """The same thing heard under water."""
    return eq(y, ("lp", top), ("lp", top * 1.6))


def lay(*parts):
    """Sounds that begin together, as one."""
    y = np.zeros(max(len(q) for q in parts))
    for q in parts:
        y[:len(q)] += q
    return y


def even(y):
    """Average level 1, so that parts can be weighed against each other."""
    return y / ((y ** 2).mean() ** .5 + 1e-12)


def wood(rng, f, v=1.0, long=1.0, hard=2000, seconds=.5):
    """A board or a box of boards is hit: a handful of short tones, the deep ones last longest, and the contact itself."""
    g = f * np.array([1, 1.53, 2.02, 2.71, 3.38, 4.25, 5.51, 7.1, 9.2]) * rng.uniform(.97, 1.03, 9)
    return lay(knock(g, np.clip(9.5 * long / g, .002, .10), seconds, rng.uniform(.6, 1, 9) / (1 + (g / hard) ** 2)), burst(rng, .05, .0045, 250, 2.4 * hard, .0004) * .45) * v


def slab(rng, f, v=1.0, ring=1.0):
    """A thin piece of stone or burnt clay clacks."""
    g = f * np.array([1, 1.74, 2.57, 3.71, 5.1]) * rng.uniform(.96, 1.04, 5)
    return lay(knock(g, np.clip(14 * ring / g, .0015, .03), .14, [.8, .6, .5, .3, .2]), burst(rng, .02, .0018, 1200, 9000, .0002) * .5) * v


def clink(rng, f, v=1.0, long=1.0):
    """A cup or a window pane that is touched."""
    g = f * np.array([1, 1.43, 2.32, 3.6]) * rng.uniform(.97, 1.03, 4)
    return knock(g, np.clip(70 * long / g, .004, .09), .35, [.7, .4, .3, .15]) * v


def glass(m, v=1.0, long=1.0, soft=.008, seconds=1.3):
    """A pane that sings on note m: nearly a pure tone with a twin a hair beside it."""
    n = int(seconds * SR)
    return modes(hz(m) * np.array([1, 1.0035, 2.0, 2.83, 4.1]), [.50, .35, .08, .10, .04], 1 / (np.array([.30, .38, .15, .09, .035]) * long), n) * rise(n, soft) * v


def cloth(rng, seconds, lo, hi, v=1.0, folds=3):
    """Cloth that is moved: a few soft strokes of air that run into each other."""
    t = ticks(None, seconds) / seconds
    c = (np.arange(folds) + .5) / folds + rng.uniform(-.06, .06, folds)
    env = sum(rng.uniform(.5, 1) * np.exp(-((t - q) / (.55 / folds)) ** 2) for q in c) * np.sin(np.pi * np.clip(t, 0, 1)) ** .6
    grain = 1 + 1.2 * np.clip(eq(rng.normal(size=len(t)), ("lp", 90)) * 12, -.7, .7)
    return eq(rng.normal(size=len(t)), ("hp", lo), ("lp", hi)) * env * grain * v


def pat(rng, lo=160, hi=1500, v=1.0, tau=.013):
    """A hand or a cap lands on something soft."""
    return lay(burst(rng, .12, tau, lo, hi, .0015), thump(205, 118, .022, .12, .012) * .6) * v


def plop(f, v=1.0, tau=.045, up=.8):
    """Something round opens: a soft, low drop of a sound."""
    t = ticks(None, 6 * tau)
    p = 2 * np.pi * np.cumsum(f * (1 + up * (1 - np.exp(-t / (.5 * tau))))) / SR
    return (np.sin(p) + .30 * np.sin(2 * p) + .10 * np.sin(3 * p)) * np.exp(-t / tau) * rise(len(t), .004) * v


def boot(rng, f, v=1.0):
    """A light boot on a plank: heel, then the board under it."""
    return lay(wood(rng, f, .9, .9, 1300, .3), knock([1450, 2700, 4600], [.004, .003, .002], .03, [.35, .3, .25]), thump(150, 96, .030, .2, .015) * .55) * v


def bird(rng, way, v=1.0):
    """Small whistles that slide. way: (start, length, first Hz, last Hz) for every one."""
    y = np.zeros(int((max(a + d for a, d, *_ in way) + .02) * SR))
    for a, d, f0, f1 in way:
        t = ticks(None, d) / d
        p = 2 * np.pi * np.cumsum(np.exp(np.interp(t, [0, .5, 1], np.log([f0, 1.05 * (f0 * f1) ** .5, f1])))) / SR
        i = int(a * SR)
        y[i:i + len(t)] += (np.sin(p) + .05 * np.sin(2 * p)) * np.sin(np.pi * t) ** .8 * rng.uniform(.6, 1)
    return y * v


def hum(rng, seconds, way, v=1.0):
    """A very big animal hums with its mouth shut. way: (second, note) points; ending higher than it begins sounds friendly."""
    t = ticks(None, seconds)
    m = np.interp(t, *zip(*way)) + .22 * np.sin(2 * np.pi * 5.1 * t) * np.clip(t / .3, 0, 1)
    p = 2 * np.pi * np.cumsum(hz(m)) / SR
    y = eq(sum(np.sin(k * p + k) / k ** .8 for k in range(1, 15)), ("bell", 250, 8, 1.3), ("bell", 640, 7, 2.2), ("lp", 950))
    return y * np.sin(np.pi * np.clip(t / seconds, 0, 1)) ** .6 * v


def crumbs(rng, tr, a, z, n, lo, hi, v=1.0, wide=.6, side=0.0):
    """Earth and small stones come loose: thick at first, then fewer."""
    for q in a + (z - a) * rng.beta(1.3, 2.4, n):
        tr.put(q, slab(rng, float(np.exp(rng.uniform(np.log(lo), np.log(hi)))), v * rng.uniform(.25, 1) ** 1.5, .6), pan=float(np.clip(side + rng.normal(0, wide), -1, 1)))


def chatter(rng, tr, t, make, n, gap, v=1.0, pan=0.0):
    """Something loose in its frame knocks quicker and softer until it lies still."""
    for i in range(n):
        tr.put(t, make() * v * .80 ** i, pan=pan)
        t += gap * (1 - .5 * i / n) * rng.uniform(.85, 1.15)


def pick(stair, a, j):
    return stair[int(np.clip(a + j, 0, len(stair) - 1))]


# --- the words ---------------------------------------------------------------------------------------------
def jar(tr, w, side, k, notes, rng, last):
    """A jar is hung on a hook: the wire clicks, the glass rings, it swings back once."""
    stair = notes.ladder(w["t0"], 69, 91)
    a = int(rng.integers(max(1, len(stair) - k)))
    for j in range(k):
        t, p = w["t0"] - .02 + j * .050, side + .3 * (j / k - .5)
        tr.put(t, knock(hz(pick(stair, a, j)) * np.array([1, 2.32, 4.25]), [.22, .07, .02], .8, [.55, .2, .1]) * (.55 + .2 * (j == k - 1)), pan=p)
        tr.put(t - .008, knock([3100, 5600], [.004, .002], .03, [.4, .3]) * .5, pan=p)
    tr.put(w["t0"] + .30, clink(rng, 2600, .16, 1.4), pan=side)


def coal(tr, w, side, k, notes, rng, last):
    """Cold coals fall into place: dry, dull, hollow."""
    stair = notes.ladder(w["t0"], 45, 64)
    a = int(rng.integers(max(1, len(stair) - k)))
    for j in range(k):
        t, f, p = w["t0"] - .02 + j * .046, hz(pick(stair, a, k - j)), side + .25 * (j / k - .5)
        tr.put(t, knock(f * np.array([1, 1.58, 2.66, 4.1]), [.060, .030, .016, .008], .3, [.9, .45, .28, .12]) * (.75 + .25 * (j == 0)), pan=p)
        tr.put(t, burst(rng, .08, .010, 500, 3600, .001) * .40, pan=p)


def fire(tr, w, side, k, notes, rng, last):
    """It catches: a soft blow of air, then warmth that stays, with small snaps in it."""
    t = w["t0"]
    stair = notes.ladder(t, 53, 84)
    tr.put(t - .05, S.whoosh(.09, .75, (160, 620, 260), 301, 1.1, .22, power=1.4) * 1.0).put(t, thump(120, 66, .14, .7, .05) * .8)
    tr.put(t + .02, S.tone([stair[0], stair[2], stair[4]], 1.3, .10, rng, .25) * .30)
    for j in range(k + 2):
        tr.put(t + .04 + .055 * j, bell(pick(stair, 3, j), .30, 1.2, 1.4), pan=.5 * (-1) ** j)
    S.crackle(tr, t + .05, t + .80, 42, rng)


def bloom(tr, w, side, k, notes, rng, last):
    """Buds open one after the other: a round small drop and a bell."""
    stair = notes.ladder(w["t0"], 72, 96)
    a = int(rng.integers(max(1, len(stair) - k)))
    for j in range(k):
        t, p = w["t0"] - .02 + j * .046, side + .35 * (j / k - .5)
        tr.put(t, plop(hz(pick(stair, a, j)) * .5, .55, .026, .7), pan=p).put(t + .012, bell(pick(stair, a, j), .36, .7, .9), pan=p)


def horn(tr, w, side, k, notes, rng, last):
    """One note of a big friendly horn for every word, and the soft thud with which the cushions stop in the air."""
    t, d = w["t0"] - .03, float(np.clip(w["t1"] - w["t0"], .16, .55))
    s = ticks(None, d + .16)
    stair = notes.ladder(w["t0"], 48, 65)
    m = pick(stair, len(stair) // 2 + int(round(2 * side)), 0)
    y = np.zeros(len(s))
    for det, v in ((-.05, .6), (.05, .6), (12, .25)):
        p = 2 * np.pi * np.cumsum(hz(m + det) * (1 - .05 * np.exp(-s / .025)) * np.ones(len(s))) / SR
        y += v * sum(np.sin(q * p) / q for q in range(1, 13))
    y = eq(y, ("lp", 1500), ("bell", 620, 5, 1.0)) * np.clip(s / .035, 0, 1) * np.exp(-np.maximum(s - d, 0) / .05)
    tr.put(t, y * .30, pan=-.35)
    for j in range(k):
        tr.put(w["t0"] + .05 + j * .040, lay(burst(rng, .10, .018, 180, 1100, .003), plop(150 + 14 * j, .35, .026, .4)) * .45, pan=side + .2 * (j / k - .5))


def tile(tr, w, side, k, notes, rng, last):
    """Painted boards flip over: clack, clack, clack."""
    for j in range(k):
        t = w["t0"] - .02 + j * .040
        tr.put(t, wood(rng, 330 * 1.06 ** ((j * 5) % 7), .7, .6, 3000, .2), pan=side + .3 * (j / k - .5)).put(t - .010, burst(rng, .03, .005, 1500, 7000, .001) * .16, pan=side)
    stair = notes.ladder(w["t0"], 72, 91)
    tr.put(w["t0"] + .03, bell(pick(stair, int(rng.integers(len(stair))), 0), .20, .6, .8), pan=side)


def stone(tr, w, side, k, notes, rng, last):
    """A block of stone is set into the wall."""
    for j in range(k):
        t, p = w["t0"] - .02 + j * .044, side + .25 * (j / k - .5)
        tr.put(t, lay(slab(rng, rng.uniform(420, 640), .8, 1.2), thump(150, 84, .035, .2, .015) * .7), pan=p)
    stair = notes.ladder(w["t0"], 57, 76)
    tr.put(w["t0"], glass(pick(stair, int(rng.integers(len(stair))), 0), .16, .8), pan=side)


def chalk(tr, w, side, k, notes, rng, last):
    """Chalk on slate: a tap and a short stroke for every letter."""
    for j in range(k):
        t, p, d = w["t0"] - .02 + j * .052, side + .25 * (j / k - .5), rng.uniform(.035, .055)
        s = ticks(None, d)
        c = rng.uniform(2300, 3900)
        y = eq(rng.normal(size=len(s)), ("hp", .6 * c), ("lp", 1.7 * c)) * np.sin(np.pi * s / d) ** .6 * (.6 + .4 * np.sin(2 * np.pi * rng.uniform(160, 260) * s))
        tr.put(t + .004, y * .55, pan=p).put(t, knock([1250, 2700], [.005, .003], .03, [.6, .35]) * .8, pan=p)


def bulb(tr, w, side, k, notes, rng, last):
    """Bulbs go on: a switch, the thin glass sings."""
    stair = notes.ladder(w["t0"], 74, 96)
    a = int(rng.integers(max(1, len(stair) - k)))
    for j in range(k):
        t, p = w["t0"] - .02 + j * .046, side + .35 * (j / k - .5)
        tr.put(t - .006, knock([2100, 4600], [.004, .002], .03, [.6, .4]) * .7, pan=p).put(t, glass(pick(stair, a, j), .30, .8, .004), pan=p)


def plank(tr, w, side, k, notes, rng, last):
    """Boards of a hanging bridge turn into place: wood, and a string of the ropes."""
    stair = notes.ladder(w["t0"], 57, 79)
    a = int(rng.integers(max(1, len(stair) - 2)))
    for j in range(k):
        tr.put(w["t0"] - .02 + j * .050, wood(rng, 240 * 1.05 ** (j * 3 % 5), .6, 1.0, 1700, .3), pan=side + .3 * (j / k - .5))
    tr.put(w["t0"] + .01, string(pick(stair, a, 0), .40, 1.1), pan=side).put(w["t0"] + .06, string(pick(stair, a, 1), .28, 1.0), pan=-side)


def prop(tr, w, side, k, notes, rng, last):
    """Painted plywood shoots up on its stick and trembles."""
    t = w["t0"]
    tr.put(t - .10, S.whoosh(.09, .05, (420, 1500, 1900), int(rng.integers(1 << 30)), .8, .025, (side, side), .4) * .35)
    for j in range(k):
        tr.put(t - .01 + j * .036, wood(rng, 420 + 30 * (j * 2 % 5), .55, .5, 2600, .2), pan=side + .25 * (j / k - .5))
    stair = notes.ladder(t, 67, 88)
    tr.put(t, string(pick(stair, int(rng.integers(len(stair))), 0), .35, .7, .9), pan=side)
    chatter(rng, tr, t + .05, lambda: knock([310, 760], [.012, .006], .06, [.5, .3]), 5, .045, .4, side)


def stencil(tr, w, side, k, notes, rng, last):
    """Paint is sprayed through a cut-out: short breaths of hiss."""
    d = min(.22, .05 * k + .04)
    s = ticks(None, d + .06)
    y = eq(rng.normal(size=len(s)), ("hp", 2100), ("lp", 8800)) * np.clip(s / .012, 0, 1) * np.exp(-np.maximum(s - d, 0) / .02) * (.75 + .25 * np.sin(2 * np.pi * 9 * s))
    tr.put(w["t0"] - .02, y * .5, pan=side)
    tr.put(w["t0"] - .035, knock([950, 2250], [.008, .004], .05, [.5, .3]) * .9, pan=side)


def spot(tr, w, side, k, notes, rng, last):
    """A stage lamp is switched on: a heavy switch, the lamp hums and glows."""
    t = w["t0"]
    stair = notes.ladder(t, 60, 84)
    tr.put(t - .012, lay(knock([420, 980, 1900, 3300], [.018, .010, .006, .003], .12, [.8, .6, .45, .3]), thump(140, 80, .040, .25, .02) * .7), pan=side)
    m = pick(stair, len(stair) // 2, int(rng.integers(-2, 3)))
    tr.put(t, glass(m, .42, 1.3, .015), pan=side).put(t + .02, glass(m + 12, .16, 1.0, .010), pan=-side)


def words(data, notes, rng):
    """name -> (track, loudness, near, far). Words of a picture go from left to right, row by row."""
    out, rows = {}, [timing.slot(i, data) for i in range(len(timing.LINE_TIMES))]
    for (line, a, b), (style, lufs, near, far) in WORDS.items():
        rng = dice(f"words{line}{a}")
        ws = rows[line - 1]["words"] if rows[line - 1] else []
        tr = Track()
        for i in range(a, min(b, len(ws)) + 1):
            w = ws[i - 1]
            room = (ws[i]["t0"] if i < len(ws) else w["t0"] + 1) - w["t0"]
            letters = len(re.sub(r"\W", "", w["w"]))
            k = int(np.clip(round(1.8 + .6 * letters), 2, 6 if room > .30 else 4 if room > .20 else 3))
            globals()[style](tr, {**w, "t0": w["t0"] - SOONER.get((line, i), 0)}, ((i - a) / max(1, b - a) * 2 - 1) * .42, k, notes, rng, i == b)
        out[f"words{line}{a}_{style}"] = (tr, lufs, near, far)
    return out


# --- moves -----------------------------------------------------------------------------------------------
def rumble(rng, seconds, top, v=1.0, up=.03, tau=.12):
    s = ticks(None, seconds)
    return eq(rng.normal(size=len(s)), ("hp", 38), ("lp", top)) * np.clip(s / up, 0, 1) * np.exp(-np.maximum(s - seconds * .55, 0) / tau) * v


def spring(m, seconds=.5, v=1.0):
    """A steel spring lets go: a tone that wobbles quicker and quicker."""
    s = ticks(None, seconds)
    p = 2 * np.pi * np.cumsum(hz(m) * (1 + .11 * np.sin(2 * np.pi * np.cumsum(17 + 26 * s) / SR) * np.exp(-s / .20))) / SR
    return (np.sin(p) + .4 * np.sin(2.76 * p) + .2 * np.sin(5.4 * p)) * np.exp(-s / .13) * rise(len(s), .001) * v


def moves(notes, rng):
    """name -> (track, near room, far hall)"""
    out = {}

    def new(name, near=.1, far=.2):
        out[name] = (Track(), near, far)
        return out[name][0]

    clip = lambda x: float(np.clip(x, -1, 1))
    side = lambda wide=.5, mid=0.0: clip(mid + rng.normal(0, wide))
    # a. the coat stand
    rng = dice("a")
    tr = new("lift", .1, .2)
    for q in (0, .05, .13, .22):
        tr.put(AT["lift"] + q, clink(rng, 2400 + 900 * q, .5, 1.2), pan=.3)
    tr = new("sink", .15, .15)
    for i, t in enumerate(AT["sink"]):                                                      # one step deeper, one tone lower
        v = .7 + .12 * i
        tr.put(t - .003, lay(thump(118 - 7 * i, 50, .085, .5, .03) * 1.3, thump(230 - 14 * i, 130, .035, .3, .02) * .6, burst(rng, .3, .040, 160, 1300, .002) * .6) * v)
        crumbs(rng, tr, t + .01, t + .28, 9 + 3 * i, 500, 2000, .5 * v)
        tr.put(t + .02, creak(rng, .16, 210 - 12 * i, 160 - 12 * i, .7 * v, 30), pan=.1)
    tr = new("runs_a", .20, .15)                                                            # she hops down and runs behind him to the other side
    for i, t in enumerate(AT["runs_a"]):
        tr.put(t, pat(rng, 140, 1200, 1.0 if i in (0, 4, 5) else .6, .018), pan=clip(-.6 + .28 * i))
    t = AT["crack"]
    tr = new("crack", .15, .30).put(t, rumble(rng, .30, 260, 1.2, .01, .08))
    for i in range(16):
        tr.put(t + .10 * rng.beta(1.1, 1.6), slab(rng, rng.uniform(500, 2600), rng.uniform(.4, 1), 1.0), pan=side())
    a, z = AT["drop"]
    stair = notes.ladder(a, 62, 98)
    tr = new("drop", .10, .35).put(a - .01, S.whoosh(z - a - .04, .14, (1300, 620, 240), 311, 1.0, .06, power=1.2)).put(a, thump(100, 46, .13, .6, .04) * 1.1)
    for i in range(9):                                                                      # the jars fly up and fall behind him
        tr.put(a + .02 + .04 * i, knock(hz(pick(stair, len(stair) - 1, -2 * i)) * np.array([1, 2.32]), [.13, .04], .4, [.5, .2]) * .6, pan=side(.5))
    crumbs(rng, tr, a, z + .1, 30, 500, 2600, .5)
    # b. the empty oven
    rng = dice("b")
    t = AT["land"]
    tr = new("land", .20, .50).put(t - .003, lay(thump(130, 52, .11, .7, .03) * 1.3, slab(rng, 520, .7, 1.4), burst(rng, .3, .035, 160, 1700, .002) * .6))
    crumbs(rng, tr, t + .03, t + .5, 14, 700, 3200, .45)
    tr = new("jars_down", .15, .50)
    for t in AT["jars_down"]:
        tr.put(t, lay(clink(rng, rng.uniform(1500, 3200), .8, .7), slab(rng, rng.uniform(1800, 3800), .5, .6)), pan=side(.6))
    tr = new("strikes", .10, .45)
    for i, t in enumerate(AT["strikes"]):                                                   # flint on flint, sparks
        tr.put(t - .004, lay(slab(rng, 1750 + 120 * i, 1.0, 1.5), burst(rng, .05, .006, 2600, 10000, .0004) * .8)).put(t + .004, burst(rng, .20, .045, 4200, 12000, .003) * .28)
        for q in t + .02 + .22 * rng.beta(1, 2.2, 9):
            tr.put(q, knock([rng.uniform(3000, 7000)], [.003], .02, [.35]) * rng.uniform(.3, 1), pan=side(.4))
    a, z = AT["blow"]
    s = ticks(None, z - a)
    new("blow", .1, .2).put(a, eq(rng.normal(size=len(s)), ("hp", 500), ("lp", 2300)) * np.sin(np.pi * np.clip(s / (z - a), 0, 1)) ** 1.3 * .5)
    tr = new("rings", .15, .40)
    for i, t in enumerate(AT["rings"]):                                                     # the furnaces catch, ring by ring, wider and higher
        stair = notes.ladder(t, 53, 84)
        p = (-.2, .3, -.55, .7)[i]
        tr.put(t - .04, S.whoosh(.05, .30, (150, 480 + 90 * i, 230), 320 + i, 1.1, .11, (p, p), .6, 1.3) * .9).put(t, thump(132, 62, .10, .5, .04) * .9)
        for j in range(3):
            tr.put(t + .015 * j, bell(pick(stair, 2 + 2 * i, j), .34, 1.2, 1.4), pan=clip(p + .2 * j))
    for i in range(23):
        for p in (-1, 1):
            q = AT["rings"][0] + (AT["rings"][-1] - AT["rings"][0]) * i / 22
            tr.put(q, lay(plop(210 + 14 * i, .35, .020, .7), burst(rng, .05, .008, 300, 2400, .002) * .3), pan=.75 * p * np.sin(np.pi * (i + 2) / 25))
    S.crackle(tr, AT["rings"][0], AT["into"][1], 34, rng)
    a, z = AT["into"]
    new("into", .1, .25).put(a, S.whoosh(z - a, .30, (240, 900, 420), 330, 1.1, .11, power=1.7))
    # c. she turns round
    rng = dice("c")
    t = AT["turn"]
    tr = new("turn", .15, .25).put(t - .06, cloth(rng, .30, 420, 4200, 1.0, 2)).put(t - .02, S.whoosh(.13, .18, (420, 1200, 640), 340, .9, .07, (-.3, .3)) * .5)
    a, z = AT["ring"]
    tr = new("ring", .05, .45).put(a - .003, lay(thump(150, 76, .07, .4, .03), plop(420, .7, .030, .8)))
    n = 34
    for i in range(n):                                                                      # colour runs over the blocks: up the stairs, every block a small pop
        q = a + (z - a) * (i / n) ** .9
        stair = notes.ladder(q, 64, 100)
        tr.put(q, bell(pick(stair, int(i / n * (len(stair) - 1)), int(rng.integers(-1, 2))), .30, .7, .9), pan=side(.55))
        tr.put(q + .008, plop(rng.uniform(500, 1300), .30, .014, .8), pan=side(.55))
    t = AT["burst"]
    tr = new("burst", .10, .30)
    for q in t + .30 * rng.beta(1.1, 2.0, 26):
        tr.put(q, plop(rng.uniform(420, 1500), rng.uniform(.3, .8), rng.uniform(.012, .026), .9), pan=side(.6))
    tr = new("hops_c", .20, .15)
    for t in AT["hops_c"]:
        tr.put(t, lay(pat(rng, 150, 1300, .9, .018), knock([1450, 2700], [.004, .003], .03, [.3, .2])), pan=-.1)
    tr = new("rustle", .10, .25)
    for q in AT["rustle"] + .26 * rng.beta(1.4, 1.2, 14):
        tr.put(q, flap(rng, rng.uniform(.05, .10), rng.uniform(26, 44), 1800, 8000, rng.uniform(.2, .6)), pan=side(.5))
    t = AT["reach"]
    tr = new("reach", .10, .30).put(t - .05, S.whoosh(.07, .30, (500, 1700, 900), 341, 1.0, .10, (.2, .5)) * .8).put(t, plop(330, .7, .05, .9), pan=.3)
    a, z = AT["petals"]
    tr = new("petals", .10, .25).put(a, S.whoosh(z - a - .04, .34, (420, 2100, 900), 342, 1.0, .12, power=1.6))
    for q in a + (z + .15 - a) * rng.beta(1.6, 1.6, 30):
        tr.put(q, flap(rng, rng.uniform(.06, .12), rng.uniform(24, 40), 1300, 7000, rng.uniform(.2, .6)), pan=side(.6))
    # d. the big horn
    rng = dice("d")
    a, z = AT["breath"]
    s = ticks(None, z - a)
    new("breath", .1, .3).put(a, eq(rng.normal(size=len(s)), ("hp", 700), ("lp", 3400)) * (s / s[-1]) ** 1.4 * np.clip((s[-1] - s) / .015, 0, 1) * .6, pan=-.35)
    tr = new("back_step", .25, .20)
    for i, t in enumerate(AT["back_step"]):
        tr.put(t, lay(pat(rng, 150, 1200, .9, .020), slab(rng, 900, .2)), pan=.4)
    a, z = AT["whistle"]                                                                    # the word flies over the gap in one piece
    s = ticks(None, z - a)
    p = 2 * np.pi * np.cumsum(np.interp(s, [0, z - a], [1500, 820])) / SR
    new("whistle", .05, .30).put(a, np.sin(p) * (s / s[-1]) ** 1.2 * np.clip((s[-1] - s) / .01, 0, 1) * .5, pan=0).put(a, S.whoosh(z - a - .02, .05, (400, 1600, 800), 349, .9, .02, (-.3, .3)) * .7)
    t = AT["blow_down"]
    tr = new("blow_down", .15, .45).put(t - .002, lay(thump(140, 46, .17, .9, .035) * 1.5, thump(250, 120, .05, .3, .02) * .7, burst(rng, .35, .055, 140, 1500, .003) * .9), pan=.2)
    tr.put(t + .02, S.whoosh(.03, .40, (300, 900, 420), 350, 1.0, .12, (.1, .6)) * .5)
    for j in range(6):                                                                      # square stars
        tr.put(t + .06 + .055 * j, bell(pick(notes.ladder(t, 84, 100), j, 0), .28, .6, .8), pan=.4 + .06 * j)
    t = AT["sit"]
    new("sit", .20, .30).put(t, lay(thump(150, 70, .07, .4, .025) * 1.2, pat(rng, 120, 900, .9, .028)), pan=.45)
    t = AT["boing"]
    new("boing", .10, .30).put(t, spring(pick(notes.ladder(t, 55, 70), 2, 0), .5, .8), pan=.3)
    tr = new("bridge", .15, .30)
    for i, t in enumerate(AT["bridge"]):                                                    # three boards out of the horn: plop, clack
        tr.put(t - .058, plop(190 + 40 * i, .8, .030, .9), pan=-.4).put(t, lay(wood(rng, 190 + 26 * i, 1.0, 1.1, 1700), thump(120, 66, .05, .3, .02) * .7), pan=-.2 + .2 * i)
    tr = new("run", .25, .20)
    for i, t in enumerate(AT["run"]):
        tr.put(t, boot(rng, 210 + 22 * i, 1.0), pan=-.30 + .25 * i)
    tr.put(AT["run"][1] + .02, creak(rng, .14, 240, 190, .4, 32), pan=0)
    tr = new("brush", .25, .05)
    for t in AT["brush"]:
        tr.put(t, cloth(rng, .055, 700, 4200, .8, 1), pan=.4)
    a, z = AT["glare"]
    stair = notes.ladder(a, 79, 103)
    tr = new("glare", .05, .45).put(a - .18, S.whoosh(z - a + .16, .12, (500, 2600, 1800), 351, .9, .05, power=1.8) * .6)
    for j in range(4):
        tr.put(a + .035 * j, glass(pick(stair, 1 + j, j), .34, 1.0, .004), pan=(-.2, .2, -.1, .1)[j])
    # e. the smiling mask
    rng = dice("e")
    t = AT["sigh"]
    s = ticks(None, .42)
    new("sigh", .1, .1).put(t, eq(rng.normal(size=len(s)), ("hp", 320), ("lp", 1500)) * np.clip(s / .05, 0, 1) * np.exp(-s / .15) * .6)
    new("take", .25, .10).put(AT["take"], wood(rng, 300, .6, .6)).put(AT["take"] + .07, cloth(rng, .16, 500, 3000, .3, 1))
    t = AT["on"]
    new("on", .30, .10).put(t, lay(wood(rng, 380, .9, .7, 2600), knock([1700, 3600], [.006, .003], .04, [.6, .4])))
    tr = new("claps", .30, .15)
    for t in AT["claps"]:
        tr.put(t, burst(rng, .06, .008, 900, 5200, .0005), pan=-.5)
    tr = new("nose", .25, .10)
    for i, t in enumerate(AT["nose"]):                                                      # pock, pock, pock: every block higher
        m = pick(notes.ladder(t, 60, 88), 1 + 2 * i, 0)
        tr.put(t, lay(plop(hz(m), .8, .040, .5), wood(rng, 420 + 60 * i, .5, .5, 2800)), pan=.1 + .1 * i)
    t = AT["ping"]
    new("ping", .15, .25).put(t, lay(spring(pick(notes.ladder(t, 74, 90), 2, 0), .55, .8), knock([2300, 4400], [.004, .002], .03, [.6, .4])), pan=.15)
    tr = new("bits", .30, .10)
    for i in range(9):
        tr.put(AT["bits"] + .30 * rng.beta(1.2, 1.8), wood(rng, rng.uniform(320, 700), rng.uniform(.3, .8), .5, 3000, .2), pan=side(.3, .3))
    a, z = AT["logs"]
    tr = new("logs", .15, .20).put(a, S.whoosh(z - a - .16, .30, (200, 720, 300), 360, 1.0, .12, (.5, -.5), .7, 1.4))
    for i in range(4):
        tr.put(a + .09 + .075 * i, lay(wood(rng, 128 + 9 * i, .9, 1.3, 900), thump(110, 60, .06, .4, .02) * .6), pan=.4 - .25 * i)
    # f. the wall of thoughts, the slate
    rng = dice("f")
    t = AT["eyes"]
    new("eyes", .10, .20).put(t, plop(520, .8, .022, .8), pan=-.15).put(t + .035, plop(640, .8, .022, .8), pan=-.05)
    tr = new("wall", .25, .10)
    for i, t in enumerate(sorted(AT["high"] + AT["low"])):                                  # a thought pops out of his head, .3 s later it sits in the wall as a stone
        high = t in AT["high"]
        p = clip(-.5 + ((i * 5) % 11) / 10)
        tr.put(t - .30, plop(rng.uniform(420, 900), .40, .020, 1.1), pan=-.4)
        tr.put(t, lay(slab(rng, rng.uniform(420, 620) if high else rng.uniform(280, 440), .8, 1.6), thump(150 if high else 128, 76, .040, .25, .015) * (.5 if high else .8)), pan=p)
    for name, v in (("main_stone", 1.0), ("last_stone", 1.1)):                              # between their noses; the one that shuts the hole
        t = AT[name]
        new(name, .25, .20).put(t - .003, lay(slab(rng, 300, 1.0, 2.2), slab(rng, 214, .9, 2.4), thump(124, 50, .11, .6, .03) * 1.3 * v, burst(rng, .2, .022, 160, 1800, .001) * .5))
    tr = new("knocks", .25, .10)
    for t in AT["knocks"]:
        tr.put(t, lay(slab(rng, 620, .8, 1.4), thump(210, 120, .025, .15, .012) * .7), pan=.15)
    tr = new("puffs", .10, .25)
    for i, t in enumerate(AT["puffs"]):
        tr.put(t, lay(plop(240 + 70 * i, .8 + .3 * (i == 3), .030 + .02 * (i == 3), .7), burst(rng, .2, .030 + .03 * (i == 3), 400, 2600, .006) * .5), pan=.1 * i)
    t = AT["sit_f"]
    new("sit_f", .20, .10).put(t, pat(rng, 110, 800, .9, .028)).put(t - .05, cloth(rng, .20, 300, 2400, .4, 1))
    tr = new("drawing", .25, .08)                                                           # the chalk draws what she sees in him
    for a, z in AT["drawing"]:
        q = a
        while q < z:
            d = rng.uniform(.035, .06)
            s = ticks(None, d)
            c = rng.uniform(2400, 4000)
            tr.put(q, eq(rng.normal(size=len(s)), ("hp", .6 * c), ("lp", 1.7 * c)) * np.sin(np.pi * s / d) ** .6 * .5, pan=-.3).put(q, knock([1250, 2700], [.005, .003], .03, [.4, .25]), pan=-.3)
            q += d + rng.uniform(.005, .03)
    a, z = AT["push"]
    s = ticks(None, z - a - .02)
    new("push", .25, .15).put(a, eq(rng.normal(size=len(s)), ("hp", 180), ("lp", 1500)) * (.4 + .6 * np.abs(np.sin(2 * np.pi * 17 * s))) * np.sin(np.pi * s / s[-1]) * .5, pan=-.3).put(z, lay(thump(120, 58, .08, .5, .03) * 1.2, slab(rng, 320, .5, 1.4)), pan=-.4)
    t = AT["duck"]
    new("duck", .15, .10).put(t, plop(760, .7, .022, -.4), pan=-.4)
    a, z = AT["cloud"]
    new("cloud", .10, .30).put(a, S.whoosh(z - a, .30, (420, 1200, 2100), 371, 1.05, .11, power=1.5))
    # h. the mirrors
    rng = dice("h")
    t = AT["alone"]
    tr = new("alone", .10, .50).put(t - .03, S.whoosh(.05, .40, (1700, 900, 400), 380, 1.0, .13) * .7)
    for q in t + .35 * rng.beta(1, 2, 14):
        tr.put(q, slab(rng, rng.uniform(1500, 4200), rng.uniform(.2, .6), .8), pan=side(.7))
    tr = new("mirrors", .10, .50)
    for i, t in enumerate(AT["mirrors"]):
        stair = notes.ladder(t, 62 + 5 * i, 98)
        for j in range(12):                                                                 # frame after frame round him
            p = float(np.sin(2 * np.pi * j / 12))
            tr.put(t + .027 * j, lay(knock([1900, 4300], [.005, .002], .04, [.6, .4]), glass(pick(stair, j % 6, i), .28, .7, .004)) if j < 12 else 0, pan=.8 * p)
        tr.put(t, thump(110, 60, .10, .5, .03) * .7)
    a, z = AT["peeps"]
    tr = new("peeps", .05, .40)
    for i in range(46):                                                                     # eyes open in the dark, a few, then very many
        q = a + (z - a) * (i / 46) ** .55
        tr.put(q, plop(rng.uniform(260, 620), .55, .018, .9), pan=side(.8))
    tr = new("turns", .15, .40)
    for i, t in enumerate(AT["turns"]):                                                     # he spins round: soles on glass
        tr.put(t, lay(knock([880, 2050, 3700], [.010, .006, .003], .06, [.6, .4, .25]), pat(rng, 150, 1200, .8, .014)), pan=(-.2, .2, 0)[i]).put(t - .03, cloth(rng, .16, 420, 3200, .35, 1))
    t = AT["arms"]
    new("arms", .30, .05).put(t - .05, cloth(rng, .24, 260, 2600, 1.0, 2))
    t = AT["lean_in"]
    tr = new("lean_in", .10, .45).put(t - .03, creak(rng, .55, 130, 82, 1.0, 20), pan=-.4).put(t + .02, creak(rng, .50, 180, 110, .8, 24), pan=.45)
    tr.put(t, rumble(rng, .50, 190, .7, .10, .12))
    a, z = AT["crack_run"]
    tr = new("crack_run", .10, .35)
    for i in range(20):
        tr.put(a + (z - a) * (i / 20) ** 1.1, lay(clink(rng, rng.uniform(2200, 6000), .8, .5), slab(rng, rng.uniform(1600, 4200), .6, .6)), pan=side(.5))
    tr.put(a - .002, burst(rng, .10, .010, 1500, 10000, .0003) * .9)
    t = AT["smash"]
    tr = new("smash", .10, .45).put(t - .002, lay(thump(140, 48, .16, .9, .03) * 1.1, burst(rng, .4, .050, 900, 9500, .0004) * 1.1))
    for i in range(70):
        tr.put(t + .50 * rng.beta(.8, 2.6), clink(rng, rng.uniform(1500, 6200), rng.uniform(.15, .7), rng.uniform(.6, 1.6)), pan=side(.7))
    # i. two islands
    rng = dice("i")
    t = AT["wide"]                                                                          # the glass falls away, then only wind
    tr = new("wide", .05, .40).put(t - .10, S.whoosh(.16, .90, (900, 520, 300), 390, 1.0, .30, power=1.2) * .8)
    for i in range(26):
        tr.put(t + .40 * rng.beta(1, 2), clink(rng, rng.uniform(1400, 4600), rng.uniform(.15, .5), 1.2), pan=side(.7))
    crumbs(rng, new("trickle", .10, .50), *AT["trickle"], 16, 900, 3600, .8)
    new("knees", .20, .10).put(AT["knees"], pat(rng, 120, 900, .9, .024), pan=.35).put(AT["knees"] - .05, cloth(rng, .16, 400, 2600, .4, 1), pan=.35)
    t = AT["split"]
    tr = new("split", .10, .45).put(t - .004, lay(thump(120, 42, .20, 1.0, .04) * 1.5, burst(rng, .4, .045, 140, 2600, .001) * .9)).put(t, rumble(rng, .70, 230, 1.2, .02, .14))
    for i in range(26):
        tr.put(t + .34 * rng.beta(1, 1.5), slab(rng, rng.uniform(320, 1900), rng.uniform(.4, 1), 1.3), pan=side(.4))
    tr = new("jerks", .10, .45)
    for i, t in enumerate(AT["jerks"]):
        v = 1 - .14 * i
        tr.put(t - .004, lay(thump(104, 46, .12, .6, .03) * 1.2, slab(rng, 300, .7, 1.8)) * v).put(t, rumble(rng, .34, 260, .9 * v, .01, .08)).put(t + .02, creak(rng, .22, 150, 105, .8 * v, 22), pan=side(.3))
        crumbs(rng, tr, t + .02, t + .4, 10, 500, 2400, .45 * v)
    t = AT["board"]
    tr = new("board", .15, .35).put(t - .002, lay(wood(rng, 210, 1.0, 1.0, 2600), burst(rng, .08, .010, 900, 7000, .0004)))
    for q in (.03, .05, .09, .14):
        tr.put(t + q, knock(rng.uniform(900, 3600, 3), [.006, .004, .002], .05, [.6, .4, .3]) * .6, pan=side(.3))
    stair = notes.ladder(t, 57, 76)
    tr.put(t + .01, string(pick(stair, 3, 0), .5, .8), pan=-.4).put(t + .05, string(pick(stair, 1, 0) - .3, .4, .7), pan=.4)
    a, z = AT["through"]
    new("through", .05, .40).put(a, S.whoosh(z - a, .22, (260, 1000, 480), 391, 1.05, .09, power=1.8))
    # j. the play
    rng = dice("j")
    t = AT["back"]
    tr = new("back", .20, .25).put(t - .04, S.whoosh(.05, .34, (1000, 520, 300), 400, .9, .12) * .6).put(t + .12, creak(rng, .30, 320, 250, .5, 28), pan=.2)
    tr = new("dance", .30, .15)
    for i, t in enumerate(AT["dance"]):                                                     # four small feet in a cardboard boat
        if i < 5:                                                                           # from the lamp click on she dances alone
            tr.put(t, boot(rng, 190 + 24 * (i % 2), .9), pan=-.2)
        tr.put(t + .017, boot(rng, 236 - 16 * (i % 2), .7), pan=.2)
    t = AT["twirl"]
    tr = new("twirl", .15, .20).put(t - .04, cloth(rng, .34, 480, 4600, 1.0, 3))
    for j in range(6):
        tr.put(t + .045 * j, bell(pick(notes.ladder(t, 76, 98), j, 0), .24, .7, .9), pan=-.3 + .12 * j)
    tr = new("pops", .15, .25)
    for i, t in enumerate(AT["pops"]):                                                      # paper out of two small tubes
        tr.put(t, lay(plop(420, .8, .020, 1.2), burst(rng, .10, .014, 500, 5200, .0008) * .6), pan=(-.4, .4)[i]).put(t + .05, burst(rng, .5, .16, 2600, 9000, .05) * .12, pan=(-.4, .4)[i])
    a, z = AT["light"]
    tr = new("light", .15, .50).put(a, creak(rng, z - a - .05, 420, 520, .22, 34), pan=-.3)
    tr.put(z - .004, lay(knock([260, 620, 1400, 2900], [.040, .022, .010, .004], .3, [.9, .7, .5, .3]), thump(120, 60, .10, .6, .02) * 1.2))
    a, *slaps = AT["panels"]
    tr = new("panels", .15, .35).put(a, creak(rng, .24, 95, 150, 1.0, 22), pan=-.3).put(a + .03, creak(rng, .20, 130, 190, .8, 26), pan=.35)
    tr.put(a, S.whoosh(.16, .22, (150, 420, 210), 401, .9, .10, (-.5, .5)) * .8)
    for i, t in enumerate(slaps):                                                           # six tall boards turn their backs and slap shut from left to right
        tr.put(t - .004, lay(wood(rng, 112 + 9 * i, .8, 1.2, 1100), thump(104, 56, .07, .4, .03) * .6), pan=-.6 + .24 * i)
    a, z = AT["string"]
    tr = new("string", .15, .15)
    for q in np.arange(a, z, .034):                                                         # a small wheel lets the string down
        tr.put(q, knock(np.array([1500, 3300]) * rng.uniform(.95, 1.05), [.005, .003], .03, [.5, .3]) * .6, pan=.05)
    for q, m in ((z, 93), (z + .035, 96), (z + .075, 91)):
        tr.put(q, bell(m + TUNE, .22, .5, 1.6), pan=.05)
    tr.put(AT["mask_on"] - .03, S.whoosh(.03, .14, (700, 2400, 3800), 403, .8, .05) * .5)      # the string whips up again
    new("mask_on", .30, .10).put(AT["mask_on"], lay(wood(rng, 370, .8, .7, 2400), knock([1700, 3400], [.005, .003], .04, [.4, .3])))
    new("mask_off", .30, .10).put(AT["mask_off"], lay(wood(rng, 300, .6, .7, 1800), burst(rng, .10, .018, 300, 1800, .004) * .4))
    tr = new("dominoes", .20, .30)
    for i, t in enumerate(AT["dominoes"]):                                                  # thin plywood falls flat on a hollow floor
        tr.put(t - .15, flap(rng, .15, 7, 200, 1600, .5), pan=(-.6, .5, -.3, .3)[i])
        tr.put(t, lay(wood(rng, 150 - 12 * i, 1.0, 1.4, 1500), thump(125, 58, .10, .6, .03), burst(rng, .2, .022, 200, 3200, .001) * .7), pan=(-.6, .5, -.3, .3)[i])
    tr = new("strings_off", .15, .25)
    for t, m in zip(AT["strings_off"], (74, 69)):                                           # the two strings of the moon
        tr.put(t, string(m + TUNE, .9, .4, .5, 1.6), pan=.3)
    a, z = AT["canvas"]
    new("canvas", .10, .25).put(a, S.whoosh(z - a - .04, .26, (180, 700, 260), 402, 1.0, .09, power=1.7)).put(z - .12, flap(rng, .40, 9, 150, 2200, 1.0)).put(z - .02, thump(112, 54, .10, .5, .03) * .9)
    # l. he sees us
    rng = dice("l")
    a, z = AT["drape"]                                                                      # the canvas slides away downwards
    new("drape", .10, .20).put(a, S.whoosh(z - a, .20, (900, 480, 220), 404, .9, .10) * .7).put(a, cloth(rng, z - a + .1, 240, 2600, .8, 2))
    tr = new("hops_l", .20, .20)
    for i, t in enumerate(AT["hops_l"]):
        tr.put(t, pat(rng, 260 + 20 * (i % 2), 1500, .8, .016), pan=.35 - .08 * i)
    tr = new("steps", .20, .45)
    for i, t in enumerate(AT["steps"]):
        tr.put(t, boot(rng, 180 + 16 * i, 1.0), pan=-.05 + .1 * i)
    t = AT["tap"]                                                                           # his finger on our glass: near, dry, everything else is far away
    tr = new("tap", .25, .10).put(t - .002, lay(knock([610, 1340, 2480, 4100], [.028, .016, .008, .004], .3, [1, .7, .45, .25]), thump(210, 120, .030, .2, .012) * .8))
    tr.put(t + .004, glass(pick(notes.ladder(t, 76, 88), 1, 0), .16, 1.2, .003))
    tr = new("clack", .25, .25)
    for t, v in zip(AT["clack"], (1.0, .4)):                                                # the wooden mask on the boards
        tr.put(t - .003, lay(wood(rng, 330, 1.0, 1.0, 2600), knock([1500, 3100], [.007, .004], .06, [.5, .3]), thump(128, 70, .05, .3, .02) * .7) * v, pan=.15)
    new("hand", .30, .10).put(AT["hand"], pat(rng, 150, 1200, .9, .018), pan=.2).put(AT["hand"] + .30, cloth(rng, .16, 320, 2400, .4, 1))
    tr = new("off", .15, .40)
    for t0, n in zip(AT["off"], (5, 3)):
        for i in range(n):
            tr.put(t0 + .021 * i, knock([360, 860, 1700], [.014, .008, .004], .1, [.7, .5, .35]) * .8, pan=(-.7, .7, -.35, .35, 0)[i])
    a, z = AT["swing"]
    tr = new("swing", .10, .35).put(a, S.whoosh(z - a - .06, .16, (300, 900, 1500), 410, 1.0, .06, power=1.3) * .7)
    for i in range(40):                                                                     # lamps run along the truss on small wheels and hook in
        q = a + (z - a) * (i + rng.random()) / 40
        tr.put(q, knock(np.array([1100, 2500, 4300]) * rng.uniform(.9, 1.1), [.006, .004, .002], .04, [.5, .4, .25]) * rng.uniform(.3, .9), pan=clip(-.7 + 1.4 * i / 40 + rng.normal(0, .15)))
    new("asleep", .10, .15).put(AT["asleep"] + .02, plop(300, .6, .030, -.35), pan=.1)
    tr = new("letters", .15, .35)
    for i, t in enumerate(AT["letters"]):                                                   # every letter switches on, one step higher
        tr.put(t - .003, lay(knock([520, 1240, 2500], [.012, .007, .004], .08, [.7, .5, .35]), bell(pick(notes.ladder(t, 69, 93), i % 6, 0), .20, .6, 1.4)), pan=-.6 + .2 * (i if i < 6 else 2 * (i - 6)))
    A, B = AT["name"]
    tr = new("name1", .10, .45).put(A - .02, S.tone([57 + TUNE, 64 + TUNE], 1.2, .05, rng, .22) * .34)
    tr.put(A - .008, lay(knock([420, 980, 1900], [.022, .012, .006], .15, [.8, .6, .4]), thump(130, 66, .08, .5, .03) * .9))
    for j, m in enumerate((76, 81, 84)):
        tr.put(A + .010 * j, bell(m + TUNE, .50, 1.2, 1.5), pan=(-.35, .35, 0)[j])
    tr = new("name2", .10, .55).put(B - .02, S.tone([57 + TUNE, 64 + TUNE, 69 + TUNE], 1.8, .05, rng, .22) * .34)
    tr.put(B - .008, lay(knock([360, 840, 1700], [.026, .014, .006], .15, [.8, .6, .4]), thump(118, 50, .14, .8, .04) * 1.2))
    for j, m in enumerate((81, 84, 88, 93, 96)):
        tr.put(B + .012 * j, bell(m + TUNE, .50 - .03 * j, 1.5, 1.8), pan=(-.45, .45, -.25, .25, 0)[j])
    t = AT["bolt"]                                                                          # our own small bolt: a spark and two high tones
    s = ticks(None, .13)
    zip_ = eq((rng.random(len(s) // 160 + 1) > .4).repeat(160)[:len(s)] * np.sin(2 * np.pi * np.cumsum(np.interp(s, [0, .13], [1600, 5200])) / SR), ("hp", 1100), ("lp", 9000)) * np.sin(np.pi * s / .13)
    tr = new("bolt", .05, .45).put(t - .11, zip_ * .35, pan=.2).put(t - .004, lay(knock([1900, 3600, 6300], [.004, .0025, .0015], .04, [.6, .5, .4]), burst(rng, .05, .008, 2500, 9000, .0004) * .4), pan=.2)
    tr.put(t + .010, glass(88 + TUNE, .42, 1.2, .004), pan=.2).put(t + .040, glass(93 + TUNE, .30, 1.1, .004), pan=.3)
    new("lean", .20, .10).put(AT["lean"], cloth(rng, .30, 220, 2200, 1.0, 2), pan=.1)
    return out


def beds(rng):
    """Quiet air in every place; the song covers most of it."""
    low = lambda top: (lambda f, t: 1 / (1 + (110 / f) ** 2) / (1 + (f / top) ** 2))
    windy = lambda c, w: (lambda f, t: np.exp(-.5 * (np.log2(f / (c + .3 * c * np.sin(1.9 * t))) / w) ** 2) * (.65 + .35 * np.sin(1.3 * t + 1)))
    J = [mid / 30 for *_, mid, _ in timing.CONFIG["seams"]]
    rng = dice("beds")
    hill = S.bed(0, J[0], windy(420, .8), 501, (.05, .1), .9, .2)
    for q in np.arange(.1, J[0] - .1, .131):                                                # crickets, far away
        if int(q / .52) % 2 == 0:
            s = ticks(None, .035)
            hill.put(q, np.sin(2 * np.pi * 4300 * s) * np.sin(np.pi * s / .035) ** 2 * .05, pan=-.6)
    cave = S.bed(J[0], J[1], low(300), 502, (.1, .1), .8, .3)
    for q in (4.45, 5.10, 5.32):                                                            # drops
        cave.put(q, S.bubble(900, .5, rng, .020, .8), pan=.6)
    meadow = S.bed(J[4], J[5], windy(700, .9), 506, (.15, .2), .9, .2)
    for t0 in (17.2, 19.5, 20.7):                                                           # one bird in the pink tree
        meadow.put(t0, bird(rng, [(.09 * i, .06, 3300 + 120 * i, 4100) for i in range(3)], .16), pan=-.6)
    return {"hill": hill, "cave": cave, "street": S.bed(J[1], J[2], low(500), 503, (.1, .1), .9, .2), "canyon": S.bed(J[2], J[3], windy(380, .8), 504, (.1, .15), 1.0, .3),
            "workshop": S.bed(J[3], J[4], low(260), 505, (.15, .1), .6, .15), "meadow": meadow, "hall": S.bed(J[5], J[6], windy(210, .5), 507, (.1, .03), 1.0, .3),
            "sky": S.bed(J[6], J[7], windy(560, .7), 508, (.1, .2), 1.0, .35), "stage": S.bed(J[7], J[8], low(320), 509, (.15, .15), .8, .15), "studio": S.bed(J[8], timing.FILM["length"], low(300), 510, (.2, .3), .8, .15)}


def backing(stems=None):
    raise SystemExit("this film is made for the song in lyrics/; there is no music of our own for it")


def clear(x, data, gap=9.6, band=(200, 4000)):
    """No effect covers a sung word: while a word is sung the effects stay `gap` dB under it (mix.py plays them 4 dB softer, the song at -16)."""
    path = os.path.join(timing.PROJECT, "lyrics", "song_cut.wav")
    if not os.path.exists(path):
        return x
    song = M.sf.read(path, dtype="float32")[0][:N]
    sos = M.signal.butter(4, band, "bandpass", fs=SR, output="sos")
    s, f = ((M.signal.sosfiltfilt(sos, y, axis=0) ** 2).mean(1) for y in (song * db(-16 - loud(song)), x * db(-4.0)))
    g = np.ones(N)
    for w in (w for line in data["lines"] for w in line["words"]):
        a, z = int(w["t0"] * SR), int(w["t1"] * SR)
        room = (s[a:z].mean() * 10 ** (-gap / 10) / (f[a:z].mean() + 1e-14)) ** .5
        g[a:z] = np.minimum(g[a:z], max(room, .25))
    n = int(.03 * SR)
    g = np.convolve(np.pad(g, n // 2, mode="edge"), np.hanning(n + 3)[1:-1] / np.hanning(n + 3).sum(), mode="valid")[:N]
    return x * np.pad(g, (0, N - len(g)), mode="edge")[:, None]


def effects(key=None, data=None, stems=None, report=True):
    """The whole effects track, stereo, 48 kHz, as long as the film."""
    data, notes, rng = data or timing.load(), Chords(), np.random.default_rng(114)
    dry, near, far = (np.zeros((N, 2), np.float32) for _ in range(3))

    def add(name, tr, lufs, a, b, cut=110):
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

    for name, (tr, lufs, a, b) in words(data, notes, rng).items():
        add(name, tr, lufs, a, b, 100)
    for name, (tr, a, b) in moves(notes, rng).items():
        add(name, tr, LEVELS[name], a, b, CUT.get(name, 110))
    for name, tr in beds(rng).items():
        add("bed_" + name, tr, LEVELS[name], 0, 0, CUT.get(name, 90))
    x = dry + eq(M.reverb(near, M.space(.6, 201, .9, .55, .004, .7, 7000, .5)), ("hp", 170)) + eq(M.reverb(far, M.space(2.2, 202, 1.0, .4, .02, .4, 6500, 1.3)), ("hp", 220))
    side = eq(((x[:, 0] - x[:, 1]) / 2)[:, None], ("hp", 130, .6))[:, 0]
    x = np.stack([x.mean(1) + side, x.mean(1) - side], 1)
    x = eq(x, ("bell", 3300, -1.5, .7), ("high", 8500, -2.0))                           # nothing sharp next to the voice
    t = np.arange(N) / SR
    x *= np.interp(t, [0, .002, *AT["fade"]], [0, 1, 1, 0])[:, None]
    x = clear(x, data)
    if report:
        print(f"effects: {sum(len(l['words']) for l in data['lines'])} words in {len(WORDS)} materials, {len(LEVELS)} moves and beds, {loud(x):.1f} LUFS")
    return x.astype(np.float32)
