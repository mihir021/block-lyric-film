# Questions before the user sees anything

`gate.py` writes this list as `QA.md` into the film's folder. Answer by looking at `build/gate/*.jpg` and the film itself, each with a second or a reason: `- [x] 1. ... : boy falls past ice at 0.0, yes`. A "no" is repaired, the scene is rendered again, the gate runs again, the question is answered again. **The film goes to the user only when `gate.py` prints `RESULT: READY`.**

**Opening** — 1. Would a stranger stop at the first picture, without sound? 2. Does something big move from frame 0, is there a question by second 1? 3. Is it a new opening?
**Song and pictures** — 4. Words hidden: does every picture tell its line? 5. Do colour and speed follow the music? 6. Does somebody act in every scene, with a face readable on a phone? 7. New idea every 1.5 s, and one moment people send to a friend?
**Words** — 8. All there when sung, spelled right? 9. Each an object of its place, never twice in a row the same kind? 10. Nothing in front, clear against what is behind?
**Cuts** — 11. Something the eye follows across every change, no empty picture? 12. Speed goes on? 13. Quarter speed: no popping, nothing through the lens, no hole in the world?
**Block world** — 14. Unmistakably blocks: one grid, pixel surfaces, people in the soft player build? 15. All our own, no game file, no famous figure, nothing rebuilt from a reference?
**Sound and end** — 16. Song in front, effects on their pictures? 17. Name once at the end, in the material of the words, good end or loop?

## The same questions earlier (cheaper)
| When | Ask | Answered by |
| --- | --- | --- |
| Plan | 3, 4, 7, 9, 11 | `plan.py`, `lyric-match-judge` |
| First stills | 1, 6, 14, 15 | you, at 270 px |
| Draft film | 2, 4, 5, 10, 11, 12 | `gate.py --draft`, `cut-inspector`, `lyric-match-judge` |
| Final film | all | `gate.py`, then you |

The one who built a scene never judges it alone.
