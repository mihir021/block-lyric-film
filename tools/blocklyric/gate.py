"""The last gate: may this film be shown to the user?   BLOCKLYRIC_PROJECT=<film> .venv/bin/python -I tools/blocklyric/gate.py [film.mp4] [--draft]

One pass over the finished file, about a minute for a film of 40 s. PASS or FAIL per point, and pictures for the eyes in build/gate/:
    opening.jpg      the first three seconds, a picture every .125 s        cuts.jpg   every seam and jump, 8 pictures each
    film.jpg         the whole film, two pictures a second
    blind.jpg        four pictures of every line with the words covered, for lyric-match-judge: does each picture still tell its line?
Then the questions of QUESTIONS (gate writes them to QA.md once). A film is ready when nothing says FAIL and every question in QA.md has [x]
with a time or a reason behind it. After any repair the gate runs again and the questions about the repaired part are answered again.
"""
import argparse
import json
import os
import re
import subprocess
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import film  # noqa: E402
import pace  # noqa: E402
import plan as planner  # noqa: E402
import timing  # noqa: E402

cv2.setNumThreads(1)
C, P = film.CONFIG, film.PROJECT
OUT = os.path.join(P, "build", "gate")
W, H = 180, 320
QUESTIONS = """# Questions before the user sees the film
Answer by looking, not from memory: [x] plus a second or a reason. "No" = repair, render that scene, run gate.py again, answer again.

## Opening (build/gate/opening.jpg)
- [ ] 1. Would a stranger stop scrolling at the very first picture, without sound?
- [ ] 2. Does something big move from frame 0 on, and is there an open question by second 1?
- [ ] 3. Is it a new opening, not the one of the last film?
## Song and pictures (build/gate/film.jpg, blind.jpg)
- [ ] 4. Words hidden: does every picture still tell what its line says? (lyric-match-judge, per line)
- [ ] 5. Does the colour and speed follow the feeling of the music (quiet part calm, drop big)?
- [ ] 6. Does somebody act in every scene, with a face that can be read on a phone?
- [ ] 7. Is there a new idea at least every 1.5 s, and one moment people would send to a friend?
## Words
- [ ] 8. Is every word there when it is sung, spelled as in the user's text, none missing?
- [ ] 9. Is every word an object of its place, never twice in a row on the same kind of thing?
- [ ] 10. Is nothing in front of a word while it is read, and does it stand out from what is behind it?
## Cuts (build/gate/cuts.jpg)
- [ ] 11. At every change of place: is there something the eye follows across it, and no empty picture?
- [ ] 12. Does the speed go on through the change (no stop, no jump back)?
- [ ] 13. Watched once at quarter speed: no popping, no object through the lens, no hole in the world?
## Block world
- [ ] 14. Is every picture unmistakably a block world: cubes on one grid, pixel surfaces, people in the soft player build (quiet eyes, layered hair, flowing cloth)?
- [ ] 15. Own people, places and things; no game file, no famous figure, nothing rebuilt from a reference?
## Sound and end
- [ ] 16. Is the song clear and in front, every effect on its picture?
- [ ] 17. Does the name come once, after the last word, in the material of the words, and does the film end well (or loop)?
"""


def read(path):
    """The whole film in one pass -> every picture N x N for measuring, every picture W x H as jpg for the sheets."""
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-threads", "4", "-i", path, "-an", "-vf", f"scale={W}:{H}:flags=area,format=bgr24", "-fps_mode", "passthrough", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    small, jpg, n = [], [], W * H * 3
    while len(b := p.stdout.read(n)) == n:
        im = np.frombuffer(b, np.uint8).reshape(H, W, 3)
        small.append(cv2.resize(im, (pace.N, pace.N), interpolation=cv2.INTER_AREA))
        jpg.append(cv2.imencode(".jpg", im, [1, 90])[1])
    p.wait()
    return small, jpg


def big(jpg, fps, times):
    """The pictures at the given seconds, with their time on them."""
    out = []
    for t in times:
        im = cv2.imdecode(jpg[min(max(0, round(t * fps)), len(jpg) - 1)], 1)
        cv2.putText(im, f"{t:.2f}", (5, 16), 0, .45, (0, 0, 0), 3)
        cv2.putText(im, f"{t:.2f}", (5, 16), 0, .45, (0, 255, 255), 1)
        out.append(im)
    return out


