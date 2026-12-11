"""Interaction highlight screenshots (real window): each object with the highlight ON and OFF, in
moonlight, firelight and flashlight, plus the Q hint pulse. Saves docs/highlight/*.png and a sheet.

    py tools/highlight_shot.py [out_dir]
"""
import math
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("FORGOTTEN_NO_DRIVE", "1")
os.environ.setdefault("FORGOTTEN_SAVE_DIR", tempfile.mkdtemp(prefix="forgotten_hlshot_"))
import OpenGL  # noqa: E402
OpenGL.ERROR_CHECKING = False
import campfire_shot as CS  # noqa: E402
from tent_shot import _fresh  # noqa: E402

LIGHTS = {"moon": dict(dusk=0.0, fire=0.0, flash=False),
          "fire": dict(dusk=0.0, fire=1.2, flash=False),
          "flash": dict(dusk=0.0, fire=0.0, flash=True)}


def setup(g, obj, light):
    """Story state + where to stand and what to look at for one object."""
    from game.campfire import layout as L
    ep = _fresh(g, "talk", 0.0)
    lv = ep.world.level
    fx, fz = L.FIRE
    li = LIGHTS[light]
    ep.light = "flash" if li["flash"] else "off"
    ep.fire_size = ep.fire_target = li["fire"]
    ep.fire_lit = li["fire"] > 0.0
    if obj == "branch":
        sticks = list(L.STICKS)
        i = min(range(len(sticks)), key=lambda k: math.hypot(sticks[k][0] - fx, sticks[k][1] - fz))
        if light == "fire":                      # probe only: one branch laid 2.4 m from the burning fire
            sticks[i] = (fx + 2.4, fz - 0.6)
        ep.sticks = sticks
        ep.add(f"stick{i}", (sticks[i][0], ep.world.ground_y(*sticks[i]) + 0.05, sticks[i][1]))
        sx, sz = sticks[i]
        d = (fx - sx, fz - sz) if light == "fire" else (0.0, 1.0)
        n = math.hypot(*d) or 1.0
        stand = (sx + d[0] / n * 1.3 + 0.3, sz + d[1] / n * 1.3)
        return ep, stand, (sx, ep.world.ground_y(sx, sz) + 0.05, sz)
    if obj == "door":
        ep.add("door", lv.spots["cabin_door"])
        x, y, z = lv.spots["cabin_door"]
        if light == "fire":                      # no campfire reaches the cabin: the porch lantern's warm light
            ep.fire_size = ep.fire_target = 0.0
        return ep, (x - 0.4, z + 1.4), (x, y, z - 0.6)
    if obj == "register":
        ep.add("register", lv.spots["register"])
        x, y, z = lv.spots["register"]
        return ep, (x + 0.3, z - 1.25), (x, y, z)
    if obj == "seat":
        ep.add("seat", (L.SEAT_N[0], lv.camp_y + 0.35, L.SEAT_N[1]))
        x, z, _ = L.SEAT_N
        return ep, (x + 1.6, z + 1.2), (x, ep.world.ground_y(x, z) + 0.25, z)
    if obj == "firepit":
        ep.add("fire", lv.spots["fire"])
        x, y, z = lv.spots["fire"]
        return ep, (x + 1.0, z + 1.9), (x, y - 0.2, z)
    raise ValueError(obj)


def shoot(g, out, name, obj, light, on, frames=50):
    g.settings["highlight"] = "subtle" if on else "off"
    ep, (x, z), look = setup(g, obj, light)
    p = ep.player
    for _ in range(frames):
        p.place(x, z)
        p.face(look[0], look[2], look[1])
        CS.frame(g, 1)
    focus = ep.focus.id if ep.focus is not None else None
    path = os.path.join(out, f"{name}.png")
    CS.grab(g, path)
    print("saved", path, "focus:", focus, flush=True)
    return path


def pulse_shot(g, out, on):
    from game.campfire import layout as L
    g.settings["highlight"] = "subtle" if on else "off"
    ep = _fresh(g, "talk", 0.0)
    ep.sticks = list(L.STICKS)
    ep.obj = "branches"
    for k, (a, b) in enumerate(ep.sticks):
        ep.add(f"stick{k}", (a, ep.world.ground_y(a, b) + 0.05, b))
    ep.fire_size = ep.fire_target = 0.0
    fx, fz = L.FIRE
    sx, sz = ep.sticks[2]                        # look toward one branch from 8 m, through the trees
    d = math.hypot(sx - fx, sz - fz)
    x, z = sx + (fx - sx) / d * 8.0, sz + (fz - sz) / d * 8.0
    p = ep.player
    for f in range(70):
        p.place(x, z)
        p.face(sx, sz, ep.world.ground_y(sx, sz) + 0.3)
        if f == 10:
            ep.highlight.pulse()
        CS.frame(g, 1)
    path = os.path.join(out, f"pulse_{'on' if on else 'off'}.png")
    CS.grab(g, path)
    print("saved", path, flush=True)
    return path


def main(out):
    os.makedirs(out, exist_ok=True)
    g = CS.make_game((1280, 720))
    g.settings["quality"] = "high"
    g.start_campfire(1)
    pairs = []
    for obj in ("branch", "door", "register"):
        for light in LIGHTS:
            a = shoot(g, out, f"{obj}_{light}_off", obj, light, False)
            b = shoot(g, out, f"{obj}_{light}_on", obj, light, True)
            pairs.append((a, b))
    for obj in ("seat", "firepit"):
        a = shoot(g, out, f"{obj}_fire_off", obj, "fire", False)
        b = shoot(g, out, f"{obj}_fire_on", obj, "fire", True)
        pairs.append((a, b))
    pairs.append((pulse_shot(g, out, False), pulse_shot(g, out, True)))
    g.shutdown()
    from PIL import Image
    W, H = 480, 270
    sheet = Image.new("RGB", (W * 2, H * len(pairs)))
    for r, (a, b) in enumerate(pairs):
        sheet.paste(Image.open(a).convert("RGB").resize((W, H)), (0, r * H))
        sheet.paste(Image.open(b).convert("RGB").resize((W, H)), (W, r * H))
    sheet.save(os.path.join(out, "sheet_off_on.png"))
    print("sheet", os.path.join(out, "sheet_off_on.png"))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "docs", "highlight"))
