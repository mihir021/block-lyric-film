"""Whole film: render every place, join them without a visible seam, add sound, export.

    .venv/bin/python -I tools/blocklyric/film.py status
    .venv/bin/python -I tools/blocklyric/film.py exit                               (the street at the end of place b's tunnel; render makes it if missing)
    .venv/bin/python -I tools/blocklyric/film.py chest                              (the living picture place d shows; render makes it if missing)
    .venv/bin/python -I tools/blocklyric/film.py insets                             (pictures of one scene inside another, see "insets" below; render makes them if missing)
    .venv/bin/python -I tools/blocklyric/film.py words                              (is every word readable? run it before rendering)
    .venv/bin/python -I tools/blocklyric/film.py render [--place a b] [--draft]     (carries on where it stopped)
    .venv/bin/python -I tools/blocklyric/film.py join [--draft] [--audio file.wav]  -> renders/block-lyric_9x16.mp4 and _1x1.mp4

--draft works at 360 px wide with few samples in its own folder, for a quick look at the whole flight.
Frames live in projects/<name>/build/ (not in git) and can be made again at any time. Every set of
words gets its own folder there, so frames with old and new words never mix.

BLOCKLYRIC_PROJECT=<name> picks the film (left out: block-lyric). Its film.json may give
    "scenes"     {"h": [[0, 214]], ...}   stretches (first, last frame) every scene renders; neighbours overlap
    "seams"      [["h", "v", 209, 2]]     from, to, middle frame, half width of the mix
    "loop_melt"  4                        the last scene renders this many frames past the end; they melt into the first ones
    "square"     false                    no 1:1 version
    "fps_out"    60                       the finished film has 60 pictures a second, every one really rendered (half frames,
                                          folder final60, files numbered in 60ths). Everything else here stays in 30ths. Drafts have 30.
    "insets"     [{"in": "g", "from": "v", "name": "window", "frames": [186, 212], "env": {...}, "size": 1080, "samples": 24}]
                 pictures of one scene that another one shows inside its own world; render makes them if missing.
                 The other scene finds their folder in BLOCKLYRIC_<NAME>; by hand: build/<name>
"""
import argparse
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timing  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
NAME, CONFIG = timing.NAME, timing.CONFIG
FIRST_FILM = "scenes" not in CONFIG
PROJECT = os.path.join(ROOT, "projects", NAME)
LAST = CONFIG.get("frames", 1830) - 1
# place: first and last frame to render. Neighbours overlap; the seam frame is where they are mixed.
RANGE = {"a": (0, 643), "b": (632, 857), "c": (849, 1280), "d": (1280, LAST)}
SEAM = [("a", "b", 635, 1), ("b", "c", 853, 2), ("c", "d", 1280, 0)]       # from, to, middle frame, half width
MELT = 0                                                                      # frames of the loop join
if not FIRST_FILM:
    RANGE = {k: [tuple(x) for x in v] for k, v in CONFIG["scenes"].items()}
    SEAM = [tuple(x) for x in CONFIG.get("seams", [])]
    MELT = CONFIG.get("loop_melt", 0)
