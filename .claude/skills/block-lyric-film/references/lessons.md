# Lessons that cost time

## From the three videos of 2026-12-26 and our own measuring
- Real 60 pictures a second did not make our films feel fast: the camera hardly moved. Pace and frame rate are two things, both are measured (`pace.py`, `gate.py`).
- A stage seen from the front with a camera that swings 4 degrees is a picture, not a flight. Fly forward through the place.
- The wall of blocks between two scenes is an empty picture. Use a door (`cuts.md`).
- Words in a fall: they fall with the hero, near his speed, and are narrow (two short ones side by side at most). In the first sample 6 of 8 words failed because they were too wide or leaves flew in front of them.
- A gate board is read while we fly at it: complete at the latest 12 blocks before the gate, and nothing between lens and board.
- Several signs one behind the other: the front one hides the next one. A **low lens** (1.1 to 1.5 blocks) sees the next board under the front one early; about 8 blocks between boards, 13 blocks a second. Found by the cut inspector (.6 s covered) after the old check had said "ok"; `check.sh` now looks for things in front of words.
- A hero who only runs away from us is a walking demo (blind judge). Let him turn round, wave, run backwards beside the words, and let somebody wait at the end of the way.
- Never switch from one pose to another in one frame (landing!): blend over .1 s, arms included. Standing up: first the body rises, then it turns.
- `sin(0) = 0`: with plain sine movements the first picture is a stiff T-pose. Give every sine a phase.
- First picture: hero dark, wall light (or the other way round); brown on brown does not stop anybody.
- If a word misses its reading time by .1 s, try six combinations of speed, distance and lens height with `check.sh` (5 s each) before giving up speed.
- The first scene of a film is the last place to save work.
- Start the first picture on the hero's face near the lens and let him drop away from it: much stronger than a small figure in a big shaft.
- A jump, landing or start of a run begins exactly on a film frame (62 / 30, not 2.05), otherwise its half frames show a kink.
- `S.Fly(soft=...)` smooths the path of the camera, it is not blur; a test board with a jump per frame needs `soft=0`.
- `film.py render` keeps finished pictures. After a change in a scene remove that scene's folder in `build/final60-*/`, otherwise the old pictures stay in the film.

## From "Lantern" (2026-12-29)
- `check` and `gate.py` do not notice a word that sits **inside** a wall: `Town.w.fill` starts at the whole block (`int(y)`), so a board at y - .5 can be swallowed. Count the words of every line on the pictures.
- Both scenes of a seam need the same background and the same big things (trunk, city, ice), not only the same camera: render frames mid-3 to mid+2 from both and compare. A word that is still lit in the first scene at the seam pops away.
- Name the words `P.crowd("line 2.3", ...)`: the gate reads the line number from the name.
- Through a light into the next place: a pane with a wooden frame that opens early, never a flat colour for more than three pictures.
- Angles from a matrix (`T.degrees`) or a somersault that goes back from 360 to 0 spin round in the half frames: keep them close to the frame before (`near_turn` in place_e.py).
- Sideways swing of the lens (1.3 blocks, 1.25 rad/s) gives a calm sky pace; roll and slow forward flight hardly count.

## From "Umbrella" (2026-12-30)
- Ambient light of a scene (`build(name, p, (r, g, b))`) counts about 4.6 times: above .08 a bright place washes out. First lower it, then lower the light of the single colours, last touch the lamps.
- Words in a fast fall or on a quick lens moved 60 px a frame: let them ride (`T.keyed(T.empty(..))` as root, `move=` in the crowd, `P.check(name, root)`), at the speed of the lens or a little less.
- A word made of small coloured things in front of many small coloured things cannot be read, also when `check` says so. Give it a calm plate of its own (cloud, board, dark back of the letter) and one flat colour.
- White letters in front of a low sun disappear: dark letters there, and a sun that is yellow and not white.
- Offsets that follow a swinging lens: use the same function for lens and thing (`side(t)`), otherwise the word drifts out of the picture.
- A big cover right in front of the lens (door, umbrella, pane) must stay in front of it: if the lens passes through it, there are empty pictures at the seam.
- Two versions of a place (grey and coloured) that switch with a small pop along a wave are cheap and very effective. Same grid, one crowd each.
- Tell blind judges nothing and give them ten pictures a line with the words covered; four are too few for an act.
- To send a finished film in a chat with a 30 MB limit: HEVC at about 5.6 Mbit/s, `-tag:v hvc1`, AAC sound at 192 kbit/s; the master stays as it is.

