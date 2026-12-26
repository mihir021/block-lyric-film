"""Sample opening, 5 s, own placeholder words. It shows the three things the best openings have in common; replace places, person and words.

    0.00  the first picture already moves: somebody falls through a shaft of blocks, the lens falls with him, light above, walls rush past
    1.75  he lands in a heap of leaves, the lens swings from straight down to level (no cut: shaft and valley are one world)
    2.35  flight through four gates; the next gate, its word and the colour of the next land are seen through the one before

Calm middle, fast edges: words and person stay near the middle of the picture (falling words keep their distance to the lens, gates lie on
the line of flight), walls and posts race past at the sides. So the film is fast and every word can still be read.
"""
import math

import numpy as np

import blocks as B
import folk as K
import letters
import look
import mats
import mood
import sets as T
import stage as S
import town

F0, F1 = 0, 151
LAND, UP, RUN = 1.75, 62 / 30, 2.45                                   # he hits the leaves, jumps out of them, runs (a jump starts ON a frame, otherwise the half frames show a kink)
FALL, TOP = 22.0, 40.0                                                 # blocks a second, height at the start
GATES = (11, 19, 26, 34)                                               # y of the four gates; the next board is seen under the one in front (low lens)
WAIT = 48                                                              # y of the one who waits
SPEED, START = 13.0, -7.0                                              # the lens: blocks a second along y, place at 2.25 s
LANDS = (("turf", "pine"), ("turf", "blossom"), ("trail", "amberleaf"), ("frost", "pine"), ("frost", "blossom"))
DAWN = dict(mood.DAY, zenith="#2C5FC4", middle="#F0A67E", horizon="#FFE2B0", dir=(.12, 1, .22), size=.075, glare=4.0, disc="#FFE9A6", halo="#FFB866", halo_power=.6,
            key=((-.6, -.7, .8), "#FFE2BC", 3.2), rim=((.3, .9, .4), "#FFB98A", 1.6), fog=("#F3C9B0", "#FFE0B0", .006))


def height(t):
    """Height of the falling person."""
    return max(TOP - FALL * t, 1.4)


def lens_y(t):
    return START + SPEED * (t - 2.25)


