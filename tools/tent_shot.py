"""Tent views for the asset pass (before/after): run from any copy of the project, e.g.

    py tools/tent_shot.py docs/asset_pass/after
    (copy this file into backup_before_assets/tools/ and run it there for the "before" set)

Views: the camp at dusk, Omar's dome and Tessa's ridge tent at 3 m, the flashlight at night, a friend
reading by lantern (new tents only), lying inside your tent, the zip opening during the scare.
"""
import math
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("FORGOTTEN_NO_DRIVE", "1")
os.environ.setdefault("FORGOTTEN_SAVE_DIR", tempfile.mkdtemp(prefix="forgotten_tentshot_"))
import OpenGL  # noqa: E402
OpenGL.ERROR_CHECKING = False
import campfire_shot as CS  # noqa: E402


def _fresh(g, beat="talk", dusk=0.7):
    return CS.pose(g, "dusk" if dusk > 0.4 else "night", 1.0)


def _look(g, ep, frames, x, z, lx, lz, ly):
    p = ep.player
    for _ in range(frames):
        p.place(x, z)
        p.face(lx, lz, ep.world.ground_y(lx, lz) + ly)
        CS.frame(g, 1)


def main(out, tier="high"):
    os.makedirs(out, exist_ok=True)
    g = CS.make_game((1280, 720))
    g.settings["quality"] = tier
    g.start_campfire(1)
    from game.campfire import layout as L
    fx, fz = L.FIRE
    shots = []

    def save(name):
        path = os.path.join(out, f"tent_{name}.png")
        CS.grab(g, path)
        shots.append(path)
        print("saved", path, flush=True)

    def near(tent, dist, side=0.0):
        x, z, yaw = tent
        a = yaw + side
        return x + math.sin(a) * dist, z + math.cos(a) * dist

    # 1 the camp at dusk: all three tents
    ep = _fresh(g, "talk", 0.75)
    _look(g, ep, 40, fx + 1.5, fz + 7.5, fx, fz - 4.5, 0.4)
    save("1_camp_dusk")
    # 2 Omar's dome from the front-side, 3 m, dusk
    ep = _fresh(g, "talk", 0.6)
    x, z = near(L.TENT_OMAR, 3.4, 0.6)
    _look(g, ep, 40, x, z, L.TENT_OMAR[0], L.TENT_OMAR[1], 0.6)
    save("2_dome_3m")
    # 3 Tessa's ridge tent, 3 m
    ep = _fresh(g, "talk", 0.6)
    x, z = near(L.TENT_TESSA, 3.6, -0.5)
    _look(g, ep, 40, x, z, L.TENT_TESSA[0], L.TENT_TESSA[1], 0.6)
    save("3_ridge_3m")
    # 4 night, flashlight on the dome
    ep = _fresh(g, "talk", 0.0)
    ep.fire_size = ep.fire_target = 0.5
    ep.light = "flash"
    x, z = near(L.TENT_OMAR, 4.0, -0.7)
    _look(g, ep, 40, x, z, L.TENT_OMAR[0], L.TENT_OMAR[1], 0.5)
    save("4_dome_flashlight")
    # 5 bedtime: a friend reading by lantern (only the new tents have a lantern)
    ep = _fresh(g, "talk", 0.05)
    ep.fire_size = ep.fire_target = 0.6
    ep.tent_doors.update(omar=0.0, tessa=0.0)
    ep.tent_lamps.update(omar=1.0, tessa=1.0)
    x, z = near(L.TENT_OMAR, 6.0, 1.1)
    _look(g, ep, 30, x, z, L.TENT_OMAR[0], L.TENT_OMAR[1], 0.6)
    save("5_lantern_night")
    # 6 / 7 inside your tent: lying in the bag, the door a slit, then open
    from game.campfire import story
    for name, door in (("6_inside", 0.15), ("7_zip_opens", 1.0)):
        ep = _fresh(g, "talk", 0.0)
        story.to_bed(ep)
        ep.tent_doors["leah"] = door
        CS.frame(g, 60)
        save(name)
    g.shutdown()
    return shots


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "docs/asset_pass/after", sys.argv[2] if len(sys.argv) > 2 else "high")
