# Fast, smooth, real 60

## Pace: calm middle, fast edges
- Fly **forward**, fall or rise. Not round a stage. Something passes close to the lens (.5 to 2 blocks) at least twice a second: posts, lamps, leaves, arches, wires.
- Words and faces lie on the line of flight: calm and readable while the edges race.
- Goals (`pace.py`): median at least 1.0, better 1.4 to 2; first 3 s at least 1.5, better 2 to 3.5. Light 70 to 140, colour 88 to 135.
- Speed follows the song: quiet line = slow push at a face (never frozen), build-up = faster and narrower, drop = the widest and fastest place of the film.
- About 6 to 10 blocks a second for a normal flight, 15 to 25 for a dive or fall, 2 to 3 in front of a face.
- Lens 55 degrees; 65 to 75 in shafts and tunnels makes it faster without less reading time.
- A small roll (3 to 8 degrees) in curves. Settle before the word.
- If a scene must stay in one place: `fly.arc()` 4 to 8 degrees a second round the words, plus something close moving in front.
- Always `S.Fly(tight=True)`; close keys overshoot without it.

## Rush and rest: the camera of the video the user called "too much good" (measured 2026-12-30)
Technique only; its places, people and pictures stay with its maker. Pace: median 1.5, mean 2.0, **3.8 to 5.0 at the changes, .8 to 1.6 while somebody acts**. Not the average makes it exciting but the difference.

| Move | How | Good for |
| --- | --- | --- |
| rest | side-on or front, hero small to middle, one huge simple shape behind (moon, sun), slow push of 1 to 3 blocks a second | the feeling of a line; at least every 8 s |
| lift through the ground | the lens sinks or rises past a cut through soil or floors, words ride along with it | from one level to the next without a cut |
| rolled dive | roll 30 to 60 degrees while flying through a door, a window, a car; settle in .3 s | after a rest, never two in a row |
| the hero stays, the world changes | hero keeps place and size in the picture, a wall passes every .8 to 1.5 s and behind it is another world with another main colour | lists, "I tried everything" |
| race back | 50 to 100 blocks backwards in 1.3 s; all of it was part of one big thing | the surprise in the middle |
| straight down, then tilt up | top view of a pattern that spreads from the feet, then in 1 s down behind the two and up to the horizon | the end: from pattern to people to sky |

- Every part has **one main colour** and the next part a clearly different one.
- Pitch, roll and speed settle before the word is complete; the word is part of a surface (umbrella, sign, label, paving, cloud).

## The 60 is guaranteed by four things
1. `"fps_out": 60` in `film.json`. `film.py` then renders every half frame in Blender. Nothing is doubled or invented by an interpolator. All times in plans and scripts stay in seconds or in 30ths.
2. **Every movement is a smooth function of the time t**, which may be 1.5 frames. Never `int(t*30)`, never `random()` without a fixed seed, no simulation, no key that jumps. Turning past 360 degrees: let the angle grow on.
3. `check.sh <scene>` and `shot.sh <scene> --range a:b --halves` find things that jump at half frames.
4. `gate.py` reads the finished file: 60 pictures a second, 1080 x 1920, and no picture a copy of its neighbour. A doubled 30 fails.

Motion blur stays off or short (words get soft); real 60 is smooth without it.
Do not use RIFE to get to 60 here: it bends letters and block edges. RIFE is for slow motion of filmed clips.

## Cost
About 2 to 2.5 s a picture on a laptop with a 4 GB graphics card, so 30 s of film = 1800 pictures = about an hour. Hold a scene under 120k quads, 12 real lamps, 6 big crowds. Baked lamps (`Set.lamp`) are free. Look at 270 or 360 px drafts first; final only once.
