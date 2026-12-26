"""Final sound of the film: music (ours, or the user's song) + effects, at the loudness of the reference.

    .venv/bin/python -I tools/blocklyric/mix.py [--sfx dB] [--no-sfx] [--key "C minor"]

Our own music   audio/backing.wav + audio/sfx.wav (made by music.py and sfx.py)
A song          lyrics/song_cut.wav, written by align.py: its first sample is time 0 of the film. The effects are
                rendered again in the key of the song and 4 dB lower, so they decorate it and never fight it.
                "effects_under_song": 9 in film.json also keeps every single effect 9 dB under the voice, moment by moment.
A loop          a film with "loop" in its film.json is mixed as a ring: its end runs into its beginning without a click.
Writes          audio/final_mix.wav: 48 kHz, 24 bit, -14 LUFS, true peak under -1 dBTP
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import music as M                                                                      # noqa: E402  (sets the thread limit before numpy loads)
import numpy as np                                                                     # noqa: E402
import soundfile as sf                                                                 # noqa: E402
from scipy import signal                                                               # noqa: E402
from scipy.ndimage import minimum_filter1d                                             # noqa: E402
import timing                                                                          # noqa: E402
from music import N, SR, db, eq, loud                                                  # noqa: E402

TARGET, CEILING = -14.0, -1.2                                                          # LUFS, dBTP (a little room for the AAC encoder)
SONG = os.path.join(timing.PROJECT, "lyrics", "song_cut.wav")
NAMES = "C C# D D# E F F# G G# A A# B".split()
MAJOR = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]       # how well each step fits a key (Krumhansl and Kessler)
MINOR = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


def load(path):
    """Any wav -> stereo at 48 kHz, exactly as long as the film."""
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    x = x[:, :2] if x.shape[1] > 1 else np.repeat(x, 2, 1)
    if sr != SR:
        x = signal.resample_poly(x, SR, sr, axis=0).astype(np.float32)
    return np.concatenate([x[:N], np.zeros((max(0, N - len(x)), 2), np.float32)])


def key_of(x):
    """Name of the key a song is in, from the notes that sound longest."""
    y = signal.resample_poly(x.mean(1), 1, 4)
    f, _, S = signal.stft(y, SR // 4, nperseg=8192, noverlap=4096)
    use = (f > 80) & (f < 2000)
    pitch = np.round(12 * np.log2(f[use] / 440) + 69).astype(int) % 12
    P = np.sqrt(np.abs(S[use]))
    c = np.array([P[pitch == k].sum() / max((pitch == k).sum(), 1) for k in range(12)])
    fit = {f"{NAMES[k]} {mode}": np.corrcoef(np.roll(shape, k), c)[0, 1] for k in range(12) for mode, shape in (("major", MAJOR), ("minor", MINOR))}
    return max(fit, key=fit.get)


def true_peak(x):
    """Highest point between the samples too (4 x oversampled), in dBTP."""
    return 20 * np.log10(max(np.abs(signal.resample_poly(x[i:i + SR * 5], 4, 1, axis=0)).max() for i in range(0, len(x), SR * 5)) + 1e-12)


def limit(x, ceiling, ahead=.004, hold=.060):
    """Look-ahead limiter: the gain is already down when a peak arrives and comes back softly."""
    top = db(ceiling)
    peak = np.zeros(len(x), np.float32)
    for i in range(0, len(x), SR * 5):                                                 # pieces overlap, so no peak hides at a joint
        a, b = max(0, i - 64), min(len(x), i + SR * 5 + 64)
        up = np.abs(signal.resample_poly(x[a:b], 4, 1, axis=0)).max(1)
        p = up.reshape(-1, 4).max(1)
        peak[a:b] = np.maximum(peak[a:b], p[:b - a])
    need = np.minimum(1, top / np.maximum(peak, 1e-9))
    size = int(ahead * SR) * 2 + 1
    g = minimum_filter1d(need, size + int(hold * SR))                                  # lowest gain near by ...
    w = np.hanning(size + 2)[1:-1]
    g = signal.oaconvolve(np.pad(g, size // 2, mode="edge"), w / w.sum(), mode="valid")          # ... reached without a corner
    return x * np.minimum(g, 1)[:, None].astype(np.float32), 20 * np.log10(g.min())


def finish(x):
    """To the target loudness; louder parts than the ceiling allows are caught by the limiter."""
    worst = 0.0
    for _ in range(4):
        y, worst = limit(x * db(TARGET - loud(x)), CEILING)
        if abs(loud(y) - TARGET) < .05:
            break
        x = x * db(TARGET - loud(y))
    return y, worst


def level(x, share=.55, most=4.0):
    """Moves quiet and loud parts of our own music towards each other, slowly (the reference stays within 3 LU).
    A finished song is never touched: its dynamics belong to it."""
    t = np.arange(0, len(x) / SR, .5)
    S = np.array([loud(x[max(0, int((k - 2) * SR)):int((k + 2) * SR)]) for k in t])
    g = np.clip(share * (np.median(S) - S), -most, most)
    g[S < np.median(S) - 14] = 0                                                       # the fade at the end stays a fade
    g = np.convolve(np.pad(g, 4, mode="edge"), np.hanning(11)[1:-1] / np.hanning(11).sum(), mode="valid")
    return x * db(np.interp(np.arange(len(x)) / SR, t, g))[:, None].astype(np.float32)


def under(fx, song, gap, band=(300, 6000), step=SR // 100):
    """The song leads: wherever an effect comes closer than `gap` dB to it in the range of the voice, it is turned down,
    softly and only for that moment. The song is measured over 2 s, so a breath between two words changes nothing."""
    sos = signal.butter(2, band, "bandpass", fs=SR, output="sos")

    def power(x, seconds):
        p = (signal.sosfiltfilt(sos, x, axis=0) ** 2).mean(1)[:len(x) // step * step].reshape(-1, step).mean(1)
        w = np.hanning(2 * int(seconds * 50) + 3)[1:-1]
        return np.convolve(np.pad(p, len(w) // 2, mode="reflect"), w / w.sum(), mode="valid")

    g = np.minimum(1, np.sqrt(power(song, 2.0) * 10 ** (-gap / 10) / np.maximum(power(fx, .08), 1e-14)))
    w = np.hanning(17)[1:-1]
    g = np.convolve(np.pad(minimum_filter1d(g, 13), 7, mode="edge"), w / w.sum(), mode="valid")
    print(f"effects at least {gap} dB under the voice: turned down in {100 * (g < .98).mean():.0f} % of the film, most {20 * np.log10(g.min()):.1f} dB")
    return fx * np.interp(np.arange(len(fx)), (np.arange(len(g)) + .5) * step, g)[:, None].astype(np.float32)


RING = 2 * SR if timing.CONFIG.get("loop") else 0                                      # samples from the other end that filters and limiter see


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--sfx", type=float, default=0.0, help="effects louder (+) or softer (-), in dB")
    a.add_argument("--no-sfx", action="store_true")
    a.add_argument("--key", help='key of the song, for example "C minor" (found by itself if left out)')
    a.add_argument("--out", default=os.path.join(M.AUDIO, "final_mix.wav"))
    o = a.parse_args()
    song = os.path.exists(SONG)
    if song:
        music = load(SONG)
        key = o.key or key_of(music)
        import sfx
        fx = np.zeros_like(music) if o.no_sfx else sfx.render(key, report=False) * db(-4.0)
        print("sound: the song in lyrics/, effects in", key)
    else:
        music, fx = load(os.path.join(M.AUDIO, "backing.wav")), load(os.path.join(M.AUDIO, "sfx.wav"))
        fx = fx * (0 if o.no_sfx else 1)
        print("sound: our own music and effects")
        music = level(music)
    music = music * db(-16.0 - loud(music))
    if song and timing.CONFIG.get("effects_under_song"):
        fx = under(fx, music, timing.CONFIG["effects_under_song"])
    x = music + fx * db(o.sfx)
    if RING:
        x, worst = finish(eq(np.concatenate([x[-RING:], x, x[:RING]]), ("hp", 28)))
        x = x[RING:RING + N]
        x[:24] *= np.linspace(0, 1, 24, dtype=np.float32)[:, None]                      # half a millisecond: silent on the first play, not heard in the loop
        x[-24:] *= np.linspace(1, 0, 24, dtype=np.float32)[:, None]
    else:
        x, worst = finish(eq(x, ("hp", 28)))
        x[:48] *= np.linspace(0, 1, 48, dtype=np.float32)[:, None]
        x[-480:] *= np.linspace(1, 0, 480, dtype=np.float32)[:, None]
    M.write(o.out, x)
    print(f"{os.path.relpath(o.out, timing.PROJECT)}: {len(x) / SR:.3f} s, {loud(x):.1f} LUFS, true peak {true_peak(x):.1f} dBTP, limiter down to {worst:.1f} dB, effects {loud(fx) + o.sfx:.1f} LUFS before the lift")


if __name__ == "__main__":
    main()
