"""Exact time of every known word, by forced alignment on this computer: several versions of the sound, several windows, the median.

    BLOCKLYRIC_PROJECT=<name> .venv/bin/python -I tools/blocklyric/force.py --rough "0.1,4.9,8.9,..." [--ends "4.8,..."] [--groups "1-4,5-9"] [--out build/force.json]

--rough   film second at which each row of lyrics.txt starts, roughly (from the heard words)
--groups  rows that are aligned together in one go (each stretch at most 28 s); default: all rows in runs of 28 s
Reads lyrics/lyrics.txt and lyrics/song_full.wav, film second 0 = "song_start" of film.json. Prints numbers only, never a word.
Spread = how far the versions disagree: more than .12 s means look at the voice there (--voice a b prints it).
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("OMP_NUM_THREADS", "4")
import numpy as np                                                                    # noqa: E402

import align                                                                          # noqa: E402
import timing                                                                         # noqa: E402

PAD = 1.0


def sound(start, seconds, f):
    p = os.path.join(timing.PROJECT, "lyrics", "song_full.wav")
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(max(start - PAD, 0)), "-t", str(seconds + 2 * PAD), "-i", p, "-af", f, "-ar", "16000", "-ac", "1", "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32).copy()


def versions(start, seconds):
    import librosa
    v = {"mix": sound(start, seconds, "pan=mono|c0=.5*c0+.5*c1"), "mid": sound(start, seconds, "pan=mono|c0=.5*c0+.5*c1,highpass=f=180,lowpass=f=6500,dynaudnorm=f=200:g=7")}
    h, _ = librosa.decompose.hpss(librosa.stft(v["mix"], n_fft=1024, hop_length=256), margin=(1.0, 2.0))
    v["harm"] = librosa.istft(h, hop_length=256, length=len(v["mix"]))
    return v


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--rough", required=True), a.add_argument("--ends"), a.add_argument("--groups"), a.add_argument("--out", default="build/force.json"), a.add_argument("--voice", nargs="*", type=float), a.add_argument("--only", help="rows to time again, one by one, e.g. 8,12")
    a = a.parse_args()
    from faster_whisper import WhisperModel
    from faster_whisper.audio import pad_or_trim
    from faster_whisper.tokenizer import Tokenizer
    rows = [r.split() for r in open(os.path.join(timing.PROJECT, "lyrics", "lyrics.txt"), encoding="utf-8").read().splitlines() if r.strip()]
    L = timing.FILM["length"]
    rough = [float(x) for x in a.rough.split(",")]
    ends = [float(x) for x in a.ends.split(",")] if a.ends else [*[x - .1 for x in rough[1:]], L]
    assert len(rows) == len(rough) == len(ends), (len(rows), len(rough), len(ends))
    groups = [tuple(int(q) for q in g.split("-")) for g in a.groups.split(",")] if a.groups else [(1, len(rows))]
    V = versions(timing.CONFIG["song_start"], L)
    here = align.models_here()
    m = WhisperModel(str(here.get("small.en") or list(here.values())[0]), device="cpu", compute_type="int8", cpu_threads=4)
    tok = Tokenizer(m.hf_tokenizer, m.model.is_multilingual, task="transcribe", language="en")

    def run(x, words):
        feat = m.feature_extractor(x)[:, :3000]
        n = feat.shape[-1]
        r = m.find_alignment(tok, [tok.encode(" " + " ".join(words))], m.encode(pad_or_trim(feat, 3000)), min(n, 3000))
        r = [w for w in (r[0] if isinstance(r[0], list) else r) if any(c.isalpha() for c in w["word"])]
        out, letters = [], lambda t: sum(c.isalpha() for c in t)
        for word in words:                                                             # a word with a hyphen comes back in pieces: put them together again
            need, got = letters(word), []
            while r and need > 0:
                got.append(r.pop(0))
                need -= letters(got[-1]["word"])
            if got:
                out.append((float(got[0]["start"]), float(got[-1]["end"]), min(float(w["probability"]) for w in got)))
        return out

    cut = lambda x, p, q: x[int((p + PAD) * 16000):int((q + PAD) * 16000)]
    S, E, Q, names, t0 = [], [], [], [], time.time()
    for k in V:
        for kind in ("line",) if a.only else ("group", "line"):
            s, e, q = [], [], []
            parts = [(g0 - 1, g1) for g0, g1 in groups] if kind == "group" else [(i, i + 1) for i in range(len(rows))]
            for i, j in parts:
                p0, p1 = max(-PAD, rough[i] - (.6 if kind == "group" else .35)), min(L + PAD, max(ends[i:j]) + (.6 if kind == "group" else .3))
                ws = [w for r in rows[i:j] for w in r]
                if a.only and str(i + 1) not in a.only.split(","):
                    s, e, q = [[*z, *[np.nan] * len(ws)] for z in (s, e, q)]
                    continue
                r = run(cut(V[k], p0, p1), ws)
                ok = len(r) == len(ws)
                if not ok:
                    print(k, kind, i + 1, "other word split", len(r), len(ws))
                s += [p0 + w[0] for w in r] if ok else [np.nan] * len(ws)
                e += [p0 + w[1] for w in r] if ok else [np.nan] * len(ws)
                q += [w[2] for w in r] if ok else [np.nan] * len(ws)
            S.append(s), E.append(e), Q.append(q), names.append(k + "/" + kind)
    S, E, Q = np.array(S), np.array(E), np.array(Q)
    print(f"{time.time() - t0:.0f} s")
    os.makedirs(os.path.join(timing.PROJECT, os.path.dirname(a.out)), exist_ok=True)
    json.dump({"names": names, "starts": S.tolist(), "ends": E.tolist(), "sure": Q.tolist(), "rows": [len(r) for r in rows]}, open(os.path.join(timing.PROJECT, a.out), "w"))
    j = 0
    for i, ws in enumerate(rows):
        n = len(ws)
        x = S[:, j:j + n]
        if np.isnan(x).all():
            j += n
            continue
        print("line", i + 1, "letters", *[sum(c.isalpha() for c in w) for w in ws])
        for k, r, e in zip(names, x, E[:, j:j + n]):
            print(f"   {k:11s}", *[f"{v:6.2f}" for v in r], f" | end {e[-1]:.2f}")
        print(f"   {'median':11s}", *[f"{v:6.2f}" for v in np.nanmedian(x, 0)], f" | end {np.nanmedian(E[:, j + n - 1]):.2f}")
        print(f"   {'spread':11s}", *[f"{v:6.2f}" for v in np.nanpercentile(x, 80, 0) - np.nanpercentile(x, 20, 0)])
        print(f"   {'sure':11s}", *[f"{v:6.2f}" for v in np.nanmean(Q[:, j:j + n], 0)])
        j += n


if __name__ == "__main__":
    main()
