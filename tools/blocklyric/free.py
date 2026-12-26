"""Where is room for the logo? Pictures with a ruler (in pixels of the 1080 x 1920 film) and the rows the words take up.

    BLOCKLYRIC_PROJECT=<film> python free.py rows [step]                          all frames: from where to where the words stand
    BLOCKLYRIC_PROJECT=<film> python free.py sheet <out.jpg> <frames 1,2,3> [tile width]   pictures of the film as film.py joins them (final, else draft)

Needs `film.py words`. Then write the places into film.json ("mark", "way", see mark.py): one quiet place per scene, "fade" at the seams,
no word, no face; check with mark.py."""
import json
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film


def rows(step=6):
    by = {}
    for p in film.RANGE:
        for w in json.load(open(film.word_file(p))):
            for f, b in enumerate(w["box"], w["first"]):
                if 0 <= f <= film.LAST and None not in b[:4] and p in [os.path.basename(os.path.dirname(q)) for q, _ in film.picture(f, False)]:
                    by.setdefault(f, []).append(b[:4])
    out = []
    for f in range(0, film.LAST + 1, step):
        b = np.array(by.get(f, []))
        out.append(f"{f:4d} x{b[:, 0].min():.0f}-{b[:, 1].max():.0f} y{b[:, 2].min():.0f}-{b[:, 3].max():.0f}" if len(b) else f"{f:4d} -")
    n = -(-len(out) // 4)
    print("\n".join("".join(q.ljust(28) for q in out[i::n]) for i in range(n)))


def sheet(out, frames, width=270):
    tiles = []
    for f in frames:
        parts = [(cv2.imread(q), k) for d in (False, True) for q, k in film.picture(f, d) if os.path.exists(q)][:2]
        if not parts:
            continue
        im = cv2.resize(parts[-1][0], (width, width * 16 // 9), interpolation=cv2.INTER_AREA)
        for y in range(200, 1920, 100):
            v = y * width // 1080
            cv2.line(im, (0, v), (10 if y % 500 else 24, v), (0, 255, 255), 1)
            if y % 200 == 0:
                cv2.putText(im, str(y), (12, v + 4), 0, .33, (0, 255, 255), 1, cv2.LINE_AA)
        for x in range(100, 1080, 100):
            cv2.line(im, (x * width // 1080, 0), (x * width // 1080, 10 if x % 500 else 24), (0, 255, 255), 1)
        cv2.putText(im, str(f), (width - 40, 14), 0, .42, (255, 255, 255), 2, cv2.LINE_AA)
        tiles.append(im)
    cv2.imwrite(out, np.hstack(tiles), [1, 88])
    print(out, len(tiles), "pictures")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["rows"]:
        rows(int(a[1]) if len(a) > 1 else 6)
    elif a[:1] == ["sheet"]:
        sheet(a[1], [int(v) for v in a[2].split(",")], int(a[3]) if len(a) > 3 else 270)
    else:
        sys.exit(__doc__)
