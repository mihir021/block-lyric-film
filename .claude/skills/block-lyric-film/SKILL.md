---
name: block-lyric-film
description: Make a Minecraft-style 3D block-world lyric video (9:16, about 30 s, real 60 FPS, the user's own song, every word a thing in the world, block people who act out the lines, one fast unbroken flight) with Blender and the engine in tools/blocklyric. Covers feeling the lyrics, new sceneries every time, the opening, smooth cuts, splitting the work over subagents, copy-paste prompts, all sub-tools, and an automatic final gate with a question list that must pass before the user gets the film. Use when the user names or sends a song for the next film, says "make like Fairytale", "Minecraft lyric video", "block world", "3D lyric video", or wants a scene, cut or opening of such a film improved.
---

# Block-world lyric film

A stranger scrolls, sees the first picture, stays, understands the song without sound, and wants to show it to a friend. Everything here serves that. **Blender 5.3 makes all pictures**, helpers round it: `references/tools.md`.

## Always
- **Minecraft style, unmistakable:** cubes on one grid, 16 px surfaces, square sun and moon, block mechanics, people in the exact player build, in the **soft look the user chose** (thick layered hair, tall quiet eyes, tiny mouth, muted clothes, one long flowing scarf or ribbon; `references/scenes.md` 4), always our own. No smooth insects, petals, paper. ("out of the Minecraft" was a refusal.)
- **The scene acts out the line.** First the feeling, then an act, then the place. A nice place with words in it was refused.
- **The opening is the most important scene:** moves from frame 0, best idea, built first.
- **Fly forward through the world.** Calm middle, fast edges. No stage seen from the front, no wall of blocks as a cut.
- **1 to 3 words at a time,** each on its own thing; spent words go dark or fall.
- **Everything new for every film:** places, models, people, opening, letter style. Only the engine is shared.
- **Real 60 FPS** (`"fps_out": 60`), 1080 x 1920, proven by `gate.py`.
- The user's real song in the background, their real words exactly on the voice. No watermark; the maker's name (`title` in `film.json`, ask the user for it) once after the last word, in the material of the words.
- PC: one Blender at a time, low priority, drafts before finals. Never stop programs you did not start.

## Never
- No game files, textures, names, mobs; no famous figure; nobody who looks like the real singer; nothing rebuilt from another creator's video.
- Song words never go into code, plans, comments, file names, chat or notes: only into the git-ignored `lyrics/`. Everywhere else `line.word` numbers. They come from the user's text or screenshot, never from memory, ear or a website. Tests use own placeholder words.
- Never change the user's song file; copy it. Publishing, pushing, merging into the main branch: only after a clear yes.

## The way (a gate closes every step; do not go on while one is red)
| # | Step | Who | Read (in `references/`) | Gate |
| --- | --- | --- | --- | --- |
| 0 | Computer ready (first time only) | you | `tools.md` | `setup_check.sh` |
| 1 | Song file and words from the user; pick the part (downbeat to downbeat, 25 to 40 s plus 3 s end); `new_film.py`; time the words | you | | text fits the singing, `timing.py` |
| 2 | Feel it, story, five openings, plan | `lyric-storyteller` | `used.md`, `scenes.md`, `opening.md`, `cuts.md`, `words.md` | `plan.py` PASS; you find it moving or funny yourself |
| 3 | People and surfaces of this film, one sheet of poses; `BRIEF.md` filled in | you | `scenes.md` 4, `lessons.md` | `look.sh cast`: beside the reference portrait it is the same kind of person, but somebody else |
| 4 | **Opening**, alone, 0 to 3 s | `block-scene-builder` | `opening.md`, `camera-60fps.md` | you would stop scrolling; show the user one picture |
| 5 | Other scenes, at most three builders at once | `block-scene-builder` x n | `BRIEF.md` | `check.sh` and `--halves` clean, act readable |
| 6 | Draft of the whole film | you | | `gate.py --draft` |
| 7 | Judge without words, cut inspector, sound (all three at once, they do not render) | `lyric-match-judge`, `cut-inspector`, `lyric-sound-maker` | `questions.md` | every line 3 or more, every cut has something the eye follows |
| 8 | Repair, only the scenes that failed; draft again until clean | builders | `lessons.md` | `gate.py --draft` |
| 9 | Final render in the background, `join` with the mix | you | `camera-60fps.md` | `gate.py` |
| 10 | Answer all 17 questions in `QA.md` by looking; repair every "no" | you | `questions.md` | **`RESULT: READY`** |
| 11 | Deliver: file, one still, two sentences; `STATUS.md`; new row in `used.md`, new lessons into `lessons.md` | you | | |

**Never give the film to the user before `RESULT: READY`.** If something cannot be repaired, say what and why instead of hiding it.

## Splitting the work
You are the director: plan, people, joints, final render and all decisions stay with you. Helpers get prompts from `references/prompts.md`; each owns its own files; only `shot.sh`, `look.sh`, `check.sh` start Blender (one queue). Give both builders of a seam the same camera numbers before they start. While builders work, do not start a render of your own that is longer than a minute. Judges are new each time and never see the plan. Tools without helpers: do the roles one after another.

A small wish ("make second 12 better") needs only steps 5 to 10 for that scene.

## Commands
```bash
.venv/bin/python -I tools/blocklyric/new_film.py NAME --song "FILE" --start 38 --length 34 --bpm 120 --beat0 0.2
export BLOCKLYRIC_PROJECT=block-lyric-NAME
.venv/bin/python -I tools/blocklyric/plan.py
tools/blocklyric/look.sh a a01 0,6,12,20,30,45,60,75,90 270
tools/blocklyric/check.sh a
.venv/bin/python -I tools/blocklyric/film.py words && .venv/bin/python -I tools/blocklyric/film.py render --draft && .venv/bin/python -I tools/blocklyric/film.py join --draft
.venv/bin/python -I tools/blocklyric/gate.py --draft
.venv/bin/python -I tools/blocklyric/film.py words && .venv/bin/python -I tools/blocklyric/film.py render && .venv/bin/python -I tools/blocklyric/film.py join --audio projects/block-lyric-NAME/audio/final_mix.wav
.venv/bin/python -I tools/blocklyric/gate.py
```

## Numbers
| | Goal |
| --- | --- |
| Pace (`pace.py`) | median at least 1.0, better 1.4 to 2; first 3 s at least 1.5, better 2 to 3.5 |
| Ideas | 20 or more in 30 s, a new one every 1.5 s |
| Words | 6 to 12 % of the picture high, at most 85 % wide, readable .6 s |
| Light / colour | 70 to 140 / 88 to 135 |
| Sound | -14 LUFS, peak at most -1, effects 9 dB under the song |

## What was learned from earlier films
One long flight with a story was loved. A garden with smooth insects and petals was refused: not a block world. Player-build people with big glasses and wide mouths were refused. All early films were too slow in the first seconds (`analysis/block-lyric-ref2/BREAKDOWN.md`). The films themselves are not in this repo.
