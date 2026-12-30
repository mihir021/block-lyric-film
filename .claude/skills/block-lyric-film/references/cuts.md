# Changes of place that nobody feels as cuts

**First choice is a door, last choice is a wall.** A picture that is only one wall for a moment is an empty picture. In a good change the next place is visible *before* this one is gone, and one thing leads the eye across.

## Three laws
1. **See it before you are there.** The next place (its colour, better its first word) is in the picture at least .3 s before the change.
2. **Something is carried across:** the person, a colour, a shape, a word, the direction of flight. Name it in `plan.json` (`carry`).
3. **The speed goes on.** Same direction and speed 5 frames before and 5 after. Never stop, turn round, start again. If a gap between two words and a beat fall together (`timing.py` lists them), change there. If not: the gap is more important than the beat, a half beat is fine; `one-world` and `gate` may also run under a word.

## Recipes
| Name | What is seen | How it is built |
| --- | --- | --- |
| `one-world` | no change at all: both places stand in one world, one behind the other, camera flies on | one scene file; `Moods.to()` changes sky and haze while you fly; hide the old land when it is behind the lens |
| `gate` | arch, door, window, tunnel mouth, ring; the next land is seen in it | same file: land 2 stands behind the gate. Wall round the gate hides where land 2 begins. The gate frame passes the lens within 3 to 5 frames |
| `picture` | painting, book page, screen, poster, stamp, snow globe is really a place | build the place behind the frame at full size, or small and scale the camera path; a surface with a slight ripple until 5 frames before |
| `eye` | into a pupil or reflection, out of something with the same colour | dark round shape grows to the full picture for at most 3 frames; next scene starts inside a shape of the same colour that opens |
| `sweep` | something runs across the lens (water, leaves, flock, train, cape) and behind its edge is the new place | two scenes; edge runs diagonally over 6 to 10 frames; at each frame part old, part new. In one file: `keyed(... hide)` behind the edge |
| `recolour` | the place itself changes block by block in a wave: city becomes sea, summer becomes snow | `vox.wave`, `vox.grow`, or tint by distance from a point; the word stays where it is |
| `waterline` | a level rises or sinks over the picture, below and above are two worlds | water plane with keyed height, two sets, hide by height |
| `dark-lamp` | all lamps go out one by one, black for at most 4 frames, one small light on a face: we are elsewhere | keyed lamps; only once a film; the light must come on a beat |
| `page` | the world is folded, turned, stacked, a pop-up book, stage flats turning | parent the set to an empty and turn it |
| `scale` | (the one case where we fly backwards; or inwards: a thing grows until it is a world) we pull back and all of it was small: on a table, in a hand, on somebody's hat | world in a second, larger set; the hand that holds it acts |
| `match` | same shape and place in the picture, other thing: moon and plate, wheel and flower | both scenes: same screen position, size, brightness; check with a two-picture sheet |
| `rooms` | the hero walks on, walls pass the lens quickly, every room is another world | one file: boxes in a row, `way(t)` quick through the walls and slow in the rooms, camera keeps hero and distance |
| `mirror` | the reflection is another person or place; he jumps, the lens rolls half round and goes through | above and below in one file, the lower one turned by 180 degrees; next scene unrolls the same way |
| `wall` | the wall of blocks of `joints.py` | only if nothing else works, at most one in four, and never two in a row |
| `hard` | an honest cut on a hard beat | list it in `film.json` `hard_cuts`; at most one or two in a film |

Not the same recipe three times in a row. For most films: 60 % `one-world` and `gate`, the rest surprises.

## Two places, two files: how the seam gets smooth
- `film.json` `"seams": [["a", "b", middle frame, half width]]` mixes both scenes for a few frames (half width 1 or 2). That hides grain and light, not a wrong place. Both files must show the same thing at the same position: put the shared part (gate frame, arch, ring) into one function that both files call with the same numbers, and give both cameras the same keys for 6 frames before and after.
- Easiest of all: put both places into one file. A film of 30 s in 4 or 5 files is easier to make smooth than one in 10.
- Same exposure everywhere (.2), sky and haze colours equal at the seam.

## Test, in this order
1. `flow.py`: is there a hole in the speed at the seam? (2 s, no render)
2. Seven frames of both sides, one sheet, before the scenes are finished: `peek.py`.
3. `gate.py`: `cuts.jpg` has 8 pictures round every change. For each one say aloud what the eye follows. If you cannot, repair it.
4. Quarter speed, whole film, once.