def shaft(p):
    """A square chimney of blocks with rings of lamps; every few blocks another layer of the earth."""
    t = town.Town(14, 14, 62, (-7, -7, 9), 3)
    w, r = t.w, np.random.default_rng(4)
    layers = ("glacier", "crag", "crag_moss", "logs", "sootbrick", "loam", "crag", "sootbrick")
    for z in range(9, 70):
        w.fill((-7, -7, z), (7, 7, z + 1), layers[(z // 5) % len(layers)])
        w.fill((-4, -4, z), (4, 4, z + 1), None)
        for _ in range(3):                                             # loose steps in the wall
            a, s = r.integers(-4, 4), r.integers(0, 4)
            x, y = ((a, -4), (a, 3), (-4, a), (3, a))[s]
            w.fill((x, y, z), (x + 1, y + 1, z + 1), layers[(z // 5 + 1) % len(layers)])
    for z in range(13, 68, 5):
        for x, y in ((-4, -4), (3, 3), (-4, 3), (3, -4)):
            w.fill((x, y, z), (x + 1, y + 1, z + 1), "litpane")
            t.lamp(x * .7, y * .7, z + .5, 1.6, 8, parts=False)
    t.build("shaft", p)


def valley(p):
    """A straight way through four lands, trees on both sides, a gate with a dark board between two lands."""
    t = town.Town(40, 84, 24, (-20, -18, -3), 5)
    w, r = t.w, np.random.default_rng(6)
    edges = (-18, *GATES, 66)
    for (ground, tree), y0, y1 in zip(LANDS, edges, edges[1:]):
        w.fill((-20, y0, -3), (20, y1, 0), ground)
        for y in range(y0, y1):
            for s in (-1, 1):
                for k, x in enumerate((7, 11, 15)):                    # steps of a hill beside the way
                    w.fill((min(s * x, s * 20), y, 0), (max(s * x, s * 20), y + 1, k + 1 + int(r.random() < .3)), ground)
        for y in range(y0 + 2, y1 - 1, 4):
            for s in (-1, 1):
                t.tree(int(s * r.integers(6, 9)), y + int(r.integers(0, 2)), tree, int(r.integers(6, 9)))
    w.fill((-2, -8, -1), (2, 66, 0), "cobbleway")
    for y in GATES:
        for x in (-4, 3):
            w.fill((x, y, 0), (x + 1, y + 1, 7), "logs")
        w.fill((-4, y, 6), (4, y + 1, 7), "timber_dk")
        t.s.put([(-3, 3, .30, .55, 3.75, 5.95, "ink"), (-3.1, 3.1, .25, .60, 5.9, 6.05, "gold"), (-3.1, 3.1, .25, .60, 3.65, 3.8, "gold")], (0, y, 0))
        for x in (-3.4, 3.4):
            t.lantern(x, y - .3, 5.6, 1.2, 1.4, 8)
    w.fill((-5, WAIT - 3, 0), (5, WAIT + 5, 1), "greystone")                                      # steps and a gate of light at the end
    w.fill((-4, WAIT - 1, 1), (4, WAIT + 5, 2), "greystone")
    for x in (-5, 4):
        w.fill((x, WAIT + 2, 0), (x + 1, WAIT + 3, 9), "logs")
        t.lantern(x + .5, WAIT + 1.6, 7.6, 1.6, 2.0, 10)
    w.fill((-5, WAIT + 2, 8), (5, WAIT + 3, 9), "timber_dk")
    t.build("valley", p, (.05, .05, .07))


def falling_words(p):
    """Line 1: the letters fall with him and come slowly nearer, so they can be read while the walls race."""
    P = letters.Phrase(1, 1, 4, rows=(2, 2), width=3.0, tall=1.2, lead=.12, early={3: .2, 4: .3}).place((0, 0, 0), up=(0, 1, 0))
    shift = lambda t: np.array([0, 1.55 - .10 * t, height(t) + .9 + .5 * t])
    root = T.keyed(T.empty("falling_words"), F0, F1, lambda t: {"loc": shift(t)})
    P.crowd("words1", letters.model("bulb"), p["power"], out=1.74, move=lambda t: {"at": shift(t)}, light=(.8, 1.2), check=False)
    P.check("line 1", root, out=1.74)


def gate_words(p):
    """Line 2: one word on every gate."""
    for k, y in enumerate(GATES):
        P = letters.Phrase(2, k + 1, k + 1, rows=(1,), early={k + 1: .24}, width=4.0, most=.20, tall=1.3).place((0, y + .15, 4.85))
        P.crowd(f"words2{k}", letters.model("bulb"), p["power"], out=2.25 + (y - 4 - START) / SPEED, light=(.8, 1.2), check=False)
        P.check(f"line 2.{k + 1}")


def leaves(p):
    """The heap he falls into: blocks fly off when he lands and once more when he jumps out."""
    n, r = 260, np.random.default_rng(8)
    a, d = r.uniform(0, 2 * math.pi, n), 2.0 * np.sqrt(r.random(n))
    home = np.stack([d * np.cos(a), d * np.sin(a), .15 + (2.0 - d) * r.random(n) * .8], 1)
    v = np.stack([np.cos(a) * r.uniform(3, 8, n), np.sin(a) * r.uniform(1, 4, n), r.uniform(2, 6, n)], 1)
    tint = np.array([B.rgb(c) for c in ("#FF9C3A", "#FFC257", "#F2603C", "#FFE08A")])[r.integers(0, 4, n)]

    def pose(t):
        s = max(t - LAND, 0.0)
        q = home + v * s + np.array([0, 0, -9.0]) * s * s
        q[:, 2] = np.maximum(q[:, 2], .12)
        return {"at": q, "size": .30 * np.ones(n), "axes": S.turn_axes(a + 5 * min(s, .8) * np.sin(7 * a), 0), "power": np.ones(n)}
    S.Crowd("leaves", T.boxes([(-.5, -.5, -.5)], [(.5, .5, .5)], "amberleaf", (1, 1, 1), .10), n, pose, p["power"], tint=tint, shadow=True)


def person(p):
    d = K.nilo(p, (0, 0, TOP), 0)
    scarf = lambda t: K.flow(t, 125, 20, 1.6, 14)

    def falling(t, big=1.0):                                           # on his back, face to the lens, arms and legs row in the air
        w = math.sin(11 * t + 1.2) * big
        return K.merge(K.arm("L", 20 * w, 88 + 14 * w), K.arm("R", -20 * w, 88 - 14 * w), {"legL": (-20 - 18 * w, -14, 0), "legR": (-20 + 18 * w, 14, 0)}, K.face("gasp" if t < 1.0 else "beam", 1.12, .4, 6), scarf(t))

    def pose(t):
        if t < LAND:
            near = 1 - float(S.ease(t, .05, .75))                      # the film starts with his face, then he drops away from the lens
            return K.merge(falling(t), {"root": {"loc": (.25 * math.sin(2.1 * t), -1.1 - .75 * near, height(t) + 4.3 * near), "tilt": (-90 + 8 * math.sin(3 * t), 10 * math.sin(2.3 * t + .8)), "yaw": 0.0, "scale": 1.0}})
        soft = float(S.ease(t, LAND, LAND + .12))                      # sinks into the leaves, arms still spread
        rise, spin, up = (float(S.ease(t, UP + a * (RUN - UP), UP + b * (RUN - UP))) for a, b in ((0, .62), (.38, 1), (0, 1)))
        back, on = float(S.ease(t, 2.80, 3.12)), float(S.ease(t, 3.95, 4.30))                    # turns round to us, runs backwards and waves, turns again
        y = -1.1 * (1 - up) + up * (lens_y(t) + 7.5 - 1.4 * (back - on))
        side = 1.05 * float(S.ease(t, 2.35, 2.75) - S.ease(t, 4.1, 4.6))                          # beside the words, not in front of them
        z = height(LAND) * (1 - soft) + .5 * soft * (1 - up) + .7 * math.sin(math.pi * up) + up * .14 * abs(math.sin(math.pi * t / .16))
        run = K.merge(K.walk(t, .16, 1.25), K.face("beam", 1.05, .3))
        wave = K.merge(K.walk(t, .16, .8), K.face("beam", 1.05, .4, joy=3.3 < t < 3.55), K.arm("L", 0, 158 + 16 * math.sin(2 * math.pi * 3 * t)), K.arm("R", 20, 14))
        q = K.blend(run, wave, back - on)
        q = K.blend(falling(t, 1 - soft), q, up)
        q = K.merge(q, K.arm("L", 0, 60 * math.sin(math.pi * up)), K.arm("R", 0, 60 * math.sin(math.pi * up)))
        return K.merge(q, {"root": {"loc": (.25 * math.sin(2.1 * LAND) * (1 - up) + side, y, z), "tilt": ((-90 + 8 * math.sin(3 * LAND)) * (1 - rise), 10 * math.sin(2.3 * LAND + .8) * (1 - rise)), "yaw": 180 * (spin + back + on), "scale": 1.0}})
    d.act(F0, F1, pose)
    s = K.suri(p, (0, WAIT, 2), 0)                                     # somebody waits where the way ends
    s.act(F0, F1, lambda t: K.merge({"root": {"loc": (0, WAIT, 2 + .25 * abs(math.sin(math.pi * t / .5))), "yaw": 0, "scale": 1.7}}, K.stand(t), K.arm("R", 0, 145 + 20 * math.sin(2 * math.pi * 2 * t)), K.arm("L", 0, 145 - 20 * math.sin(2 * math.pi * 2 * t)), K.face("beam", 1.1, .3)))


def flight():
    c = S.Fly(fov=60, soft=.05, tight=True)
    for t in np.arange(-.1, LAND - .10, .1):
        c.key(t, (0, 0, TOP - FALL * t + 7.6), yaw=0, pitch=-89.5, roll=6 * math.sin(1.5 * t), fov=64, dist=9)
    c.key(LAND + .12, (0, -1.6, 9.0), yaw=0, pitch=-80, fov=62, dist=9)
    c.key(2.02, (0, -7.4, 4.4), yaw=0, pitch=-30, fov=60, dist=9)
    for t in np.arange(2.25, 5.3, .25):
        c.key(t, (.35 * math.sin(2.2 * t), lens_y(t), 1.15), yaw=.6 * math.sin(2.2 * t + 1), pitch=float(np.interp(t, (2.25, 2.5, 2.75), (-3.5, 4, 6))), roll=1.5 * math.sin(1.7 * t), fov=60, dist=16)
    return c


def build():
    look.use()
    p = look.paints("a")
    mood.Moods(DAWN).bake()
    mats.env_set("FogStart", 30.0)
    mats.env_set("GlowGain", 1.1)
    shaft(p)
    valley(p)
    leaves(p)
    person(p)
    falling_words(p)
    gate_words(p)
    c = flight()
    for name, a, b, w in (("fall", 0, 1.75, 150), ("walk", 2.2, 5.1, 90)):                                                     # a lamp for the face, travels with the lens
        q = S.lamp("face_" + name, (0, 0, 0), "#FFE2BC", w, .6, reach=12)
        q.data.specular_factor = 0
        T.keyed(q, F0, F1, lambda t: {"loc": c.at(t)[:3] + (np.array([1.2, -1.6, -1.2]) if t < LAND else np.array([1.5, 3.0, 1.0])), "hide": not a <= t <= b})
    c.bake("cam", F0, F1, clip=(.05, 900))
    return {"raytrace": True, "bloom": .4, "bloom_size": .5, "threshold": 1.2, "exposure": .2}
