# block-lyric-film

Turn a song into a **Minecraft-style 3D lyric video**: vertical, real 60 FPS, every sung word is a thing in a block world. An AI tool does the work with the skill, prompts and tools in this repo; **Blender** makes the pictures.

![Sample opening](docs/sample.gif)

The sample is 5 seconds with placeholder words and no sound: [watch it in 60 FPS](docs/sample.mp4). The preview above is only 20 FPS.

![Block people from the starter kit](docs/people.jpg)

## What you need
- An AI coding tool: Claude Code (finds the skill and helpers by itself), Codex, or another one that can run commands
- [Blender 5.3](https://www.blender.org/download/), ffmpeg 6 or newer, Python 3.11
- Linux, macOS or Windows (no WSL needed, see "On Windows")
- About 15 GB of free disk for a film. 30 seconds took about an hour to render on a laptop with a 4 GB graphics card

## Set up
```bash
git clone https://github.com/mihir021/block-lyric-film.git
cd block-lyric-film
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
bash tools/blocklyric/setup_check.sh
```

## Test it (5 seconds, small draft)
```bash
.venv/bin/python -I tools/blocklyric/new_film.py lab-test --sample
export BLOCKLYRIC_PROJECT=block-lyric-lab-test
.venv/bin/python -I tools/blocklyric/film.py render --draft
.venv/bin/python -I tools/blocklyric/film.py join --draft
.venv/bin/python -I tools/blocklyric/film.py words
.venv/bin/python -I tools/blocklyric/gate.py --draft
```
The gate should show only PASS and note lines, and end with `NOT READY: 17 questions`: those are answered by looking at the film.

## On Windows
`bl.cmd` in the main folder does what the `.sh` files and `.venv/bin/python -I tools/blocklyric/` do elsewhere. In PowerShell:
```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.\bl setup
.\bl new_film.py lab-test --sample
$env:BLOCKLYRIC_PROJECT = "block-lyric-lab-test"
.\bl film.py render --draft
.\bl film.py join --draft
.\bl film.py words
.\bl gate.py --draft
```
Scenes: `.\bl look a a01 "0,6,12" 270`, `.\bl check a`, `.\bl shot a --range 0:150 --halves` (number lists in quotes). All commands: [win.py](tools/blocklyric/win.py).

## Make your film
Open the folder in your AI tool, give it your song file and the words (text or screenshot), and write:

> New block lyric film. Use the skill block-lyric-film. The song is `path/to/song.mp3`, the words are in the screenshot. My name at the end: `...`

## What is inside
| Part | Where |
| --- | --- |
| The skill: 11 steps, each with a gate | [SKILL.md](.claude/skills/block-lyric-film/SKILL.md) |
| Copy-paste prompts | [prompts.md](.claude/skills/block-lyric-film/references/prompts.md) |
| Opening, cuts, scenes, words, 60 FPS | [references](.claude/skills/block-lyric-film/references) |
| The 17 questions before a film is finished | [questions.md](.claude/skills/block-lyric-film/references/questions.md) |
| Five helpers: story, scenes, blind judge, cuts, sound | [agents](.claude/agents) |
| Blender engine and all smaller tools | [tools.md](.claude/skills/block-lyric-film/references/tools.md) |
| Study of three videos in this style, with numbers | [BREAKDOWN.md](analysis/block-lyric-ref2/BREAKDOWN.md) |

`gate.py` checks a film before you get it: real 60 FPS (no doubled pictures), a fast opening, smooth cuts, words on time, loudness.

## Rights
You bring your own song and are responsible for the rights to it. Songs, words and films stay on your computer (`projects/` is git-ignored). All block models are our own. No files of any game are used, and this is not connected to Mojang or Microsoft.

## Licence
[MIT](LICENSE): use, change and share this kit freely, just keep the licence text with it. It covers the kit, not the songs you use with it.
