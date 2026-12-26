"""Finds when every word of the user's text is sung in their song, and writes it for the film.

    .venv/bin/python tools/blocklyric/align.py [--song file] [--text file] [--start about-seconds [--exact]]
                                               [--length 61] [--model small.en]

Reads   projects/<name>/lyrics/song.* and lyrics.lrc, lyrics.srt or lyrics.txt (BLOCKLYRIC_PROJECT=<name>, else block-lyric)
Writes  song_cut.wav  the wanted part of the song; its first sample is time 0 of the film
        aligned.json  the user's words with their times, the file timing.load() reads
        check.html    a page to listen, correct the times, or tap the words in by hand

How: a speech model that is already on this computer (faster-whisper, CPU only) says roughly when it
heard which word; a matcher lays the user's words over what was heard; then one solver places every
syllable on the sound itself (voice band of the middle channel) and fills the words nobody heard.
Without a model the solver still makes a first guess, and the page is used to tap the words.

A film with "song_start" in its film.json starts there, whatever the first word of the text is: the start only
moves by up to a third of a second, to the beat and to the line times the film was built on. If the film loops,
song_cut.wav loops too. Where the beats of the song fall is written to aligned.json as well.

Everything stays on this computer. The words are never printed, only line and word numbers.
"""
import argparse
import difflib
import glob
import json
import os
import re
import subprocess
import sys
import traceback
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["HF_HUB_OFFLINE"] = "1"            # never ask the internet for a model
os.environ["CUDA_VISIBLE_DEVICES"] = ""       # never touch the graphics card

import numpy as np                                                                    # noqa: E402
from numpy.lib.stride_tricks import sliding_window_view                               # noqa: E402
from scipy.ndimage import gaussian_filter1d, maximum_filter1d, uniform_filter1d       # noqa: E402
from scipy.signal import resample_poly                                                # noqa: E402

import timing                                                                         # noqa: E402

RATE, LOW, FPS = 48000, 16000, 100            # file rate, analysis rate, analysis frames per second
MIN_WORD, MAX_WORD, HOLD = 0.12, 1.6, 0.9     # seconds
MAX_WORDS, MAX_LETTERS = 10, 46               # what fits on screen in one line
LINE_PLAY = 0.35                              # how far a line start from an .lrc or .srt may move
LAST_LINE = timing.bar(timing.FILM["bars"]) - .2   # lines that begin later are never shown (see timing.in_window)
BEYOND = 8.0                                  # seconds that are heard past the end of the film
SONG_TYPES = (".mp3", ".m4a", ".wav", ".flac", ".opus")
TEXT_FILES = ("lyrics.lrc", "lyrics.srt", "lyrics.txt")        # same order as timing.load()
MODELS = ("small.en", "small", "distil-small.en", "medium.en", "medium", "large-v3-turbo", "distil-large-v3", "large-v3", "large-v2", "base.en", "base", "tiny.en", "tiny")


class Stop(Exception):
    """Something the user has to fix; the message is shown as it is."""


# ------------------------------------------------------------------ the user's text

def spoken(word):
    return any(c.isalnum() for c in word) or word in "&+"


def heading(row):
    """[Chorus], Verse 2: and the like are labels, not words that are sung."""
    return bool(re.fullmatch(r"\s*\[.*\]\s*", row) or re.fullmatch(r"\W*(verse|chorus|pre-?chorus|bridge|intro|outro|hook|refrain|interlude|instrumental)\W*\d*\W*", row, re.I))


def read_text(path, start=0.0, length=1e9):
    """-> (lines, notes). A line = {"no", "words", "t0", "end", "times"}; times are film time or None."""
    kind, notes, lines = os.path.splitext(path)[1].lower(), [], []
    try:
        raw = open(path, encoding="utf-8-sig").read()
    except UnicodeDecodeError:
        raise Stop(f"{os.path.basename(path)} could not be read. Open it in a text editor and save it again as UTF-8.")
    if kind in (".lrc", ".srt"):
        m = re.search(r"\[offset:\s*([+-]?\d+)\s*\]", raw, re.I) if kind == ".lrc" else None
        shift = start + (int(m[1]) / 1000 if m else 0.0)
        by_word = kind == ".lrc" and re.search(r"<\d+:\d+", raw)
        outside = 0
        for i, l in enumerate(timing.read_lrc(path) if kind == ".lrc" else timing.read_srt(path)):
            words, times = [], []
            for w in l["words"]:
                parts = [p for p in re.sub(r"</?\w[^>]*>|\{[^}]*\}", " ", w["w"]).split() if spoken(p)]
                for k, p in enumerate(parts):
                    words.append(p)
                    times.append(w["t0"] - shift + k * (w["t1"] - w["t0"]) / len(parts))
            t0 = l["t0"] - shift
            if words and -LINE_PLAY <= t0 < length - 0.3:
                lines.append({"no": str(i + 1), "words": words, "t0": max(t0, 0.0), "end": l["t1"] - shift, "times": times if by_word else None})
            else:
                outside += bool(words)
        if outside:
            notes.append(f"{outside} lines of the text are outside the part that was cut and are not used.")
    else:
        for i, row in enumerate(raw.splitlines()):
            if not row.strip():
                continue
            if heading(row):
                notes.append(f"Row {i + 1} looks like a label, not words that are sung. It is left out.")
                continue
            words = [w for w in row.split() if spoken(w)]
            if words:
                lines.append({"no": str(len(lines) + 1), "words": words, "t0": None, "end": None, "times": None})
    if not lines:
        raise Stop(f"{os.path.basename(path)} has no words for this part of the song.")
    return lines, notes


# ------------------------------------------------------------------ the song