## From the films before
- **The scene must act out the line and its feeling**, not only show a nice place with the words in it. Refused by the user: a field for a morning line, a mine cart for a line about missing somebody. Test: hide the words, can one still guess the line? Two independent ratings per line (says it / feels like the music / scenery) found the same weak lines as the user.
- The last word before a fast camera move needs at least .3 s to be read.
- Check every joint on the real frames of both scenes before giving a scene to a helper.
- A 9:16 picture is narrow: a board as wide as the picture hides the place behind it.
- Films with people: words behind the couple stand at 2.5 blocks or higher, otherwise the heads hide them; a bubble starts .3 block above the top of a jump.
- Films with people: in a pull-back the couple grows with the distance and runs after the camera, otherwise it is gone.
- Words that fall together become a heap: another way in for each, one per half beat.
- A square sun: deep orange, little glow, otherwise a white board. Rooms and nights need a lamp in front of the faces.
- `mats.falling(path=...)` needs `fly.path()`, not frames; a flake or petal in front of the lens can cover a word, so look at the final frames too.
- Hair needs side pieces on the head: long hair that swings leaves bare skin otherwise.
- Close camera keys overshoot without `tight=True`.
- Reading time is won with `Phrase(..., early={word: seconds})` for the last words of a group and by letting the camera leave later; check with `film.py words`.
- A wide camera swing pushes words over the edge: at least 40 px to the sides while they are read. Make the second half of a swing smaller than the first (8 to -5.5 degrees), because the camera is nearer by then.
- Words must differ from what is behind them in brightness, not only in colour: pumpkins on grass were weak, on brown soil strong; a green letter in front of a fir disappears.
- Loose blocks, snow or bubbles that fly for the joke stop before the last word is complete.
- Lamps and the moon give a round mirror disc on ice or wet floors: `lamp.data.specular_factor = 0`, moon direction to the side.
- A word never has the colour of what stands behind it (autumn red in front of orange trees was lost). Move it in front of the sky or make it clearly darker or lighter.
- Leaves, petals and bubbles get lanes beside the words, never across them; the hero's path also stays out of the last word of a line.
- Under water or in shade, dark small blocks look like holes in the picture: use light, coloured ones.
- The three points above only showed in full-size final frames, so look at eight or more of them per scene before `join`.
- The camera must not stand still while words are read (`c.arc(...)` at the end of `flight()`, measured with `flow.py`). "Love Me Not" first had 7 reading moments that were nearly frozen (.05 to .3 % a frame): pretty stills, no flight. `arc()` fixed all of them in half an hour. Things close to the lens (a hero in front) slide sideways: there only 2 to 3 degrees, or choose the direction that keeps them in the picture. Swings are 0 at the seams; at a loop the last one starts like the first one (`arc(end, ...)` with the same angles).
- Every crowd in a scene file gets its own variable names: a pose function that reads `n`, `at` or `ph` sees the last value given to that name in the file, and one error in a pose stops all later crowds of the frame ("Error in bpy.app.handlers" in the log).
- Own surface names must differ from the engine's (`bark` turned black, `rind` works).
- Loose things in the air (seeds, bubbles, leaves) must vanish before they reach the words or pass behind them; letters of the same colour as the sun or its rays need the sun lower.
- Words at 85 % of the width touch the edge when the camera drifts: look at the last frame of every phrase too.
- Long closed eyes look like blank screens: use the happy eyes (`face(joy=True)` in `bugs.py` of the "Love Me Not" film).
- Two figures that hug or whisper: turn both about 35 degrees to the camera and put a lamp in front, otherwise only the backs of their heads are seen.
- Loop: everything that carries words (ropes, posts, frames) must stand at the same height in the first and the last picture, also when the two word groups have different rows. Look at the last 7 and the first 7 frames side by side **before** the final render (`peek.py <film> <out.jpg> 1004,1007,1010,0,3,6`): in Lanternvale the lamp posts hopped by 100 px, found only in the finished film.
