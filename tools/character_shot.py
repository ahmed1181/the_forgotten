"""Character quality gate screenshots (real window): one character in the Episode 3 world at three
distances (1.5 m, 5 m, 15 m) and four lights (dusk, firelight, moonlight, flashlight), plus walk / sit.

    py tools/character_shot.py omar docs/characters/omar
"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("FORGOTTEN_NO_DRIVE", "1")
import OpenGL  # noqa: E402
OpenGL.ERROR_CHECKING = False
import campfire_shot as CS  # noqa: E402


def main(name, out):
    os.makedirs(out, exist_ok=True)
    g = CS.make_game((1280, 720))
    g.settings["quality"] = "high"
    g.start_campfire(1)
    from game.campfire import layout as L
    ep = g.campfire
    fx, fz = L.FIRE
    lights = {"dusk": (0.75, False, 1.0), "fire": (0.15, False, 1.2), "moon": (0.0, False, 0.0),
              "flash": (0.0, True, 0.0)}
    for light, (dusk, flash, fire) in lights.items():
        for dist in (1.5, 5.0, 15.0):
            CS.pose(g, "dusk" if dusk > 0.4 else "night", fire, "flash" if flash else "off")
            npc = getattr(ep, name)                    # begin() makes new NPCs
            # him standing on the fire's south side, facing the camera north of him
            x, z = fx + 0.5, fz - 2.6
            npc.place(x, z, 0.0, clip="idle")
            npc.face = None
            p = ep.player
            a = math.radians(55.0)                     # camera to the north-east: the fire lights his side
            p.place(x + math.sin(a) * dist, z + math.cos(a) * dist)
            npc.yaw = math.atan2(p.x - x, p.z - z)
            ep.fire_size = ep.fire_target = fire
            look_y = npc.y + (1.55 if dist < 3 else 1.0)
            for _ in range(40):
                p.face(x, z, look_y)
                CS.frame(g, 1)
            path = os.path.join(out, f"{name}_{light}_{dist:g}m.png")
            CS.grab(g, path)
            print("saved", path, flush=True)
    # walking toward you and sitting
    for pose in (("walk", "sit") if name != "pryce" else ("walk",)):      # Pryce never sits at the fire
        CS.pose(g, "dusk", 1.0)
        p = ep.player
        npc = getattr(ep, name)
        if pose == "walk":
            npc.place(fx - 8.0, fz - 8.0)
            if hasattr(npc, "walk_to"):                    # Pryce
                npc.walk_to([(fx + 8.0, fz - 8.0)])
            else:
                npc.walk([(fx + 8.0, fz - 8.0)])
            p.place(fx, fz - 3.0)
            for _ in range(150):
                p.face(npc.x, npc.z, npc.y + 1.0)
                CS.frame(g, 1)
        else:
            from game.campfire import story
            story.seat_friends(ep)
            p.place(fx + 1.5, fz + 3.2)
            for _ in range(60):
                sx, sz, _ = L.SEAT_W
                p.face(sx, sz, ep.world.ground_y(sx, sz) + 0.8)
                CS.frame(g, 1)
        path = os.path.join(out, f"{name}_{pose}.png")
        CS.grab(g, path)
        print("saved", path, flush=True)
    g.shutdown()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "omar", sys.argv[2] if len(sys.argv) > 2 else "docs/characters/omar")