SQUARE = CONFIG.get("square", True)
SUB = {False: CONFIG.get("fps_out", 30) // 30, True: 1}                       # draft? -> pictures per film frame
SHOT = [sys.executable, "-X", "utf8", "-I", os.path.join(HERE, "win.py"), "shot"] if os.name == "nt" else [os.path.join(HERE, "shot.sh")]
SIZE = {False: (1080, 14), True: (360, 6)}                                    # draft? -> width, samples


def frames_of(place, draft=True):
    """All pictures this place has to render (their numbers: film frame x SUB)."""
    r, n = RANGE[place], SUB[draft]
    return [f for a, b in (r if isinstance(r, list) else [r]) for f in range(a * n, b * n + (n if b >= LAST else 1))]


def words_key():
    """'' for our own preview words, else a short name made from the words, their times and the title."""
    d = timing.load()
    if d["source"] == "placeholder" and timing.title() == timing.TITLE:
        return ""
    return "-" + hashlib.sha1(json.dumps([d["lines"], timing.title()]).encode()).hexdigest()[:8]


KEY = words_key()


def folder(place, draft):
    return os.path.join(PROJECT, "build", ("draft" if draft else "final" + (str(30 * SUB[draft]) if SUB[draft] > 1 else "")) + KEY, place)


def inset(name, what, frames, *options, place="c", **env):
    """Frames of `place` that another place shows as a picture inside its own world -> their folder."""
    d = os.path.join(PROJECT, "build", name + KEY)
    left = [f for f in frames if not os.path.exists(f"{d}/{f:05d}.exr")]
    if left:
        cmd = [*SHOT, place, "--frames", ",".join(map(str, left)), *options, "--exr", "--polite", "--out", d]
        r = subprocess.run(cmd, capture_output=True, text=True, env={**os.environ, **env})
        if r.returncode:
            sys.exit(r.stdout[-1500:] + r.stderr[-500:])
    print(f"{what}: {len(glob.glob(d + '/*.exr'))} frames in {os.path.relpath(d, ROOT)}")
    return d


def exit_picture():
    """The rain street seen through the far end of the tunnel; place b shows it while it flies towards it."""
    return inset("street", "street picture", range(820, 858), "--size", "1080", "--samples", "10", BLOCKLYRIC_VIEW="1")


def chest():
    """Place c hangs still over the glade for these frames; place d shows them inside Tock's chest window."""
    return inset("chest", "chest picture", range(1280, 1401), "--size", "1920", "--samples", "14", "--square")


def insets(place):
    """The pictures of other scenes that this one shows (film.json, "insets")."""
    for q in CONFIG.get("insets", []):
        if q["in"] == place:
            inset(q["name"], f"{q['name']} in {place}", range(q["frames"][0], q["frames"][1] + 1), "--size", str(q["size"]), "--samples", str(q["samples"]), place=q["from"], **q["env"])


def places_env():
    if not FIRST_FILM:
        return {**os.environ, **{"BLOCKLYRIC_" + q["name"].upper(): os.path.join(PROJECT, "build", q["name"] + KEY) for q in CONFIG.get("insets", [])}}
    return {**os.environ, "BLOCKLYRIC_CHEST": os.path.join(PROJECT, "build", "chest" + KEY), "BLOCKLYRIC_STREET": os.path.join(PROJECT, "build", "street" + KEY)}


def word_file(place):
    return os.path.join(PROJECT, "build", "words" + KEY, place + ".json")


def check_words(places):
    """Look through the camera at every word (no pictures, about 15 seconds a place) and keep where each one stands."""
    for p in places:
        r = subprocess.run([*SHOT, p, "--check"], capture_output=True, text=True, env={**places_env(), "BLOCKLYRIC_BOXES": word_file(p)})
        told = [x.strip() for x in r.stdout.splitlines() if "CHECK" in x or x.startswith(("words to check", "all words"))]
        print(f"place {p}:", "\n   ".join(told) if told else "failed\n" + r.stdout[-1500:] + r.stderr[-500:], flush=True)


def missing(place, draft):
    d = folder(place, draft)
    return [f for f in frames_of(place, draft) if not os.path.exists(f"{d}/{f:05d}.jpg")]


def render(places, draft, chunk):
    w, samples = SIZE[draft]
    env = places_env()
    for p in places:
        if FIRST_FILM and missing(p, draft):                 # pictures of place c that this place shows (nothing to do if they exist)
            {"b": exit_picture, "d": chest}.get(p, lambda: 0)()
        elif missing(p, draft):
            insets(p)
        while True:
            todo = missing(p, draft)
            if not todo:
                break
            run = todo[:chunk]
            t = time.time()
            cmd = [*SHOT, p, "--frames", ",".join(map(str, run)), "--size", str(w), "--samples", str(samples), "--sub", str(SUB[draft]), "--polite", "--out", folder(p, draft)]
            r = subprocess.run(cmd, capture_output=True, text=True, env=env)
            left = len(missing(p, draft))
            print(f"place {p}: {run[0]}-{run[-1]}, {(time.time() - t) / max(len(run), 1):.2f} s/frame, {left} left", flush=True)
            if left == len(todo):
                if r.returncode == 75:                       # both render slots busy
                    time.sleep(20)
                    continue
                sys.exit(f"place {p} makes no progress:\n{r.stdout[-1500:]}\n{r.stderr[-500:]}")


def picture(f, draft):
    """[(file, weight), ...] for picture f of the film (f counts 60ths when SUB is 2; seams are given in film frames)."""
    n = SUB[draft]
    x = f / n
    if x < MELT:                                             # the loop: the end of the film runs on under its beginning
        k = (x + 1) / (MELT + 1)
        k = k * k * (3 - 2 * k)
        return [(f"{folder(SEAM[-1][1], draft)}/{(LAST + 1) * n + f:05d}.jpg", 1 - k), (f"{folder(SEAM[0][0], draft)}/{f:05d}.jpg", k)]
    for a, b, mid, half in SEAM:
        if half and abs(x - mid) < half + 1:
            k = (x - mid + half + 1) / (2 * half + 2)
            k = k * k * (3 - 2 * k)
            return [(f"{folder(a, draft)}/{f:05d}.jpg", 1 - k), (f"{folder(b, draft)}/{f:05d}.jpg", k)]
    p = SEAM[0][0] if SEAM else next(iter(RANGE))                # a film with one scene has no seams
    for a, b, mid, half in SEAM:
        if x >= mid + (1 if half else 0):
            p = b
    return [(f"{folder(p, draft)}/{f:05d}.jpg", 1.0)]


def square_rows(edge=34, reach=24):
    """First picture row (of 1920) of the 1:1 version for every frame: the middle, moved up or down gently
    where a word would be cut off. Without word files (film.py words) it stays in the middle."""
    import numpy as np
    from scipy.ndimage import maximum_filter1d, minimum_filter1d
    n = LAST + 1
    lo, hi = np.full(n, 0.0), np.full(n, 840.0)
    for p in RANGE:
        if not os.path.exists(word_file(p)):
            print(f"no word file for place {p}: the square version stays in the middle there")
            continue
        words = json.load(open(word_file(p)))
        read = {l: max(w["first"] for w in words if w["line"] == l) + 24 for l in {w["line"] for w in words}}      # the line is read until here
        for w in words:
            for f, (x0, x1, y0, y1, step) in enumerate(w["box"], w["first"]):
                if None in (x0, x1, y0, y1, step) or not 0 <= f <= min(LAST, read[w["line"]]) or p not in [os.path.basename(os.path.dirname(q)) for q, _ in picture(f, True)]:
                    continue
                if step < 11 and x0 > 0 and x1 < 1080 and y0 > 0 and y1 < 1920:                                    # not while the camera flies away
                    hi[f], lo[f] = min(hi[f], y0 - edge), max(lo[f], y1 + edge - 1080)
    lo, hi = maximum_filter1d(lo, 2 * reach + 1), minimum_filter1d(hi, 2 * reach + 1)
    row = np.where(lo > hi, (lo + hi) / 2, np.clip(420.0, lo, np.maximum(lo, hi)))
    k = np.hanning(2 * reach + 3)[1:-1]
    return np.clip(np.convolve(np.pad(row, reach, "edge"), k / k.sum(), "valid"), 0, 840)


def join(draft, audio, out):
    import cv2
    import numpy as np
    w = SIZE[draft][0]
    h = w * 16 // 9
    rows = square_rows() * w / 1080 if SQUARE else None
    n = SUB[draft]
    total = (LAST + 1) * n
    lost = [f for f in range(total) if not all(os.path.exists(p) for p, _ in picture(f, draft))]
    if lost:
        print(f"{len(lost)} of {total} frames are not rendered yet (first {lost[0]}); the last good frame stands in for them")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    snd = ["-i", audio] if audio else []
    mapa = ["-map", "1:a", "-c:a", "aac", "-b:a", "256k", "-shortest"] if audio else []
    square = out.replace("9x16", "1x1")
    told = [x for k, v in CONFIG.get("credit", {}).items() for x in ("-metadata", f"{k}={v}")]                     # who made it, inside the file too
    pipes = [subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{high}", "-r", str(30 * n), "-i", "-", *snd, "-map", "0:v",
                               "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-threads", "4", "-preset", "veryfast" if draft else "slow", "-crf", "22" if draft else "15",
                               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", *told, *mapa, name], stdin=subprocess.PIPE)
             for name, high in ((out, h), (square, w))[:2 if SQUARE else 1]]
    last = np.zeros((h, w, 3), np.uint8)
    logo = None
    if CONFIG.get("mark"):                                   # the channel's logo on every frame (mark.py)
        import mark
        logo = mark.Mark(PROJECT, CONFIG["mark"], mark.small(sys.modules[__name__], draft), LAST + 1, w)
    for f in range(total):
        parts = [(cv2.imread(p), k) for p, k in picture(f, draft) if os.path.exists(p)]
        parts = [(im, k) for im, k in parts if im is not None]
        if parts:
            s = sum(k for _, k in parts)
            last = parts[0][0] if len(parts) == 1 else np.clip(sum(im.astype(np.float32) * (k / s) for im, k in parts) + .5, 0, 255).astype(np.uint8)
        pipes[0].stdin.write((logo.put(f // n, last) if logo else last).tobytes())
        if not SQUARE:
            continue
        r = np.interp(f / n, np.arange(LAST + 1), rows)
        part = last[round(r):round(r) + w] if abs(r - round(r)) < .02 else cv2.warpAffine(last, np.float32([[1, 0, 0], [0, 1, -r]]), (w, w), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
        pipes[1].stdin.write(part.tobytes())
    for x in pipes:
        x.stdin.close()
    if any([x.wait() for x in pipes]):
        sys.exit("ffmpeg failed")
    for p in (out, square)[:len(pipes)]:
        print(p, f"{os.path.getsize(p) / 1e6:.1f} MB")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("what", choices=["status", "words", "exit", "chest", "insets", "render", "join"])
    a.add_argument("--place", nargs="+", default=list(RANGE))
    a.add_argument("--draft", action="store_true")
    a.add_argument("--chunk", type=int, default=60)
    a.add_argument("--audio")
    a.add_argument("--out")
    o = a.parse_args()
    if o.what == "status":
        for p in RANGE:
            print(p, *(f"{'draft' if d else 'final'} {len(frames_of(p, d)) - len(missing(p, d))}/{len(frames_of(p, d))}" for d in (True, False)))
        print("words from:", timing.load()["source"], "| disk free", f"{shutil.disk_usage(ROOT).free / 1e9:.0f} GB")
    elif o.what == "words":
        check_words(o.place)
    elif o.what == "exit":
        exit_picture()
    elif o.what == "chest":
        chest()
    elif o.what == "insets":
        for p in o.place:
            insets(p)
    elif o.what == "render":
        render(o.place, o.draft, o.chunk)
    else:
        snd = o.audio or next(iter(glob.glob(os.path.join(PROJECT, "audio", "final_mix.wav"))), None)
        join(o.draft, snd, o.out or os.path.join(PROJECT, "renders", NAME + ("_9x16_draft.mp4" if o.draft else "_9x16.mp4")))
