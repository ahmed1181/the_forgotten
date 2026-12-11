"""Draws top-down floor plans of every level into docs/ (needs Pillow: pip install pillow).

    py tools/floorplan.py              the original house -> docs/floorplan_*.png
    py tools/floorplan.py --episode1   Episode 1 (THE HOUSE-SITTER) -> docs/ep1_floorplan_*.png
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw  # noqa: E402

from game import config as C  # noqa: E402
from game.world import World  # noqa: E402

SCALE = 30
PAD = 30


ITEM_COLORS = {"key": (255, 220, 0), "part": (80, 220, 255), "pistol": (255, 140, 60), "ammo": (255, 170, 90),
               "medkit": (255, 90, 90), "note": (235, 235, 235)}


def draw_level(world, level, path):
    x0, z0, x1, z1 = -1.0, -1.0, 31.0, (28.5 if level == 0 else 18.5)
    w, h = int((x1 - x0) * SCALE) + 2 * PAD, int((z1 - z0) * SCALE) + 2 * PAD
    img = Image.new("RGB", (w, h), (18, 18, 22))
    d = ImageDraw.Draw(img)
    px = lambda x: PAD + (x - x0) * SCALE
    pz = lambda z: PAD + (z - z0) * SCALE
    for r in world.room_list:
        if r.level != level:
            continue
        a, b, c, e = r.rect
        d.rectangle([px(a), pz(b), px(c), pz(e)], fill=(42, 42, 50), outline=(90, 90, 100))
        d.text((px(a) + 6, pz(b) + 4), r.name, fill=(220, 220, 180))
    for st in world.stairs:
        if level in (st.lower, st.upper):
            a, b, c, e = st.rect
            d.rectangle([px(a), pz(b), px(c), pz(e)], fill=(110, 80, 40), outline=(200, 150, 80))
            d.text((px(a) + 3, pz(b) + 3), "UP" if level == st.lower else "DOWN", fill=(255, 230, 160))
    mn, mx = world.cmin3[level], world.cmax3[level]
    for i in range(len(mn)):
        if mx[i][0] > 1000 or mx[i][2] > z1 or mn[i][2] < -2 or mn[i][0] < -2 or mx[i][0] > 32:
            continue
        d.rectangle([px(mn[i][0]), pz(mn[i][2]), px(mx[i][0]), pz(mx[i][2])], fill=(150, 120, 90))
    for dr in world.doors:
        if dr.level == level:
            hw = dr.width / 2
            if dr.axis == "x":
                box = [px(dr.x - hw), pz(dr.z) - 4, px(dr.x + hw), pz(dr.z) + 4]
            else:
                box = [px(dr.x) - 4, pz(dr.z - hw), px(dr.x) + 4, pz(dr.z + hw)]
            col = (80, 200, 120) if dr.kind == "arch" else ((220, 70, 70) if dr.locked_by else (80, 160, 230))
            d.rectangle(box, fill=col)
    if level == 0 and world.car is not None:
        car = world.car
        (ax, _, az), (bx, _, bz) = car.aabb
        d.rectangle([px(ax), pz(az), px(bx), pz(bz)], outline=(110, 140, 255), width=3)
        d.text((px(ax) + 4, pz(az) + 4), "YOUR CAR", fill=(170, 190, 255))
    for it in world.items:
        if (world.rooms[it.room].level if it.room in world.rooms else 0) == level:
            col = ITEM_COLORS.get(it.kind, (255, 220, 0))
            d.ellipse([px(it.pos[0]) - 6, pz(it.pos[2]) - 6, px(it.pos[0]) + 6, pz(it.pos[2]) + 6], fill=col)
            d.text((px(it.pos[0]) + 8, pz(it.pos[2]) - 6), it.name, fill=col)
    for ls in world.lights:
        lvl = world.rooms[ls.room].level if ls.room in world.rooms else 0
        if lvl == level:
            d.ellipse([px(ls.pos[0]) - 3, pz(ls.pos[2]) - 3, px(ls.pos[0]) + 3, pz(ls.pos[2]) + 3], fill=(255, 140, 40))
    if level == 0:
        sx, sz = world.player_start
        d.ellipse([px(sx) - 7, pz(sz) - 7, px(sx) + 7, pz(sz) + 7], outline=(80, 255, 80), width=3)
    names = {-1: "CELLAR (level -1)", 0: "GROUND FLOOR (level 0)", 1: "UPPER FLOOR (level 1)", 2: "ATTIC (level 2)"}
    d.text((PAD, 8), names[level] + "   doors: blue / red=locked / green=arch   items: yellow=key cyan=car part "
           "orange=gun+ammo red=first aid white=note", fill=(255, 255, 255))
    img.save(path)


if __name__ == "__main__":
    prefix = ""
    if "--episode1" in sys.argv:
        from game.episodes import house_sitter_layout
        world, prefix = World(house_sitter_layout), "ep1_"
    else:
        world = World()
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
    os.makedirs(out, exist_ok=True)
    for lvl, name in ((2, "floorplan_attic.png"), (1, "floorplan_upper.png"), (0, "floorplan_ground.png"),
                      (-1, "floorplan_cellar.png")):
        if any(r.level == lvl for r in world.room_list):
            draw_level(world, lvl, os.path.join(out, prefix + name))
    print("wrote floor plans to", out)
