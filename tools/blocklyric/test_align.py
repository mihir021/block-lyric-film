"""Proves align.py on songs that are made here, so the true time of every word is known.

    .venv/bin/python tools/blocklyric/test_align.py [--cache folder]

Only our own placeholder lines are used (timing.PLACEHOLDER). A computer voice sings them (espeak-ng,
which comes with the Python packages; its vowels are held and put on notes), over a backing made here
at 67.5 BPM. Everything happens in a temporary folder; projects/block-lyric/lyrics/ is not touched.

The speech model is replaced by a simulated one that makes the mistakes a real one makes, so the test
says nothing about how well a real model hears a real singer.

BLOCKLYRIC_PROJECT=<name> of a film with line times: its own test is run instead (fixed start in a long song).
"""
import argparse
import ctypes
import hashlib
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np                                        # noqa: E402
import soundfile as sf                                    # noqa: E402
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt   # noqa: E402

import align                                              # noqa: E402
import timing                                             # noqa: E402

SR, BEAT = 48000, 60 / timing.FILM["bpm"]
LINES = timing.PLACEHOLDER.splitlines()
CACHE = os.path.join(tempfile.gettempdir(), "blocklyric-test-voice")


# ------------------------------------------------------------------ a voice with known word times

class Espeak:
    """The espeak-ng library, called directly: samples plus the time of every sound it makes."""

    class Event(ctypes.Structure):
        _fields_ = [("type", ctypes.c_int), ("uid", ctypes.c_uint), ("text", ctypes.c_int), ("length", ctypes.c_int), ("ms", ctypes.c_int), ("sample", ctypes.c_int), ("user", ctypes.c_void_p), ("name", ctypes.c_char * 8)]

    def __init__(self):
        import espeakng_loader
        self.lib = ctypes.CDLL(espeakng_loader.get_library_path())
        self.rate = self.lib.espeak_Initialize(2, 0, espeakng_loader.get_data_path().encode(), 1)
        self.lib.espeak_Synth.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_int, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        kind = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.POINTER(self.Event))
        self.hook = kind(self._take)
        self.lib.espeak_SetSynthCallback(self.hook)

    def _take(self, wav, n, ev):
        if wav and n > 0:
            self.wav.append(np.ctypeslib.as_array(wav, (n,)).copy())
        i = 0
        while ev[i].type:
            if ev[i].type in (1, 7):
                self.events.append((ev[i].type, ev[i].sample / self.rate, ev[i].name.decode("utf8", "ignore")))
            i += 1
        return 0

    def say(self, text, voice="en-us", speed=110):
        """-> samples, [[(start, sound name), ...] per word], end"""
        self.wav, self.events = [], []
        if self.lib.espeak_SetVoiceByName(voice.encode()):
            raise ValueError(voice)
        self.lib.espeak_SetParameter(1, speed, 0)
        self.lib.espeak_Synth(text.encode(), len(text.encode()) + 1, 0, 1, 0, 1, None, None)
        words = []
        end = None
        for kind, t, name in self.events:
            if kind == 1:
                words.append([])
            elif name.startswith("_"):
                end = t if end is None and len(words) == len(text.split()) else end
            elif words:
                words[-1].append((t, name.strip("',%=")))
        return np.concatenate(self.wav) / 32768.0, words, end or len(np.concatenate(self.wav)) / self.rate


