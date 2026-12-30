"""Everything on Windows without WSL. Start it through bl.cmd in the main folder:

    .\\bl setup                                        is everything here? (like setup_check.sh)
    .\\bl shot  <scene> [render.py options]            like shot.sh
    .\\bl look  <scene> <new name> "1,2,3" [size] [columns] [tile width] [log lines]      like look.sh
    .\\bl check <scene>                                like check.sh
    .\\bl sheet <frames dir> <out.jpg> [columns] [tile width]                             like sheet.sh
    .\\bl flow  [scene ...]                            where does the picture stand still?
    .\\bl save_blend <scene> <file.blend> [...]         Blender file for the user
    .\\bl film.py render --draft                       any other script of this folder

In PowerShell put number lists in quotes ("1,2,3"). Blender and ffmpeg are found in the PATH, in BLOCKLYRIC_BLENDER /
BLOCKLYRIC_FFMPEG (folders or programs), in ..\\tools next to the repo, or where winget puts ffmpeg.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import locks  # noqa: E402

PY = [sys.executable, "-X", "utf8", "-I"]
NOISE = re.compile(r"^(Blender|Read|Saved|Fra:|Info|Time:| Time:|$)| Saved: |Blender quit|DeprecationWarning")


def tool(name, variable, *places):
    """Folder of a program that is not in the PATH, or None."""
    own = os.environ.get(variable)
    if own:
        return own if os.path.isdir(own) else os.path.dirname(own)
    if shutil.which(name):
        return None
    found = [p for q in places for p in sorted(glob.glob(os.path.join(q, name + ".exe")), reverse=True)]
    return os.path.dirname(found[0]) if found else None


def paths():
    local = os.environ.get("LOCALAPPDATA", "")
    program = os.environ.get("ProgramFiles", "")
    more = [tool("blender", "BLOCKLYRIC_BLENDER", os.path.join(ROOT, "..", "tools", "blender-*"), os.path.join(program, "Blender Foundation", "Blender *")),
            tool("ffmpeg", "BLOCKLYRIC_FFMPEG", os.path.join(ROOT, "..", "tools", "ffmpeg*", "bin"), os.path.join(local, "Microsoft", "WinGet", "Packages", "Gyan.FFmpeg*", "ffmpeg-*", "bin"))]
    os.environ["PATH"] = os.pathsep.join([os.path.abspath(p) for p in more if p] + [os.environ["PATH"]])


def blender(args, script="render.py"):
    """One Blender at the lowest priority; prints what matters, returns its exit code."""
    exe = shutil.which("blender")
    if not exe:
        print("blender not found: .\\bl setup", file=sys.stderr)
        return 127
    threads = os.environ.get("BLOCKLYRIC_THREADS") or str(max(4, (os.cpu_count() or 8) // 2))
    cmd = [exe, "-b", "-t", threads, "--factory-startup", "--python-exit-code", "3", "--python", os.path.join(HERE, script), "--", *args]
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                         creationflags=getattr(subprocess, "IDLE_PRIORITY_CLASS", 0))
    for line in p.stdout:
        line = line.rstrip("\r\n")
        if not NOISE.search(line):
            print(line, flush=True)
    return p.wait()


def shot(args):
    folder = os.environ.setdefault("BLOCKLYRIC_LOCKS", os.path.join(tempfile.gettempdir(), "blocklyric"))
    os.makedirs(folder, exist_ok=True)
    if "--polite" in args:                                              # the long final render needs no slot, it gives way instead
        return blender(args)
    slots = [open(os.path.join(folder, f"slot{n}.lock"), "a") for n in range(1, 1 + (2 if os.environ.get("BLOCKLYRIC_SLOTS") == "2" else 1))]
    end = time.time() + 480
    while time.time() < end:
        for f in slots:
            try:
                locks.lock(f, wait=False)
            except OSError:
                continue
            try:
                return blender(args)
            finally:
                locks.unlock(f)
        time.sleep(.5)
    print("shot: the render slot stayed busy, try again shortly", file=sys.stderr)
    return 75


def film_name():
    return os.environ.get("BLOCKLYRIC_PROJECT") or sys.exit('name the film: $env:BLOCKLYRIC_PROJECT = "block-lyric-<name>"')


def quiet(args):
    """shot, with its lines caught."""
    r = subprocess.run([*PY, os.path.abspath(__file__), "shot", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout.splitlines()


def look(args):
    if len(args) < 3:
        sys.exit(__doc__)
    size, columns, width, lines = (args[3:] + ["360", "8", "230", "14"][len(args) - 3:])[:4]
    out = f"projects/{film_name()}/build/test/{args[1]}"
    code, told = quiet([args[0], "--frames", args[2], "--size", size, "--samples", "6", "--out", out, "--force"])
    print("\n".join([x for x in told if not re.match(r"^  +[0-9]+- *[0-9]+ ", x)][-int(lines):]))
    return code or subprocess.run([*PY, os.path.join(HERE, "peek.py"), out, out + ".jpg", "all", columns, width]).returncode


def check(args):
    film_name()
    code, told = quiet([args[0], "--check"])
    print("\n".join(x for x in told if re.search(r"word|readable|rror|line [0-9]+, in", x)))
    return code


def sheet(args):
    import cv2
    import numpy as np
    columns, width = (int(x) for x in (args[2:] + ["6", "300"][len(args) - 2:])[:2])
    pics = [cv2.imdecode(np.fromfile(p, np.uint8), 1) for p in sorted(glob.glob(os.path.join(args[0], "*.jpg")))]
    if not pics:
        sys.exit("no pictures in " + args[0])
    pics = [cv2.resize(p, (width, round(p.shape[0] * width / p.shape[1])), interpolation=cv2.INTER_AREA) for p in pics]
    h = max(p.shape[0] for p in pics)
    rows = -(-len(pics) // columns)
    page = np.full((rows * (h + 3) - 3, columns * (width + 3) - 3, 3), 255, np.uint8)
    for i, p in enumerate(pics):
        y, x = i // columns * (h + 3), i % columns * (width + 3)
        page[y:y + p.shape[0], x:x + width] = p
    cv2.imencode(".jpg", page)[1].tofile(args[1])
    print(f"{args[1]}: {len(pics)} frames, {columns}x{rows}")
    return 0


def setup(_):
    import importlib
    bad = 0

    def told(good, name, text):
        nonlocal bad
        bad |= not good
        print(f"  {'ok     ' if good else 'MISSING'}  {name:<16} {text}")

    def first(*cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, errors="replace").stdout.splitlines()[0]
        except (OSError, IndexError):
            return ""
    v = re.search(r"(\d+)\.\d+(\.\d+)?", first(shutil.which("blender") or "blender", "--version"))
    told(bool(v) and int(v[1]) >= 5, "blender", v[0] if v else "5.3 from blender.org/download, unpack it into ..\\tools")
    for t in ("ffmpeg", "ffprobe"):
        x = first(shutil.which(t) or t, "-version").split(" ")
        told(len(x) > 2, t, x[2] if len(x) > 2 else "winget install Gyan.FFmpeg")
    for m, pip in {"numpy": "numpy", "scipy": "scipy", "cv2": "opencv-python", "soundfile": "soundfile", "librosa": "librosa", "PIL": "pillow", "faster_whisper": "faster-whisper"}.items():
        try:
            told(True, pip, getattr(importlib.import_module(m), "__version__", ""))
        except Exception as e:
            told(False, pip, f"pip install {pip} ({e})")
    hub = os.path.join(os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface"), "hub")
    models = [os.path.basename(p).split("--")[-1] for p in glob.glob(os.path.join(hub, "models--*whisper*"))]
    print(f"  {'ok     ' if models else 'note   '}  {'whisper model':<16} {', '.join(models) or 'is loaded once, with internet, when words are timed'}")
    free = shutil.disk_usage(ROOT).free / 1e9
    told(free >= 15, "disk", f"{free:.0f} GB free, a film needs about 15")
    print("NOT READY: see MISSING" if bad else "READY. Test: .\\bl new_film.py lab-test --sample")
    return int(bad)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    paths()
    what, rest = sys.argv[1], sys.argv[2:]
    if what in ("look", "check"):
        os.chdir(ROOT)
    own = {"setup": setup, "shot": shot, "look": look, "check": check, "sheet": sheet, "flow": lambda x: blender(x or list(json.load(open(os.path.join(ROOT, "projects", film_name(), "film.json"), encoding="utf-8"))["scenes"]), "flow.py"),
           "save_blend": lambda x: blender(x, "save_blend.py")}
    if what in own:
        sys.exit(own[what](rest))
    script = os.path.join(HERE, what if what.endswith(".py") else what + ".py")
    if not os.path.exists(script):
        script = os.path.abspath(what)                                  # a script of the film itself, like its sound.py
    sys.exit(subprocess.run([*PY, script, *rest]).returncode)
