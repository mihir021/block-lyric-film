"""Reads the words and their times from projects/<name>/lyrics/ and lays them on the film.

BLOCKLYRIC_PROJECT=<name> picks the project (left out: block-lyric, the first film). A project may have a
film.json: bars, length, frames, its own preview lines ("placeholder"), "line_times" (film seconds at which the lines
are sung; without them there is one line per bar), title, scenes and joins (read by film.py), "loop" (the sound runs
in a circle) and "picture_loop" (the picture does).

Accepted files (first one found wins): lyrics.lrc (line times, optional <mm:ss.xx> word times),
lyrics.srt, lyrics.txt (one line per row; times come from the bar grid, or from the song when
lyrics/song.* exists and align.py has been run). With no file, our own placeholder words are used.

The film itself runs on a bar grid. Every place owns a stretch of bars, and a line is shown in the
place that is on screen when it is sung, so any text fits without touching a scene.
"""
import glob
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
NAME = os.environ.get("BLOCKLYRIC_PROJECT") or "block-lyric"
if NAME.startswith("projects/"):                                         # a path instead of the name is understood too
    NAME = NAME.strip("/").split("/")[-1]
if not os.path.isdir(os.path.join(HERE, "..", "..", "projects", NAME)):
    raise SystemExit(f'no film "{NAME}" in projects/: export BLOCKLYRIC_PROJECT=block-lyric-<name>')
PROJECT = os.path.join(HERE, "..", "..", "projects", NAME)
_file = os.path.join(PROJECT, "film.json")
CONFIG = json.load(open(_file, encoding="utf-8")) if os.path.exists(_file) else {}

FILM = {"fps": 30, "bpm": 67.5, "beats": 4, "bars": 16, "length": 61.0}
FILM.update({k: CONFIG[k] for k in FILM if k in CONFIG})
LINE_TIMES = CONFIG.get("line_times")                                    # None: one line per bar
HALVES = {int(k): float(t) for k, t in CONFIG.get("halves", {}).items()}   # line number (from 1) -> when its second half is sung

# Our own words for the preview, written for this film. They describe what is on screen.
PLACEHOLDER = """Evening lands on Emberholm
Every window wears a star
Tock is up and sweeping
Humming to the floor
Steam climbs off the kettle
Morning in a cup
Small wheels long road
Headlamps count the bends
Rain drums on copper
Room for two beneath
Winter holds its breath
Then the ground turns green
All this little world
Kept behind the glass
Lanterns learn the sky
Stay until they land"""
if CONFIG.get("placeholder"):
    PLACEHOLDER = "\n".join(CONFIG["placeholder"])
TITLE = CONFIG.get("title", ["Tock & Wren", "Your name"])


# Same idea with very long, normal-song and very short lines: BLOCKLYRIC_TEXT=long, medium or short tests every slot.
LONG = "All the little lanterns on the harbour wall are listening"
MEDIUM = "Little lanterns on the wall are humming too"
SHORT = "Stay warm"


def bar(n):
    """Film time in seconds of bar n (fractions allowed)."""
    return n * FILM["beats"] * 60.0 / FILM["bpm"]


def syllables(w):
    w = re.sub(r"[^a-z]", "", w.lower())
    k = len(re.findall(r"[aeiouy]+", w)) - (1 if len(w) > 3 and w.endswith("e") and not w.endswith("le") else 0)
    return max(1, k)


def spread(text, t0, t1):
    """Give each word a time: by syllables, filling at most 78 % of the line."""
    ws = text.split()
    s = [syllables(w) for w in ws]
    span = min((t1 - t0) * 0.78, 0.42 * sum(s))
    out, t = [], t0
    for w, k in zip(ws, s):
        d = span * k / sum(s)
        out.append({"w": w, "t0": round(t, 3), "t1": round(t + d, 3)})
        t += d
    return out


def _sec(m, s):
    return int(m) * 60 + float(s.replace(",", "."))