def decode(path):
    """Any audio file -> float32 stereo at 48 kHz, from its first sample."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0", "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout[:len(r.stdout) // 8 * 8], np.float32).reshape(-1, 2)
    if len(x) < RATE:
        raise Stop(f"{os.path.basename(path)} could not be opened as a song.")
    return x


def ring(x, start, length, melt=.045):
    """A piece that can follow itself without a click: what comes after its end melts into its first 45 ms."""
    a, n, k = int(round(start * RATE)), int(round(length * RATE)), int(melt * RATE)
    y, after = x[a:a + n].copy(), x[a + n:a + n + k]
    if len(y) == n and len(after) == k:
        w = np.linspace(0, np.pi / 2, k, dtype=np.float32)[:, None]
        y[:k] = y[:k] * np.sin(w) + after * np.cos(w)
    return y


def cut(x, start, length):
    """The wanted part, sample exact, 10 ms fade in and 0.6 s fade out."""
    a = int(round(start * RATE))
    y = x[a:a + int(round(length * RATE))].copy()
    i, o = int(.010 * RATE), int(.6 * RATE)
    y[:i] *= np.linspace(0, 1, i, dtype=np.float32)[:, None]
    y[-o:] *= (np.cos(np.linspace(0, np.pi, o)) * .5 + .5).astype(np.float32)[:, None]
    return y


def spectrum(x, win, size, hop=LOW // FPS):
    """(frames, bins) complex; frame i is centred on i * hop samples."""
    f = sliding_window_view(np.pad(x, win // 2), win)[::hop][:len(x) // hop + 1]
    return np.fft.rfft(f * np.hanning(win), size, axis=1)


def bands(lo, hi, n, size):
    """n triangular filters, evenly spaced on the mel scale."""
    mel = np.linspace(*(2595 * np.log10(1 + np.array([lo, hi]) / 700)), n + 2)
    hz = 700 * (10 ** (mel / 2595) - 1)
    f = np.fft.rfftfreq(size, 1 / LOW)
    return np.stack([np.clip(np.minimum((f - a) / (b - a), (c - f) / (c - b)), 0, None) for a, b, c in zip(hz, hz[1:], hz[2:])], 1)


def rises(E):
    """How much louder each frame got, summed over the bands (log scale)."""
    L = np.log10(E + 1e-2 * np.percentile(E, 60, axis=0, keepdims=True) + 1e-12)
    return np.maximum(np.diff(L, axis=0, prepend=L[:1]), 0).sum(1)


class Sound:
    """What the ear needs from the song: when the voice sounds and when it starts something new."""

    def __init__(self, cut48):
        self.length = len(cut48) / RATE
        x = resample_poly(cut48.astype(np.float64), 1, 3, axis=0)
        self.mono = x.mean(1).astype(np.float32)
        L, R = (spectrum(x[:, c], 640, 1024) for c in (0, 1))
        self.n = len(L)
        self.beat_env = rises((np.abs(L) ** 2 + np.abs(R) ** 2) @ bands(40, 7500, 40, 1024))
        # singers are mixed to the middle: keep what is the same on both sides
        sm = lambda a: uniform_filter1d(uniform_filter1d(a, 3, axis=1), 5, axis=0)
        same = sm(np.real(L * np.conj(R))) / (sm(np.abs(L) ** 2 + np.abs(R) ** 2) / 2 + 1e-12)
        mid = (L + R) / 2 * np.clip((same - .6) / .35, 0, 1)
        voice = np.abs(mid) ** 2 @ bands(200, 4000, 32, 1024)
        o = rises(voice)
        top = maximum_filter1d(uniform_filter1d(maximum_filter1d(o, 60), 200), 3)
        self.onset = np.clip(o / (0.75 * top + 0.25 * np.percentile(o, 97) + 1e-9), 0, 1.2)
        self._starts = {}
        self.voice = self._voice(mid)
        self.cum = np.concatenate([[0], np.cumsum(self.voice)]) / FPS

    def _voice(self, mid):
        """0..1 per frame: is somebody singing? Uses the small voice detector inside faster-whisper."""
        hop, win = LOW // FPS, 640
        y = np.zeros(self.n * hop + win)
        w = np.hanning(win)
        for i, fr in enumerate(np.fft.irfft(mid, 1024, axis=1)[:, :win] * w):
            y[i * hop:i * hop + win] += fr
        y = (y[win // 2:] / 2).astype(np.float32)
        P = []
        try:
            from faster_whisper.vad import get_vad_model
            detect = get_vad_model()
            for s in (y, self.mono):
                s = s / (np.percentile(np.abs(s), 99) + 1e-9) * .5
                p = np.asarray(detect(np.pad(s, (0, -len(s) % 512)).astype(np.float32))).ravel()
                P.append(np.interp(np.arange(self.n) / FPS, (np.arange(len(p)) + .5) * 512 / LOW, p))
        except Exception:
            pass                                          # no detector: fall back to loudness alone
        e = np.sqrt(uniform_filter1d(y ** 2, 800)[::hop][:self.n] + 1e-12)
        e = np.log10(np.pad(e, (0, self.n - len(e)), "edge"))
        lo, hi = np.percentile(e, [15, 85])
        loud = np.clip((e - lo) / max(hi - lo, .3), 0, 1)
        if not P:
            return loud
        p = np.maximum(*P)
        p = p / max(np.percentile(p, 90), .15)
        return np.clip(.75 * p + .25 * loud, 0, 1)

    def starts(self, lead):
        """How well a word can start at each frame, if its vowel comes `lead` seconds later."""
        k = round(lead * FPS)
        if k not in self._starts:
            o = self.onset
            if k < 2:
                self._starts[k] = o
            else:
                far = np.arange(max(1, k // 2), k + k // 2 + 2)
                later = np.max([np.pad(o[d:], (0, d)) * (1 - .5 * abs(d - k) / k) for d in far], 0)
                self._starts[k] = .5 * o + .6 * later
            sung = maximum_filter1d(self.voice, 36, origin=-18)      # and somebody sings within .35 s
            self._starts[k] = self._starts[k] * (.35 + .65 * sung)
        return self._starts[k]

    def exact(self, t, lead):
        """The start nearest to frame t, finer than one frame, in seconds."""
        o = self.starts(lead)
        i = max(1, t - 2) + int(np.argmax(o[max(1, t - 2):t + 4]))
        i = min(i, self.n - 2)
        a, b, c = o[i - 1:i + 2]
        d = a - 2 * b + c
        return float(i + (np.clip(.5 * (a - c) / d, -.5, .5) if d < 0 else 0)) / FPS


def tempo(sound, near=timing.FILM["bpm"]):
    """-> beats per minute, first beat (s), first beat of a bar (s), how sure the bar is (0..1)."""
    env = sound.beat_env - uniform_filter1d(sound.beat_env, 2 * FPS)
    t = np.arange(len(env)) / FPS

    def strength(b):
        f = b / 60
        return sum(w * np.abs(np.exp(-2j * np.pi * np.outer(f * h, t)) @ env) for h, w in ((1, 1.0), (2, .7), (4, .4)))

    grid = np.arange(near / 2 ** .5, near * 2 ** .5, .1)
    b = grid[np.argmax(strength(grid) * np.exp(-.5 * (np.log2(grid / near) / .6) ** 2))]
    fine = np.arange(b - .3, b + .3, .01)
    bpm = float(fine[np.argmax(strength(fine))])
    beat = 60 / bpm
    e = gaussian_filter1d(np.maximum(env, 0), 1.5)
    phases = np.arange(0, beat, .005)
    comb = lambda p, step: np.interp(np.arange(p, t[-1], step), t, e).mean()
    first = float(phases[np.argmax([comb(p, beat) + .5 * comb(p, beat / 2) for p in phases])])
    # which beat is the "one": bass and chords change there, and the kick is strongest
    P = np.abs(spectrum(sound.mono.astype(np.float64), 4096, 4096)) ** 2
    hz = np.fft.rfftfreq(4096, 1 / LOW)
    use = (hz > 55) & (hz < 1200)
    pitch = np.round(12 * np.log2(hz[use] / 55)).astype(int) % 12
    C = np.stack([np.sqrt(P[:, use][:, pitch == k].sum(1)) for k in range(12)], 1)
    k = np.arange(int((sound.length - first) / beat))
    mean = [C[int((first + (i + .1) * beat) * FPS):int((first + (i + .9) * beat) * FPS) + 1].mean(0) for i in k]
    mean = np.stack([m / (np.linalg.norm(m) + 1e-9) for m in mean])
    change = np.concatenate([[np.nan], 1 - (mean[1:] * mean[:-1]).sum(1)])
    low = rises(P[:, (hz > 35) & (hz < 130)].sum(1, keepdims=True))
    kick = np.array([low[max(0, int((first + i * beat - .04) * FPS)):int((first + i * beat + .06) * FPS) + 1].max() for i in k])
    score = np.array([np.nanmean(change[j::4]) / (np.nanmean(change) + 1e-9) + .5 * kick[j::4].mean() / (kick.mean() + 1e-9) for j in range(4)])
    one = int(np.argmax(score))
    return bpm, first, first + one * beat, float(np.clip((score[one] - np.sort(score)[-2]) / .5, 0, 1))


# ------------------------------------------------------------------ what a speech model heard

def models_here():
    """Speech models faster-whisper can use that are already on this disk -> {name: folder}."""
    home = os.path.expanduser("~")
    hub = os.environ.get("HF_HUB_CACHE") or os.path.join(os.environ.get("HF_HOME") or os.path.join(home, ".cache", "huggingface"), "hub")
    found = {}
    for p in glob.glob(os.path.join(hub, "models--*whisper*", "snapshots", "*")) + glob.glob(os.path.join(home, ".cache", "hyperframes", "**", "*whisper*"), recursive=True):
        size = os.path.getsize(os.path.join(p, "model.bin")) if os.path.exists(os.path.join(p, "model.bin")) else 0
        if size > 1e7 and os.path.exists(os.path.join(p, "config.json")):
            name = next((q for q in p.split(os.sep) if "whisper" in q.lower()), p)
            found[re.sub(r"^.*?(distil-)?whisper-", r"\1", name.lower())] = p
    return found


def recognise(sound, folder):
    """-> [(word, start, end, how sure)] as the model heard it. Never shown, never stored."""
    from faster_whisper import WhisperModel
    m = WhisperModel(folder, device="cpu", compute_type="int8", cpu_threads=min(4, os.cpu_count() or 4), local_files_only=True)
    parts, _ = m.transcribe(sound.mono, language="en", word_timestamps=True, beam_size=5, temperature=0.0, condition_on_previous_text=False, vad_filter=False, no_speech_threshold=None)
    return [(w.word, float(w.start), float(w.end), float(w.probability)) for p in parts for w in p.words or []]


# ------------------------------------------------------------------ matching

SHORT = {"wanna": "want to", "gonna": "going to", "gotta": "got to", "gimme": "give me", "lemme": "let me", "kinda": "kind of", "outta": "out of", "cannot": "can not", "cant": "can not", "wont": "will not", "aint": "is not",
         "im": "i am", "ive": "i have", "id": "i would", "youre": "you are", "youve": "you have", "youll": "you will", "youd": "you would", "were": "were", "theyre": "they are", "theyll": "they will", "itll": "it will",
         "its": "it is", "thats": "that is", "whats": "what is", "hes": "he is", "shes": "she is", "theres": "there is", "heres": "here is", "lets": "let us",
         "cause": "because", "cos": "because", "cuz": "because", "coz": "because", "til": "until", "till": "until", "em": "them", "ya": "you", "yall": "you all", "ok": "okay", "thru": "through", "tho": "though"}
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "x x twenty thirty forty fifty sixty seventy eighty ninety".split()


def number(n):
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + (" " + ONES[n % 10] if n % 10 else "")
    if n < 1000:
        return ONES[n // 100] + " hundred" + (" " + number(n % 100) if n % 100 else "")
    return number(n // 1000) + " thousand" + (" " + number(n % 1000) if n % 1000 else "") if n < 1000000 else str(n)


def plain(word):
    """One written word -> the simple words it is made of, in one spelling."""
    w = unicodedata.normalize("NFKD", word.lower().replace("&", " and ").replace("+", " plus ")).encode("ascii", "ignore").decode()
    out = []
    for p in re.split(r"[^a-z0-9']+", w):
        q = p.replace("'", "")
        if not q:
            continue
        if q.isdigit() and len(q) < 7:
            out += number(int(q)).split()
        elif q in SHORT and not (q in ("id", "were", "wont", "cant") and "'" not in p):
            out += SHORT[q].split()
        elif re.search(r"[a-z]'(ll|re|ve|d|m)$", p):
            stem, end = p.rsplit("'", 1)
            out += [stem.replace("'", ""), {"ll": "will", "re": "are", "ve": "have", "d": "would", "m": "am"}[end]]
        elif p.endswith("n't"):
            out += [p[:-3].replace("'", ""), "not"]
        elif p.endswith("in'"):
            out.append(q + "g")
        else:
            out.append(q)
    return out


SOUNDS = [(r"^kn|^gn", "n"), (r"^wr", "r"), (r"^wh", "w"), (r"mb$", "m"), (r"ph", "f"), (r"igh", "i"), (r"gh", ""), (r"tch|ch", "C"), (r"sh|tio|cio|sio", "S"), (r"th", "T"), (r"ck", "k"), (r"dg", "j"), (r"qu", "kw"), (r"x", "ks"),
          (r"c(?=[eiy])", "s"), (r"c", "k"), (r"z", "s"), (r"(?<=.)e$", ""), (r"(?<=.)es$", "s"), (r"(?<=.)ed$", "d"), (r"[aeiouy]+[wh]?", "a"), (r"(.)\1+", r"\1")]


def sounds(w):
    """A rough picture of how a word sounds, so different spellings can be compared."""
    for a, b in SOUNDS:
        w = re.sub(a, b, w)
    return w


def likeness(a, b, _seen={}):
    """0..1: same word, nearly the same letters, or nearly the same sound."""
    if a == b:
        return 1.0
    k = (a, b)
    if k not in _seen:
        r = lambda x, y: difflib.SequenceMatcher(None, x, y, autojunk=False).ratio()
        sa, sb = sounds(a), sounds(b)
        by_sound = r(sa, sb) * (.95 if min(len(sa), len(sb)) > 2 else .8)
        _seen[k] = max(r(a, b), .5 * r(a, b) + .5 * by_sound)
    return _seen[k]


def match(words, heard, spans=None):
    """Lay the user's words over the heard ones, in order -> for each word (start, end, how sure) or None.

    Works like comparing two texts: every pair of words gets points for being alike, skipping costs a
    little, and pairs that follow each other directly get a bonus, so a repeated line finds its own turn.
    spans = allowed (from, to) seconds per word when the text came with times.
    """
    A = [(p, i, k, n) for i, w in enumerate(words) for ps in [plain(w)] for n in [len(ps)] for k, p in enumerate(ps)]
    B = [(p, s + (e - s) * k / n, s + (e - s) * (k + 1) / n, c) for w, s, e, c in heard for ps in [plain(w)] for n in [len(ps)] for k, p in enumerate(ps)]
    na, nb = len(A), len(B)
    if not na or not nb:
        return [None] * len(words)
    SKIP_MINE, SKIP_HEARD, NEXT = -.45, -.35, .25

    def points(i, j, di=1, dj=1):
        if spans and not (spans[A[i][1]][0] <= B[j][1] <= spans[A[i][1]][1]):
            return -9.0
        mine, theirs = [a[0] for a in A[i:i + di]], [b[0] for b in B[j:j + dj]]
        s = likeness("".join(mine), "".join(theirs))
        if di + dj > 2 and (s < .85 or s <= max(likeness(x, y) for x in mine for y in theirs)):
            return -9.0
        short = len(A[i][0]) <= 3 and di == 1
        return (-9.0 if s < (.99 if short else .6) else (.7 if short else 1.0 + .06 * min(len(A[i][0]), 8)) * (2.2 * s - 1.2)) * 1.0

    S = np.zeros((na + 1, nb + 1))              # best points so far
    M = np.full((na + 1, nb + 1), -1e9)         # ... when the last step was a pair
    back = {}
    S[1:, 0] = np.cumsum([SKIP_MINE] * na)
    S[0, 1:] = np.cumsum([SKIP_HEARD] * nb)
    for i in range(1, na + 1):
        for j in range(1, nb + 1):
            best, step = -1e9, None
            for di, dj in ((1, 1), (1, 2), (2, 1)):
                if i >= di and j >= dj:
                    p = points(i - di, j - dj, di, dj)
                    if p > 0:
                        v = p + max(S[i - di, j - dj], M[i - di, j - dj] + NEXT)
                        if v > best:
                            best, step = v, (di, dj)
            M[i, j] = best
            v = max((best, 0), (S[i - 1, j] + SKIP_MINE, 1), (S[i, j - 1] + SKIP_HEARD, 2))
            S[i, j] = v[0]
            back[i, j] = (v[1], step)
    got = [[] for _ in words]
    i, j = na, nb
    pair = False
    while i and j:
        kind, step = back[i, j]
        if kind == 0 or pair:
            di, dj = step
            c = float(np.mean([b[3] for b in B[j - dj:j]]))
            s, e = B[j - dj][1], B[j - 1][2]
            for k in range(di):
                _, w, part, n = A[i - di + k]
                got[w].append((part, n, s + (e - s) * k / di, s + (e - s) * (k + 1) / di, c))
            pair = M[i - di, j - dj] + NEXT > S[i - di, j - dj]
            i, j = i - di, j - dj
        elif kind == 1:
            i -= 1
        else:
            j -= 1
    out = []
    for g in got:
        g.sort()
        out.append((g[0][2], g[-1][3], max(x[4] for x in g)) if g and g[0][0] == 0 else None)
    return out


def sure_lines(rows, hits):
    """For each line: was it really heard? At least half of its words, and not only one short word."""
    k, out = 0, []
    for r in rows:
        mine = [(w, h) for w, h in zip(r["words"], hits[k:k + len(r["words"])])]
        k += len(mine)
        got = [w for w, h in mine if h]
        out.append(len(got) >= .5 * len(mine) and (len(got) > 1 or (len(got) == len(mine) and len(got[0]) > 3)))
    return out


def this_part(rows, hits):
    """If the text holds the words of the whole song, keep the lines from the first to the last one that was heard.
    One or two unheard lines at either end stay in: the model may just have missed them."""
    sure = np.flatnonzero(sure_lines(rows, hits))
    if not len(sure):
        return rows, hits, []
    a, b = (int(sure[0]) if sure[0] > 2 else 0), (int(sure[-1]) + 1 if len(rows) - sure[-1] > 3 else len(rows))
    at = np.cumsum([0] + [len(r["words"]) for r in rows])
    n = len(rows) - (b - a)
    return rows[a:b], hits[at[a]:at[b]], [f"{n} lines of the text are not sung in this part and are not used."] if n else []


# ------------------------------------------------------------------ placing words on the sound

# A word starts with its first consonant, but the loud jump is the vowel after it. Usual time between them (s):
LEAD = [(r"s(t|p|k|c|qu)", .22), (r"s[lmnwh]|sch|z", .18), (r"s|c(?=[eiy])|ch|j", .16), (r"f|ph|th(?!(e|is|at|ey|en|ere|em|ese|ose|us|an|eir|ough|y|ou|ee|ine)$)", .13), (r"([pbcgfdt][lr])|qu|tw", .12), (r"[hptkc]|wh", .08), (r"[lrmnwyv]|kn|wr|th", .065), (r"[bdg]", .025)]


def lead(word):
    w = "".join(plain(word))
    return next((t for p, t in LEAD if re.match(p, w)), 0.0)


def likely(hit, syl, late):
    """Where a heard word really starts. Speech models turn to the next word as soon as they have understood
    this one: measured, after 2/3 of it. So on long notes the heard start is far too early, and the heard
    end says more: the word starts about .4 of its length and .15 s per syllable before it.
    late = 0 trusts the heard start, 1 follows the measured pattern."""
    s, e = hit[:2]
    return s + late * max(e - .4 * min(e - s, 1.0) - .15 * syl - s, 0)


def lateness(hits, sound):
    """How much of that pattern this song shows: try several, keep the one with most sound at the starts.
    hits = [(hit, syllables, lead)]"""
    tries = np.arange(0, 1.25, .1)
    v = np.zeros(len(tries))
    for h, n, l in hits:
        o = maximum_filter1d(sound.starts(l), 7)
        v += o[[int(np.clip(likely(h, n, x) * FPS, 0, sound.n - 1)) for x in tries]] / len(hits)
    v = gaussian_filter1d(v, 1.0, mode="nearest") + .06 * np.exp(-.5 * ((tries - .9) / .4) ** 2)
    return float(tries[np.argmax(v)])


def sets_in(sound, hit, back=.9, w=25, least=.30):
    """The moment at which the voice sets in after a pause, near a heard word (start, end, ...); None if it does not."""
    s, e = int(np.clip(hit[0] * FPS, 0, sound.n)), hit[1] * FPS
    f = np.arange(max(0, s - int(back * FPS)), int(min(sound.n - w, e - 8)))
    if not len(f):
        return None
    c = sound.cum * FPS
    before, after = (c[f] - c[np.maximum(f - w, 0)]) / w, (c[f + w] - c[f]) / w
    stays = np.array([(c[s] - c[i]) / max(s - i, 1) if i < s - 5 else 1.0 for i in f])      # it sings on until the word: nothing else in between
    step = np.where((before < .45) & (stays > .5), after - before, 0)
    k = int(np.argmax(step))
    if step[k] < least:
        return None
    # the detector is sure only when the vowel comes: go back to where the rise began
    v, t = uniform_filter1d(sound.voice, 5), int(f[k])
    low = v[max(0, t - 30):t + 1].min() + .12
    while t > max(0, f[k] - 30) and v[t - 1] > low:
        t -= 1
    return t / FPS


def solve(lines, sound, pace, lo=0.0, hi=None):
    """Best start for every syllable of `lines` between lo and hi seconds -> (word starts per line, points).

    A start wants a sound that begins there, the place where the model heard the word (if it did), and a
    natural length after the syllable before it. Lines want to cover the voice and leave the pauses free.
    A line = {"syl": [syllables per word], "lead": [...], "hits": [(centre, spread, weight) or None]}, and
    "from", "to" (seconds) when its start is known from an .lrc or .srt. Works in steps of 20 ms.
    """
    K = 2
    fps = FPS / K
    a, b = int(lo * fps), int((hi if hi else sound.length) * fps)
    T = b - a
    units = [(i, k, s) for i, l in enumerate(lines) for k, n in enumerate(l["syl"]) for s in range(n)]
    if T < 6 * len(units):
        return None, -1e9
    coarse = lambda c: np.maximum(c[a * K:b * K:K], np.pad(c, (0, K))[a * K + 1:b * K + 1:K])
    on, cum, now = coarse(sound.onset), sound.cum[a * K:(b + 1) * K:K][:T + 1], np.arange(T)
    dmin, dmax = int(.08 * fps), min(int(2.4 * fps), T - 1)
    d = np.arange(dmin, dmax)
    stretch = np.maximum(-.5 * (np.log(d / fps / pace) / .5) ** 2, -6)
    QUIET, LOUD = 1.2, 2.5                      # cost per second: silence inside a line, voice outside
    ends = np.minimum(now + int(np.clip(pace * 1.3, .2, 1.0) * fps), T)
    step = stretch - QUIET * d / fps
    best, back = None, []
    for u, (i, k, s) in enumerate(units):
        l = lines[i]
        here = coarse(sound.starts(l["lead"][k])) if s == 0 else .5 * on
        if s == 0 and l["hits"][k]:
            c, sd, w = l["hits"][k]
            here = here + w * np.maximum(-.5 * ((now + a - c * fps) / (sd * fps)) ** 2, -5)
        if s == 0 and k == 0 and l.get("from") is not None:
            here = np.where((now + a >= l["from"] * fps - .5) & (now + a <= l["to"] * fps + .5), here, -1e6)
        if u == 0:
            best = here - LOUD * cum[now] + LOUD * cum[0]
            continue
        if k == 0 and s == 0:                   # a new line: any pause is fine, uncovered voice is not
            src = best + LOUD * cum[ends]
            run = np.maximum.accumulate(src)
            arg = np.maximum.accumulate(np.where(src >= run, now, 0))
            gap = int(MIN_WORD * fps)
            v = np.full(T, -1e9)
            v[gap:] = run[:-gap] - LOUD * np.maximum(cum[gap:T], cum[ends[arg[:-gap]]])
            back.append(np.concatenate([np.zeros(gap, int), arg[:-gap]]))
        else:                                   # score of every (now, syllable length) pair
            src = np.concatenate([np.full(dmax, -1e9), best - QUIET * cum[now]])
            W = sliding_window_view(src, dmax - dmin)[now + 1][:, ::-1] + step
            j = np.argmax(W, 1)
            v = W[now, j] + QUIET * cum[now]
            back.append(np.maximum(now - d[j], 0))
        best = v + here
    total = best - LOUD * (cum[T] - cum[ends])
    t = int(np.argmax(total))
    points, path = float(total[t]), [t]
    for bk in back[::-1]:
        t = int(bk[t])
        path.append(t)
    out = [[None] * len(l["syl"]) for l in lines]
    for (i, k, s), t in zip(units, path[::-1]):
        if s == 0:
            out[i][k] = sound.exact((t + a) * K, lines[i]["lead"][k])
    return out, points


def place(rows, sound, hits=None):
    """Times for all lines. Fills row["starts"], row["heard"] (share) and row["how"]."""
    every = [timing.syllables(w) for r in rows for w in r["words"]]
    for r in rows:
        r["syl"], r["lead"] = [timing.syllables(w) for w in r["words"]], [lead(w) for w in r["words"]]
        r["starts"], r["heard"], r["how"] = None, 0.0, "guess"
        r["hits"] = [None] * len(r["words"])
    timed = rows[0]["t0"] is not None
    voiced = max(sound.cum[-1], 1.0)
    pace = float(np.clip(voiced / sum(every), .16, .6))
    if hits:
        flat = [(h, n, l) for h, (n, l) in zip(hits, [x for r in rows for x in zip(r["syl"], r["lead"])]) if h]
        late = lateness(flat, sound) if len(flat) > 7 else .9
        k, steps = 0, []
        for r in rows:
            mine = hits[k:k + len(r["words"])]
            k += len(r["words"])
            r["heard"] = sum(h is not None for h in mine) / len(mine)
            weight = sum((.4 if len(w) <= 3 else 1.0) for w, h in zip(r["words"], mine) if h)
            if weight < 1 and not (len(mine) <= 2 and weight):
                r["heard"] = 0.0
                continue
            c = [likely(h, n, late) if h else None for h, n in zip(mine, r["syl"])]
            r["hits"] = [(x, .06 + .10 * min(h[1] - h[0], 2.0), .4 + .6 * h[2]) if h else None for x, h in zip(c, mine)]
            # after a pause the model is often half a second late or early: there the voice itself says when the line begins
            j = next(i for i, x in enumerate(c) if x is not None)
            begin = sets_in(sound, mine[0] if not j else (max(c[j] - pace * sum(r["syl"][:j]), 0), c[j]))
            if begin is not None:
                r["hits"][0], c[0] = (begin, .15, .6) if j else (begin, .10, max(r["hits"][0][2], .8)), begin
            steps += [(c[i + 1] - c[i]) / r["syl"][i] for i in range(len(c) - 1) if c[i] is not None and c[i + 1] is not None]
        if len(steps) > 5:
            pace = float(np.clip(np.median(steps), .12, .8))
    if timed:
        for r in rows:
            r["from"], r["to"] = max(r["t0"] - LINE_PLAY, 0), r["t0"] + LINE_PLAY
            for i, t in enumerate(r["times"] or []):
                r["hits"][i] = r["hits"][i] if r["hits"][i] and abs(r["hits"][i][0] - t) < .3 else (t, .06, 1.0)
        got = solve(rows, sound, pace)[0]
        for r, s in zip(rows, got or [None] * len(rows)):
            r["starts"], r["how"] = s or [w["t0"] for w in timing.spread(" ".join(r["words"]), r["t0"], r["end"])], "file"
        return pace
    known = [r for r in rows if r["heard"]]
    if len(known) < max(2, .2 * len(rows)):        # nothing useful was heard: guess from the voice alone
        tries = [(solve(rows, sound, p), p) for p in pace * np.array([.6, .75, .9, 1.05])]
        (got, _), pace = max(tries, key=lambda x: x[0][1])
        for r, s in zip(rows, got or [None] * len(rows)):
            r["starts"] = s
        if not got:
            lay_on_bars(rows, sound)
        return pace
    for r, s in zip(known, solve(known, sound, pace)[0] or []):
        r["starts"], r["how"] = s, "heard"
    # lines nobody heard go into the room that is left; they never push the others
    i = 0
    while i < len(rows):
        j = i
        while j < len(rows) and not rows[j]["heard"]:
            j += 1
        if j > i:
            lo = rows[i - 1]["starts"][-1] + max(.2, pace * rows[i - 1]["syl"][-1]) if i else 0.0
            hi = rows[j]["starts"][0] - .1 if j < len(rows) else sound.length - .3
            group = rows[i:j]
            while group:
                need = .5 * pace * sum(sum(r["syl"]) for r in group)
                sung = sound.cum[int(np.clip(hi * FPS, 0, sound.n))] - sound.cum[int(np.clip(lo * FPS, 0, sound.n))]
                fits = hi - lo > max(need, .3) and (sung > need or (i > 0 and j < len(rows)))      # at the ends of the film only where somebody sings
                got = solve(group, sound, pace, lo, hi)[0] if fits else None
                if got:
                    for r, s in zip(group, got):
                        r["starts"] = s
                    break
                (group.pop(0) if not i else group.pop())["how"] = "no room"
        i = j + 1
    return pace


def lay_on_bars(rows, sound):
    """Last resort: lines evenly on the bars of the film."""
    step = max(1, round(sound.length / timing.bar(1) / len(rows) * 2)) / 2
    for i, r in enumerate(rows):
        t = timing.bar(i * step)
        r["starts"] = [w["t0"] for w in timing.spread(" ".join(r["words"]), t + .12, t + timing.bar(step))]


# ------------------------------------------------------------------ clean lines for the film

def finish(rows, sound, pace):
    """Starts -> lines for timing.load(): order, shortest and longest word, line ends, long lines split."""
    lines = []
    for r in rows:
        if r["starts"]:
            lines.append({"no": r["no"], "heard": r["heard"], "how": r["how"], "words": [{"w": w, "t0": t} for w, t in zip(r["words"], r["starts"])], "syl": r["syl"]})
    flat = [(w, n, l) for l in lines for w, n in zip(l["words"], l["syl"])]
    t = 0.0
    for w, _, _ in flat:                           # strictly in order, each at least MIN_WORD after the last
        w["t0"] = t = max(w["t0"], t)
        t += MIN_WORD
    t = sound.length - .02
    for w, _, _ in flat[::-1]:                     # and nothing past the end of the song
        t -= MIN_WORD
        w["t0"] = t = min(w["t0"], t)
    for i, (w, n, l) in enumerate(flat):
        stop = min(w["t0"] + MAX_WORD, flat[i + 1][0]["t0"] if i + 1 < len(flat) else sound.length)
        a = int((w["t0"] + max(.2, .5 * pace * n)) * FPS)
        silent = np.nonzero(uniform_filter1d(sound.voice, 7)[a:int(stop * FPS)] < .15)[0]
        w["t1"] = max(min(stop, (a + silent[0]) / FPS if len(silent) else stop), w["t0"] + MIN_WORD)
    out, notes = [], []
    for l in lines:
        parts = split(l["words"])
        if len(parts) > 1:
            notes.append(f"Line {l['no']} is long ({len(l['words'])} words), so it is shown as {len(parts)} lines, split after word " + " and ".join(str(int(x)) for x in np.cumsum([len(p) for p in parts])[:-1]) + ".")
        for k, p in enumerate(parts):
            out.append({**{q: l[q] for q in ("heard", "how")}, "no": l["no"] + ("abcdefgh"[k % 8] if len(parts) > 1 else ""), "words": p})
    for i, l in enumerate(out):
        for w in l["words"]:
            w["t0"], w["t1"] = round(w["t0"], 3), round(w["t1"], 3)
    for i, l in enumerate(out):
        l["t0"] = l["words"][0]["t0"]
        l["t1"] = round(min(out[i + 1]["words"][0]["t0"] if i + 1 < len(out) else 1e9, l["words"][-1]["t1"] + HOLD), 3)
    return out, notes


def letters(words):
    return sum(c.isalnum() for w in words for c in w["w"])


def split(words):
    """A line that does not fit on screen becomes two (or more) at its best pause."""
    if len(words) <= MAX_WORDS and letters(words) <= MAX_LETTERS or len(words) < 2:
        return [words]
    best = None
    for k in range(1, len(words)):
        a, b = words[:k], words[k:]
        pause = words[k]["t0"] - words[k - 1]["t1"]
        sign = .3 if re.search(r"[,;:.!?)\u2014-]\W*$", words[k - 1]["w"]) else 0
        uneven = abs(letters(a) - letters(b)) / letters(words)
        too_long = sum(max(0, len(p) - MAX_WORDS) + max(0, letters(p) - MAX_LETTERS) for p in (a, b))
        v = pause + sign - .8 * uneven ** 2 - .3 * (min(len(a), len(b)) == 1) - .5 * too_long
        if best is None or v > best[0]:
            best = (v, k)
    return split(words[:best[1]]) + split(words[best[1]:])


def film_json(lines, beat=None):
    """Exactly what timing.load() reads, one line of the song per row."""
    rows = [json.dumps({"t0": l["t0"], "t1": l["t1"], "words": [{k: w[k] for k in ("w", "t0", "t1")} for w in l["words"]]}) for l in lines]
    return "{" + (f'"beat": {beat}, ' if beat is not None else "") + '"lines": [\n' + ",\n".join(rows) + "\n]}\n"


# ------------------------------------------------------------------ the page

PAGE = os.path.join(HERE, "check_page.html")


def page(lines, seconds):
    """check.html: listen, correct, or tap the words in. It holds the user's own words and stays in their folder."""
    data = json.dumps({"seconds": seconds, "hold": HOLD, "longest": MAX_WORD, "shortest": MIN_WORD, "lines": [{"no": l["no"], "how": l["how"], "t1": l["t1"], "words": l["words"]} for l in lines]})
    return open(PAGE, encoding="utf-8").read().replace("/*DATA*/null", data.replace("</", "<\\/"))


