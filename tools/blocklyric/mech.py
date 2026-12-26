"""When block-world things move: the timing of pistons, falling blocks, lamps, fuses, hovering things and ripples.

Only the timing is used, every model is our own.
All functions take the film time in seconds and work for one number or for arrays.
"""
import math

import numpy as np

TICK = 1 / 20.0


def _course(pull, drag, n=400):
    """Blocks fallen after every tick: speed = (speed + pull) x drag."""
    v, z, out = 0.0, 0.0, [0.0]
    for _ in range(n):
        v = (v + pull) * drag
        z += v
        out.append(z)
    return np.array(out)


BLOCK, BODY = _course(.04, .98), _course(.08, .98)                                  # loose sand; a person


def fall_time(blocks, course=BLOCK):
    """Seconds for a fall of `blocks` blocks (sand: 5 blocks .9 s, 10 blocks 1.2 s)."""
    return float(np.interp(blocks, course, np.arange(len(course)) * TICK))


def fall(t, land, blocks, course=BLOCK, pace=1.0):
    """Height above its place of a thing that drops `blocks` blocks and lands at `land`. pace > 1 falls faster than the real thing."""
    T = fall_time(blocks, course) / pace
    x = np.clip((np.asarray(t, float) - (land - T)) * pace, 0, None)
    return np.where(np.asarray(t) >= land, 0.0, blocks - np.interp(x, np.arange(len(course)) * TICK, course))


def piston(t, on, off=1e9, long=.10):
    """0 in .. 1 out. Three frames each way."""
    t = np.asarray(t, float)
    return np.clip((t - on) / long, 0, 1) * (1 - np.clip((t - off) / long, 0, 1))


def lamp(t, on, off=1e9):
    """A signal lamp: on at once, off a fifth of a second after the signal ends."""
    t = np.asarray(t, float)
    return ((t >= on) & (t < off + .2)).astype(float)


def hover(t, late=0.0):
    """A thing that waits to be picked up: (height in blocks, turn in degrees)."""
    t = np.asarray(t, float) + late
    return .1 + .1 * np.sin(2 * np.pi * t / math.pi), (t * 360 / (2 * math.pi)) % 360


def fuse(t, start, long=4.0):
    """White flash of a lit charge: half a second white, half a second plain; it swells in the last half second. -> (white, size)"""
    x = t - start
    if not 0 <= x < long:
        return 0.0, 1.0
    end = max(0.0, 1 - (long - x) / .5)
    return float((x % 1.0) < .5), 1 + .3 * end ** 4


def ripple(far, t, start, speed=20.0, reach=8.0, stay=1.5):
    """Light level of ground tiles `far` blocks from the middle when a ring of light runs outwards."""
    x = t - start - np.asarray(far, float) / speed
    return np.where((x < 0) | (np.asarray(far) > reach), 0.0, np.clip(1 - x / stay, 0, 1))


def cracks(t, start, end):
    """Breaking a block: picture 0..9, -1 before it starts, 10 when it is gone."""
    x = (t - start) / (end - start)
    return -1 if x < 0 else 10 if x >= 1 else int(x * 10)


def bead(t, start, way):
    """Share 0..1 of the way a small bead of light has done towards the one who collects it: slow, then very fast."""
    x = np.clip((np.asarray(t, float) - start) / max(way / 9.0, .12), 0, 1)
    return x * x * (1.6 * x - .6 * x * x)


def tone(step, steps=25):
    """Colour of a note from low to high, once round the colour circle, bright like enamel. -> (r, g, b) 0..1"""
    h = 2 * np.pi * (np.asarray(step, float) / (steps - 1) + .28)
    return np.clip(np.stack([.58 + .42 * np.cos(h + k) for k in (0, -2 * np.pi / 3, 2 * np.pi / 3)], -1), 0, 1)