def read_lrc(path):
    rows = []
    for l in open(path, encoding="utf-8-sig"):
        stamps = re.findall(r"\[(\d+):(\d+(?:[.,]\d+)?)\]", l)
        text = re.sub(r"\[[^\]]*\]", "", l).strip()
        for m, s in stamps:
            if text:
                rows.append((_sec(m, s), text))
    rows.sort()
    lines = []
    for i, (t0, text) in enumerate(rows):
        t1 = rows[i + 1][0] if i + 1 < len(rows) else t0 + bar(1)
        t1 = min(t1, t0 + 1.6 * bar(1))
        parts = re.findall(r"<(\d+):(\d+(?:[.,]\d+)?)>\s*([^<]+)", text)
        if parts:
            ts = [_sec(m, s) for m, s, _ in parts] + [t1]
            words = [{"w": w.strip(), "t0": ts[k], "t1": min(ts[k + 1], ts[k] + 1.2)} for k, (_, _, w) in enumerate(parts) if w.strip()]
        else:
            words = spread(text, t0, t1)
        lines.append({"t0": t0, "t1": t1, "words": words})
    return lines


def read_srt(path):
    lines = []
    for block in re.split(r"\n\s*\n", open(path, encoding="utf-8-sig").read()):
        m = re.search(r"(\d+):(\d+):(\d+[.,]\d+)\s*-->\s*(\d+):(\d+):(\d+[.,]\d+)", block)
        if not m:
            continue
        g = m.groups()
        t0, t1 = int(g[0]) * 3600 + _sec(g[1], g[2]), int(g[3]) * 3600 + _sec(g[4], g[5])
        text = " ".join(x.strip() for x in block[m.end():].splitlines() if x.strip())
        if text:
            lines.append({"t0": t0, "t1": t1, "words": spread(text, t0, t1)})
    return lines


def on_times(texts):
    """Plain text on the line times of film.json; a line with a known second half gets its words in two groups."""
    ends = LINE_TIMES[1:] + [FILM["length"]]
    out = []
    for i, (t, t0, t1) in enumerate(zip(texts, LINE_TIMES, ends), 1):
        ws = t.split()
        if i in HALVES and len(ws) > 1:
            k = (len(ws) + 1) // 2
            words = spread(" ".join(ws[:k]), t0, HALVES[i]) + spread(" ".join(ws[k:]), HALVES[i], t1)
        else:
            words = spread(t, t0, t1)
        out.append({"t0": t0, "t1": min(t1, round(words[-1]["t1"] + .9, 3)), "words": words})
    return out


def on_grid(texts, start=0.0):
    """Plain text: one line per bar, or on the line times of film.json if there is one for every line."""
    if LINE_TIMES and len(texts) == len(LINE_TIMES):
        return on_times(texts)
    return [{"t0": start + bar(i), "t1": start + bar(i + 1), "words": spread(t, start + bar(i) + (0.12 if i else 0.0), start + bar(i + 1))} for i, t in enumerate(texts)]


def in_film(lines):
    """Times of a whole song -> film time, when film.json says where in the song the film starts."""
    start = CONFIG.get("song_start")
    if not start or not lines or max(l["t0"] for l in lines) < FILM["length"]:
        return lines
    move = lambda x: {**x, "t0": round(x["t0"] - start, 3), "t1": round(x["t1"] - start, 3)}
    out = [{**move(l), "words": [move(w) for w in l["words"]]} for l in lines]
    return [l for l in out if -.2 <= l["t0"] < FILM["length"] - .3]


def load():
    """-> {"source": ..., "lines": [...]} in film time. "beat" (only from align.py): film time of a beat of the song."""
    test = os.environ.get("BLOCKLYRIC_TEXT")
    if test:
        return {"source": test, "lines": on_grid([{"long": LONG, "medium": MEDIUM}.get(test, SHORT)] * len(LINE_TIMES or range(FILM["bars"])))}
    d = os.path.join(PROJECT, "lyrics")
    timed = os.path.join(d, "aligned.json")
    if os.path.exists(timed):
        got = json.load(open(timed, encoding="utf-8"))
        return {"source": "aligned.json", "lines": got["lines"], **({"beat": got["beat"]} if "beat" in got else {})}
    for name, fn in (("lyrics.lrc", read_lrc), ("lyrics.srt", read_srt)):
        p = os.path.join(d, name)
        if os.path.exists(p):
            return {"source": name, "lines": in_film(fn(p))}
    p = os.path.join(d, "lyrics.txt")
    if os.path.exists(p):
        rows = [r.strip() for r in open(p, encoding="utf-8-sig") if r.strip()]
        return {"source": "lyrics.txt", "lines": on_grid(rows)}
    return {"source": "placeholder", "lines": on_grid(PLACEHOLDER.splitlines())}