# ------------------------------------------------------------------ all steps

def find(folder, names, what, hint):
    for n in names:
        hits = sorted(glob.glob(os.path.join(folder, n)))
        if hits:
            return hits[0]
    raise Stop(f"No {what} in {folder}. {hint}")


def fit_to_times(lines, bpm, beat, most=.33):
    """A film with line times: how many seconds earlier (+) or later (-) it should start, so that the lines come when
    its places expect them, the first word is not cut off and the song's beat falls on the film's (half) beat."""
    half, T = timing.bar(1) / 8, np.array(timing.LINE_TIMES)
    t = np.array([l["t0"] for l in lines if l["no"][-1] not in "bcdefgh"])
    same = abs(bpm / timing.FILM["bpm"] - 1) < .006
    best = (1e9, 0.0)
    for d in np.arange(-most, most + .001, .01):
        away = np.abs((t + d)[:, None] - T[None]).min(1)
        off = abs((beat + d + half / 2) % half - half / 2) if same else 0
        early = max(.08 - (t[0] + d), 0)
        best = min(best, (np.median(np.minimum(away, .6)) + .6 * off + 20 * early + .05 * abs(d), float(d)))
    return best[1]


def fit_to_film(lines, bpm, beat, most=1.4):
    """The film has one place per bar, and its camera moves on the beat. How many seconds earlier should it start,
    so that every place gets its own line and the beat of the song falls on the beat (or half beat) of the film?"""
    bar, half = timing.bar(1), timing.bar(1) / 8
    t = np.array([l["t0"] for l in lines if l["no"][-1] not in "bcdefgh"])                # a long line that was split counts once
    same = abs(bpm / timing.FILM["bpm"] - 1) < .006
    best = (-1e9, 0.0)
    for d in np.arange(0, max(most, 0) + .001, .01):
        place = np.floor((t + d + .2) / bar).astype(int)
        place = place[place < timing.FILM["bars"]]
        if not len(place):
            break
        one = np.mean(np.bincount(place, minlength=place.max() + 1) == 1)                  # places with exactly one line
        room = min(((t + d + .2) % bar).min() / .15, 1)                                    # no line right on the border between two places
        off = abs((beat + d + half / 2) % half - half / 2) if same else 0
        best = max(best, (8 * one + .5 * room - 5 * off - .15 * d, float(d)))
    return best[1]


