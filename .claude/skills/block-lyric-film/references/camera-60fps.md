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

## The 60 is guaranteed by four things
1. `"fps_out": 60` in `film.json`. `film.py` then renders every half frame in Blender. Nothing is doubled or invented by an interpolator. All times in plans and scripts stay in seconds or in 30ths.
2. **Every movement is a smooth function of the time t**, which may be 1.5 frames. Never `int(t*30)`, never `random()` without a fixed seed, no simulation, no key that jumps. Turning past 360 degrees: let the angle grow on.
3. `check.sh <scene>` and `shot.sh <scene> --range a:b --halves` find things that jump at half frames.
4. `gate.py` reads the finished file: 60 pictures a second, 1080 x 1920, and no picture a copy of its neighbour. A doubled 30 fails.

Motion blur stays off or short (words get soft); real 60 is smooth without it.
Do not use RIFE to get to 60 here: it bends letters and block edges. RIFE is for slow motion of filmed clips.

## Cost
About 2 to 2.5 s a picture on a laptop with a 4 GB graphics card, so 30 s of film = 1800 pictures = about an hour. Hold a scene under 120k quads, 12 real lamps, 6 big crowds. Baked lamps (`Set.lamp`) are free. Look at 270 or 360 px drafts first; final only once.
