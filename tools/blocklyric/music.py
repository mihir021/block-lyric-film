"""The film's own music: an original 61-second piece in D major at 67.5 BPM.

Every sound is computed here from sines, noise and filters: no samples, no downloads, no existing tune.

    .venv/bin/python -I tools/blocklyric/music.py [--stems FOLDER]     -> projects/block-lyric/audio/backing.wav

How the piece is built
    Loop    Gmaj9 | F#m7  Bm9 | Em9 | A9sus  D/F#      it starts away from home and never quite lands
    Motif   D E A F#      two steps, a leap, a sigh. The leap grows with the film: A, then B, then D at the reveal
    Home    D in the bass on a downbeat is kept for bar 12 (the reveal) and bar 16 (the end)
    Colour  every place hands the tune to another instrument; "tick, tock" on wood is Tock's own sound

sfx.py imports the chords and the tools of this file, so the effects are always in tune with the music.
The piece above belongs to the first film. A project with its own sound.py (projects/<name>/sound.py, functions
backing() and effects()) is played from there; the tools of this file serve it too.
"""
import functools
import os
import sys
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")                                     # many small products: more threads only wait for each other
import numpy as np                                                                     # noqa: E402
import soundfile as sf                                                                 # noqa: E402
from scipy import fft, signal                                                          # noqa: E402
from scipy.ndimage import gaussian_filter1d                                            # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timing                                                                          # noqa: E402
from timing import bar                                                                 # noqa: E402

SR = 48000
LENGTH = timing.FILM["length"]
N = int(round(LENGTH * SR))
AUDIO = os.path.abspath(os.path.join(timing.PROJECT, "audio"))


# --- small tools ---------------------------------------------------------------------------------------
def db(x):
    return 10 ** (np.asarray(x, float) / 20)


def midi(name):
    """'F#4' -> 66"""
    pc = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[name[0]]
    return pc + name.count("#") - name[1:].count("b") + 12 * (int(name[-1]) + 1)


def hz(m):
    return 440.0 * 2 ** ((np.asarray(m, float) - 69) / 12)


def curve(points, n=None):
    """Automation in bars: [(bar, value), ...] -> one value per sample, straight lines in between."""
    b, v = zip(*points)
    return np.interp(np.arange(n or N) / SR, [bar(x) for x in b], v).astype(np.float32)


def rise(n, seconds):
    """Soft start without a corner: 0 -> 1, 98 % after 2 x seconds."""
    y, k = np.ones(n), min(n, int(6 * seconds * SR) + 1)
    y[:k] -= np.exp(-(np.arange(k) / SR / seconds) ** 2)
    return y


def spread_pan(p):
    """Equal-power pan, -1 left to 1 right -> (left, right)."""
    a = (np.clip(p, -1, 1) + 1) * np.pi / 4
    return np.stack([np.cos(a), np.sin(a)]) * 2 ** .5


