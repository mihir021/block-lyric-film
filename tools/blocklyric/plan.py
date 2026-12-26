"""Is the plan of a film good enough to be built?   BLOCKLYRIC_PROJECT=<film> .venv/bin/python -I tools/blocklyric/plan.py

Reads projects/<film>/plan.json (shape: starter/plan.json) and the times of the words. Nothing is rendered. PASS or a list of what is missing:
every word has its picture, a new idea often enough, words never stand on the same kind of thing twice in a row, somebody acts,
the opening is a real one, every change of place has a recipe, and no words of the song are written in the plan.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timing  # noqa: E402

OPENINGS = ("fall", "through-picture", "street-dive", "burst", "wake", "chase", "eye", "giant", "own")
CUTS = ("one-world", "gate", "picture", "eye", "sweep", "recolour", "waterline", "dark-lamp", "page", "scale", "match", "wall", "hard")
PACE, MOST = 1.5, 4                                                    # seconds for one idea; words in one picture
FLAT = {"walk", "walks", "stand", "stands", "nothing", "look", "looks", "idle", "run", "runs", "sit", "sits", "sings", "is", "smiles"}      # alone they are no act
FILL = {"he", "she", "they", "it", "a", "an", "the", "and", "his", "her", "their", "in", "on", "at", "of", "to", "with", "around", "slowly", "fast", "forward", "along", "there", "both"}
SMALL = FILL | set("i you we me my your our us is am are was were be been do does did don't i'm it's you're for from by as so but or if not no yes all this that these those can could will would just now then than when what who how why one up down out into over under again back go get got have has had like know want say said see come make take let never ever only every some more very too here".split())


def words_of(text):
    out = []
    for part in re.split(r"[,;]\s*", text):
        m = re.fullmatch(r"(\d+)\.(\d+)(?:-(?:(\d+)\.)?(\d+))?", part.strip())
        if not m:
            raise ValueError(f'"{part}" is not line.word or line.word-line.word')
        a, i, b, j = int(m[1]), int(m[2]), int(m[3] or m[1]), int(m[4] or m[2])
        if a != b:
            raise ValueError(f'"{part}": one picture stays inside one line')
        out += [(a, k) for k in range(i, j + 1)]
    return out


def plain(text):
    return re.findall(r"[\w']+", str(text).lower())


def check(plan, lines, length):
    """-> (faults, notes)"""
    bad, note, beats = [], [], plan.get("beats", [])
    want = [(i, k) for i, l in enumerate(lines, 1) for k in range(1, len(l["words"]) + 1)]
    at = {(i, k): (w["t0"], w["t1"]) for i, l in enumerate(lines, 1) for k, w in enumerate(l["words"], 1)}
    got = []
    for n, b in enumerate(beats, 1):
        try:
            ws = words_of(b.get("words", ""))
        except ValueError as e:
            bad.append(f"beat {n}: {e}")
            continue
        got += ws
        for k in ("means", "see", "act", "place", "words_on", "camera", "colour"):
            if len(set(re.sub(r"\W", "", str(b.get(k, "")).lower()))) < 3:
                bad.append(f'beat {n} ({b.get("words")}): "{k}" is empty')
        act = set(plain(b.get("act", ""))) - FILL - {x for q in plan.get("people", []) for x in plain(q.get("name", ""))}
        if not act - FLAT:
            bad.append(f'beat {n} ({b.get("words")}): "{b.get("act", "")}" is no act that tells the line (what is done, with what, to whom?)')
        if len(ws) > MOST:
            bad.append(f"beat {n}: {len(ws)} words in one picture, at most {MOST}: split it")
        if ws and all(w in at for w in ws):
            long = at[ws[-1]][1] - at[ws[0]][0]
            if long > 2 * PACE:
                bad.append(f"beat {n}: {long:.1f} s without a new idea")
    lost, twice, wrong = [w for w in want if w not in got], sorted({w for w in got if got.count(w) > 1}), [w for w in got if w not in at]
    tell = lambda v: ", ".join(f"{a}.{b}" for a, b in v)
    for what, v in (("words without a picture", lost), ("words planned twice", twice), ("words that do not exist", wrong)):
        if v:
            bad.append(f"{what}: {tell(v)}")
    if not (lost or twice or wrong) and got != want:
        bad.append("the beats are not in the order of the song")
    for a, b in zip(beats, beats[1:]):
        x, y = (set(plain(q.get("words_on", ""))) - FILL - {"another", "next", "second", "third", "same", "last", "first"} for q in (a, b))
        if x and (x == y or len(x & y) / len(x | y) > .6):
            bad.append(f'{a.get("words")} and {b.get("words")}: words on the same kind of thing twice in a row')
    sung = max((w[1] for w in at.values()), default=length)
    if beats and sung / len(beats) > PACE:
        bad.append(f"{len(beats)} ideas for {sung:.0f} s = one every {sung / len(beats):.1f} s; needed: one every {PACE} s or faster ({int(sung / PACE + .999)} ideas)")
    o = plan.get("opening", {})
    if o.get("recipe") not in OPENINGS:
        bad.append(f'opening: "recipe" must be one of {", ".join(OPENINGS)}')
    for k in ("first_picture", "moves_from_frame_0", "question"):
        if len(str(o.get(k, ""))) < 8:
            bad.append(f'opening: "{k}" is empty')
    if at and min(w[0] for w in at.values()) < 2 and float(o.get("first_word_by", 9)) > .7:
        bad.append("opening: the first word must be readable by .7 s")
    if o.get("recipe") == "own" and len(str(o.get("why_own", ""))) < 15:
        bad.append('opening: "own" needs "why_own": why is it stronger than the known ones?')
    if len(plan.get("openings_tried", [])) < 5 and length > 12:
        bad.append('"openings_tried": five openings, one line each, with the sum of their ratings')
    if not plan.get("people") or any(len(str(q.get(k, ""))) < 3 for q in plan.get("people", []) for k in ("name", "wants", "look")):
        bad.append('"people": everybody needs "name", "wants" and "look"')
    e = plan.get("ending", {})
    if len(str(e.get("name", ""))) < 8:
        bad.append('"ending": how does the name come ("name")?')
    if length > 12 and at and length - max(w[1] for w in at.values()) < 2:
        note.append(f"only {length - max(w[1] for w in at.values()):.1f} s after the last word: ask the director for about 3 s")
    cuts = plan.get("cuts", [])
    for c in cuts:
        if c.get("recipe") not in CUTS:
            bad.append(f'cut at {c.get("at")}: "recipe" must be one of {", ".join(CUTS)}')
        t = float(c.get("at", -1))
        if not 0 < t < length:
            bad.append(f"cut at {t}: outside the film")
        inside = [k for k, (x, y) in at.items() if x + .08 < t < min(y, x + .6) - .05]
        if inside and c.get("recipe") not in ("one-world", "gate", "recolour"):
            note.append(f"cut at {t}: in the middle of word {inside[0][0]}.{inside[0][1]}")
        if not c.get("carry"):
            bad.append(f'cut at {c.get("at")}: what does the eye follow across it ("carry")?')
        if not c.get("next_seen_before") and c.get("recipe") not in ("hard", "dark-lamp", "recolour"):
            (bad if not c.get("why_not_seen") else note).append(f'cut at {c.get("at")}: the next place is not seen before we are in it (repair, or give the reason in "why_not_seen")')
    walls = sum(c.get("recipe") == "wall" for c in cuts)
    if walls > max(1, len(cuts) // 4):
        bad.append(f"{walls} of {len(cuts)} cuts are walls of blocks (an empty picture): at most {max(1, len(cuts) // 4)}")
    for a, b, c in zip(cuts, cuts[1:], cuts[2:]):
        if a.get("recipe") == b.get("recipe") == c.get("recipe"):
            bad.append(f'three times "{a.get("recipe")}" in a row (from {a.get("at")})')
    if length > 12 and len(cuts) < length / 5:
        bad.append(f"{len(cuts)} changes of place in {length:.0f} s; needed about {int(length / 4)}")
    if len(plan.get("story", "")) < 15 or len(plan.get("feeling", "")) < 5:
        bad.append('"story" and "feeling" of the film are missing')
    return bad, note, len(beats)


def leaks(text, lines):
    """Song words in a file that goes into git? Three in a row, or two in a row that are not everyday words. -> line numbers"""
    flat = " " + " ".join(plain(text)) + " "
    out = []
    for i, l in enumerate(lines, 1):
        ws = [x for w in l["words"] for x in plain(w["w"])]
        for n in (2, 3):
            if any(" " + " ".join(ws[k:k + n]) + " " in flat and sum(w not in SMALL for w in ws[k:k + n]) >= (2 if n == 2 else 1) for k in range(len(ws) - n + 1)):
                out.append(i)
                break
    return out


def main():
    p = os.path.join(timing.PROJECT, "plan.json")
    if not os.path.exists(p):
        sys.exit(f"no plan.json in {timing.NAME}: copy the shape from tools/blocklyric/starter/plan.json")
    text = open(p, encoding="utf-8").read()
    story = os.path.join(timing.PROJECT, "STORYBOARD.md")
    d = timing.load()
    bad, note, n = check(json.loads(text), d["lines"], timing.FILM["length"])
    if d["source"] != "placeholder":
        for f in (p, story, os.path.join(timing.PROJECT, "BRIEF.md"), os.path.join(timing.PROJECT, "STATUS.md")):
            if os.path.exists(f):
                bad += [f"words of the song (line {i}) are written in {os.path.basename(f)}: use numbers and your own description" for i in leaks(open(f, encoding="utf-8").read(), d["lines"])]
        if not os.path.exists(story) and not timing.NAME.startswith("block-lyric-lab"):
            bad.append("STORYBOARD.md is missing")
    for x in bad:
        print("FAIL", x)
    for x in note:
        print("note", x)
    print(f"plan of {timing.NAME}: {n} ideas, {'PASS' if not bad else str(len(bad)) + ' to repair'}")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
