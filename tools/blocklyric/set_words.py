"""Puts words onto times that were already measured: lyrics/lyrics.txt + word_times.json -> lyrics/aligned.json.

    BLOCKLYRIC_PROJECT=<name> .venv/bin/python -I tools/blocklyric/set_words.py [--check]

word_times.json holds numbers only: "starts" (one row per sung line, one number per word), "ends" (when the last word
of each line fades out) and "beat". lyrics.txt holds the words, one sung line per row.
Same number of words as times: word by word, the line breaks come from the times, so other row breaks do no harm.
Otherwise, with one row per line: a row with another number of words is spread evenly over its own line.
No lyrics.txt: our own placeholder lines from film.json. Prints numbers only, never a word.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timing  # noqa: E402

LINGER = .9        # a line stays this long after its last word, or until the next line starts


def rows_of(text):
    """Rows with at least one letter; section names in brackets, time stamps and dashes that stand alone are dropped."""
    out = []
    for r in text.splitlines():
        r = re.sub(r"\[[^\]]*\]|<[^>]*>", " ", r)
        ws = [w for w in r.replace("\u2014", " ").replace("\u2013", " ").split() if re.search(r"\w", w)]
        if ws:
            out.append(ws)
    return out


def fit(rows, starts, ends):
    """-> (lines of aligned.json, what was done per line)."""
    flat = [w for r in rows for w in r]
    told = []
    if len(flat) == sum(map(len, starts)):
        k, cut = 0, []
        for s in starts:
            cut.append(flat[k:k + len(s)])
            k += len(s)
        rows = cut
    elif len(rows) != len(starts):
        raise SystemExit(f"{len(flat)} words in {len(rows)} rows, but {sum(map(len, starts))} times in {len(starts)} lines: "
                         f"put one sung line in each row ({len(starts)} rows), or let align.py find the times")
    lines = []
    for i, (ws, s, end) in enumerate(zip(rows, starts, ends)):
        if len(ws) != len(s):
            told.append(f"line {i + 1}: {len(ws)} words on {len(s)} times")
            edge = s + [end]
            at = [k * len(s) / len(ws) for k in range(len(ws))]
            s = [edge[int(a)] + (a - int(a)) * (edge[int(a) + 1] - edge[int(a)]) for a in at]
        stop = [*s[1:], end]
        nxt = starts[i + 1][0] if i + 1 < len(starts) else timing.FILM["length"] + 1.0
        lines.append({"t0": round(s[0], 3), "t1": round(min(nxt, end + LINGER), 3),
                      "words": [{"w": w, "t0": round(a, 3), "t1": round(b, 3)} for w, a, b in zip(ws, s, stop)]})
    return lines, told


def main():
    p = os.path.join(timing.PROJECT, "word_times.json")
    T = json.load(open(p, encoding="utf-8"))
    txt = os.path.join(timing.PROJECT, "lyrics", "lyrics.txt")
    own = os.path.exists(txt)
    rows = rows_of(open(txt, encoding="utf-8-sig").read() if own else timing.PLACEHOLDER)
    lines, told = fit(rows, T["starts"], T["ends"])
    words = [w for l in lines for w in l["words"]]
    assert all(a["t0"] < b["t0"] and a["t1"] <= b["t0"] + 1e-6 for a, b in zip(words, words[1:])), "times must rise"
    print("words from", "lyrics.txt" if own else "film.json (placeholder)", "| lines", len(lines), "| words", " ".join(str(len(l["words"])) for l in lines), "|", "; ".join(told) or "every word on its own time")
    if "--check" not in sys.argv:
        out = os.path.join(timing.PROJECT, "lyrics", "aligned.json")
        json.dump({"words_from": "lyrics.txt" if own else "placeholder", "beat": T["beat"], "lines": lines}, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        print("written:", os.path.relpath(out, timing.PROJECT))


if __name__ == "__main__":
    main()