def files(folder, song=None, text=None):
    """The user's song and words in `folder`."""
    return (song or find(folder, ["song" + e for e in SONG_TYPES], "song", "Put your own copy there and name it song.mp3 (or .m4a, .wav, .flac)."),
            text or find(folder, TEXT_FILES, "words", "Put them there as lyrics.txt, one sung line per row (or as lyrics.lrc or lyrics.srt)."))


def line_start(song, text, about, model=None, hear=None, reach=4.0):
    """The user says "about second 42": the exact second just before the line that begins nearest to it.
    about = None: the first line of the text that is sung anywhere in the song. -> (second, what was done)"""
    whole = decode(song)
    seconds = len(whole) / RATE
    rows, _ = read_text(text)
    if rows[0]["t0"] is not None:                                       # .lrc and .srt know when their lines begin
        t = min((r["t0"] for r in rows), key=lambda t: abs(t - (about or 0.0)))
        return (max(t - .3, 0.0), "moved to the nearest line") if about is None or abs(t - about) < reach else (about, "no line begins near it, so it stays")
    if hear is None:
        here = models_here()
        if not here:
            return about or 0.0, "no speech model, so it stays"
        hear = lambda s: recognise(s, here[model or next((m for m in MODELS if m in here), next(iter(here)))])
    a = max(about - 6.0, 0.0) if about is not None else 0.0
    sound = Sound(cut(whole, a, min(24.0, seconds - a) if about is not None else seconds))
    hits = match([w for r in rows for w in r["words"]], hear(sound))
    k, found = 0, []
    for r, ok in zip(rows, sure_lines(rows, hits)):
        if ok and hits[k]:
            begin = sets_in(sound, hits[k])
            found.append(a + (begin if begin is not None else hits[k][0]))
        k += len(r["words"])
    if about is not None:
        found = sorted((t for t in found if abs(t - about) < reach), key=lambda t: abs(t - about))
    if not found:
        return about or 0.0, "no line was heard near it, so it stays"
    return max(found[0] - .10, 0.0), "moved to the start of the line" if about is not None else "the first line that is sung"


