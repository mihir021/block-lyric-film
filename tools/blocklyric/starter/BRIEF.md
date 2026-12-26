# Build brief for the scenes of <FILM>
*The director fills in every <...>; helpers read all of it before they write.*

## 0. What this is
A vertical 9:16 film (1080x1920, real 60 pictures a second, <BPM> BPM, <LENGTH> s): one fast flight through <WORLD>, our own block world, over the user's own song. Every sung word is a thing in the world exactly when it is sung. Two things decide: it is unmistakably a BLOCK WORLD, and the pictures ACT OUT the line, so that a viewer without sound understands what these people feel.
**The story:** <somebody wants ..., but ..., until ...>
**People:** <name, look, want>. The colour only the hero has: <colour>. Tone: <...>.
Project folder P = projects/<FILM>. Plan: P/STORYBOARD.md and P/plan.json. Engine: tools/blocklyric (read it, never change it).

## 1. Hard rules
- Own only the files named in your task (P/blender/place_X.py). Never edit another file, no git, never delete what you did not make. Others work at the same time.
- Read P/lyrics/lyrics.txt to feel the line, but NEVER write song words: not in code, comments, file names, notes or your answer. line.word numbers only. Words come into the picture through letters.Phrase(...). No web search.
- Everything our own: no texture, creature, tool or building of any game, no famous figure, nobody like a real singer, no brand.
- ONE Blender at a time: only through the scripts below (they queue; use a timeout of 600000 ms). Normally 6 to 12 small pictures in one go. Never `film.py render`.
- 60 pictures a second: every movement is a smooth function of t (seconds, half frames included). Never int(t*30), no random without a seed, no jump by one key, turns past 360 grow on.
- Start every command with: cd "<REPO>" && export BLOCKLYRIC_PROJECT=<FILM>

## 2. Tools
- `tools/blocklyric/look.sh <scene> <new name> <frames 10,20,30> [size 360] [columns] [tile width] [log lines]` -> P/build/test/<new name>.jpg, open it with your picture reader. A NEW name every time, starting with your scene letter. Size 270 = what a phone shows.
- `tools/blocklyric/check.sh <scene>` -> for every word: when sung, seconds readable, height, speed; "CHECK" = repair.
- `tools/blocklyric/shot.sh <scene> --range <a:b> --halves` -> things that jump at half frames.
- `.venv/bin/python -I tools/blocklyric/flow.py` -> where the picture stands still.
- A scene X is P/blender/place_X.py with F0, F1 (first and last frame in 30ths, 2 frames of margin) and build() returning {"raytrace": True, "bloom": .4, "bloom_size": .5, "threshold": 1.2, "exposure": .2}. Exposure .2 everywhere. Budget: 120k quads, 12 real lamps, 6 crowds of more than 1000 pieces, about 2.5 s a picture.

## 3. Read before you write
P/blender: folk.py (people, poses), look.py (surfaces), letters.py (words), town.py (buildings), sample_a.py or tools/blocklyric/starter/blender/place_a.py (pattern: a fall, a landing, a flight through four gates in one world). Skill files: .claude/skills/block-lyric-film/references/ camera-60fps.md, words.md, cuts.md.