def sing(x, rate, words, end, row, octave):
    """A spoken line -> sung: vowels are held until the next word is due, consonants stay short, one note
    per word with a glide and vibrato. row = [(word, start, length, note)], the true times."""
    import pyworld as pw
    fp = 5.0
    x = np.ascontiguousarray(x, float)
    f0, t = pw.dio(x, rate, f0_floor=60, f0_ceil=500, frame_period=fp)
    f0 = pw.stonemask(x, f0, t, rate)
    sp, ap, n = pw.cheaptrick(x, f0, t, rate), pw.d4c(x, f0, t, rate), len(f0)
    was, now = [], []                              # the same moments before and after
    for k, (word, (_, a, length, _)) in enumerate(zip(words, row)):
        edge = [p[0] for p in word] + [words[k + 1][0][0] if k + 1 < len(words) else end]
        size = np.diff(edge)
        vowel = np.array([p[1][:1] in "aAeEiIoO0uUV@3" for p in word])
        want = (row[k + 1][1] if k + 1 < len(row) else a + length) - a
        extra = want - size.sum()
        if extra > 0 and vowel.any():
            size = size + extra * np.where(vowel, size, .06 * size) / (size * np.where(vowel, 1, .06)).sum()
        else:
            size = size * want / size.sum()
        was += edge[:-1]
        now += list(a + np.concatenate([[0], np.cumsum(size)[:-1]]))
    was.append(end)
    now.append(row[-1][1] + row[-1][2])
    T = np.arange(now[0], now[-1], fp / 1000)
    src = np.clip(np.interp(T, now, was) * 1000 / fp, 0, n - 1)
    note = np.array([row[max(0, np.searchsorted([r[1] for r in row], s, "right") - 1)][3] for s in T]) * octave
    note = np.exp(np.convolve(np.pad(np.log(note), 6, "edge"), np.ones(13) / 13, "valid")) * 2 ** (.3 * np.sin(2 * np.pi * 5.3 * T) / 12)
    i = src.astype(int)
    j, f = np.minimum(i + 1, n - 1), (src - i)[:, None]
    S = np.exp((1 - f) * np.log(sp[i] + 1e-16) + f * np.log(sp[j] + 1e-16))
    y = pw.synthesize(np.where(f0[np.round(src).astype(int)] > 0, note, 0.0), np.ascontiguousarray(S), np.ascontiguousarray((1 - f) * ap[i] + f * ap[j]), rate, fp)
    y = resample_poly(y, 320, 147) if rate == 22050 else resample_poly(y, SR, rate)
    y[-960:] *= np.linspace(1, 0, 960)
    return y / (np.sqrt(np.mean(y ** 2)) + 1e-9)


NOTES = [220.0, 246.9, 261.6, 293.7, 329.6, 392.0]


def score(lines, seed=1, fill=.86, late=0.0, drift=.03, skip=(), bars=1.0):
    """Where every word is sung: one line per bar, words on sixteenths, with human drift."""
    rng = np.random.default_rng(seed)
    out = []
    for i, l in enumerate(lines):
        words = l.split()
        n = np.array([timing.syllables(w) for w in words], float)
        at = np.round(np.concatenate([[0], np.cumsum(n) / n.sum()]) * timing.bar(bars) * fill / (BEAT / 4)) * BEAT / 4
        a = timing.bar(i * bars) + late + at[:-1] + rng.uniform(-drift, drift, len(words))
        a[0] = max(a[0], .02)
        end = np.append(a[1:], timing.bar(i * bars) + late + at[-1])
        out.append(None if i in skip else [(w, float(s), float(min(e - s, 1.5)), NOTES[rng.integers(len(NOTES))]) for w, s, e in zip(words, a, end)])
    return out


def voice_track(lines, plan, seconds, voice="en-us", octave=.5, cache=CACHE):
    """All sung lines on one track, with silence between them."""
    key = hashlib.md5(json.dumps([lines, plan, seconds, voice, octave, 3]).encode()).hexdigest()[:16]
    path = os.path.join(cache, key + ".npy")
    if not os.path.exists(path):
        os.makedirs(cache, exist_ok=True)
        global _espeak
        if "_espeak" not in globals():
            _espeak = Espeak()
        v = np.zeros(int((seconds + 4) * SR), np.float32)
        for l, row in zip(lines, plan):
            if row:
                x, words, end = _espeak.say(l, voice)
                y = sing(x, _espeak.rate, words, end, row, octave)
                a = int(round(row[0][1] * SR))
                v[a:a + len(y)] += y[:len(v) - a].astype(np.float32)
        np.save(path, v[:int(seconds * SR)])
    return np.load(path).astype(float)


# ------------------------------------------------------------------ a backing