def run(folder, song=None, text=None, start=0.0, length=timing.FILM["length"], model=None, hear=None, fit=False):
    """Everything from the two files to aligned.json -> (lines, report). hear(sound) replaces the model in tests.
    fit: the start may move up to 1.4 s earlier so that lines and beat meet the places of the film."""
    import soundfile as sf
    song, text = files(folder, song, text)
    whole = decode(song)
    if start > len(whole) / RATE - 5:
        raise Stop(f"The song is {len(whole) / RATE:.0f} s long, so it cannot start at {start:.0f} s.")
    y = cut(whole, start, length)
    more = cut(whole, start, length + BEYOND)      # listen a little past the end of the film, so no line is heard only by half
    rows, notes = read_text(text, start, len(more) / RATE)
    sound = Sound(more)
    bpm, beat, one, sure = tempo(sound)
    here, name = models_here(), None
    if hear is None and here:
        name = model or next((m for m in MODELS if m in here), next(iter(here)))
        if name not in here:
            raise Stop(f"The speech model {name} is not on this computer. There is: {', '.join(here)}.")
        hear = lambda s: recognise(s, here[name])
    hits = None
    if hear:
        spans = None
        if rows[0]["t0"] is not None:
            spans = [(r["t0"] - 1.0, r["end"] + 1.0) for r in rows for _ in r["words"]]
        hits = match([w for r in rows for w in r["words"]], hear(sound), spans)
        if not spans:
            rows, hits, left_out = this_part(rows, hits)
            notes += left_out
    pace = place(rows, sound, hits)
    lines, long = finish(rows, sound, pace)
    fixed = timing.CONFIG.get("song_start") is not None and timing.LINE_TIMES
    keep = ring if timing.CONFIG.get("loop") else cut
    if keep is ring:
        y = ring(whole, start, length)
    if fit and lines:
        d = fit_to_times(lines, bpm, beat) if fixed else fit_to_film(lines, bpm, beat, min(1.4, start))
        d = min(d, start)
        start, one, beat, y = start - d, (one + d) % timing.bar(1), beat + d, keep(whole, start - d, length)
        for l in lines:
            for x in (l, *l["words"]):
                x["t0"], x["t1"] = round(x["t0"] + d, 3), round(x["t1"] + d, 3)
    late = [l for l in lines if l["t0"] >= min(LAST_LINE, len(y) / RATE - .3)]
    if late:
        lines = [l for l in lines if l not in late]
        notes.append(f"{len(late)} more lines begin after {LAST_LINE:.1f} s, where the film has no place for words any more. They are not used.")
    if not lines:
        raise Stop("No line could be placed on this part of the song.")
    os.makedirs(folder, exist_ok=True)
    sf.write(os.path.join(folder, "song_cut.wav"), y, RATE, subtype="PCM_24")
    pulse = round(beat % (60 / timing.FILM["bpm"]), 3) if fixed and abs(bpm / timing.FILM["bpm"] - 1) < .006 else None
    for file, body in (("aligned.json", film_json(lines, pulse)), ("check.html", page(lines, len(y) / RATE))):
        with open(os.path.join(folder, file), "w", encoding="utf-8") as f:
            f.write(body)
    return lines, {"song": os.path.basename(song), "text": os.path.basename(text), "seconds": len(y) / RATE, "model": name or ("test" if hear else None), "bpm": bpm, "one": one, "sure": sure, "notes": notes + long, "start": start, "folder": folder}


