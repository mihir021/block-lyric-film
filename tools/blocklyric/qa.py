"""Compare rendered frames with the reference: tone and motion. CPU only.

    .venv/bin/python -I tools/blocklyric/qa.py tone <frames dir>
    .venv/bin/python -I tools/blocklyric/qa.py flow <frames dir>     (needs consecutive frames, --step 1)

Reference numbers were measured once with this same code (analysis/block-lyric-ref).
"""
import glob
import sys
import cv2
import numpy as np

REF_TONE = {   # luma percentiles 5/25/50/75/95, saturation, share of warm and cool pixels
    "dusk town": (22, 45, 66, 99, 153, 0, .12, .33), "night plaza": (16, 30, 48, 78, 150, 0, .09, .56),
    "snowy hamlet": (46, 78, 98, 126, 185, 0, .11, .49), "whole film (average)": (0, 0, 66, 0, 0, 143, 0, 0)}


def square(im):
    h, w = im.shape[:2]
    return im[(h - w) // 2:(h + w) // 2] if h > w else im


def tone(files):
    R = []
    for p in files:
        im = cv2.resize(square(cv2.imread(p)), (288, 288), interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(float)
        h, s, v = hsv.T
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        R.append([*np.percentile(g, [5, 25, 50, 75, 95]), s.mean(), ((h < 25) & (s > 60) & (v > 90)).mean(), ((h > 90) & (h < 135) & (s > 60)).mean()])
        print(p.split("/")[-1], " luma", *(f"{x:3.0f}" for x in R[-1][:5]), f" sat {R[-1][5]:3.0f}  warm {R[-1][6]:.2f}  cool {R[-1][7]:.2f}")
    m = np.mean(R, 0)
    print("\nAVERAGE    luma", *(f"{x:3.0f}" for x in m[:5]), f" sat {m[5]:3.0f}  warm {m[6]:.2f}  cool {m[7]:.2f}")
    for k, v in REF_TONE.items():
        print(f"reference  luma", *(f"{x:3.0f}" if x else "  -" for x in v[:5]), f" sat {v[5] or '  -'}  warm {v[6] or '-'}  cool {v[7] or '-'}   {k}")


def flow(files):
    prev, F = None, []
    for p in files:
        g = cv2.cvtColor(cv2.resize(square(cv2.imread(p)), (144, 144), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        if prev is not None:
            fl = np.linalg.norm(cv2.calcOpticalFlowFarneback(prev, g, None, .5, 3, 21, 3, 5, 1.1, 0), axis=2)
            F.append((float(np.median(fl)) * 100 / 144, float(np.abs(g.astype(float) - prev).mean())))
        prev = g
    F = np.array(F)
    f = F[:, 0]
    print(f"flow, % of frame width per frame: median {np.median(f):.2f} (reference .89), 95th {np.percentile(f, 95):.2f} (reference about 4), top {f.max():.2f}")
    smooth = np.convolve(np.pad(f, 3, mode="edge"), np.ones(7) / 7, "valid")
    jump = np.abs(f - smooth) - .35 - .45 * smooth
    d = F[:, 1]
    cut = (d > 14) & (d > 3 * (np.roll(d, 1) + np.roll(d, -1)) / 2)
    for i in np.flatnonzero(jump > 0):
        print("  speed jump at", files[i + 1].split("/")[-1], f"{f[i]:.2f} against {smooth[i]:.2f} around it")
    for i in np.flatnonzero(cut):
        print("  visible cut at", files[i + 1].split("/")[-1])
    if not (jump > 0).any() and not cut.any():
        print("  no jump, no visible cut")


if __name__ == "__main__":
    fs = sorted(glob.glob(sys.argv[2] + "/*.jpg"))
    {"tone": tone, "flow": flow}[sys.argv[1]](fs)
