"""The people of the film before any scene is built: look.sh cast c01 0,1,2,3,4,5,6 540 4 480
0 both, 1 and 2 faces near (the picture of the user's wish), 3 feelings of the first one, 4 of the second one, 5 from behind, 6 running. Soft light, blurred meadow."""
import math

import folk as K
import look
import mats
import stage as S
import vox

F0, F1 = 0, 6


def build():
    look.use()
    p = look.paints("cast")
    mats.sky("#7FA6D8", "#B9D2EA", "#FBE9D2", (-.6, -.5, .5), disc="#FFF0CC", disc_size=.05, disc_power=3, strength=.8)
    mats.env_set("FogDensity", .012)
    mats.sun_lamp((-.6, -.7, .8), "#FFF0DC", 2.6)
    w = vox.World(110, 72, 12, (-55, -14, -2))
    w.fill((-55, -14, -2), (55, 58, 0), "turf")
    for y0 in (8, 48):                                                                               # steps, bushes and trees far behind, only soft colour
        for i in range(60):
            x, y = -54 + (i * 37) % 106, y0 + (i * 13) % 8
            w.fill((x, y, 0), (x + 2, y + 2, 1 + i % 4), ("turf", "blossom", "pine", "pine")[i % 4])
    vox.add("land", vox.to_mesh("land", *w.terrain_arrays()), p["soft"])
    f = K.face
    A, M = K.arm, K.merge
    cast = {
        "n0": (K.nilo, (-.75, 0), 12, lambda t: M(K.stand(t), f("smile", look=(.5, 0)))), "s0": (K.suri, (.75, 0), -14, lambda t: M(K.stand(t, .4), A("R", 30, 12, 20), f("smile", look=(-.5, .1)))),
        "n1": (K.nilo, (20, 0), 48, lambda t: M(K.stand(t), A("L", 88, -6, 4), {"head": (6, -7, 4)}, f("smile", .95, look=(.3, .2)), K.flow(t, 30, 6))),
        "s1": (K.suri, (40, 0), -32, lambda t: M(K.stand(t), A("R", 100, 0, 30), {"head": (4, 6, -4)}, f("flat", 1.0, .2, 8, look=(-.3, .3)), K.flow(t, 30))),
        "r1": (K.nilo, (0, 38), 62, lambda t: M(K.walk(.25, .5, 1.3), {"body": (10, 0, 0)}, f("open", 1.05, .3))), "r2": (K.suri, (1.9, 38.9), 62, lambda t: M(K.walk(.75, .5, 1.3), {"body": (10, 0, 0)}, f("beam", joy=True)))}
    moods = (f("beam", 1.05, .3), f("down", .92, .1, 13, look=(.3, -.6)), f("gasp", 1.14, .6), f("wry", .9, -.3, -9, look=(-.8, 0)), f("smile", joy=True), f("flat", shut=1))
    for k, who in enumerate((K.nilo, K.suri)):
        for i, q in enumerate(moods):
            cast[f"m{k}{i}"] = (who, (-20 - 20 * k + 1.15 * (i % 3), -1.2 * (i // 3)), 14 - 14 * (i % 3), lambda t, q=q, i=i: M(K.stand(t, i * .2), {"head": ((8 if i == 1 else 0), 0, 0)}, q))
    for n, (who, (x, y), yaw, fn) in cast.items():
        low = -.0 if not n.startswith("m") or int(n[2]) < 3 else -.95                                  # the front row stands lower
        d = who(p, (x, y, low), yaw, name=n)
        d.act(F0, F1, lambda t, d=d, fn=fn: M({"root": {"loc": d.at, "yaw": d.yaw}}, fn(t)))
    b1 = K.nilo(p, (-20, 38, 0), 158, name="b1")
    b1.act(F0, F1, lambda t: M({"root": {"loc": b1.at, "yaw": 158}}, K.stand(t), K.flow(t, 24)))
    b2 = K.suri(p, (-18.4, 38, 0), 200, name="b2")
    b2.act(F0, F1, lambda t: M({"root": {"loc": b2.at, "yaw": 200}}, K.stand(t), K.flow(t, 24)))
    c = S.Fly(fov=30, soft=0)
    for i, (at, to, fov) in enumerate((((.1, -7.6, 1.5), (0, 0, 1.12), 36), ((19.7, -4.3, 1.7), (19.72, 0, 1.36), 34), ((40.7, -3.7, 1.75), (40.0, 0, 1.5), 32), ((-18.85, -8.2, 1.7), (-18.85, 0, .75), 42), ((-38.85, -8.2, 1.7), (-38.85, 0, .75), 42), ((-19.2, 30.4, 1.9), (-19.2, 38, 1.1), 34), ((1.0, 30.4, 1.2), (1.0, 38, 1.1), 40))):
        c.key(i / 30, at, look=to, fov=fov)
    c.bake(f0=F0, f1=F1)
    return {"raytrace": True, "bloom": .3, "exposure": .1, "shutter": 0}
