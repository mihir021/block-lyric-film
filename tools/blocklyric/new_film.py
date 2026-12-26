"""Make the folder of a new block-world lyric film, ready to render: python -I tools/blocklyric/new_film.py <name> [--song file] [--start s] [--length s] [--bpm n] [--beat0 s] [--sample]

Copies the starter kit (people, surfaces, letters, building kit, plan, brief), writes film.json and leaves the song and its words in the git-ignored
lyrics/. --sample keeps the 5 s sample opening with own placeholder words (a test that the computer can do everything).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
IGNORE = """# The user's words and song stay on this computer
lyrics/*
!lyrics/README.md
audio/*.wav
audio/*.mp3
audio/*.m4a
build/
renders/
"""
README = """Put here (never into git): the song file and lyrics.txt with one sung line per row, both from the user.
new_film.py --song cuts song_cut.wav; align.py or force.py find the times; word_times.json (numbers only) + set_words.py write aligned.json.
"""


def main():
    a = argparse.ArgumentParser()
    a.add_argument("name", help="short name of the film; the folder is projects/block-lyric-<name>")
    a.add_argument("--song")
    a.add_argument("--start", type=float, default=0.0)
    a.add_argument("--length", type=float, default=30.0)
    a.add_argument("--bpm", type=float, default=120.0)
    a.add_argument("--beat0", type=float, default=0.0, help="film second of a downbeat")
    a.add_argument("--sample", action="store_true")
    o = a.parse_args()
    name = o.name if o.name.startswith("block-lyric-") else "block-lyric-" + o.name
    p = os.path.join(ROOT, "projects", name)
    if os.path.exists(p):
        sys.exit(f"{p} exists already: choose another name (nothing was changed)")
    if o.song and not os.path.isfile(o.song):
        sys.exit(f"no song file at {o.song} (nothing was changed)")
    shutil.copytree(os.path.join(HERE, "starter"), p, ignore=shutil.ignore_patterns("__pycache__"))
    for d in ("lyrics", "audio", "build", "renders"):
        os.makedirs(os.path.join(p, d), exist_ok=True)
    open(os.path.join(p, ".gitignore"), "w").write(IGNORE)
    open(os.path.join(p, "lyrics", "README.md"), "w").write(README)
    C = json.load(open(os.path.join(p, "film.json"), encoding="utf-8"))
    C["name"] = name
    if not o.sample:
        n = round(o.length * 30)
        C.update(bpm=o.bpm, beat0=o.beat0, length=round(n / 30, 4), frames=n, song_start=o.start, bars=max(1, round(o.length * o.bpm / 240)), line_times=[], placeholder=[], scenes={"a": [[0, n]]}, seams=[], hard_cuts=[])
        for f in ("blender/place_a.py", "plan.json", "word_times.json"):                                    # the sample stays as something to learn from
            os.rename(os.path.join(p, f), os.path.join(p, f.replace("place_a", "sample_a").replace("plan.json", "plan_sample.json").replace("word_times", "word_times_sample")))
    json.dump(C, open(os.path.join(p, "film.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for f in ("BRIEF.md", "STATUS.md"):                                                                    # what is known already
        q = os.path.join(p, f)
        t = open(q, encoding="utf-8").read()
        for k, v in {"<FILM>": name, "<BPM>": f"{C['bpm']:g}", "<LENGTH>": f"{C['length']:g}", "<REPO>": ROOT, "<from - to>": f"{C['song_start']:g} to {C['song_start'] + C['length']:g} s"}.items():
            t = t.replace(k, v)
        open(q, "w", encoding="utf-8").write(t)
    if o.song:
        full = os.path.join(p, "lyrics", "song" + os.path.splitext(o.song)[1])
        shutil.copyfile(o.song, full)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(o.start), "-t", str(C["length"]), "-i", full, "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", os.path.join(p, "lyrics", "song_cut.wav")], check=True)
    print(f"made {os.path.relpath(p, ROOT)}" + (" with the sample opening" if o.sample else ""))
    print(f"next: export BLOCKLYRIC_PROJECT={name}")


if __name__ == "__main__":
    main()