WORDS_FOR = {"heard": "heard by the speech model", "file": "from the times in the file", "guess": "GUESS, check it", "no room": "GUESS, no room for it"}


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--song"), a.add_argument("--text"), a.add_argument("--model")
    a.add_argument("--start", type=float, help="about where in the song the film starts, in seconds; it is moved to the nearest sung line (left out: the first line of the text that is sung)")
    a.add_argument("--exact", action="store_true", help="start exactly at --start")
    a.add_argument("--length", type=float, default=timing.FILM["length"])
    a.add_argument("--folder", default=os.path.abspath(os.path.join(timing.PROJECT, "lyrics")))
    o = a.parse_args(argv)
    try:
        about, why = o.start, "exactly as asked"
        if about is None and timing.CONFIG.get("song_start") is not None:
            o.start = about = float(timing.CONFIG["song_start"])
            why = "where this film starts in the song"
        elif not o.exact:
            o.start, why = line_start(*files(o.folder, o.song, o.text), about, o.model)
        lines, r = run(o.folder, o.song, o.text, o.start or 0.0, o.length, o.model, fit=not o.exact)
    except Stop as e:
        print(e)
        return 1
    print(f"{r['song']} from {r['start']:.2f} s" + (f" (asked for {about:.2f} s)" if about is not None else "") + f": {why}" + (f", {abs(o.start - r['start']):.2f} s {'earlier' if o.start > r['start'] else 'later'} for the beat and the places" if not o.exact and abs(o.start - r["start"]) > .005 else ""))
    print(f"{r['seconds']:.1f} s long; about {r['bpm']:.1f} BPM (the film runs at {timing.FILM['bpm']})")
    if timing.LINE_TIMES:
        got = [timing.slot(i, {"lines": lines}) for i in range(len(timing.LINE_TIMES))]
        print(f"first word of each of the {len(got)} places, against the times the film was built on:", " ".join("none" if g is None else f"{g['t0'] - t:+.2f}" for g, t in zip(got, timing.LINE_TIMES)))
    else:
        place = [int((l["t0"] + .2) / timing.bar(1)) for l in lines if l["no"][-1] not in "bcdefgh"]
        print("lines in each of the 16 places of the film:", " ".join(str(place.count(k)) for k in range(timing.FILM["bars"])))
    if not r["model"]:
        print("No speech model on this computer: the times are a first guess. Open check.html and tap the words in.")
    for l in lines:
        print(f"  line {l['no']:>3}: {l['t0']:6.2f} to {l['t1']:6.2f} s, {len(l['words'])} words, {WORDS_FOR[l['how']]}" + (f" ({l['heard']:.0%} of the words)" if l["how"] == "heard" else ""))
    for n in r["notes"]:
        print("  note:", n)
    print("Written: song_cut.wav, aligned.json, check.html in", r["folder"])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(2)
