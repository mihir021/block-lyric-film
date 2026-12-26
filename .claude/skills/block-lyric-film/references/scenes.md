# From the song to scenes people do not leave

## 1. Feel it (before any idea)
Hear the part three times: once only the voice, once only the beat, once with eyes on the clock. (An AI cannot hear: `timing.py` prints the loudness second by second and where words leave gaps; that is the course of the music. Without a song, guess it from the words and say so.) Write per line, in your own words and with line numbers only:
**who says it to whom · what they want · what they hide · where the music gets bigger or smaller · the one word that carries it.**
Then one sentence for the whole film: *Somebody wants ..., but ..., until ...* That is the story. A film without it is a row of nice places, and the user has refused those ("this does not match the lyrics").

## 2. Line → act → place (in this order)
1. **Act:** what would somebody *do* who feels this? One strong verb: catches, hides, pulls, drops, climbs, waits with two cups.
2. **Place:** where is that act the largest, funniest, saddest? The place is chosen for the act, never the other way round.
3. **Twist:** what can only a block world do with it?
Make three ideas per line and throw away the first one (everybody has it). Test with words hidden: can somebody guess the line? If the picture only shows the noun of the line, it is an illustration, not a scene.

## 3. Places that hold people
A good place has: a strong silhouette in one second, depth (near, middle, far), one source of light you can point at, one thing that is alive, one thing that is impossible, and a colour the scene before did not have.
**Never use one twice (`used.md` lists what is gone); invent from these seeds and combine two:**
- Scale: town inside a lantern · harbour in a bathtub · village on the brim of a hat · library whose books are houses · piano as a street, keys are doorsteps · forest on the back of a sleeping animal
- Gravity: street that bends up into the sky · waterfall that falls up · stairs on the underside · lake standing upright like a mirror · two cities, head to head, one rains on the other
- Time: market where every stall is another season · a year in one corridor · a clock tower whose gears are gardens · a train that lays its rails from memories, wagon by wagon
- Weather as a thing: storm in a jar · snow made of torn letters (blank) · fog that is wool and gets knitted · lightning kept as a pet · night pulled over the town like a blanket
- Work of dreams: moon workshop where moons are repaired · factory of sunrises · lost-and-found for hearts · bakery that bakes doors · post office under water · observatory that looks inward
- Between two people: bridge that only grows when both walk · two windows with one lamp on a string · seesaw as large as a valley · house cut in the middle · rowing boat on a sea of lamps
- Danger: floor that vanishes behind you · closing doors · tide of blocks · tower that builds itself faster than one can climb down
**Block mechanics that delight:** pistons that open a street, falling sand that uncovers a word, rails, minecart jumps, lamps running along a line, crops growing on a beat, water spreading on steps, ice cracking, slime bouncing, block-by-block building under the feet. Beats: `mech.py`.

## 4. People
**The look of the people is fixed (user, 2026-12-26: "I need the character like shown in the 2nd screenshot"):** the player build in a *soft* style.
- Thick hair in layers that stands out from the head, uneven tips, four calm shades from light (top) to dark (tips).
- Eyes tall and quiet: about 1 pixel wide and 3 high, dark above, warm below, one small spark, no white around them. A tiny mouth, soft skin almost without pixel noise, a breath of pink on the cheeks.
- Slim arms, muted clothes in two or three tones with ONE thin trim line, and **one long cloth or lock that flows** (scarf, ribbon, coat tail, hair) in the hero's own colour. `folk.flow(t, wind, wave)` moves it: standing 18, running 34, falling 125.
- Turned a little, head tilted, whole body in the pose, face near and lit from the front, soft far background.
- Refused: big white goggle eyes, thick glasses, wide cartoon mouths, loud pixel noise, stiff frontal poses (the people of "Self Aware").
- Everybody is new for every film: other hair, clothes, colours, names. Never the boy with the red scarf of the reference himself.
Kit: `blender/folk.py` (`nilo`, `suri` as examples; `_mop` hair, `_chain` cloth, `_person` body). Test board: `look.sh cast c01 0,1,2,3,4,5,6 540 4 460`: portrait beside the reference picture first (described in `analysis/block-lyric-ref2/BREAKDOWN.md`; a picture from the user is better), then the rest.

1 or 2 heroes, perhaps one small companion. One hero carries **one colour** nothing else has. In every scene somebody wants something and does it. When the feeling changes, the face fills a third of the picture. Acting: eyes, head, body; anticipation, strong pose .3 s, next.

## 5. The curve of the film
| Part | Job |
| --- | --- |
| 0-3 s | the best picture and movement of all (`opening.md`) |
| to 1/3 | who are they, what do they want; new place every 3 to 4 s |
| middle | turn: it goes wrong or becomes huge; the quietest picture just before the drop |
| drop | widest, brightest, fastest place; the moment people send to a friend |
| last line | answers the question of the opening |
| end | name in the material of the words, then rest, or loop into the first picture |
A new idea at least every 1.5 s, contrast at every change: dark / bright, narrow / wide, warm / cold, still / fast.

Write it into `plan.json` (shape: `starter/plan.json`), run `plan.py`, let `lyric-match-judge` guess blind. Only then build.

## 6. What can be built (so that the plan is not a dream)
- One picture idea = one act + one place + one thing for the words. Not two acts at once. A new *place* at most every 2.5 to 3 s, inside it new ideas every 1 to 1.5 s.
- A scene: 120k quads, 12 real lamps (baked lamps are free), 6 crowds of more than 1000 pieces. One builder makes about 6 to 8 s of film.
- Easy: falls, flights, gates, trains, boats, stairs, towers that build themselves, crowds of the same thing, snow, leaves, lanterns, water surface, ice, lights switching on. Costly: hands that hold small things, hugs, water that flows round things, cloth other than the scarf, crowds that act differently, more than 12 x change of scale in one shot.
- Files: about one for every 6 s (16 s = 3, 30 s = 5).
- After the last word about 3 s are needed for the name and the end. If the film is shorter, tell the director.
