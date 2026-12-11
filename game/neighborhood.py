"""The neighbours: houses along the forest road that you can see (and walk up to) but not enter.

A plot is a dict in the layout's STYLE["neighbors"]:
    dict(x=26.0, w=10.0, d=8.0, setback=9.0, floors=2, wall="clapboard", tint=(0.8, 0.82, 0.78),
         lit=(0, 3), porch=True, seed=3)
x is the house's centre along the road, the house stands on the far (+z) side of the road with its
front door facing the road. `lit` lists which windows glow (index order: front windows left to right,
ground floor first, then the sides) - somebody is home. Built from plain boxes plus a gable roof, so
they cost little to draw.
"""
import random

WINDOW_LIT = (1.05, 0.72, 0.38)
WINDOW_DARK = (0.02, 0.024, 0.035)
FRAME = (0.85, 0.84, 0.8)


def plot_rect(nb, road_z):
    """(x0, z0, x1, z1) of the whole plot: front yard, house and a strip behind it."""
    z_front = road_z + 3.0 + nb.get("setback", 9.0)
    return (nb["x"] - nb.get("w", 10.0) / 2 - 3.0, road_z + 3.0,
            nb["x"] + nb.get("w", 10.0) / 2 + 3.0, z_front + nb.get("d", 8.0) + 3.0)


def build_neighbors(world, yid, plots, road_z):
    from .house import gable
    for nb in plots:
        rng = random.Random(nb.get("seed", 1))
        x, w, d = nb["x"], nb.get("w", 10.0), nb.get("d", 8.0)
        floors = nb.get("floors", 1)
        wall = nb.get("wall", "clapboard")
        tint = nb.get("tint", (0.85, 0.85, 0.82))
        lit = set(nb.get("lit", ()))
        z0 = road_z + 3.0 + nb.get("setback", 9.0)           # front wall (faces the road, -z)
        z1 = z0 + d
        x0, x1 = x - w / 2, x + w / 2
        base = 0.35
        h = base + 2.8 * floors
        # body, foundation, roof
        world._add(yid, wall, (x, (base + h) / 2, (z0 + z1) / 2), (w, h - base, d), tint)
        world._add(yid, "concrete", (x, base / 2, (z0 + z1) / 2), (w + 0.1, base, d + 0.1), (0.6, 0.6, 0.58))
        world._collide(0, (x, h / 2, (z0 + z1) / 2), (w, h, d))
        gable(world, yid, (x0, z0, x1, z1), h, nb.get("rise", 2.2), "x", wall)
        if nb.get("chimney", True):
            cx = x1 - 1.2 if rng.random() < 0.5 else x0 + 1.2
            world._add(yid, "brick", (cx, h + 1.4, (z0 + z1) / 2 + 1.0), (0.7, 2.6, 0.7), (0.7, 0.55, 0.5))

        # front door, porch, porch light
        door_x = x + nb.get("door", -w * 0.18)
        world._add(yid, "darkwood", (door_x, base + 1.05, z0 - 0.04), (1.0, 2.1, 0.1), nb.get("door_tint", (0.5, 0.25, 0.2)))
        world._add(yid, "wood", (door_x, base + 1.05, z0 - 0.02), (1.2, 2.25, 0.06), FRAME)
        world._add(yid, "concrete", (door_x, 0.12, z0 - 1.0), (2.6, 0.24, 2.0), (0.62, 0.62, 0.6))
        world._collide(0, (door_x, 0.12, z0 - 1.0), (2.6, 0.24, 2.0))
        on = nb.get("porch", True)
        world._add(yid, "glow" if on else "metal", (door_x + 0.85, base + 2.2, z0 - 0.1), (0.16, 0.24, 0.12),
                   (1.6, 1.25, 0.8) if on else (0.3, 0.3, 0.3))

        # windows: front (each floor), then the two sides
        spots = []
        n_front = max(2, int(w / 2.6))
        for f in range(floors):
            for i in range(n_front):
                wx = x0 + (i + 0.5) * w / n_front
                if f == 0 and abs(wx - door_x) < 1.1:
                    continue
                spots.append(("z", wx, base + 1.5 + f * 2.8, z0 - 0.05))
        for f in range(floors):
            for sx in (x0 - 0.05, x1 + 0.05):
                spots.append(("x", sx, base + 1.5 + f * 2.8, (z0 + z1) / 2))
        for idx, (axis, wx, wy, wz) in enumerate(spots):
            glow = idx in lit
            if axis == "z":
                world._add(yid, "wood", (wx, wy, wz), (1.3, 1.5, 0.08), FRAME)
                world._add(yid, "glow" if glow else "wall", (wx, wy, wz - 0.03), (1.1, 1.3, 0.06),
                           WINDOW_LIT if glow else WINDOW_DARK)
                world._add(yid, "wood", (wx, wy, wz - 0.07), (0.06, 1.3, 0.03), FRAME)       # mullions
                world._add(yid, "wood", (wx, wy, wz - 0.07), (1.1, 0.06, 0.03), FRAME)
                if glow and rng.random() < 0.6:                                         # half-drawn curtain
                    world._add(yid, "cloth", (wx - 0.32, wy, wz - 0.05), (0.42, 1.28, 0.03), (0.55, 0.35, 0.3))
            else:
                world._add(yid, "wood", (wx, wy, wz), (0.08, 1.5, 1.3), FRAME)
                world._add(yid, "glow" if glow else "wall", (wx + (0.03 if wx > x else -0.03), wy, wz),
                           (0.06, 1.3, 1.1), WINDOW_LIT if glow else WINDOW_DARK)

        # gravel driveway to the road and a mailbox at its end
        gx = x1 - 1.8 if nb.get("drive_right", True) else x0 + 1.8
        world._slab(yid, "gravel", (gx - 1.5, road_z + 3.0, gx + 1.5, z0 + 0.5), -0.06, -0.035)
        world._place_in(yid, 0, 0.0, "mailbox_post", gx - 2.1, road_z + 3.6, 2, {})
        # a car in some driveways (a plain dark box sedan: cheap, and it reads at night)
        if nb.get("car"):
            col = nb["car"]
            cz = z0 - 3.5
            world._add(yid, "metal", (gx, 0.55, cz), (1.8, 0.7, 4.4), col)
            world._add(yid, "metal", (gx, 1.15, cz + 0.2), (1.6, 0.55, 2.3), col)
            world._add(yid, "wall", (gx, 1.17, cz + 0.2), (1.62, 0.4, 2.0), (0.03, 0.035, 0.05))
            for wx in (-0.85, 0.85):
                for wz in (-1.4, 1.4):
                    world._add(yid, "wall", (gx + wx, 0.32, cz + wz), (0.22, 0.64, 0.64), (0.04, 0.04, 0.04))
            world._collide(0, (gx, 0.7, cz), (1.9, 1.4, 4.5))