def title():
    """Closing title: first row of lyrics/title.txt (second row = small line under it), else the film's own."""
    p = os.path.join(PROJECT, "lyrics", "title.txt")
    rows = [r.strip() for r in open(p, encoding="utf-8-sig") if r.strip()] if os.path.exists(p) else []
    return (rows + TITLE[len(rows):])[:2] if len(rows) < 2 else rows[:2]


def in_window(b0, b1, data=None):
    """Lines that start inside bars [b0, b1). Each gets `out`, the time it should be gone by."""
    data = data or load()
    t0, t1 = bar(b0) - 0.2, bar(b1) - 0.2
    ls = [l for l in data["lines"] if t0 <= l["t0"] < t1]
    for i, l in enumerate(ls):
        l["out"] = ls[i + 1]["t0"] if i + 1 < len(ls) else l["t1"]
    return ls


def slot(i, data=None):
    """Films with line times: everything that is sung where line i (from 0) belongs, as one line, even if the text
    has it in two rows. `out` = when the next one starts, `rows` = how many words each row has. None: nothing there."""
    data = data or load()
    T = LINE_TIMES + [FILM["length"] + 9]
    edge = [-9.0] + [b - min(1.0, .3 * (b - a)) for a, b in zip(T, T[1:])]
    ls = [l for l in data["lines"] if edge[i] <= l["t0"] < edge[i + 1] and l["words"]]
    if not ls:
        return None
    later = [l["t0"] for l in data["lines"] if l["t0"] >= edge[i + 1] and l["words"]]
    return {"t0": ls[0]["t0"], "t1": ls[-1]["t1"], "words": [w for l in ls for w in l["words"]], "rows": [len(l["words"]) for l in ls],
            "out": min(later) if later else ls[-1]["t1"]}


def own(name):
    """Module <name>.py of the selected project (projects/<project>/<name>.py), or None."""
    p = os.path.join(PROJECT, name + ".py")
    if not os.path.exists(p):
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location(name + "_of_" + re.sub(r"\W", "_", NAME), p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def table(d):
    """What a planner needs: gaps where a cut may fall, loudness of the song per line, seconds after the last word."""
    ws = sorted((w["t0"], w["t1"], i, k) for i, l in enumerate(d["lines"], 1) for k, w in enumerate(l["words"], 1))
    beat = 60 / FILM["bpm"]
    b0 = CONFIG.get("beat0", 0.0)
    print("\nplaces for a cut (between two words; * = on a beat, + = on a half beat):")
    out = []
    for a, b in zip(ws, ws[1:]):
        t = b[0] - .06
        off = abs((t - b0) / beat - round((t - b0) / beat)) * beat
        half = abs((t - b0) / beat * 2 - round((t - b0) / beat * 2)) * beat / 2
        if b[0] - a[1] > .12 or a[2] != b[2] or off < .08:
            out.append(f"{t:.2f}{'*' if off < .08 else '+' if half < .08 else ''} (before {b[2]}.{b[3]})")
    print("  " + ", ".join(out))
    if ws:
        print(f"after the last word: {FILM['length'] - ws[-1][1]:.1f} s (3 s are needed for the name and the end)")
    song = os.path.join(PROJECT, "lyrics", "song_cut.wav")
    if os.path.exists(song):
        import numpy as np
        import soundfile as sf
        x, sr = sf.read(song)
        x = x.mean(1) if x.ndim > 1 else x
        db = lambda v: 20 * np.log10(np.sqrt(np.mean(np.square(v))) + 1e-6) if len(v) else -120.0
        full = db(x)
        print("loudness of the song against its average, one number a second: " + " ".join(f"{i}:{db(x[i * sr:(i + 1) * sr]) - full:+.0f}" for i in range(int(len(x) / sr))))
    else:
        print("no song_cut.wav: the course of the music has to be guessed from the words")


if __name__ == "__main__":
    d = load()
    print("film:", NAME, "| source:", d["source"], "| lines:", len(d["lines"]), "| bar", round(bar(1), 3), "s | song files:", [os.path.basename(x) for x in glob.glob(os.path.join(PROJECT, "lyrics", "song.*"))])
    for i, l in enumerate(d["lines"]):
        print(f"{i:2d} {l['t0']:6.2f}-{l['t1']:6.2f}  {len(l['words'])} words, first at {l['words'][0]['t0']:.2f}, last ends {l['words'][-1]['t1']:.2f}")
    table(d)
