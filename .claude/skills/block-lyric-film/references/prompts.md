# Prompts, ready to copy

For Claude Code the subagents in `.claude/agents/` hold prompts 2 to 6. For Codex, Gemini, ChatGPT or another AI tool that can work in this folder paste them. Replace `<...>`.

## 1. Start a film (the person writes this)
> Make a block-world lyric film for the song `<path of the song file>`. The words are in the screenshot I send with this. Use the skill `.claude/skills/block-lyric-film/SKILL.md` from start to end: feel the song first, plan, opening first, scenes with helpers, 60 FPS, the gate and all questions. Show me one picture of the opening before the final render. Give me the film only when `gate.py` says READY.

Shorter: *"New block lyric film: `<song file>` + words in the picture."*
Improve one: *"Second 12 to 16 of `<film>` does not fit the line. Make three other ideas, take the best, rebuild only that scene, run the gate again."*

## 2. Storyteller (one, first)
> You plan a vertical block-world lyric film of `<length>` s. Read `references/scenes.md`, `opening.md`, `cuts.md`, `words.md` in `.claude/skills/block-lyric-film/`, then `lyrics/lyrics.txt` and the word times in `<project>`. Feel the song: who says what to whom, what is hidden, where does the music turn. Write one story sentence. Then five openings with ratings, three ideas a line, and choose. Fill `<project>/plan.json` (shape: `tools/blocklyric/starter/plan.json`) and `STORYBOARD.md` (per scene: seconds, act, place, light, colours, camera path, which thing carries which word, what is carried over the cut, sounds). Never write a song word anywhere, only line.word numbers. Nothing from the reference videos or from our older films is repeated. Run `plan.py` until it says PASS. Answer: story sentence, opening, list of scenes, the three riskiest points.

## 3. Scene builder (one for one or two scenes; at most three at the same time)
> You build scene `<x>` (`<from>` to `<to>` s) of `<project>`. Read `<project>/BRIEF.md` fully, then your part of `STORYBOARD.md` and `plan.json`, and `tools/blocklyric/starter/blender/place_a.py` as the pattern for a fast forward flight. Own only `<project>/blender/place_<x>.py`. First 8 stills at 270 px with the acting, then words, then light and small things. Look only through `look.sh` and `check.sh` (they queue for the one Blender). The seams you share: `<before>`, `<after>`: position, direction and speed of the camera there are fixed: `<numbers>`. Finish when every word is readable, `--halves` shows no jump, the picture never stands still and a stranger can guess the line. Answer: moments with exact seconds for the sound, seconds a frame, path of the last sheet, what you would still improve.

The opening gets its own builder, starts first and is accepted before the others finish.

## 4. Judge without words (one, new each time)
> You see pictures of a film with the words covered: `<sheet>`. You do not know the song. For every numbered group write: what happens, who feels what, which sentence could be said here, 1 to 5 how sure you are, and where you would scroll away. Do not open any other file.

Then compare with the lines yourself: under 3, or another feeling = new idea for that scene. (The sheet is `build/gate/blind.jpg`, made by `gate.py`; for first stills cover the words by hand or render before the words are in.)

## 5. Cut inspector (one, for the draft and again for the final)
> Look at `<project>/build/gate/opening.jpg`, `cuts.jpg`, `film.jpg`, `report.json` and at `peek.py` sheets of single frames where needed. For every change of place: what does the eye follow, is the next place seen before, does speed and direction go on, is any picture empty, does anything pop? Then the opening second by second as somebody who scrolls with the thumb. Answer: table second / fault / cause / smallest repair, worst first. Change nothing.

## 6. Sound maker (one, when the draft stands)
> Make the effects for `<project>`: read the moments of the builders in `STATUS.md`, take `sound_pattern.py` in the film folder as the pattern (an earlier film: its numbers are not yours), write an own `sound.py`. One sound family per material, notes from the chord of the bar, whoosh on every fast passage, landing and burst of the opening first. The song stays in front (effects 9 dB below), -14 LUFS, peak at most -1. Check the times against the pictures. No samples without licence.

## 7. When the AI has no helpers
Do 2 to 6 one after the other in one chat. For the judge open a new chat and give only the sheet.