Short API:
- S.Fly(fov=55, soft=.05, tight=True).key(t, (x,y,z), yaw=0, pitch=.., fov=.., dist=..) or .key(t, pos, look=(x,y,z)); .arc(t0, t1, pivot, a0, a1, lead=, tail=); .bake("cam", F0, F1, clip=(.05, 900)); .at(t) -> x y z yaw pitch roll fov dist; .axes(row); .project(t, pts) -> px py depth (1080x1920). yaw 0 looks along +y, pitch up positive. Seconds, not frames.
- Picture size at distance d: height = 2 d tan(fov/2), width = 9/16 of that (fov 55: height 1.041 d, width .586 d).
- S.Crowd(name, mesh, n, pose(t)->{"at" (n,3), "size" (n,) or (n,3), "axes" (n,3,3), "power" (n,)}, material, tint=(n,3), span=(t0,t1), shadow=). Materials with power: p["power"] or S.matter(name, power=True, noise=.02).
- S.ease(t,a,b), S.pop(x, over), S.out(x), S.pulse(t) (1 on every beat), S.BEAT (seconds of a beat), S.BEAT0 (first downbeat), S.turn_axes(angle, axis). Beats are at S.BEAT0 + n x S.BEAT.
- letters.Phrase(line, a, b, rows=(3,2,2), width=8.0, most=cell limit, gap=, lead=.13, grow=.20, early={word: seconds}, tall=1.3, ws=[own words]); P.place((x,y,z)) = middle of the block, P.high = its height; P.c (n,3), P.size, P.who (index of the word), P.birth, P.f, P.row, P.col; P.crowd(name, letters.model("jar"), material, out=t, move=fn, light=(base, flash), tint=); or your own S.Crowd + P.check(name, out=t). Hand-made crowds must stretch the cells: size [s, s, s * P.tall]. Models: jar ember bloom horn tile stone chalk bulb plank prop stencil spot (letters.KIND), one per scene, or your own from T.boxes(lo, hi, "flat", colours, light), cell = 1 x 1, front towards -y.
- T.Set(): .put([(x0,x1,y0,y1,z0,z1,"stuff"[,light]), ...], at, yaw, scale, tint), .add(arrays, finish), .many(lo, hi, stuff, tint=), .lamp(at, colour, power, size) (baked light), .build(name, p, ambient) -> .objects (dict of objects).
- T.thing(name, arrays, material, at, ambient=), T.empty(name, at, parent), T.keyed(object, f0, f1, fn(t)->{"loc","rot" degrees,"scale","hide","lit"}), T.visible(objects, f0, f1), T.rods(a, b, w, colour), T.hang(a, b, sag, n), T.boxes, T.join, T.turned, T.yawed, T.both (mirror), T.dial / T.can (round things), T.blink(t, every, late).
- town.Town(sx, sy, sz, origin, seed): .w.fill((x0,y0,z0), (x1,y1,z1), "block" or None), .pane, .door, .lantern, .post, .garland, .tree, .house, .crate, .barrel, .fence, .lamp(x,y,z,power,reach,colour), .build(name, p, ambient) -> .land and .s.objects. To move a built thing: root = T.empty(...); for o in [t.land, *t.s.objects.values()]: o.parent = root; then T.keyed(root, ...).
- Blocks: turf loam crag crag_moss timber timber_dk logs thatch tileroof pine blossom amberleaf frost cobbleway litpane greypane greywall greystone greyturf furnace furnace_lit sootbrick glacier quay velvet canvas rawboard stageboard moonrock paperwall trail. Own ones: B.add_tile(name, rgb16[, light16][, sides=]) after look.use(), before look.paints().
- Own surfaces: look.use(petrol=("cloth", "#1F5E66", "soft", 0.0), ...): name = (pattern "flat"|"cloth"|"knit"|"fur"|tile, colour, finish "soft|glaze|wet|metal|foil|light", light). Names must differ from those in look.STUFF.
- People: K.nilo(p, at, yaw, name=), K.suri(...) are the examples of the starter; this film's people: <K.name, K.name>. Every pose needs K.flow(t, wind, wave) (stand 18, run 34, fall 125; K.stand and K.walk have it inside). d.act(F0, F1, pose(t)). Poses are dicts, add with K.merge(...), mix with K.blend(a, b, w): K.stand(t), K.walk(t, step), K.arm("L"|"R", forward, out, bend) (degrees), K.face(mouth, eyes, brow, slant, look, shut, joy) (see folk.py), K.track, K.shake, K.limbs, K.body, K.peep_eye(look, shut, wide), K.hop. "head": (nod x, tilt y, turn z), "body": (lean x, side y, twist z), {"root": {"loc": (x,y,z), "yaw": deg, "scale": s}}. Front of a figure = -y at yaw 0 (looks at a camera that stands at smaller y), +x at yaw 90, -x at yaw -90; own left hand on +x. d.reach("L"|"R", world point, pose, bend=) gives arm angles so that the hand reaches a point; d.spot(part, local, pose). A figure is 2.0 blocks high at scale 1, its head .5 block (.57 with hair); shoulders at pixel (+-6, 0, 22), elbows z 18, hands z 12, neck z 24, face plane y -4, eyes z 27..29, mouth z 25..26. Arms are straight: whole-arm gestures, elbow bend at most about 40 degrees. K.still(who, pose, tint=, light=) = one mesh of a figure for crowds.
- mood.Moods(dict(mood.DAY, zenith=, middle=, horizon=, dir=, size=0, stars=, strength=, key=((dir), colour, power), rim=(...), fog=(colour, colour, density))).to(t, dict, over).bake(). mats.env_set("GlowGain", 1.1[, frame]) = strength of baked lamp light, mats.env_set("FogStart", 24.0).
- mats.falling(name, lo, hi, n, size=, velocity=, color=, light=, sway=, path=camera.path(F0, F1), t1=): snow, rain, sparks.

## 4. Changes of place
Film changes of this project (the director fixes the numbers, both sides use the same ones):
| At s | Recipe (cuts.md) | What is carried | Camera there: position, direction, speed |
| --- | --- | --- | --- |
| <...> | <gate> | <the hero> | <x y z, yaw, pitch, blocks a second> |
The next place is seen before this one is gone; same direction and speed for 5 frames on both sides; no empty picture, no wall of blocks unless the table says so. No jump inside a scene.

## 5. Lessons that cost time before
- Night and indoor faces need a real lamp in front of them: S.lamp("faces", (x, in front, a bit higher), "#FFD9A6", 100-260, .5, reach=10) with .data.specular_factor = 0. Skin not black and not burnt out (check every skin colour).
- Words: 6-12 % of the picture high, 1 to 3 at a time, at most 85 % wide at the NEAREST camera point, at least 45 px from the sides, never in the brightness of what is behind them. People and words must not cover each other; nothing important in the lowest 12 %.
- The camera flies forward; words lie on its line of flight. In front of a face it pushes in slowly. A word needs about .3 s after it is complete before a fast move.
- People must be large enough to read a smile on a phone: head at least about 7 % of the picture high when the face matters (scale the figures up, 1.5-2.2 is normal, or go nearer), turned 0-55 degrees to the camera, never in profile nose to nose.
- Hands on a face, hugs, hands that hold something: test with one 1080 px frame, arms easily go through the head.
- Acting is quick and clear: anticipation, one strong pose held at least .3 s, then the next. Every hit on a beat or a word. Eyes lead, then the head, then the body.
- Everything is a function of film time t; any frame can be rendered alone.
- Close camera keys overshoot without tight=True.
- Moving feet: no sliding; hops and steps in time with the beat (half a beat or a beat a step).
- Colours: strong and clean, bright enough for a phone in daylight; each scene has its own palette (see storyboard). No brown mush, no plain black.

## 6. Before you finish
Look at your scene at size 270 as a stranger: Do I read every word at once? Do I understand what they feel without sound? Is it clearly a world of blocks? Does it race, or is it a stage? Is there something funny or touching I would show a friend? Repair what fails; two or three rounds are normal. Then check.sh, --halves, and the first and last 6 frames.
Your answer (short): files, what happens at which second (exact, for the sound), seconds a picture, path of the last sheet, what you would still improve. No song words.
