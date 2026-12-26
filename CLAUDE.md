# Block-world lyric films

This repo makes vertical (9:16), real 60 FPS, Minecraft-style 3D lyric videos with Blender. Use the skill `block-lyric-film` (`.claude/skills/block-lyric-film/SKILL.md`) for every film and follow its steps and gates in order.

- Engine: `tools/blocklyric/`. Python: `.venv/bin/python -I tools/blocklyric/<script>.py`, always with `BLOCKLYRIC_PROJECT=block-lyric-<name>`.
- Helpers: `.claude/agents/` (story, scenes, blind judge, cuts, sound). One Blender at a time.
- Films live in `projects/block-lyric-<name>/` and are git-ignored. Song words live only in the film's `lyrics/` folder, never in code, plans, comments or chat.
- The user gets a film only after `tools/blocklyric/gate.py` prints `RESULT: READY`.
- No game files, textures, names or mobs; nothing copied from another creator's video. Own block people every time.
- Ask the user before publishing or pushing anything.