def band(seconds, seed=0, strum=False, bpm=timing.FILM["bpm"], late=0.0):
    """Drums, bass and chords. strum=True: looser drums and a strummed instrument in the middle, where the
    voice is; else plucked notes and chords left and right."""
    rng = np.random.default_rng(seed)
    beat, n = 60 / bpm, int((seconds + 4) * SR)
    out = np.zeros((n, 2))
    loose = .008 if strum else 0

    def put(x, t, l=1.0, r=1.0):
        a = int(round((t + late + rng.normal(0, 1) * loose) * SR))
        if 0 <= a < n:
            x = x[:n - a]
            out[a:a + len(x), 0] += l * x
            out[a:a + len(x), 1] += r * x

    tt = lambda s: np.arange(int(s * SR)) / SR
    tone = lambda f, t, k, p: sum(np.sin(2 * np.pi * f * m * t) / m ** p for m in range(1, k + 1))
    t = tt(.3)
    kick = np.sin(2 * np.pi * (50 * t + 2.7 * (1 - np.exp(-t / .03)))) * np.exp(-t / .1)
    noise = sosfilt(butter(2, [900, 7000], "band", fs=SR, output="sos"), rng.standard_normal(len(t)))
    snare = .5 * noise * np.exp(-t / .07) + .4 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / .05)
    hat = sosfilt(butter(4, 7000, "high", fs=SR, output="sos"), rng.standard_normal(int(.06 * SR))) * np.exp(-tt(.06) / .018)
    chords = [(110.0, [220, 261.6, 329.6]), (87.3, [220, 261.6, 349.2]), (130.8, [196, 261.6, 329.6]), (98.0, [196, 246.9, 293.7])]
    for b in range(int(seconds / beat) + 4):
        t0, (root, ch) = b * beat, chords[(b // 4) % 4]
        put(.9 * kick * (b % 4 in (0, 2)) + .5 * snare * (b % 4 in (1, 3)), t0)
        for e in range(2):
            put(.15 * hat, t0 + e * beat / 2, .6, 1)
            s = tt(beat / 2)
            put(.2 * np.sin(2 * np.pi * root * s) * np.exp(-s / .3) * np.minimum(s / .004, 1), t0 + e * beat / 2)
        s = tt(.5)
        for e in range(4 if strum else 2):
            if strum and rng.random() < (1 if e % 2 == 0 else .6):
                for q, f in enumerate([ch[0] / 2, *ch, ch[0] * 2]):
                    put(.045 * rng.uniform(.6, 1) * tone(f, s, 8, 1.2) * np.exp(-s / .16) * np.minimum(s / .002, 1), t0 + e * beat / 4 + q * .007, 1, .95)
            elif not strum:
                put(.09 * tone(2 * ch[(2 * b + e) % 3], s, 5, 1.3) * np.exp(-s / .15) * np.minimum(s / .002, 1), t0 + e * beat / 2, *((1, .3) if e else (.3, 1)))
        if b % 4 == 0:
            s = tt(4 * beat)
            env = np.minimum(s / .05, 1) * np.minimum((s[-1] - s) / .08, 1)
            for f in ch:
                put(.04 * env * tone(f - .7, s, 4, 1), t0, 1, .25)
                put(.04 * env * tone(f + .8, s, 4, 1), t0, .25, 1)
    return out[:int(seconds * SR)]


def mix(v, b, db):
    """The voice in the middle with a little room around it, `db` louder than the backing while it sings."""
    on = np.abs(v) > 1e-3
    v = v * np.sqrt(np.mean(b[on] ** 2)) / np.sqrt(np.mean(v[on] ** 2)) * 10 ** (db / 20)
    rng, n = np.random.default_rng(5), int(.5 * SR)
    room = rng.standard_normal((n, 2)) * np.exp(-np.arange(n) / SR / .12)[:, None]
    room[:int(.012 * SR)] = 0
    room /= np.sqrt((room ** 2).sum(0))
    y = b + v[:, None] + .24 * np.stack([fftconvolve(v, room[:, c])[:len(v)] for c in (0, 1)], 1)
    return (y / np.abs(y).max() * .89).astype(np.float32)


def true_times(plan):
    return [[(w, a, d) for w, a, d, _ in r] if r else None for r in plan]


# ------------------------------------------------------------------ the tests

def as_heard(plan, seed=3, lost=.12, wrong=.10):
    """What a speech model would say: it turns to the next word after 2/3 of this one, loses some words,
    mishears others, and is a few hundredths off."""
    rng, out = np.random.default_rng(seed), []
    for row in plan:
        for k, (w, a, d, _) in enumerate(row or []):
            s = row[k - 1][1] + .67 * row[k - 1][2] if k else a - .05
            e = a + .67 * d
            if rng.random() < lost:
                continue
            w = w[:-1] + "m" if rng.random() < wrong and len(w) > 3 else w
            out.append((" " + w, max(0.0, s + rng.normal(0, .03)), e + rng.normal(0, .03), float(rng.uniform(.5, .99))))
    return out


def errors(lines, plan):
    """Found minus true start of every word, in seconds (split lines are put together again)."""
    found = [w["t0"] for l in lines for w in l["words"]]
    true = [a for row in plan for _, a, _, _ in row or []]
    assert len(found) == len(true), "words were lost"
    assert all(b > a for a, b in zip(found, found[1:])), "words are out of order"
    return np.array(found) - np.array(true)


def places():
    """fit_to_film: with singers who start up to a third of a second early or late, every place of the film must
    still get its own line, and the beat must meet the film's beat."""
    rng, bad, bar = np.random.default_rng(4), 0, timing.bar(1)
    for case in range(200):
        late, beat = rng.uniform(0, bar), 0.0
        t = np.array([timing.bar(i) + late + rng.uniform(-.33, .33) for i in range(16)])
        start = t[0] - .10                                                # what line_start finds
        lines = [{"no": str(i + 1), "t0": x - start} for i, x in enumerate(t)]
        d = align.fit_to_film(lines, timing.FILM["bpm"], (-start) % BEAT)
        place = np.floor((t - start + d + .2) / bar)
        off = abs((beat - start + d + BEAT / 4) % (BEAT / 2) - BEAT / 4)
        bad += len(set(place)) < 16 or place[0] < 0 or off > .06
    print(f"{'lines and beat':>22}: {200 - bad} of 200 singers fit the 16 places and the beat  {'ok' if bad < 10 else 'NOT GOOD'}")
    return bad >= 10


def fixed_start(cache):
    """A film that starts at a known second of a long song: the lines are sung there and, a minute earlier, once
    before. Every place must get its line, the start may only move to the beat, and the cut must loop."""
    begin, seconds, bad = timing.CONFIG["song_start"], timing.CONFIG["song_start"] + 42.0, 0
    for case, (late, off) in enumerate(((0.0, .07), (.12, -.10), (-.10, .20))):
        rng, part = np.random.default_rng(case), []
        for l in timing.on_times(LINES):
            ws = l["words"]
            at = np.array([w["t0"] for w in ws]) + late + rng.uniform(-.03, .03, len(ws))
            end = np.append(at[1:], at[-1] + .45)
            part.append([(w["w"], float(s), float(min(e - s, 1.2)), NOTES[rng.integers(len(NOTES))]) for w, s, e in zip(ws, at, end)])
        shift = lambda d: [[(w, a + d, k, n) for w, a, k, n in r] for r in part]
        plan = shift(begin)
        song = mix(voice_track(LINES * 2, shift(begin - 62.0) + plan, seconds, cache=cache), band(seconds, late=(begin + off) % BEAT), 3)
        truth = np.array([a for r in plan for _, a, _, _ in r])

        def hear(s):
            return [(w, a, b, p) for w, a, b, p in as_heard(shift(0.0), seed=case)]
        with tempfile.TemporaryDirectory() as d:
            sf.write(os.path.join(d, "song.wav"), song, SR)
            with open(os.path.join(d, "lyrics.txt"), "w", encoding="utf-8") as f:
                f.write("\n".join(LINES))
            here = align.models_here
            align.models_here = dict
            t = time.time()
            try:
                lines, r = align.run(d, start=begin, hear=hear, fit=True)
            finally:
                align.models_here = here
            got = json.load(open(os.path.join(d, "aligned.json")))
            y = sf.read(os.path.join(d, "song_cut.wav"))[0]
            e = np.abs(np.array([w["t0"] for l in lines for w in l["words"]]) + r["start"] - truth)
            full = sum(timing.slot(i, got) is not None for i in range(len(LINES)))
            beat = abs((got.get("beat", 9) + r["start"] - begin - off + BEAT / 2) % BEAT - BEAT / 2)
            step = np.abs(y[0] - y[-1]).max() / np.abs(np.diff(y, axis=0)).max()
            ok = full == len(LINES) and abs(r["start"] - begin) < .34 and np.median(e) < .06 and (e < .2).mean() > .9 and lines[0]["t0"] > .04 and beat < .03 and step < 1.2 and len(y) == int(round(timing.FILM["length"] * SR))
            bad += not ok
            print(f"song {case + 1}: starts {r['start'] - begin:+.2f} s from the fixed second, {full} of {len(LINES)} places filled, first word at {lines[0]['t0']:.2f} s, half of the words within {np.median(e):.3f} s, "
                  f"{(e < .2).mean():.0%} within 0.2 s, beat off by {beat:.3f} s, step at the loop {step:.2f} of the largest inside, {time.time() - t:.0f} s  {'ok' if ok else 'NOT GOOD'}")
    print("all good" if not bad else f"{bad} of 3 songs failed")
    return bad


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--cache", default=CACHE)
    o = a.parse_args()
    if timing.LINE_TIMES:
        return fixed_start(o.cache)
    seconds = timing.FILM["length"]
    plan = score(LINES)
    song = mix(voice_track(LINES, plan, seconds, cache=o.cache), band(seconds), 3)
    bad = int(places())
    stamp = lambda t: f"[{int(t // 60):02d}:{t % 60:05.2f}]"
    lrc = "\n".join(stamp(r[0][1]) + l for r, l in zip(plan, LINES))
    cases = [("words + speech model", "lyrics.txt", "\n".join(LINES), lambda s: as_heard(plan), .06, .90),
             ("line times, no model", "lyrics.lrc", lrc, None, .15, .60),
             ("words only, no model", "lyrics.txt", "\n".join(LINES), None, None, None)]
    for name, file, text, hear, mid, share in cases:
        with tempfile.TemporaryDirectory() as d:
            sf.write(os.path.join(d, "song.wav"), song, SR)
            with open(os.path.join(d, file), "w", encoding="utf-8") as f:
                f.write(text)
            here = align.models_here
            align.models_here = dict                                      # no real model in these tests
            t = time.time()
            try:
                lines, r = align.run(d, hear=hear)
            finally:
                align.models_here = here
            e = np.abs(errors(lines, plan))
            saved = json.load(open(os.path.join(d, "aligned.json")))["lines"]
            html = open(os.path.join(d, "check.html"), encoding="utf-8").read()
            assert len(saved) == len(lines) and "/*DATA*/null" not in html and len(sf.read(os.path.join(d, "song_cut.wav"))[0]) == int(seconds * SR)
            ok = mid is None or (np.median(e) <= mid and (e < .2).mean() >= share)
            bad += not ok
            print(f"{name:>22}: half of the words within {np.median(e):.3f} s, {(e < .2).mean():.0%} within 0.2 s, worst {e.max():.2f} s, {r['bpm']:.1f} BPM, {time.time() - t:.0f} s  {'ok' if ok else 'NOT GOOD ENOUGH'}{'' if mid else '  (only a first guess: tap mode is for this)'}")
    print("all good" if not bad else f"{bad} of {len(cases) + 1} tests failed")
    return bad


if __name__ == "__main__":
    sys.exit(main())
