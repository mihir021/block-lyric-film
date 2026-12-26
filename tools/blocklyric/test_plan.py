"""Does plan.py catch bad plans? Spoils a good plan in one way after the other.   .venv/bin/python -I tools/blocklyric/test_plan.py"""
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan as P  # noqa: E402

good = json.load(open(os.path.join(HERE, "starter", "plan.json"), encoding="utf-8"))
T = {(1, 1): .25, (1, 2): .6, (1, 3): .9, (1, 4): 1.2, (2, 1): 2.35, (2, 2): 2.85, (2, 3): 3.35, (2, 4): 3.85}
lines = [{"words": [{"w": f"tin{i}{k} kettle{i}{k}", "t0": t, "t1": t + .3} for (i, k), t in T.items() if i == n]} for n in (1, 2)]


def spoil(fn):
    p = copy.deepcopy(good)
    fn(p)
    return bool(P.check(p, lines, 5.0)[0])


def every(key, value):
    return lambda p: [b.update({key: value(i) if callable(value) else value}) for i, b in enumerate(p["beats"])]


cases = {
    "no people": lambda p: p.pop("people"), "no ending": lambda p: p.pop("ending"), "xxx everywhere": every("see", "xxx"), "cuts outside the film": lambda p: [c.update(at=99) for c in p["cuts"]],
    "own opening without a reason": lambda p: p["opening"].update(recipe="own"), "only walking": every("act", "she walks"), "board, a board": every("words_on", lambda i: ("board", "a board")[i % 2]),
    "a word lost": lambda p: p["beats"].pop(2), "next place not seen": lambda p: p["cuts"][0].pop("next_seen_before"), "three walls": lambda p: [c.update(recipe="wall") for c in p["cuts"]], "no story": lambda p: p.pop("story"),
}
bad = [k for k, fn in cases.items() if not spoil(fn)]
clean = P.check(good, lines, 5.0)[0]
leak = P.leaks("and then tin11 kettle11 falls", lines) == [1] and P.leaks("he falls down the well", lines) == []
print("good plan passes:", not clean, *clean)
print(f"bad plans caught: {len(cases) - len(bad)} of {len(cases)}", *bad)
print("song words found in text:", leak)
sys.exit(bool(bad or clean or not leak))
