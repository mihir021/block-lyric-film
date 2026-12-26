# blocklyric: block-world lyric films with Blender

Turns a song and a plan into a vertical, real 60 FPS 3D film in which every sung word is a thing in a block world.

**With an AI tool** (Claude Code, Codex, or any that can work in this folder): give it the song file, the words, and say *"make a block-world lyric film with the skill .claude/skills/block-lyric-film"*. Claude Code finds the skill and its helpers by itself. All prompts: [prompts.md](../../.claude/skills/block-lyric-film/references/prompts.md).

**First time on a computer**
```bash
bash tools/blocklyric/setup_check.sh
.venv/bin/python -I tools/blocklyric/new_film.py lab-test --sample
export BLOCKLYRIC_PROJECT=block-lyric-lab-test
.venv/bin/python -I tools/blocklyric/film.py render --draft
.venv/bin/python -I tools/blocklyric/film.py join --draft
```
You get 5 seconds: a fall down a shaft, a landing in leaves, a flight through four gates.

What each tool does: [tools.md](../../.claude/skills/block-lyric-film/references/tools.md). You bring your own song and are responsible for the rights to it; songs and their words are kept out of git. All models are our own; no files of any game are used, and this is not connected to Mojang or Microsoft.