def modes(f, a, d, n, ph=0.0):
    """Sum of decaying sines. f in Hz, d = decay per second, a = amplitude (P,) or (2, P) for stereo."""
    f, d, ph = (np.broadcast_to(np.asarray(v, float), np.shape(f)) for v in (f, d, ph))
    a = np.asarray(a, np.float32)
    keep = f < SR * .46
    s = (2j * np.pi * f - d)[keep] / SR
    size = 256
    grid = np.exp(np.outer(np.arange(-(-n // size)) * size, s) + 1j * ph[keep]).astype(np.complex64)
    fine = np.exp(np.outer(s, np.arange(size))).astype(np.complex64)
    out = [((grid * row[..., keep]) @ fine).imag.reshape(-1)[:n] for row in np.atleast_2d(a)]
    return out[0] if a.ndim == 1 else np.stack(out, 1)


def noise(n, shape, seed, width=1.0, win=1024):
    """Stereo noise with a moving spectrum: shape(f, t) = gain at f Hz and t seconds. width 0 = mono."""
    rng = np.random.default_rng(seed)
    hop, bins = win // 4, win // 2 + 1
    frames = (n // hop + 5 + 3) // 4 * 4
    f = np.maximum(np.fft.rfftfreq(win, 1 / SR), 1.0)[:, None]
    t = np.maximum((np.arange(frames) - 1.5) * hop / SR, 0)[None]
    g = (np.broadcast_to(shape(f, t), (bins, frames)).T * (win / 3) ** .5).astype(np.float32)
    w = np.hanning(win + 1)[:win].astype(np.float32)

    def one():
        z = rng.standard_normal((frames, bins, 2), np.float32).view(np.complex64)[..., 0]
        y = fft.irfft(z * g, win, axis=1) * w
        out = np.zeros(frames * hop + win, np.float32)
        for k in range(4):
            part = y[k::4].reshape(-1)
            out[k * hop:k * hop + len(part)] += part
        return out[win // 2:win // 2 + n]

    mid = one()
    side = one() if width else 0
    a, b = (1 - width / 4) ** .5, (width / 4) ** .5
    return np.stack([a * mid + b * side, a * mid - b * side], 1)


_HISS = np.random.default_rng(1).normal(size=N + SR) * 1e-10


def awake(x):
    """Adds noise at -200 dB: filters crawl on perfectly silent stretches (denormal numbers)."""
    h = _HISS[:len(x)] if len(x) <= len(_HISS) else np.resize(_HISS, len(x))
    return x + (h if x.ndim == 1 else h[:, None])


def eq(x, *bands):
    """Filters in a row: ("hp", 120), ("lp", 5000), ("bell", 300, -3, 1.0), ("low", 200, -2), ("high", 6000, 2)."""
    sos = []
    for kind, f, *rest in bands:
        g, q = (rest + [0, .707][len(rest):]) if kind in ("bell", "low", "high") else (0, rest[0] if rest else .707)
        A, w = 10 ** (g / 40), 2 * np.pi * f / SR
        c, s = np.cos(w), np.sin(w) / (2 * q)
        r = 2 * A ** .5 * s
        b, a = {
            "lp": ([(1 - c) / 2, 1 - c, (1 - c) / 2], [1 + s, -2 * c, 1 - s]),
            "hp": ([(1 + c) / 2, -1 - c, (1 + c) / 2], [1 + s, -2 * c, 1 - s]),
            "bp": ([s, 0, -s], [1 + s, -2 * c, 1 - s]),
            "bell": ([1 + s * A, -2 * c, 1 - s * A], [1 + s / A, -2 * c, 1 - s / A]),
            "low": ([A * (A + 1 - (A - 1) * c + r), 2 * A * (A - 1 - (A + 1) * c), A * (A + 1 - (A - 1) * c - r)],
                    [A + 1 + (A - 1) * c + r, -2 * (A - 1 + (A + 1) * c), A + 1 + (A - 1) * c - r]),
            "high": ([A * (A + 1 + (A - 1) * c + r), -2 * A * (A - 1 + (A + 1) * c), A * (A + 1 + (A - 1) * c - r)],
                     [A + 1 - (A - 1) * c + r, 2 * (A - 1 - (A + 1) * c), A + 1 - (A - 1) * c - r]),
        }[kind]
        sos.append(np.array(b + a) / a[0])
    return signal.sosfilt(np.array(sos), awake(x), axis=0).astype(np.float32)


K_WEIGHT = np.array([[1.53512485958697, -2.69169618940638, 1.19839281085285, 1, -1.69065929318241, .73248077421585],
                     [1, -2, 1, 1, -1.99004745483398, .99007225036621]])


def loud(x):
    """Loudness of a piece of sound in LUFS (BS.1770 weighting and gates)."""
    x = x if x.ndim > 1 else np.stack([x, x], 1) / 2 ** .5
    y = signal.sosfilt(K_WEIGHT, awake(np.concatenate([x, np.zeros((SR // 10, 2))])), axis=0) ** 2
    c = np.concatenate([[0], np.cumsum(y.sum(1))])
    size, hop = min(int(.4 * SR), len(y)), int(.1 * SR)
    i = np.arange(0, max(1, len(y) - size + 1), hop)
    p = (c[i + size] - c[i]) / size + 1e-20
    p = p[p > 10 ** ((-70 + .691) / 10)]
    if not len(p):
        return -99.0
    p = p[p > p.mean() / 10]
    return -.691 + 10 * np.log10(p.mean())


class Track:
    """One stereo strip as long as the film; sounds are laid into it. It remembers which part is in use."""

    def __init__(self):
        self.x, self.a, self.z = np.zeros((N, 2), np.float32), N, 0

    def put(self, t, y, gain=1.0, pan=0.0):
        i = int(round(t * SR))
        a, b = max(0, -i), min(len(y), N - i)
        if b > a:
            y = y[a:b] if y.ndim == 2 else y[a:b, None] * spread_pan(pan)[None]
            self.x[i + a:i + b] += (gain * y).astype(np.float32)
            self.a, self.z = min(self.a, i + a), max(self.z, i + b)
        return self

    def used(self, tail=.25):
        """The part with sound in it, plus a little room for filters to ring out."""
        return slice(min(self.a, self.z), min(N, self.z + int(tail * SR)))


# --- rooms ---------------------------------------------------------------------------------------------
def space(seconds, seed, low=1.0, high=.35, pre=.018, early=.5, dark=6500, size=1.0):
    """Impulse response of a room: shaped noise whose bass, middle and treble die away at their own speed,
    behind a handful of first reflections. Energy 1 per side."""
    n = int(min(seconds * max(low, 1) * 1.15, 6) * SR)

    def shape(f, t):
        rt = seconds * np.interp(np.log2(f / 1000), [-3, 0, 3], [low, 1.0, high])
        t = np.maximum(t - pre, 0)
        return 10 ** (-3 * t / rt) * (1 - np.exp(-t / (.016 * size))) / (1 + (f / dark) ** 2) / (1 + (130 / f) ** 2)

    late = noise(n, shape, seed, 1.0, 512).astype(float)
    late /= (late ** 2).sum(0) ** .5
    rng = np.random.default_rng(seed + 1)
    first = np.zeros((n, 2))
    for k in range(12):
        i = int((pre * .45 + size * (.004 + .0058 * k + rng.uniform(0, .004))) * SR)
        w = int(5 + 1.4 * k)
        first[i:i + w] += np.hanning(w + 2)[1:-1, None] / w * 2 * spread_pan((-1) ** k * rng.uniform(.3, .95)) * .84 ** k
    first /= (first ** 2).sum(0) ** .5
    return late * (1 - early ** 2) ** .5 + first * early


def reverb(x, ir):
    m = x.mean(1, keepdims=True)
    return signal.oaconvolve(.55 * m + .45 * x, ir, axes=0)[:len(x)].astype(np.float32)


def echo(x, delay, feedback=.42, times=5, cut=2600, lift=260):
    """Repeats that jump from side to side and get darker."""
    out, y = np.zeros_like(x), x
    for k in range(1, times + 1):
        y = eq(y[:, ::-1], ("lp", cut), ("hp", lift)) * feedback
        i = int(k * delay * SR)
        out[i:] += y[:len(x) - i]
    return out


# --- instruments ---------------------------------------------------------------------------------------
def _piano(m, v, dur, rng):
    """Felt piano: stiff-string partials on two or three strings that drift apart, a fast and a slow decay,
    a colour of its own for every key, and the soft thump of felt and wood."""
    f0, key = hz(m), np.random.default_rng(900 + int(m))
    k = np.arange(1, max(3, min(36, int(7500 / f0))) + 1)
    f = k * f0 * np.sqrt(1 + (np.exp(-.0847 * m - 5.82) + np.exp(.0926 * m - 13.64)) * k * k)
    cut = 430 + 1500 * v ** 1.5 + .55 * f0
    a = np.abs(np.sin(np.pi * k * .121)) ** .8 / k ** .5 / (1 + (f / cut) ** 2) ** 1.1 * db(key.normal(0, 2.0, len(k)))
    d = .95 * 2 ** ((m - 60) / 19) * (1 + .40 * (f / 1000) ** 1.15) * np.exp(key.normal(0, .2, len(k)))
    strings = 3 if m > 50 else 2
    cents = np.concatenate([key.normal(0, .55, strings), key.normal(0, .8, 1)])
    F = np.concatenate([f * 2 ** (c / 1200) for c in cents])
    A = np.concatenate([a * .78 / strings] * strings + [a * .28])
    D = np.concatenate([d * w for w in key.uniform(.9, 1.15, strings)] + [d * .3])
    n = int(min(dur + .7, 7.5 / D.min()) * SR)
    where = np.clip((m - 64) / 44, -.42, .42) + key.normal(0, .22, len(F))
    y = modes(F, A * spread_pan(where), D, n, rng.uniform(-.5, .5, len(F)))
    t = np.arange(n) / SR
    y *= (rise(n, .0028 + .0045 * (1 - v)) * np.exp(-np.maximum(t - dur, 0) / (.085 + .09 * (m < 52))))[:, None]
    w = min(n, int(.22 * SR))                                                           # felt and wood
    y[:w] += modes(key.uniform(75, 520, 10), key.normal(0, .030, 10) * spread_pan(key.uniform(-.5, .5, 10)), key.uniform(26, 60, 10), w)
    c = min(n, int(.03 * SR))
    puff = signal.lfilter([.22], [1, -.78], rng.normal(size=c)) * np.exp(-t[:c] / .0055) * rise(c, .001)
    y[:c] += puff[:, None] * .030 * (.4 + v)
    return y


def _music_box(m, v, dur, rng):
    """Steel comb in a small wooden box: nearly pure tone, a slightly detuned twin, a short clank, a pluck."""
    f, key = hz(m), np.random.default_rng(300 + int(m))
    r = np.array([1, 1.0011 + key.uniform(0, .0007), 2.003, 3.01, 6.27])
    a = np.array([1, .62, .075, .035, .10 * v])
    tau = np.array([1.05, 1.3, .38, .2, .075]) * (1000 / f) ** .55
    n = int(min(dur + 1.2, 7 * tau[1]) * SR)
    y = modes(f * r, a * spread_pan(np.array([0, 0, .3, -.3, .5]) + key.uniform(-.2, .2)), 1 / tau, n, rng.uniform(0, .4, 5))
    y *= rise(n, .0011)[:, None]
    w = min(n, int(.09 * SR))
    y[:w] += (modes([330, 505, 790, 1240], [.045, .05, .035, .02], [48, 60, 75, 95], w))[:, None]
    c = int(.008 * SR)
    y[:c] += (eq(rng.normal(size=c), ("bp", 4200, 1.0)) * np.exp(-np.arange(c) / SR / .0017))[:, None] * .16 * v
    return y


def _tine(m, v, dur, rng):
    """Copper tongue on a wooden box (thumb-piano family): short, warm, a hint of metal."""
    f, key = hz(m), np.random.default_rng(500 + int(m))
    r = np.array([1, 1.0016, 2.01, 2.74, 5.62, 9.3])
    a = np.array([1, .4, .16, .085 * v, .10 * v, .03 * v])
    tau = np.array([.50, .62, .24, .15, .055, .03]) * (440 / f) ** .35
    n = int(min(dur + .9, 7 * tau[1]) * SR)
    y = modes(f * r, a * spread_pan(key.uniform(-.25, .25, 6)), 1 / tau, n, rng.uniform(0, .4, 6)) * rise(n, .0016)[:, None]
    w = min(n, int(.12 * SR))
    y[:w] += (modes([172, 268, 415, 690], [.16, .12, .07, .04], [34, 45, 60, 80], w))[:, None] * (.5 + .5 * v)
    return y


def _electric(m, v, dur, rng):
    """Soft electric piano: one sine bends another; the bend fades, so it starts like a bell and ends like a hum."""
    f = hz(m)
    n = int((dur + .35) * SR)
    t = np.arange(n) / SR
    p = 2 * np.pi * f * t
    bend = 1.15 * v * np.exp(-t / .38) + .16 + .12 * v
    y = np.sin(p + bend * np.sin(p + .3)) + .22 * np.sin(p * 1.0009 + .5)
    y += .055 * v * np.sin(p * min(13.9, 5200 / f)) * np.exp(-t / .07)
    y *= rise(n, .0032) * (.35 * np.exp(-t / .35) + .65 * np.exp(-t / (2.6 * (300 / f) ** .4))) * np.exp(-np.maximum(t - dur, 0) / .075)
    sway = .20 * np.sin(2 * np.pi * 3.1 * t + rng.uniform(0, 6.28))
    return np.stack([y * (1 - sway), y * (1 + sway)], 1)


def _bass(m, v, dur, rng):
    """Round plucked bass: a sine body, a few overtones so a phone can still follow it, a bit of finger."""
    f = hz(m)
    n = int((dur + .25) * SR)
    t = np.arange(n) / SR
    p = 2 * np.pi * (f * t + f * .012 * .03 * (1 - np.exp(-t / .03)))
    y = np.sin(p) + .42 * np.exp(-t / .8) * np.sin(2 * p) + .24 * np.exp(-t / .42) * np.sin(3 * p + .4) + .10 * np.exp(-t / .22) * np.sin(4 * p) + .05 * np.exp(-t / .12) * np.sin(6 * p)
    y *= .42 * np.exp(-t / .22) + .58 * np.exp(-t / 2.4)
    c = min(n, int(.05 * SR))
    y[:c] += signal.lfilter([.06], [1, -.94], rng.normal(size=c)) * np.exp(-t[:c] / .010) * .9
    y = np.tanh(1.5 * y) / 1.5
    return y * rise(n, .0048) * np.exp(-np.maximum(t - dur, 0) / .055)


@functools.lru_cache(None)
def _wave(m, cut, slope):
    """One cycle of a warm saw without anything above the hearing range of the filter."""
    k = np.arange(1, max(2, min(400, int(9000 / hz(m)))) + 1)
    c = np.zeros(2049, complex)
    c[k] = -1j / k ** slope / (1 + (k * hz(m) / cut) ** 2) ** 1.3
    w = np.fft.irfft(c, 4096)
    return np.append(w, w[0]) / np.abs(w).max()


def _pad(m, dur, rng, bright, attack=.55, players=5, off=.9):
    """Bowed-like pad: several players, each a little out of tune in a slowly changing way.
    bright: 0..1 per sample (or a number), blends a dark and an open tone.
    Made at half the sample rate (nothing in it is above 9 kHz), slow movements at 200 steps a second."""
    rate, size = SR // 2, 120
    n = int((dur + off * 1.6) * rate)
    k = np.arange(n // size + 2)
    t, part = k * size / rate, (np.arange(size) / size)[None]
    glide = lambda v: (v[:-1, None] + (v[1:] - v[:-1])[:, None] * part).reshape(-1)[:n]
    env = np.sin(np.pi / 2 * np.clip(t / attack, 0, 1)) ** 2 * np.where(t < dur, 1, np.cos(np.pi / 2 * np.clip((t - dur) / (off * 1.6), 0, 1)) ** 2)
    b = bright if np.ndim(bright) == 0 else glide(bright[np.minimum(k * size * 2, len(bright) - 1)])
    lo, hi = _wave(m, 620.0, 1.15), _wave(m, 2100.0, 1.0)
    out = np.zeros((n, 2))
    lfo = lambda a, b: np.sin(2 * np.pi * rng.uniform(a, b) * t + rng.uniform(0, 6.28))
    for q in range(players):
        cents = (q - (players - 1) / 2) * 3.4 + rng.normal(0, 1.2) + 2.2 * lfo(.09, .28) + 1.2 * lfo(.4, .8)
        step = hz(m) * 2 ** (cents / 1200) * size / rate * 4096
        ph = glide(np.concatenate([[0], np.cumsum(step)[:-1]]) + rng.random() * 4096)
        i = ph.astype(np.int64)
        r = ph - i
        i &= 4095
        d, h = lo[i] + (lo[i + 1] - lo[i]) * r, hi[i] + (hi[i + 1] - hi[i]) * r
        out += ((d + (h - d) * b) * glide(env * (1 + .16 * lfo(.12, .35))))[:, None] * spread_pan((q / max(1, players - 1) * 2 - 1) * .8)
    return signal.resample_poly(out / players, 2, 1, axis=0)


def _line(notes, kind, rng, glide=.018):
    """One sung-like voice through a list of (start, end, midi, loudness): 'whistle' or 'bow'."""
    t0, t1 = notes[0][0], notes[-1][1] + .5
    n, size = int((t1 - t0) * SR), SR // 200                                            # slow parts at 200 steps a second
    k = np.arange(n // size + 2)
    t, part = k * size / SR + t0, (np.arange(size, dtype=np.float32) / size)[None]
    full = lambda v: (v[:-1, None] + (v[1:] - v[:-1])[:, None] * part).reshape(-1)[:n]
    pitch, amp, since = np.zeros(len(t)), np.zeros(len(t)), np.zeros(len(t))
    for q, (a, b, m, v) in enumerate(notes):
        i, j = round((a - t0) * 200), round((b - t0) * 200)
        nxt = round((notes[q + 1][0] - t0) * 200) if q + 1 < len(notes) else len(t)
        pitch[i:nxt], since[i:nxt] = m, t[i:nxt] - a
        amp[i:min(j, nxt)] = v
    slow = lambda x, s: gaussian_filter1d(x, s * 200)
    pitch, amp = slow(pitch, glide), slow(amp, .032 if kind == "whistle" else .075)
    vib = slow(np.clip((since - .22) / .5, 0, 1), .05)
    phase = lambda f: 2 * np.pi * np.cumsum(full(f)) / SR
    if kind == "whistle":
        sway = np.sin(2 * np.pi * 5.0 * t)
        p = phase(hz(pitch + .15 * vib * sway))
        y = np.sin(p) + .085 * np.sin(2 * p + .4) + .03 * np.sin(3 * p)
        air = eq(rng.normal(size=n), ("bp", 1900, .8)) + .5 * eq(rng.normal(size=n), ("bp", 5200, .9))
        return t0, y * full(amp * (1 + .10 * vib * np.sin(2 * np.pi * 5.0 * t - .7))) + air * .085 * full(amp ** .7)
    out = np.zeros((n, 2))
    for q in range(3):                                                                  # three quiet players
        f = hz(pitch + rng.normal(0, .035) + (.13 * vib + .02) * np.sin(2 * np.pi * rng.uniform(4.7, 5.6) * t + rng.uniform(0, 6)))
        p = phase(f) + rng.uniform(0, 6)
        y = np.zeros(n)
        for h in range(1, 15):
            body = np.interp(h * f, [90, 180, 280, 380, 470, 700, 1050, 1400, 2200, 3600, 6000], [.25, .7, 1, .7, .95, .5, .6, .32, .16, .05, .01])
            y += np.sin(h * p + h * h * .7) * full(body / h ** .75)
        out += y[:, None] * spread_pan((q - 1) * .45)
    hair = eq(rng.normal(size=(n, 2)), ("bp", 2600, .6))
    return t0, (out * .28 + hair * .035) * full(amp)[:, None]


def even(fn, m, v=.6):
    """Every key of an instrument equally loud: gain that brings its first .8 s to -20 LUFS."""
    return db(-20 - loud(fn(m, v, .7, np.random.default_rng(5))[:int(.8 * SR)]))


VOICES = {"piano": _piano, "box": _music_box, "tine": _tine, "electric": _electric, "bass": _bass}


@functools.lru_cache(None)
def voicing(name, m):
    return float(even(VOICES[name], m))


def play(name, m, v, dur, rng):
    """One note of a keyed instrument, at an even level over the keyboard. v .6 = -20 LUFS."""
    return VOICES[name](m, v, dur, rng) * voicing(name, m) * (v / .6) ** 1.25


# --- brushes, wood, felt drum --------------------------------------------------------------------------
def kick(v, rng):
    t = np.arange(int(.5 * SR)) / SR
    y = np.sin(2 * np.pi * (52 * t + 58 * .020 * (1 - np.exp(-t / .020)))) * np.exp(-t / .15)
    y += .10 * signal.lfilter([.09], [1, -.91], rng.normal(size=len(t))) * np.exp(-t / .012) * 4
    return np.tanh(1.4 * y) / 1.4 * rise(len(t), .0022) * v


def mallet(v, rng, f=73.4):
    """Big soft drum hit with a felt mallet, tuned to D."""
    n = int(1.8 * SR)
    y = modes(f * np.array([1, 1.51, 1.99, 2.44, 2.9]), [1, .38, .24, .12, .07], [2.6, 4.5, 6.5, 9, 13], n)
    return y * rise(n, .006) * v


def tap(v, rng):
    """Brush on a snare head."""
    n = int(.32 * SR)
    t = np.arange(n) / SR
    y = noise(n, lambda f, t: 1 / (1 + (700 / f) ** 3) / (1 + (f / 4300) ** 2.4), int(rng.integers(1 << 30)), .5, 256)
    y = y * (np.exp(-t / .030) + .34 * np.exp(-t / .105))[:, None] * 1.1
    y += modes([188, 331, 472], [.20, .09, .05], [26, 34, 44], n)[:, None]
    return y * rise(n, .0026)[:, None] * v


def swish(dur, v, rng, side=1):
    """A brush drawn over the head: the bristles brighten in the middle of the stroke and wander across."""
    n = int(dur * SR)
    y = noise(n, lambda f, t: np.exp(-.5 * (np.log2(f / (1900 + 2300 * np.sin(np.pi * np.clip(t / dur, 0, 1)))) / .85) ** 2), int(rng.integers(1 << 30)), .6)
    x = np.arange(n) / n
    env = np.sin(np.pi * x ** .75) ** 1.6
    return y * env[:, None] * np.stack([1 - side * .45 * (2 * x - 1), 1 + side * .45 * (2 * x - 1)], 1) * v


def wood(m, v, rng):
    """Small wooden block: 'tick' on A, 'tock' on D."""
    n = int(.16 * SR)
    f = hz(m)
    y = modes(f * np.array([1, 2.57, 4.3, 5.9]), [1, .42, .2, .1], [44, 70, 110, 150], n, .3)
    y += np.exp(-np.arange(n) / SR / .0016) * rng.normal(size=n) * .10
    return y * rise(n, .0007) * v


def shaker(v, rng):
    n = int(.12 * SR)
    t = np.arange(n) / SR
    y = noise(n, lambda f, t: np.exp(-.5 * (np.log2(f / 6200) / .55) ** 2), int(rng.integers(1 << 30)), .5, 256)
    return y * (np.clip(t / .016, 0, 1) ** 1.5 * np.exp(-np.maximum(t - .016, 0) / .026))[:, None] * v


def bells(v, rng):
    """A few tiny harness bells."""
    n = int(.5 * SR)
    y = np.zeros((n, 2))
    for _ in range(7):
        i = int(rng.uniform(0, .045) * SR)
        y[i:] += modes(rng.uniform(3300, 8200, 3), rng.uniform(.3, 1, 3) * spread_pan(rng.uniform(-.7, .7, 3)), rng.uniform(9, 22, 3), n - i)
    return y * rise(n, .001)[:, None] * v / 4


# --- the score -----------------------------------------------------------------------------------------
KEY = {midi(n + "4") % 12 for n in ("D", "E", "F#", "G", "A", "B", "C#")}
BORROWED = {"Gm6": {midi("Bb4") % 12}}                                                  # the one dark colour, in the rain

# bar, name, bass, four voices that move by step
CHORDS = [
    (0, "Gmaj9", "G2", "B3 D4 F#4 A4"), (1, "F#m7", "F#2", "A3 C#4 E4 A4"), (1.5, "Bm9", "B1", "A3 D4 F#4 C#5"),
    (2, "Em9", "E2", "G3 D4 F#4 B4"), (3, "A9sus", "A1", "G3 D4 E4 B4"), (3.5, "D/F#", "F#2", "A3 D4 E4 A4"),
    (4, "Gmaj9", "G2", "B3 D4 F#4 A4"), (5, "F#m7", "F#2", "A3 C#4 E4 A4"), (5.5, "Bm9", "B1", "A3 D4 F#4 C#5"),
    (6, "Em9", "E2", "G3 D4 F#4 B4"), (7, "A9sus", "A1", "G3 D4 E4 B4"), (7.5, "D/F#", "F#2", "A3 D4 E4 A4"),
    (8, "Bm9", "B1", "F#3 A3 D4 C#5"), (8.5, "Bm9/A", "A2", "F#3 B3 D4 C#5"), (9, "Gmaj7", "G2", "G3 B3 D4 F#4"), (9.5, "Gm6", "G2", "G3 Bb3 D4 E4"),
    (10, "D5add9", "D3", "D4 A4 D5 E5"), (11, "Gmaj9", "G2", "B3 D4 F#4 A4"), (11.5, "A13sus", "A2", "G3 B3 D4 F#4"),
    (12, "D6/9", "D2", "F#3 B3 E4 A4"), (13, "Bm9", "B1", "F#3 D4 A4 C#5"), (13.5, "A6", "A1", "F#3 C#4 E4 A4"),
    (14, "Gmaj9", "G2", "B3 D4 F#4 A4"), (14.5, "F#m7", "F#2", "A3 C#4 E4 A4"), (14.75, "Bm7", "B1", "A3 D4 F#4 B4"),
    (15, "Em9", "E2", "G3 D4 F#4 B4"), (15.5, "A13sus", "A1", "G3 B3 D4 F#4"), (15.875, "A13", "A1", "G3 C#4 F#4 B4"),
    (16, "D6/9", "D2", "F#3 B3 E4 A4"),
]


def chord_at(b):
    """(name, pitch classes, bass midi) of the chord that sounds at bar b."""
    _, name, bass, up = [c for c in CHORDS if c[0] <= b + 1e-6][-1] if b >= 0 else CHORDS[0]
    return name, sorted({midi(x) % 12 for x in up.split() + [bass]}), midi(bass)


# Notes are "step:note/length" in 16ths of a bar; + stacks notes, ! is louder, ? is softer.
TUNE = {
    0: "0:D5/1 1:E5/1 2:A5/2! 4:F#5/3 7:D5/1 8:E5/2 10:B4/5",
    1: "0:A4/1 1:B4/1 2:E5/2! 4:C#5/3 7:A4/1 8:D5/2 10:F#5/6",
    2: "0:D5/1 1:E5/1 2:B5/2! 4:A5/3 7:F#5/1 8:G5/2 10:D5/5",
    3: "0:B4/1 1:D5/1 2:E5/2 4:G5/2! 6:E5/1 7:D5/1 8:F#5/2 10:D5/2 12:A4/4",
    4: "0:D4/2 2:E4/2 4:A4/6! 10:F#4/6",
    5: "0:E4/4 4:C#4/4 8:D4/3 11:C#4/1? 12:B3/4",
    6: "2:D5/1 3:E5/1 4:A5/2! 6:F#5/3 9:D5/1 10:E5/2 12:B4/3",
    7: "2:B4/1 3:D5/1 4:E5/2 6:G5/2! 8:F#5/3 11:E5/1 12:D5/2 14:A4/2",
    8: "0:F#4/6 6:E4/2 8:D4/6 14:C#4/2",
    9: "0:B3/6 6:D4/2 8:Bb3/8",
    10: "6:D6/1 7:E6/1 8:A6/4! 12:F#6/4",
    11: "0:D5/1 1:E5/1 2:B5/3! 5:A5/1 6:F#5/2 8:G5/2 10:A5/2 12:B5/2! 14:D5/1 15:E5/1",
    12: "0:D6/5! 5:C#6/1 6:A5/2 8:F#5/3 11:D5/1 12:E5/4",
    13: "0:C#6/3! 3:B5/1 4:A5/2 6:F#5/2 8:E5/3 11:C#5/1 12:A4/2 14:D5/1 15:E5/1",
    14: "0:D6/1 1:E6/1 2:A6/2! 4:F#6/3 7:D6/1 8:E6/2 10:C#6/2 12:D6/2 14:F#6/2",
    15: "0:D6/1 1:E6/1 2:B6/2! 4:A6/2 6:G6/1 7:F#6/1 8:E6/2 10:F#6/1 11:E6/1 12:D6/2 14:C#6/2",
    16: "0:D6/8!",
}
# who plays the tune: bars -> [(instrument, octaves up, level)]
LEAD = [
    (0, 2, [("piano", 0, 1.0), ("box", 1, .42)]),
    (2, 4, [("whistle", 0, 1.0), ("tine", 0, .55)]),
    (4, 6, [("piano", 0, 1.0)]),
    (6, 8, [("tine", 0, 1.0), ("box", 1, .28)]),
    (8, 10, [("bow", 0, 1.0)]),
    (10, 11, [("box", 0, 1.0)]),
    (11, 12, [("piano", 0, .85), ("box", 1, .5)]),
    (12, 14, [("piano", 0, 1.0), ("piano", -1, .6), ("box", 0, .7)]),
    (14, 17, [("piano", 0, .85), ("piano", -1, .9), ("whistle", -1, .8), ("box", 0, .8)]),
]
PARTS = {
    "piano": {                                                                          # left hand, rain, waves
        0: "0:G2+D3+B3/15 3:A3/11 6:D4/9? 9:F#4/6? 12:B3/4? 14:D4/2?", 1: "0:F#2+C#3/8 3:A3/5 6:E4/2? 8:B2/8 10:F#3/6? 12:A3/4 14:D4/2?",
        8: "0:F#5/2! 1:C#5/2? 2:D5/2 3:A4/2 4:F#5/2 5:C#5/2? 6:D5/2 7:B4/2? 8:F#5/2! 9:C#5/2? 10:D5/2 11:A4/2 12:E5/2 13:C#5/2? 14:D5/2 15:A4/2?",
        9: "0:F#5/2! 1:B4/2? 2:D5/2 3:A4/2 4:F#5/2 5:B4/2? 6:D5/2 7:G4/2? 8:E5/2! 9:Bb4/2? 10:D5/2 11:A4/2 12:E5/2 13:Bb4/2? 14:D5/2 15:G4/2?",
        10: "0:E5/5 1.1:A5/5? 2.5:D6/5? 4.4:E6/6?",
        11: "0:G2+D3/8? 4:B3/4? 8:A2+E3/8 10:G3/6 12:B3/4 13:D4/3 14:F#4/2",
        12: "0:D2+D3/16! 1:A3/7? 2:E4/6? 3:F#4/5? 4:A4/4 5:F#4/3? 6:E4/2? 7:A3/1? 8:D3/8 9:A3/7? 10:E4/6? 11:F#4/5? 12:A4/4 13:F#4/3? 14:E4/2? 15:A3/1?",
        13: "0:B1+B2/8! 1:F#3/7? 2:C#4/6? 3:D4/5? 4:F#4/4 5:D4/3? 6:C#4/2? 7:F#3/1? 8:A1+A2/8 9:E3/7? 10:C#4/6? 11:E4/5? 12:F#4/4 13:E4/3? 14:C#4/2? 15:E3/1?",
        14: "0:G2+D3/8! 2:B3/6? 4:F#4/4 6:D4/2? 8:F#2+C#3/4 10:A3/2? 11:E4/1? 12:B2+F#3/4 14:A3/2? 15:D4/1?",
        15: "0:E2+B2/8! 2:G3/6? 4:F#4/4 6:D4/2? 8:A2+E3/4! 10:B3/2? 11:D4/1? 12:A2+G3/4! 14:C#4+F#4/2 15:B4/1?",
        16: "0:D2+A2+F#3+B3+E4+A4+D5/19!",
    },
    "tine": {
        2: "0:E4/2 3:B4/1? 4:G4/2 6:F#4/2? 8:E4/2 11:B4/1? 12:G4/2 14:D4/2?", 3: "0:E4/2 3:B4/1? 4:G4/2 6:D4/2? 8:D4/2 11:A4/1? 12:F#4/1 13:A4/1? 14:D5/1 15:F#5/1",
    },
    "electric": {
        4: "0:B4+D5+F#5/9 10:A4+D5/5?", 5: "0:A4+C#5+E5/7 8:A4+D5+F#5/7 14:C#5/2?",
        6: "0:G3+B3+D4+F#4/2 3:B3+D4/1? 6:G3+B3+F#4/3 10:B3+D4+F#4/1? 13:G3+D4+F#4/2", 7: "0:G3+B3+D4+E4/2 3:B3+E4/1? 6:G3+D4+E4/1 8:A3+D4+E4/3 11:D4+A4/1? 13:A3+D4+F#4/2",
        12: "0:F#4+A4+E5/10? 12:F#4+B4/4?", 13: "0:F#4+A4+D5/7? 8:E4+A4+C#5/7?",
        14: "0:B3+D4+F#4/2 3:D4+A4/1? 6:B3+D4+F#4/2 8:A3+C#4+E4/2 11:C#4+E4/1? 12:A3+D4+F#4/2 15:D4+F#4/1?",
        15: "0:G3+D4+F#4/2 3:B3+D4/1? 6:G3+D4+F#4/2 8:G3+B3+D4/2 11:D4+F#4/1? 12:G3+D4/2 14:C#4+F#4/2?",
    },
    "box": {
        4: "7:F#6/2? 10:A6/2? 13:D6/3?", 5: "6:E6/2? 13:C#6/3?",
        16: "4:D6/2 5.3:E6/2 6.9:A6/3! 9.3:F#6/8",
    },
    "bass": {
        0: "0:G2/10 12:G2/3?", 1: "0:F#2/7 8:B1/7", 2: "0:E2/3 8:B1/3 14:D2/1?", 3: "0:A1/3 5:E2/1? 8:F#2/3 12:A2/2? 14:F#2/2?",
        4: "0:G1/14", 5: "0:F#2/7 8:B1/6",
        6: "0:E2/5! 7:E2/1? 8:G2/1 10:B2/2 13:D3/1? 14:B2/1", 7: "0:A1/5! 7:E2/1? 8:F#2/4 13:A2/1? 14:D2/1 15:C#2/1",
        8: "0:B1/7? 8:A2/7?", 9: "0:G2/7? 8:G2/7?", 11: "0:G2/7? 8:A2/3 12:A2/3!",
        12: "0:D2/14!", 13: "0:B1/7 8:A1/7", 14: "0:G1/5! 7:G2/1? 8:F#2/3 12:B1/3", 15: "0:E2/5! 7:E2/1? 8:A1/5 14:C#2/2", 16: "0:D2/18!",
    },
    "bow": {12: "4:A3/8 12:B3/4", 13: "0:D4/8 8:C#4/8", 14: "0:B3/8 8:A3/4 12:D4/4", 15: "0:G4/8 8:F#4/4 12:E4/4", 16: "0:F#4/9"},
}
# brushes and wood, 16 steps a bar: X loud, x normal, o ghost
DRUMS = {
    "kick": {(6, 8): "x......o..x.....", (8, 10): "o...............", (14, 16): "X.....ox..x....."},
    "tap": {(2, 3): "....x.......x...", (3, 4): "....x.......x.oo", (6, 7): "....x.......x..o", (7, 8): "....x..o....x.oo", (11, 12): "............ooxX", (12, 13): "........x.......", (13, 14): "........x...ooxX", (14, 15): "....X..o....X..o", (15, 16): "....X..o....xoxX"},
    "swish": {(2, 4): "x.......x.......", (12, 14): "x...............", (14, 16): "x.......x......."},
    "shaker": {(3, 4): "..o...o...o...o.", (11, 12): "........o.o.oxxX", (6, 8): "o.x.o.x.o.x.o.xo", (12, 14): "..o...o...o...o.", (14, 16): "o.x.o.x.o.x.o.xo"},
    "tick": {(2, 4): "..x.......x.....", (6, 8): "...x......o.....", (8, 10): "....o...........", (14, 16): "...x......x....."},
    "tock": {(2, 4): "......x.......x.", (6, 8): "......x.......x.", (8, 10): "............o...", (14, 16): "......x.......x."},
    "bells": {(14, 16): "x...o...x...o..."},
    "mallet": {(12, 13): "x...............", (13, 14): "o...............", (14, 15): "o...............", (16, 17): "x..............."},
}
DYNAMICS = [(0, .64), (2, .60), (3.9, .60), (4, .50), (6, .56), (6.1, .66), (8, .62), (8.1, .50), (9.9, .46), (10, .46), (11, .50), (11.9, .74), (12, .78), (14, .80), (15.9, .88), (16, .72), (17, .55)]
SWING = .13


# --- playing it ----------------------------------------------------------------------------------------
STEP = bar(1) / 16


def at(b, step):
    """Film time of a 16th step (fractions allowed) in bar b; every second 16th leans back a little."""
    pair, x = divmod(step, 2)
    x = x * (1 + SWING) if x < 1 else 1 + SWING + (x - 1) * (1 - SWING)
    return bar(b) + (2 * pair + x) * STEP


def notes(text):
    """'0:D5+A5/4!' -> [(step, [midi, ...], length in steps, accent -1/0/1)]"""
    out = []
    for tok in text.split():
        pos, rest = tok.split(":")
        names, ln = rest.rstrip("!?").split("/")
        out.append((float(pos), [midi(x) for x in names.split("+")], float(ln), rest.count("!") - rest.count("?")))
    return out


def chord_end(t):
    """When the harmony under time t changes (the pedal is lifted there)."""
    return min([bar(c[0]) for c in CHORDS if bar(c[0]) > t + .02] + [LENGTH])


def lead_in(b):
    return next((who for a, z, who in LEAD if a <= b < z), [])


def score():
    """All keyed notes: instrument -> [(time, midi, seconds, velocity, gain)], played by hand so to speak:
    a few ms early or late, the tune a touch behind the beat, high and long notes a little louder."""
    rng = np.random.default_rng(67)
    out = {k: [] for k in [*VOICES, "whistle", "bow"]}

    def add(name, b, text, gain=1.0, shift=0, late=0.0, tune=False):
        for step, ms, ln, acc in notes(text):
            for k, m in enumerate(sorted(ms)):
                m += shift
                t = at(b, step)
                roll = (.052 if b == 16 else .013) * k if name in ("piano", "electric") else 0
                v = np.interp(b + step / 16, *zip(*DYNAMICS)) * (1, 1.15, .72)[acc]
                v *= (1 + .005 * (m - 74 - shift) + .012 * min(ln, 5) - .02) if tune else 1
                v *= (.94 if step % 2 else 1) * (1 + rng.normal(0, .045))
                t2 = max(0, t + roll + late + float(np.clip(rng.normal(0, .0042), -.009, .009)))
                out[name].append([t2, m, ln * STEP, float(np.clip(v, .08, 1)), gain])

    for b, text in TUNE.items():
        for name, octave, gain in lead_in(b):
            add(name, b, text, gain, 12 * octave, .004, True)
    for name, bars in PARTS.items():
        for b, text in bars.items():
            add(name, b, text, late={"bass": .002, "electric": .003}.get(name, 0))
    for name, ev in out.items():
        ev.sort(key=lambda e: e[0])
        for i, e in enumerate(ev):
            again = [q[0] - e[0] for q in ev[i + 1:] if q[1] == e[1]][:1]                # the same key is struck again
            e[2] = {"piano": max(e[2], min(chord_end(e[0]) - e[0], e[2] + 1.1)), "box": 2.6, "tine": e[2] + .45, "electric": e[2] * .96, "bass": e[2] * .97}.get(name, e[2] * .98)
            if again and again[0] > .03:
                e[2] = min(e[2], again[0])
    return out


def lines(events, kind, rng):
    """Whistle and bow: notes that touch each other become one breath or one bow."""
    tr, run = Track(), []
    for e in events + [None]:
        if run and (e is None or e[0] - (run[-1][0] + run[-1][2]) > .30):
            seq = [(a, a + d, m, v * g) for a, m, d, v, g in run]
            for k in range(len(seq) - 1):
                if seq[k + 1][0] - seq[k][1] < .06:
                    seq[k] = (seq[k][0], seq[k + 1][0], *seq[k][2:])
            t0, y = _line(seq, kind, rng)
            tr.put(t0, y)
            run = []
        if e:
            run.append(e)
    return tr


def drums(rng):
    hit = {"kick": kick, "tap": tap, "shaker": shaker, "bells": bells, "mallet": mallet,
           "tick": lambda v, r: wood(81, v, r), "tock": lambda v, r: wood(74, v, r)}
    out = {}
    for name, rows in DRUMS.items():
        tr = out[name] = Track()
        for (a, z), row in rows.items():
            for b in range(a, z):
                for step, c in enumerate(row):
                    if c == ".":
                        continue
                    v = {"X": 1.0, "x": .8, "o": .42}[c] * (1 + rng.normal(0, .06))
                    t = at(b, step) + (0 if name in ("kick", "mallet") else float(np.clip(rng.normal(.002, .004), -.007, .010)))
                    if name == "swish":
                        tr.put(t - .05, swish(bar(.5 if b >= 12 else .235), v, rng, 1 if step % 16 < 8 else -1))
                    else:
                        tr.put(t, hit[name](v, rng), pan={"tick": -.35, "tock": .3}.get(name, 0))
    return out


def pads(rng):
    """Four voices that move by step; a note that belongs to the next chord as well is simply held."""
    bright = curve([(0, .42), (2, .36), (4, .16), (6, .30), (8, .10), (10, .10), (11, .12), (12, .62), (14, .72), (16, .55), (17.2, .30)])
    swell = curve([(0, 1), (1.8, .85), (2.2, .62), (4, .66), (5.8, .72), (6.2, .72), (8, .62), (9.6, .62), (10, .25), (10.9, .12), (11.3, .70), (11.97, 1.25), (12.1, 1.1), (14, 1.05), (15.9, 1.3), (16, 1.1), (17.2, 1)])
    main, shine, ice = Track(), Track(), Track()
    for v in range(4):
        run = []
        for i, (b, name, _, up) in enumerate(CHORDS):
            m, t0, t1 = midi(up.split()[v]), bar(b), bar(CHORDS[i + 1][0]) if i + 1 < len(CHORDS) else LENGTH
            if name == "D5add9":                                                       # the frozen bar has no pad, only glass
                run.append([t0, t1, None])
            elif run and run[-1][2] == m:
                run[-1][1] = t1
            else:
                run.append([t0, t1, m])
        for t0, t1, m in run:
            if m is None:
                continue
            first = t0 < .01
            i = int(t0 * SR)
            main.put(t0, _pad(m, t1 - t0, rng, bright[i:], .07 if first else 1.1 if 38 < t0 < 40 else .42) * (.8 if v in (1, 2) else 1))
            if t0 >= bar(12) - .1:
                shine.put(t0, _pad(m + 12, t1 - t0, rng, .5, .7))
    main.x *= swell[:, None]
    n = int(bar(1.55) * SR)                                                             # bar 10: bowed glass, no third in the chord
    t = np.arange(n) / SR
    for m, p in ((74, -.4), (81, .35), (88, -.1), (93, .5)):
        y = sum(np.sin(2 * np.pi * hz(m) * (1 + c) * t + rng.uniform(0, 6)) for c in (0, .0009, -.0011)) / 3
        y *= (.75 + .25 * np.sin(2 * np.pi * rng.uniform(.3, .6) * t + rng.uniform(0, 6))) * 2 ** (-(m - 74) / 12)
        ice.put(bar(9.95), y * np.sin(np.pi * np.clip(t / t[-1], 0, 1)) ** 1.3, pan=p)
    return main, shine, ice


# strip: filters, send to the small room, to the hall, to the echo
STRIPS = {
    "piano": ([("hp", 45), ("bell", 240, -2.0, .8), ("high", 3000, 3.0)], .30, .34, 0),
    "box": ([("hp", 320), ("high", 5000, 2)], .12, .55, .30),
    "tine": ([("hp", 130), ("bell", 420, -1.5, .9)], .34, .30, .30),
    "electric": ([("hp", 125), ("bell", 330, -2.0, .8), ("lp", 5200)], .25, .30, 0),
    "whistle": ([("hp", 300)], .25, .50, .10),
    "bow": ([("hp", 110), ("bell", 330, -1.5, .9)], .15, .55, 0),
    "pad": ([("hp", 165), ("hp", 120), ("bell", 340, -3.0, .7), ("lp", 7000)], 0, .30, 0),
    "shine": ([("hp", 420), ("lp", 9000)], 0, .55, 0),
    "ice": ([("hp", 300)], 0, .70, 0),
    "bass": ([("hp", 34), ("bell", 210, -1.0, .8)], .05, 0, 0),
    "kick": ([("hp", 36)], .10, .03, 0),
    "tap": ([("hp", 140)], .35, .16, 0),
    "swish": ([("hp", 700), ("lp", 9000)], .25, .10, 0),
    "shaker": ([("hp", 2500)], .25, .08, 0),
    "tick": ([("hp", 350)], .45, .18, .12),
    "tock": ([("hp", 300)], .45, .18, .12),
    "bells": ([("hp", 2500)], .20, .25, 0),
    "mallet": ([("hp", 40)], .10, .35, 0),
    "swell": ([("hp", 220)], 0, .10, 0),
    "air": ([("hp", 180)], 0, 0, 0),
}
# the balance: loudness (LUFS) of each strip while it plays, place by place; . = rests (or only rings on)
BALANCE = """
bars      0      2      4      6      8      10     11     12     14     16
piano     -19.5  .      -22.5  .      -26    -35    -22.5  -19    -19    -20
box       -27    .      -33    -32    .      -25.5  -28.5  -25.5  -23.5  -24
tine      .      -26    .      -19.8  .      .      .      .      .      .
electric  .      .      -27    -25    .      .      .      -28    -25    .
whistle   .      -21    .      .      .      .      .      .      -23    .
bow       .      .      .      .      -23    .      .      -25.5  -24.5  -28
pad       -25.5  -29    -28.5  -28    -29    .      -26    -23    -23    -24
shine     .      .      .      .      .      .      .      -29    -28.5  -30
ice       .      .      .      .      .      -31    .      .      .      .
bass      -23    -23.5  -24.5  -19.8  -26    .      -23.5  -21    -20    -21.5
kick      .      .      .      -22.5  -32    .      .      .      -22.5  .
tap       .      -28.5  .      -25.5  .      .      -36    -29    -25.5  .
swish     .      -30.5  .      .      .      .      .      -33    -31    .
shaker    .      -37    .      -30    .      .      -37    -34    -30    .
tick      .      -31    .      -31.5  -37    .      .      .      -32.5  .
tock      .      -30    .      -30.5  -37    .      .      .      -31.5  .
bells     .      .      .      .      .      .      .      .      -36    .
mallet    .      .      .      .      .      .      .      -26    -32    -26
swell     .      .      .      .      .      .      -29    .      .      .
air       -55    -55    -52    -55    -53    -50    -53    -53    -53    -53
"""
ROOM = [(0, .5), (1.95, .5), (2.05, 1.1), (4, 1.1), (6, 1.0), (6.1, .8), (8, .5), (10, .2), (12, .5), (17.2, .5)]
HALL = [(0, .95), (1.95, .95), (2.05, .50), (3.95, .50), (4.05, .30), (5.8, .32), (6.1, .55), (7.6, .60), (7.9, 1.25), (8.1, .95), (10, 1.1), (11, 1.1), (12, 1.05), (14, .90), (16, 1.15), (17.2, 1.15)]
# under the surface of the coffee: how much of the sound is muffled (bars)
MUFFLE = [(0, 0), (5.80, 0), (5.955, 1), (6.0, 1), (6.13, 0), (17.2, 0)]
WIDTH = [(0, 1.05), (2, 1.0), (3.9, .95), (4.1, .55), (5.9, .55), (6.05, .85), (7.7, .8), (7.9, .5), (8.15, 1.1), (10, 1.25), (11, 1.1), (11.95, 1.0), (12.02, 1.35), (16, 1.35), (17.2, 1.25)]
TUNNEL = [(0, 0), (7.70, 0), (7.93, .8), (8.02, .8), (8.18, 0), (17.2, 0)]


def strips(rng):
    """Every instrument on its own strip."""
    ev, out = score(), {}
    for name in VOICES:
        tr = out[name] = Track()
        for t, m, d, v, g in ev[name]:
            y = play(name, m, v, d, rng) * g
            tr.put(t, y, pan=0)
    for name in ("whistle", "bow"):
        out[name] = lines(ev[name], name, rng)
    out["pad"], out["shine"], out["ice"] = pads(rng)
    out.update(drums(rng))
    # breath before the reveal: its own chord, played into the hall and turned round
    burst = sum(play("tine", midi(x), .6, .5, rng)[:int(.6 * SR)] for x in ("D4", "A4", "E5", "F#5", "A5"))
    y = np.concatenate([burst, np.zeros((int(2.2 * SR), 2))])
    y = signal.oaconvolve(y, space(2.2, 77, .8, .5, 0, 0, 7000), axes=0)[:int(2.1 * SR)][::-1]
    x = np.linspace(0, 1, len(y))[:, None]
    out["swell"] = Track().put(bar(12) - len(y) / SR, y * x ** 1.5 * np.clip((1 - x) / .012, 0, 1))
    out["air"] = Track().put(0, noise(N, lambda f, t: 1 / (1 + (f / 2600) ** 1.6) / (1 + (240 / f) ** 2), 5, .8))
    return out


def glue(x, threshold=-21.0, ratio=1.7, attack=.030, release=.28):
    """Slow bus compressor; it follows the loudness of 5 ms blocks."""
    size = int(.005 * SR)
    k = -(-len(x) // size)
    y = eq(x, ("hp", 90)).mean(1)
    p = np.array([np.mean(y[i * size:(i + 1) * size] ** 2) for i in range(k)])
    env, e, up, down = np.zeros(k), 0.0, 1 - np.exp(-.005 / attack), 1 - np.exp(-.005 / release)
    for i, v in enumerate(p):
        e += (v - e) * (up if v > e else down)
        env[i] = e
    over = np.maximum(10 * np.log10(env + 1e-12) - threshold, 0)
    g = db(-over * (1 - 1 / ratio))
    return x * np.interp(np.arange(len(x)), (np.arange(k) + .5) * size, g)[:, None].astype(np.float32), over.max() * (1 - 1 / ratio)


def muffle(x, how_much, cut, gain=1.0):
    """Fades over to a low-passed copy (no delay, so the two can be mixed) where how_much is above 0."""
    on = np.flatnonzero(how_much)
    u = slice(max(0, on[0] - 1024), on[-1] + 1024)
    m, low = how_much[u, None], signal.oaconvolve(x[u], signal.firwin(1025, cut, fs=SR)[:, None], mode="same", axes=0)
    x[u] = x[u] * (1 - m) + low * m * gain
    return x


def master(x):
    side = eq(((x[:, 0] - x[:, 1]) / 2 * curve(WIDTH))[:, None], ("hp", 130, .6))[:, 0]    # deep notes stay in the middle
    mid = x.mean(1)
    x = np.stack([mid + side, mid - side], 1)
    x = eq(x, ("hp", 30), ("bell", 2800, 2.0, .6), ("high", 6000, 2.5))
    x, gr = glue(x * db(-18 - loud(x)))
    x = signal.resample_poly(x, 2, 1, axis=0)                                           # soft tape curve, twice the rate
    x = np.tanh(1.25 * x) / 1.25
    t = np.arange(len(x)) / (2 * SR)                                                    # tape drift: +-3 cents, under a millisecond
    where = np.clip(np.arange(len(x)) + 2 * SR * (.00035 * np.sin(2.64 * t) + .00016 * np.sin(6.9 * t + 1)) * np.clip(t, 0, 1), 0, len(x) - 1)
    x = np.stack([np.interp(where, np.arange(len(x)), x[:, c]) for c in (0, 1)], 1)
    return signal.resample_poly(x, 1, 2, axis=0)[:N], gr


def balance(name, x):
    """Bring a strip to its row of the balance table; the level changes just before each bar line."""
    rows = [r.split() for r in BALANCE.strip().splitlines()]
    edges = [float(v) for v in rows[0][1:]] + [LENGTH / bar(1)]
    want = next(r[1:] for r in rows if r[0] == name)
    gain = []
    for a, z, w in zip(edges, edges[1:], want):
        here = loud(x[int(bar(a) * SR):int(bar(z) * SR)]) if w != "." else -99
        gain.append(float(w) - here if here > -70 else None)
    known = [g for g in gain if g is not None]
    last = known[0]
    pts = []
    for a, z, g in zip(edges, edges[1:], gain):
        g = last if g is None else g
        pts += [(a if a == 0 else a - .004, db(g)), (z - .05, db(g))]
        last = g
    return x * curve(pts)[:, None]


def mix(st):
    """Balance by measured loudness, rooms, coffee and tunnel, tape, end."""
    room, hall = space(.55, 21, .9, .55, .003, .75, 7000, .45), space(2.6, 33, 1.05, .30, .024, .40, 5000, 1.4)
    dry, r, h, e = (np.zeros((N, 2), np.float32) for _ in range(4))
    for name, tr in st.items():
        (bands, a, b, c), u = STRIPS[name], tr.used()
        tr.x[u] = eq(tr.x[u], *bands)
        x = tr.x = balance(name, tr.x)
        for bus, send in ((dry, 1), (r, a), (h, b), (e, c)):
            if send:
                bus[u] += send * x[u]
    e = echo(e, bar(3 / 16))
    r, h = r * curve(ROOM)[:, None], (h + .35 * e) * curve(HALL)[:, None]
    wet = eq(reverb(r, room), ("hp", 160)) + eq(reverb(h, hall), ("hp", 190), ("bell", 420, -2, .8))
    x = muffle(muffle(dry + e + wet, curve(MUFFLE), 380, 1.15), curve(TUNNEL), 1500)
    x, gr = master(x)
    t = np.arange(N) / SR
    x *= np.minimum(1, np.cos(np.pi / 2 * np.clip((t - bar(16) - 1.9) / (60.80 - bar(16) - 1.9), 0, 1)) ** 1.5)[:, None]
    x[:48] *= np.linspace(0, 1, 48)[:, None]
    return x.astype(np.float32), gr


# --- check and run -------------------------------------------------------------------------------------
def check():
    """Every written note against the key and against the chord it sounds over."""
    bad, clash, n = [], [], 0
    names = "C C# D D# E F F# G G# A A# B".split()
    for b, name, bass, up in CHORDS:
        extra = {midi(x) % 12 for x in up.split() + [bass]} - KEY - BORROWED.get(name, set())
        bad += [(f"bar {b}", name, names[p]) for p in extra]
    parts = [("tune", TUNE)] + [(k, v) for k, v in PARTS.items()]
    for part, bars in parts:
        for b, text in bars.items():
            for step, ms, ln, _ in notes(text):
                name, pcs, _ = chord_at(b + step / 16)
                for m in ms:
                    n += 1
                    if m % 12 not in KEY | BORROWED.get(name, set()):
                        bad.append((part, f"bar {b} step {step}", names[m % 12]))
                    rub = [names[p] for p in pcs if (m - p) % 12 == 1 and m % 12 not in pcs]
                    if rub and (ln >= 2 or step % 4 == 0):
                        clash.append((part, f"bar {b} step {step:g}", names[m % 12], "over", name))
    print(f"notes: {n} written, outside the key: {bad or 'none'}, long notes a semitone above a chord note: {clash or 'none'}")
    return not bad and not clash


def write(path, x):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sf.write(path, x, SR, subtype="PCM_24")


def main(argv):
    t0 = time.time()
    own = timing.own("sound")
    if own:
        x = own.backing(argv[argv.index("--stems") + 1] if "--stems" in argv else None)
        write(os.path.join(AUDIO, "backing.wav"), x)
        print(f"backing.wav: {len(x) / SR:.3f} s, {loud(x):.1f} LUFS, sample peak {20 * np.log10(np.abs(x).max()):.1f} dBFS, {time.time() - t0:.0f} s to make")
        return 0
    ok = check()
    st = strips(np.random.default_rng(675))
    x, gr = mix(st)
    x *= db(-16.0 - loud(x))
    peak = np.abs(x).max()
    if peak > db(-1.5):
        x *= db(-1.5) / peak
    write(os.path.join(AUDIO, "backing.wav"), x)
    if "--stems" in argv:
        folder = argv[argv.index("--stems") + 1]
        for name, tr in st.items():
            write(os.path.join(folder, name + ".wav"), tr.x)
    print(f"backing.wav: {len(x) / SR:.3f} s, {loud(x):.1f} LUFS, sample peak {20 * np.log10(np.abs(x).max()):.1f} dBFS, bus compression up to {gr:.1f} dB, {time.time() - t0:.0f} s to make")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
