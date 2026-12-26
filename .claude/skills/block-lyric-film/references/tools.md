# Tools

**The film is made with Blender** (free, 5.3.1, started without a window from the command line). Everything else are helpers round it.

| Tool | What it does here | Needed |
| --- | --- | --- |
| **Blender 5.3** (EEVEE, its own Python `bpy`, numpy) | all pictures: world, people, words, camera, light | yes |
| `tools/blocklyric/` | our engine on top of Blender (list below) | yes |
| **ffmpeg / ffprobe** 6 or newer | cut the song, join pictures and sound (H.264, 60 fps), measure loudness | yes |
| **Python 3.11** in `.venv` with numpy, scipy, opencv-python, soundfile, librosa | checks, sheets, sound, chords | yes |
| **faster-whisper** (`small.en`; for other languages `small`) | finds when each word of the user's text is sung (`align.py`, `force.py`) | yes, or time the words by hand |
| **Claude Code subagents** `.claude/agents/`, or Codex / any other AI with `references/prompts.md` | story, scenes, judges, sound | recommended |
| Real-ESRGAN, RIFE | upscaling, slow motion of filmed clips; **not** for the 60 fps here | no |
| Kdenlive | cut the finished film by hand if somebody wants to | no |

Check a computer: `bash tools/blocklyric/setup_check.sh`. It installs nothing, it says what is missing. Works on Linux and macOS; on Windows inside WSL. Graphics card: any that runs Blender EEVEE; 4 GB is enough.

## The engine, by job
| Job | Command (with `BLOCKLYRIC_PROJECT=block-lyric-<name>` in front; Python always `.venv/bin/python -I`) |
| --- | --- |
| New film | `tools/blocklyric/new_film.py <name> --song file --start s --length s --bpm n --beat0 s` (`--sample` = 5 s test film) |
| Times of the words | `align.py` (or `force.py`), `word_times.json` + `set_words.py`; `timing.py` prints them |
| Plan good enough? | `plan.py` |
| Look at a scene | `look.sh <scene> <new name> 8,20,33 [size]` |
| Words readable, smooth at 60? | `check.sh <scene>`; `shot.sh <scene> --range 0:150 --halves` |
| Where does the picture stand still? | `flow.py` (2 s, no render) |
| Whole film | `film.py words`, `film.py render [--draft] [scenes]`, `film.py join [--draft] [--audio mix.wav]` |
| Frames side by side | `peek.py <folder or film> <out.jpg> 3,8,20` |
| Sound | own `sound.py` in the film's folder, then `mix.py` |
| Pace against the references | `pace.py <film>` |
| **Last gate** | `gate.py` (`--draft` for the draft) |
| Blender files for the user | `save_blend.py <scene>` |
| Study a video in the browser without download | `refsheet.js` |

Modules for scene files: `stage.py` camera, crowds, light · `sets.py` sets, figures, keyed things · `vox.py` block grids, waves · `mood.py` sky · `mech.py` timing of block mechanics · `mats.py` surfaces, falling things, water · starter `blender/`: `folk.py` people, `look.py` surfaces, `letters.py` words, `town.py` buildings, `joints.py` wall (last choice).

## Weak computers
One Blender at a time (`shot.sh` waits in a queue), lowest priority, drafts first. Before a long render: `free -m` shows at least 3 GB available. Never stop a program you did not start.