def sheet(name, pics, cols):
    while len(pics) % cols:
        pics.append(np.zeros((H, W, 3), np.uint8))
    cv2.imwrite(os.path.join(OUT, name), np.vstack([np.hstack(pics[i:i + cols]) for i in range(0, len(pics), cols)]), [1, 88])


def main():
    a = argparse.ArgumentParser()
    a.add_argument("film", nargs="?")
    a.add_argument("--draft", action="store_true", help="a 360 px draft with 30 pictures a second")
    a.add_argument("--out", help="folder for the pictures, the report and QA.md, to leave the project untouched")
    o = a.parse_args()
    global OUT
    OUT = os.path.abspath(o.out) if o.out else OUT
    path = o.film or os.path.join(P, "renders", film.NAME + ("_9x16_draft.mp4" if o.draft else "_9x16.mp4"))
    if not os.path.exists(path):
        sys.exit(f"no film at {path}")
    os.makedirs(OUT, exist_ok=True)
    fails, told = [], []

    def say(ok, what, detail):
        """ok: True, False or None (only a remark)"""
        ok = None if ok is None else bool(ok)
        told.append({"ok": ok, "what": what, "detail": detail})
        print(f"{'PASS' if ok else 'note' if ok is None else 'FAIL'}  {what}: {detail}")
        if ok is False:
            fails.append(what)

    ear = subprocess.Popen(["ffmpeg", "-nostdin", "-hide_banner", "-threads", "1", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"], stderr=subprocess.PIPE, text=True)
    small, jpg = read(path)
    # --- the file ---
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path], capture_output=True, text=True).stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    snd = [s for s in j["streams"] if s["codec_type"] == "audio"]
    fps, long = eval(v["avg_frame_rate"].replace("/", "*1./")), float(v.get("duration") or j["format"]["duration"])
    size = (360, 640) if o.draft else (1080, 1920)
    say((v["width"], v["height"]) == size, "size", f"{v['width']} x {v['height']}")
    say(abs(long - timing.FILM["length"]) < .1, "length", f"{long:.2f} s, planned {timing.FILM['length']} s")
    say(fps > 59 if not o.draft else None, "frame rate", f"{fps:.2f} pictures a second" + (" (drafts have 30)" if o.draft else ""))

    old = []                                                                                                # pictures from before the last change of a scene?
    for q in film.RANGE:
        code, d_ = os.path.join(P, "blender", f"place_{q}.py"), film.folder(q, o.draft)
        shots = [os.path.join(d_, x) for x in os.listdir(d_) if x.endswith(".jpg")] if os.path.isdir(d_) else []
        if shots and os.path.exists(code) and min(map(os.path.getmtime, shots)) < os.path.getmtime(code):
            old.append(f"scene {q} was changed after its pictures were rendered (remove {os.path.relpath(d_, film.ROOT)}, render again)")
        elif shots and max(map(os.path.getmtime, shots)) > os.path.getmtime(path):
            old.append(f"scene {q} has newer pictures than the film (film.py join)")
    say(not old, "up to date", "; ".join(old) or "the film shows the latest scenes")
    # --- real 60: every stored picture is a new one ---
    if fps > 40:
        grey = [cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.int16) for im in small]
        d = np.array([0.0] + [float(np.abs(q - p_).mean()) for p_, q in zip(grey, grey[1:])])
        m = len(d) // 2 * 2
        x, y = d[1:m - 1:2], d[2:m:2]
        moving = x + y > .8
        copies = float((np.minimum(x, y) < .1 * (x + y))[moving].mean()) if moving.any() else 0.0
        say(copies < .04, "real 60", f"{copies:.0%} of the moving pictures are copies of their neighbour (a doubled 30 has 100 %)")
    # --- pace ---
    thirty = small[::2] if fps > 40 else small
    speed, change, light, colour = pace.measure(thirty)
    r = pace.row(speed, change, light, colour)
    say(r[0] >= 1.0, "speed", f"median {r[0]:.2f}, mean {r[1]:.2f} (references 1.37 to 2.17; our old films .43 to .90; at least 1.0)")
    say(r[4] >= 1.5, "opening moves", f"first 3 s {r[4]:.1f} (references 1.7 to 3.5; at least 1.5)")
    say(speed[1:16].mean() >= .5, "moves at once", f"first half second {speed[1:16].mean():.1f} (at least .5)")
    say(None if 60 <= r[2] <= 145 else False, "light", f"{r[2]:.0f} (references 71 to 137)")
    say(None if r[3] >= 80 else False, "colour", f"{r[3]:.0f} (references 88 to 132)")
    last = max((w["t1"] for l in timing.load()["lines"] for w in l["words"]), default=long)
    still, i = [], 0
    calm = np.convolve(speed, np.ones(15) / 15, "same") < .15
    while i < min(len(calm), int(last * 30)):
        k = i
        while k < len(calm) and calm[k]:
            k += 1
        if k - i >= 21:
            still.append(f"{i / 30:.1f}-{k / 30:.1f}")
        i = max(k, i + 1)
    say(not still, "never frozen", "no still moment before the last word" if not still else "still at " + ", ".join(still) + " s: fly on, swing round the words or let somebody act")
    flat = [i for i, im in enumerate(thirty) if cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).std() < 9]
    runs = [q for q in np.split(np.array(flat, int), np.flatnonzero(np.diff(flat) > 1) + 1) if len(q) >= 4] if flat else []
    say(not runs, "no empty picture", "every picture shows a place" if not runs else "nearly one colour at " + ", ".join(f"{q[0] / 30:.2f}-{q[-1] / 30:.2f}" for q in runs) + " s: show the next place before this one is gone")
    # --- cuts ---
    hard = [float(x) for x in C.get("hard_cuts", [])]
    around = np.array([np.median(np.r_[change[max(1, i - 4):i], change[i + 1:i + 5]]) if 0 < i < len(change) - 1 else 0 for i in range(len(change))])
    jump = [i for i in range(2, len(change) - 2) if change[i] > 20 and change[i] > 2.4 * around[i]]                # small bumps on a beat stay under 20
    wild = [i for i in jump if not any(abs(i / 30 - x) < .1 for x in hard)]
    wild = [i for k, i in enumerate(wild) if k == 0 or i - wild[k - 1] > 2]                                # neighbours are one jump
    say(not wild, "smooth cuts", "no jump" if not wild else "jump at " + ", ".join(f"{i / 30:.2f} s ({change[i]:.0f} against {around[i]:.0f})" for i in wild))
    seams = [(f"{x}>{y}", mid / 30) for x, y, mid, _ in film.SEAM] if not film.FIRST_FILM else []
    for n, t in seams:
        k = int(round(t * 30))
        before, at, after = speed[max(1, k - 9):k - 2].mean(), speed[max(1, k - 2):k + 3].mean(), speed[k + 3:k + 10].mean()
        if at < .25 * min(before, after):
            say(False, f"seam {n}", f"the flight stops at {t:.2f} s (speed {before:.1f} > {at:.1f} > {after:.1f})")
    # --- words ---
    if timing.load()["source"] == "placeholder" and not film.NAME.startswith("block-lyric-lab"):
        say(False, "real words", "the film still has placeholder words: lyrics/lyrics.txt + set_words.py")
    lines = timing.load()["lines"]
    boxes, none = {}, []
    for p in film.RANGE:
        if os.path.exists(film.word_file(p)):
            for w in json.load(open(film.word_file(p))):
                n = re.findall(r"\d+", w["line"])
                if n:
                    boxes.setdefault(int(n[0]), []).append((w["first"] / 30, w))
        else:
            none.append(p)
    if none:
        say(False, "words", f"no word file for scene {', '.join(none)}: run film.py words")
    else:
        bad = []
        for i, l in enumerate(lines, 1):
            have = sorted(x for x, _ in boxes.get(i, []))
            if len(have) < len(l["words"]):
                bad.append(f"line {i}: {len(have)} of {len(l['words'])} words are in the picture")
                continue
            for k, (w, x) in enumerate(zip(l["words"], have), 1):
                if x > w["t0"] + .22:
                    bad.append(f"{i}.{k} complete {x - w['t0']:.2f} s after it is sung")
        say(not bad, "words with the voice", "all words are there when they are sung" if not bad else "; ".join(bad[:12]))
        first = min((x for v_ in boxes.values() for x, _ in v_), default=9)
        sung = lines[0]["words"][0]["t0"] if lines else 0
        say(first <= max(.7, sung + .25), "first word", f"complete at {first:.2f} s")
    # --- plan ---
    f = os.path.join(P, "plan.json")
    if os.path.exists(f):
        b, _, n = planner.check(json.load(open(f, encoding="utf-8")), lines, timing.FILM["length"])
        say(not b, "plan", f"{n} ideas" if not b else "; ".join(b[:6]))
    else:
        say(False, "plan", "no plan.json")
    # --- sound ---
    if snd:
        q = ear.communicate()[1]
        q = q[q.rfind("Summary"):]
        I, peak = (float(re.search(k + r":\s+(-?[\d.]+|-inf)", q)[1]) for k in ("I", "Peak"))
        say(abs(I + 14) <= 1, "loudness", f"{I:.1f} LUFS (goal -14)")
        say(peak <= -.8, "peak", f"{peak:.1f} dBTP (at most -1)")
    else:
        say(None if film.NAME.startswith("block-lyric-lab") else False, "sound", "the film has no sound")
    # --- loop ---
    if C.get("picture_loop") or C.get("loop"):
        im = thirty
        gap = float(np.abs(im[-1].astype(np.int16) - im[0]).mean())
        usual = float(np.median(change[-8:])) + 2
        say(gap < 2.5 * usual, "loop", f"last to first picture {gap:.1f}, usual step {usual:.1f}")
    # --- pictures for the eyes ---
    marks = [(n, t) for n, t in seams] + [("jump", i / 30) for i in wild] + [(c.get("recipe", "cut"), float(c["at"])) for c in (json.load(open(f, encoding="utf-8")).get("cuts", []) if os.path.exists(f) else []) if all(abs(float(c["at"]) - t) > .3 for _, t in seams)]
    marks = sorted(marks, key=lambda x: x[1])
    marks = [m for k, m in enumerate(marks) if k == 0 or m[1] - marks[k - 1][1] > .2][:24]
    t1, t2 = [i * .125 for i in range(24)], [i * .5 for i in range(int(long * 2))]
    t3 = [min(max(t + s, 0), long - .05) for _, t in marks for s in (-.3, -.2, -.1, -.03, .03, .1, .2, .3)]
    pics = big(jpg, fps, t1 + t2 + t3)
    sheet("opening.jpg", pics[:len(t1)], 12)
    sheet("film.jpg", pics[len(t1):len(t1) + len(t2)], 16)
    if t3:
        sheet("cuts.jpg", pics[len(t1) + len(t2):], 16 if len(marks) > 6 else 8)
    if boxes and not none:                                                                                  # for the judge who must not know the words
        blind = []
        for i, l in enumerate(lines, 1):
            t0, t1_ = l["words"][0]["t0"], l["words"][-1]["t1"]
            for k in range(4):
                t = min(t0 + (t1_ - t0) * (k + .5) / 4, long - .05)
                im = cv2.imdecode(jpg[min(round(t * fps), len(jpg) - 1)], 1)
                for _, w in (x for v_ in boxes.values() for x in v_):
                    n = round(t * 30) - w["first"]
                    if -14 <= n < len(w["box"]) + 12:
                        b = w["box"][min(max(n, 0), len(w["box"]) - 1)]
                        if b is None or b[0] is None:                                                  # outside the picture at this moment
                            continue
                        x0, x1, y0, y1 = (np.array(b[:4]) * W / 1080 + (-5, 5, -5, 5)).astype(int).tolist()
                        cv2.rectangle(im, (x0, y0), (x1, y1), (128, 128, 128), -1)
                cv2.putText(im, f"group {i}", (5, H - 8), 0, .5, (0, 0, 0), 3)
                cv2.putText(im, f"group {i}", (5, H - 8), 0, .5, (255, 255, 255), 1)
                blind.append(im)
        sheet("blind.jpg", blind, 8)
    # --- the questions ---
    qa = os.path.join(OUT if o.out else P, "QA.md")
    if not os.path.exists(qa):
        open(qa, "w", encoding="utf-8").write(QUESTIONS)
    text = open(qa, encoding="utf-8").read()
    left, bare = len(re.findall(r"^- \[ \]", text, re.M)), len([x for x in re.findall(r"^- \[x\].*", text, re.M) if x.rstrip().endswith(("?", ")"))])
    json.dump({"film": os.path.relpath(path, film.ROOT), "points": told}, open(os.path.join(OUT, "report.json"), "w"), indent=1)
    print(f"\npictures: {os.path.relpath(OUT, film.ROOT)}/opening.jpg, film.jpg" + (", cuts.jpg" if t3 else ""))
    print(f"questions: {left} open, {bare} answered without a reason ({os.path.relpath(qa, film.ROOT)})")
    print("RESULT: " + ("READY" if not fails and not left and not bare else "NOT READY: " + "; ".join([*fails, *([f"{left + bare} questions"] if left or bare else [])])))
    sys.exit(bool(fails or left or bare))


if __name__ == "__main__":
    main()
