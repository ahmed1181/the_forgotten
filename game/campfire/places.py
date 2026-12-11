"""THE LAST CAMPFIRE - the places the story needs beyond the campground itself (pure NumPy, no OpenGL):
the dock and the boathouse, Wren Island, the fire tower, the culvert, the snare clearing, the hollow log,
the low bridge and its creek, the host's shed, pickup and telephone pole, and the cabin's inside.

`build(lv)` gets the level.Level: it adds colliders, walkable platforms, textured models and named spots
to it and returns the prop-shader rows (see level.py for the row format and the kinds).
Asset names that start with "kit:" are built in kitparts.py.
"""
import math

import numpy as np

from . import layout as L
from . import terrain as T

WATER, CONCRETE, RUST, ROPE = 29, 30, 31, 32


def build(lv):
    parts = [dock(lv), boathouse(lv), island(lv), tower(lv), culvert(lv), snare(lv), hollow_log(lv), bridge(lv),
             shed(lv), cabin_inside(lv), camp_gear(lv), signs(lv)]
    return np.concatenate([p for p in parts if len(p)])


def _obox(*a, **k):
    from .level import obox
    return obox(*a, **k)


def wall_box(lv, x0, z0, x1, z1, half=0.14):
    """A straight wall collider between two points (axis-aligned)."""
    lv.boxes.append(((x0 + x1) / 2, (z0 + z1) / 2, abs(x1 - x0) / 2 + half, abs(z1 - z0) / 2 + half, 0.0))


# ------------------------------------------------------------------------------------ dock, boathouse
def dock(lv):
    x0, x1 = L.DOCK
    zc, hw, top = L.DOCK_Z, L.DOCK_HALF, L.DOCK_Y
    rng = np.random.default_rng(3)
    rows = []

    def deck(xa, xb, za, zb):
        n = int((xb - xa) / 0.19)
        for i in range(n):                                # single planks with real gaps (you see water)
            x = xa + (i + 0.5) * (xb - xa) / n
            rows.append(_obox((x, top - 0.03 + rng.uniform(-0.012, 0.008), (za + zb) / 2 + rng.uniform(-0.03, 0.03)),
                              (0.152 + rng.uniform(-0.01, 0.008), 0.05, zb - za), 5, yaw=rng.uniform(-0.012, 0.012)))
    deck(x0, x1 - 4.0, zc - hw, zc + hw)
    deck(x1 - 4.0, x1, zc - 2.6, zc + 2.6)                # the T at the end
    for z in (zc - hw + 0.15, zc + hw - 0.15):            # stringers and posts
        rows.append(_obox(((x0 + x1) / 2, top - 0.15, z), (x1 - x0, 0.16, 0.09), 15))
    for i, x in enumerate(np.arange(x0 + 1.0, x1, 3.2)):
        for z in (zc - hw - 0.08, zc + hw + 0.08):
            bed = min(lv.gy(x, z), 0.0)
            h = top + 0.35 - bed
            rows.append(_post((x, bed, z), h, 0.1))
    for x, z in ((x1 - 0.2, zc - 2.5), (x1 - 0.2, zc + 2.5), (x1 - 3.8, zc - 2.5), (x1 - 3.8, zc + 2.5)):
        rows.append(_post((x, lv.gy(x, z), z), top + 0.5 - lv.gy(x, z), 0.11))
        lv.circles.append((x, z, 0.14))
    # the swimming ladder at the end
    lx = x1 + 0.1
    for z in (zc - 0.3, zc + 0.3):
        rows.append(_obox((lx, top - 0.5, z), (0.05, 2.2, 0.05), 10))
    for y in (-0.9, -0.55, -0.2, 0.15, 0.5):
        rows.append(_obox((lx, y, zc), (0.05, 0.04, 0.6), 10))
    # cleats and a lantern hook
    for x in (-54.0, -47.0, -42.5):
        rows.append(_obox((x, top + 0.05, zc + hw - 0.15), (0.3, 0.05, 0.07), 10))
        rows.append(_obox((x, top + 0.02, zc + hw - 0.15), (0.1, 0.05, 0.05), 10))
    hx, hz = x1 - 0.2, zc + 2.5
    rows.append(_obox((hx, top + 1.2, hz), (0.07, 1.6, 0.07), 15))
    rows.append(_obox((hx - 0.2, top + 1.95, hz), (0.45, 0.05, 0.05), 10))
    lv.models.append(("kit:rope_coil", x1 - 3.2, top, zc - 1.9, 0.4, 1.0))
    lv.models.append(("wooden_bucket_01", x1 - 0.9, top, zc + 1.7, 0.4, 1.0))
    lv.platforms.append(((x0 + x1) / 2, zc, (x1 - x0) / 2, hw, 0.0, top))
    lv.platforms.append((x1 - 2.0, zc, 2.0, 2.6, 0.0, top))
    lv.spots["dock_start"] = (x0 + 2.0, top + 0.2, zc)
    lv.spots["dock_end"] = (x1 - 0.6, top + 0.1, zc)
    lv.spots["fish"] = (x1 - 0.4, top + 0.3, zc - 1.6)
    lv.spots["canoe"] = (L.CANOE_SPOT[0], 0.5, L.CANOE_SPOT[1] - 0.6)
    lv.spots["cable"] = (L.CABLE[0], 0.1, L.CABLE[1] + 0.4)
    return np.concatenate(rows)


def _post(base, h, r):
    from .level import log_rows
    x, y, z = base
    rows = log_rows(0.0, 0.0, 0.0, 0.0, h, r)             # a log lying along x, stood up on its end
    out = rows.copy()
    out[:, 0], out[:, 1] = rows[:, 1] + x, rows[:, 0] + y + h / 2
    out[:, 2] = rows[:, 2] + z
    out[:, 3], out[:, 4] = rows[:, 4], rows[:, 3]
    return out


def boathouse(lv):
    cx, cz = L.BOATHOUSE
    W, D = L.BOATHOUSE_SIZE
    hw, hd, H = W / 2, D / 2, 2.7
    g = T.pad_height(cx, cz)
    fy = g + 0.12
    rows = [_obox((cx, fy - 0.1, cz), (W, 0.2, D), 5, ao=0.8)]

    def wall(x0, z0, x1, z1, y0, y1, collide=True):
        along_x = abs(x1 - x0) > abs(z1 - z0)
        n = max(1, int(round(math.hypot(x1 - x0, z1 - z0) / 0.24)))
        for i in range(n):                                # vertical boards, some split or short
            t0 = (i + 0.5) / n
            x, z = x0 + (x1 - x0) * t0, z0 + (z1 - z0) * t0
            short = 0.05 * ((i * 7) % 3) if y0 < 0.1 else 0.0
            w = 0.225
            rows.append(_obox((x, fy + (y0 + short + y1) / 2, z),
                              (w, y1 - y0 - short, 0.05) if along_x else (0.05, y1 - y0 - short, w), 5))
        if collide:
            wall_box(lv, x0, z0, x1, z1)
    n, s, w, e = cz - hd, cz + hd, cx - hw, cx + hw        # "n" is the dock side (-z)
    wall(w, n, cx - 1.2, n, 0, H)                          # front, a wide double doorway
    wall(cx + 1.2, n, e, n, 0, H)
    wall(cx - 1.2, n, cx + 1.2, n, 2.1, H, False)
    wall(w, s, e, s, 0, H)
    wall(w, n, w, s, 0, H)
    wall(e, n, e, cz - 1.0, 0, H)                          # the lake side: the slip's opening
    wall(e, cz + 1.4, e, s, 0, H)
    wall(e, cz - 1.0, e, cz + 1.4, 2.0, H, False)
    for x in (w, e, cx - 1.2, cx + 1.2):
        rows.append(_obox((x, fy + H / 2, n), (0.14, H, 0.14), 15))
    for x in (w, e):
        rows.append(_obox((x, fy + H / 2, s), (0.14, H, 0.14), 15))
    # roof: two rusty corrugated slopes, beams below
    ridge = fy + H + 1.3
    ang = math.atan2(1.3, hd)
    slab = math.hypot(1.3, hd) + 0.5
    for side in (1, -1):
        rows.append(_obox((cx, ridge - 0.65 - 0.1, cz + side * (hd / 2 + 0.2)), (W + 0.8, 0.06, slab), RUST,
                          pitch=side * ang))
    for x in (w, cx, e):
        rows.append(_obox((x, fy + H, cz), (0.14, 0.16, D), 15))
    from .level import tri
    for x in (w, e):
        rows.append(tri((x, fy + H, n), (x, ridge, cz), (x, fy + H, s), 5))
    # inside: a rack with the second canoe, workbench, stove, nets, life jackets, paddles, fuel
    for z in (s - 1.3, s - 0.35):
        for yy in (0.5, 1.25):
            rows.append(_obox((cx - 0.6, fy + yy, z), (4.6, 0.07, 0.07), 15))
    for x in (cx - 2.8, cx + 1.6):
        for z in (s - 1.3, s - 0.35):
            rows.append(_obox((x, fy + 0.7, z), (0.09, 1.4, 0.09), 15))
    lv.models.append(("kit:canoe_red", cx - 0.6, fy + 1.32, s - 0.82, math.pi / 2, 0.95))
    lv.boxes.append((cx - 0.6, s - 0.8, 2.4, 0.6, 0.0))
    rows.append(_obox((w + 0.45, fy + 0.85, cz - 0.9), (0.75, 0.07, 2.4), 5))             # workbench
    for z in (cz - 2.0, cz + 0.2):
        for x in (w + 0.15, w + 0.75):
            rows.append(_obox((x, fy + 0.42, z), (0.08, 0.84, 0.08), 15))
    lv.boxes.append((w + 0.45, cz - 0.9, 0.42, 1.25, 0.0))
    lv.models += [("metal_toolbox", w + 0.45, fy + 0.89, cz - 1.5, 1.5, 1.0),
                  ("kit:tackle_box", w + 0.45, fy + 0.89, cz - 0.5, 1.4, 1.0),
                  ("wooden_bucket_01", w + 0.5, fy, cz + 0.75, 0.0, 1.0),
                  ("barrel_stove", e - 0.75, fy, n + 0.85, -1.2, 1.0),
                  ("life_jacket", w + 0.16, fy + 0.95, cz + 1.0, math.pi / 2, 0.75), ("life_jacket", w + 0.16, fy + 0.95, cz + 1.6, math.pi / 2, 0.75),
                  ("lifebuoy", cx - 1.6, fy + 1.1, n + 0.16, 0.0, 0.85), ("handsaw_wood", w + 0.5, fy + 0.96, cz - 1.0, 0.4, 1.0),
                  ("can_rusted", w + 0.3, fy + 0.89, cz - 0.15, 0.0, 1.0), ("can_rusted", w + 0.44, fy + 0.89, cz - 0.05, 1.0, 0.9),
                  ("wooden_stool_01", w + 1.2, fy, cz - 1.0, 0.6, 1.0), ("wooden_ladder", w - 0.45, lv.gy(w - 0.45, cz + 1.2), cz + 1.2, math.pi / 2, 1.4),
                  ("wooden_barrels_01", e + 2.2, g, cz - 0.6, 1.3, 0.55),
                  ("kit:paddles_wall", cx + 2.3, fy + 1.2, s - 0.12, math.pi, 1.0),
                  ("kit:rod", w + 0.35, fy + 0.02, cz + 1.5, 0.3, 1.0),
                  ("kit:rope_coil", w + 0.35, fy + 0.89, cz + 0.1, 0.2, 0.9),
                  ("kit:net", cx + 0.4, fy + 1.3, n + 0.14, 0.0, 1.0),
                  ("wooden_crate_01", e - 0.7, fy, s - 0.7, 0.2, 0.9)]
    lv.circles.append((e - 0.75, n + 0.85, 0.5))
    lv.spots["fuel"] = (e - 0.65, fy + 0.3, cz + 1.9)
    # the last logs (night 5): a stack in the middle of the boathouse floor - on boards, over the water
    from .level import log_rows
    rng = np.random.default_rng(9)
    for r in range(3):
        for i in range(5 - r):
            rows.append(log_rows(cx + 0.9, fy + 0.12 + r * 0.21, cz - 0.4, math.pi / 2 + rng.uniform(-.05, .05),
                                 0.5, 0.1) + np.array([0.23 * i - 0.5 + 0.11 * r, 0, 0, 0, 0, 0, 0, 0], np.float32))
    lv.spots["boathouse_wood"] = (cx + 0.9, fy + 0.35, cz - 0.4)
    lv.spots["boathouse"] = (cx, fy + 1.0, n)
    lv.lights["boathouse"] = (cx, fy + 2.2, cz)
    lv.platforms.append((cx, cz, hw, hd, 0.0, fy + 0.01))
    lv.sight_boxes.append((cx, cz, hw - 0.2, hd - 0.2, 0.0))
    return np.concatenate(rows)


# ------------------------------------------------------------------------------------ Wren Island
def island(lv):
    ix, iz = L.ISLAND
    rows = []
    g = lv.gy(ix - 1.5, iz + 1.0)
    # a stone fireplace: hearth, two cheeks and what is left of the chimney
    fx, fz = ix - 2.0, iz + 1.0
    rock = T.rock_mesh(1, seed=21)
    rng = np.random.default_rng(12)

    def stone(x, y, z, s, sy=0.75):
        p = rock[:, :3] * [s, s * sy, s]
        a = rng.uniform(0, 6.3)
        c, sn = math.cos(a), math.sin(a)
        q = np.column_stack([c * p[:, 0] + sn * p[:, 2] + x, p[:, 1] + y, -sn * p[:, 0] + c * p[:, 2] + z])
        rows.append(np.concatenate([q, rock[:, 3:]], 1))
    for layer in range(7):
        y = g + 0.15 + layer * 0.28
        w = 0.75 if layer < 4 else 0.5
        for k in range(4):
            stone(fx - 0.45, y, fz - w + k * 2 * w / 3, 0.3)
        if layer < 4:
            for k in range(3):
                stone(fx - 0.1 + k * 0.3, y, fz - w, 0.27)
                stone(fx - 0.1 + k * 0.3, y, fz + w, 0.27)
        elif layer == 4:
            for k in range(4):
                stone(fx + 0.1, y, fz - w + k * 2 * w / 3, 0.3)
    lv.circles.append((fx, fz, 0.95))
    tx, tz = L.CARVED_TREE
    ty = lv.gy(tx, tz)
    lv.models.append(("kit:carving", tx - 0.42, ty + 0.95, tz, -math.pi / 2, 1.0))
    lv.spots["carving"] = (tx - 0.5, ty + 0.95, tz)
    lx, lz = L.CANOE_LAND
    lv.spots["island_landing"] = (lx, 0.4, lz)
    lv.spots["island_fireplace"] = (fx, g + 0.6, fz)
    return np.concatenate(rows).astype(np.float32)


# ------------------------------------------------------------------------------------ the fire tower
def tower(lv):
    cx, cz = L.TOWER
    g = T.pad_height(cx, cz)
    top = g + L.TOWER_H
    hb, ht = L.TOWER_HALF, L.TOWER_HALF
    rows = []

    def strut(a, b, t=0.1, kind=RUST):
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        ln = float(np.linalg.norm(d))
        yaw = math.atan2(d[0], d[2])
        pitch = -math.asin(max(-1.0, min(1.0, d[1] / ln)))
        rows.append(_obox((a + b) / 2, (t, t, ln), kind, yaw=yaw, pitch=pitch))
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for sx, sz in corners:
        strut((cx + sx * hb, g - 0.3, cz + sz * hb), (cx + sx * ht, top, cz + sz * ht), 0.16)
        rows.append(_obox((cx + sx * hb, g + 0.1, cz + sz * hb), (0.6, 0.4, 0.6), CONCRETE))
    levels = np.linspace(g + 0.2, top - 0.1, 6)
    for k in range(5):
        y0, y1 = levels[k], levels[k + 1]
        for i in range(4):
            (ax, az), (bx, bz) = corners[i], corners[(i + 1) % 4]
            strut((cx + ax * hb, y1, cz + az * hb), (cx + bx * hb, y1, cz + bz * hb), 0.08)
            strut((cx + ax * hb, y0, cz + az * hb), (cx + bx * hb, y1, cz + bz * hb), 0.06)
            strut((cx + bx * hb, y0, cz + bz * hb), (cx + ax * hb, y1, cz + az * hb), 0.06)
        # a flight of stairs inside the frame, turning at each landing
        s = 1 if k % 2 == 0 else -1
        for j in range(12):
            u = j / 11.0
            rows.append(_obox((cx + s * (-1.4 + 2.8 * u), y0 + (y1 - y0) * u, cz + s * 0.8), (0.3, 0.04, 0.9), RUST))
        strut((cx - s * 1.4, y0 + 0.9, cz + s * 0.35), (cx + s * 1.4, y1 + 0.9, cz + s * 0.35), 0.04)
        rows.append(_obox((cx + s * 1.8, y1, cz), (0.8, 0.05, 3.0), RUST))
    # the cab: floor, waist-high plank walls, corner posts, a pyramid roof with an overhang
    rows.append(_obox((cx, top - 0.08, cz), (2 * ht + 0.5, 0.16, 2 * ht + 0.5), 5))
    for sx, sz in corners:
        rows.append(_obox((cx + sx * ht, top + 1.25, cz + sz * ht), (0.14, 2.5, 0.14), 15))
    for i in range(4):
        (ax, az), (bx, bz) = corners[i], corners[(i + 1) % 4]
        mx, mz = cx + (ax + bx) / 2 * ht, cz + (az + bz) / 2 * ht
        along_x = az == bz
        rows.append(_obox((mx, top + 0.5, mz), (2 * ht, 1.0, 0.07) if along_x else (0.07, 1.0, 2 * ht), 7))
        rows.append(_obox((mx, top + 1.03, mz), (2 * ht, 0.06, 0.2) if along_x else (0.2, 0.06, 2 * ht), 15))
        for t0 in (-0.33, 0.33):                          # window mullions
            px, pz = (mx + t0 * 2 * ht, mz) if along_x else (mx, mz + t0 * 2 * ht)
            rows.append(_obox((px, top + 1.75, pz), (0.06, 1.45, 0.06), 15))
        wall_box(lv, cx + ax * ht, cz + az * ht, cx + bx * ht, cz + bz * ht, 0.1)
    rows.append(_obox((cx, top + 2.53, cz), (2 * ht + 0.3, 0.1, 2 * ht + 0.3), 15))
    ang = math.atan2(1.2, ht + 0.5)
    from .level import tri
    apex = (cx, top + 3.8, cz)
    e = ht + 0.6
    for i in range(4):
        (ax, az), (bx, bz) = corners[i], corners[(i + 1) % 4]
        rows.append(tri((cx + ax * e, top + 2.5, cz + az * e), (cx + bx * e, top + 2.5, cz + bz * e), apex, 8))
    # inside: the map table in the middle, the radio cabinet, the register shelf
    rows.append(_obox((cx - 0.2, top + 0.88, cz - 0.3), (1.1, 0.06, 0.9), 5))
    for sx, sz in corners:
        rows.append(_obox((cx - 0.2 + sx * 0.48, top + 0.43, cz - 0.3 + sz * 0.38), (0.07, 0.86, 0.07), 15))
    lv.circles.append((cx - 0.2, cz - 0.3, 0.62))
    lv.models += [("kit:lake_map", cx - 0.2, top + 0.915, cz - 0.3, 0.0, 1.0),
                  ("binoculars", cx + 0.1, top + 0.92, cz - 0.1, 0.7, 1.0)]
    rows.append(_obox((cx - ht + 0.35, top + 0.45, cz + 1.2), (0.5, 0.9, 1.0), 15))        # radio cabinet
    lv.boxes.append((cx - ht + 0.35, cz + 1.2, 0.3, 0.55, 0.0))
    for yy in (0.35, 0.75, 1.15):                                                          # register shelf
        rows.append(_obox((cx + 0.6, top + yy, cz - ht + 0.22), (1.3, 0.04, 0.3), 5))
    for xx in (cx - 0.05, cx + 1.25):
        rows.append(_obox((xx, top + 0.62, cz - ht + 0.22), (0.05, 1.24, 0.32), 15))
    for i in range(9):
        rows.append(_obox((cx + 0.08 + i * 0.125, top + 0.5 + 0.4 * (i % 2), cz - ht + 0.2),
                          (0.06, 0.26, 0.2), 33 if i % 3 else 15, roll=0.05 * (i % 4 - 1)))
    lv.boxes.append((cx + 0.6, cz - ht + 0.25, 0.7, 0.2, 0.0))
    lv.platforms.append((cx, cz, ht + 0.1, ht + 0.1, 0.0, top, "high"))
    lv.tower_top = top
    lv.spots["tower_base"] = (cx + 1.2, g + 1.2, cz - hb - 0.4)
    lv.spots["tower_hatch"] = (cx + 1.5, top + 0.05, cz + 1.4)
    lv.spots["tower_radio"] = (cx - ht + 0.45, top + 1.1, cz + 1.2)
    lv.spots["tower_registers"] = (cx + 0.6, top + 0.9, cz - ht + 0.3)
    lv.spots["tower_rail"] = (cx + ht - 0.2, top + 1.3, cz - 0.8)
    # bare concrete steps at the foot, where the climb begins
    rows.append(_obox((cx + 1.2, g + 0.1, cz - hb - 0.5), (1.4, 0.3, 1.0), CONCRETE))
    return np.concatenate(rows)


# ------------------------------------------------------------------------------------ in the woods
def culvert(lv):
    """A concrete drain pipe under a low bank beside the trail: crawl in and hide."""
    x, z = L.CULVERT
    g = lv.gy(x, z)
    rows = []
    n, L_, r = 18, 5.4, 0.78
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        for rr, inward in ((r, True), (r + 0.13, False)):
            p = [(x - L_ / 2, g + 0.62 + rr * math.sin(a0), z + rr * math.cos(a0)),
                 (x + L_ / 2, g + 0.62 + rr * math.sin(a0), z + rr * math.cos(a0)),
                 (x + L_ / 2, g + 0.62 + rr * math.sin(a1), z + rr * math.cos(a1)),
                 (x - L_ / 2, g + 0.62 + rr * math.sin(a1), z + rr * math.cos(a1))]
            s = -1.0 if inward else 1.0
            for idx in ((0, 1, 2), (0, 2, 3)):
                row = []
                for j in idx:
                    a = a0 if j in (0, 1) else a1
                    row.append([*p[j], 0.0, s * math.sin(a), s * math.cos(a), CONCRETE, 0.5 if inward else 1.0])
                rows.append(np.array(row, np.float32))
        for ex, nx in ((x - L_ / 2, -1.0), (x + L_ / 2, 1.0)):            # the rim
            q = [(ex, g + 0.62 + rr * math.sin(a), z + rr * math.cos(a)) for rr, a in
                 ((r, a0), (r + 0.13, a0), (r + 0.13, a1), (r, a1))]
            for idx in ((0, 1, 2), (0, 2, 3)):
                rows.append(np.array([[*q[j], nx, 0.0, 0.0, CONCRETE, 1.0] for j in idx], np.float32))
    rock = T.rock_mesh(1, seed=31)
    rng = np.random.default_rng(4)
    for i in range(46):                                    # the bank over it
        a = rng.uniform(0, 6.3)
        px, pz = x + rng.uniform(-2.3, 2.3), z + rng.uniform(-1.5, 1.5)
        off = abs(pz - z)
        s = rng.uniform(0.5, 0.85)
        py = g + (1.75 - off * 0.62)
        if off < 0.95 and py - s * 0.7 < g + 1.5:
            py = g + 1.5 + s * 0.45
        p = rock[:, :3] * [s, s * 0.8, s]
        c, sn = math.cos(a), math.sin(a)
        q = np.column_stack([c * p[:, 0] + sn * p[:, 2] + px, p[:, 1] + py, -sn * p[:, 0] + c * p[:, 2] + pz])
        rows.append(np.concatenate([q, rock[:, 3:]], 1).astype(np.float32))
    lv.boxes.append((x, z, L_ / 2, 1.5, 0.0))
    lv.spots["culvert"] = (x + L_ / 2 + 0.1, g + 0.8, z)
    lv.culvert = (x, g + 0.1, z, L_)
    return np.concatenate(rows)


def snare(lv):
    x, z = L.SNARE
    g = T.pad_height(x, z)
    rows = [_post((x + 1.6, g - 0.1, z), 5.2, 0.12)]        # a bare bent trunk with the rope over its arm
    rows.append(_obox((x + 0.7, g + 4.6, z), (2.4, 0.12, 0.12), 0, roll=0.16))
    rows.append(_obox((x - 0.3, g + 0.05, z + 1.4), (0.05, 0.3, 0.05), 15))
    rows.append(_obox((x + 0.5, g + 0.05, z + 1.7), (0.05, 0.3, 0.05), 15))
    rows.append(_obox((x + 0.1, g + 0.17, z + 1.55), (0.85, 0.02, 0.02), ROPE, yaw=0.35))     # the trip line
    lv.circles.append((x + 1.6, z, 0.2))
    lv.spots["snare"] = (x, g + 1.6, z)
    lv.spots["snare_rope"] = (x + 1.45, g + 1.3, z)
    return np.concatenate(rows)


def hollow_log(lv):
    x, z = L.HOLLOW_LOG
    g = lv.gy(x, z)
    lv.models += [("root_cluster_01", x - 3.4, g - 0.15, z + 1.6, 0.9, 0.6), ("rock_moss_set_02", x + 5.5, g - 0.1, z + 4.5, 0.4, 0.5)]
    rows = []
    n, L_, r = 14, 3.6, 0.62
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        for rr, s in ((r, -1.0), (r + 0.14, 1.0)):
            p = [(x + e * L_ / 2, g + 0.5 + rr * math.sin(a), z + rr * math.cos(a)) for e, a in
                 ((-1, a0), (1, a0), (1, a1), (-1, a1))]
            for idx in ((0, 1, 2), (0, 2, 3)):
                rows.append(np.array([[*p[j], 0.0, s * math.sin((a0 + a1) / 2), s * math.cos((a0 + a1) / 2),
                                       0.0 if s > 0 else 16.0, 1.0 if s > 0 else 0.45] for j in idx], np.float32))
        for e in (-1, 1):
            q = [(x + e * L_ / 2, g + 0.5 + rr * math.sin(a), z + rr * math.cos(a)) for rr, a in
                 ((r, a0), (r + 0.14, a0), (r + 0.14, a1), (r, a1))]
            for idx in ((0, 1, 2), (0, 2, 3)):
                rows.append(np.array([[*q[j], float(e), 0.0, 0.0, 16.0, 1.0] for j in idx], np.float32))
    lv.boxes.append((x, z, L_ / 2, r + 0.1, 0.0))
    lv.spots["hollow_log"] = (x + L_ / 2 + 0.2, g + 0.6, z)
    return np.concatenate(rows)


# ------------------------------------------------------------------------------------ the road's bridge
def bridge(lv):
    x = L.BRIDGE_C
    zc = L.road_z(x)
    y = 12.1
    rows = [_obox((x, y - 0.17, zc), (13.0, 0.3, 7.4), CONCRETE)]
    for side in (-1, 1):
        rows.append(_obox((x, y + 0.35, zc + side * 3.55), (13.0, 0.7, 0.3), CONCRETE))
        for dx in (-4.5, 0.0, 4.5):
            rows.append(_obox((x + dx, y + 0.45, zc + side * 3.55), (0.4, 0.95, 0.42), CONCRETE))
        lv.boxes.append((x, zc + side * 3.55, 6.5, 0.2, 0.0))
    # the creek: a strip of flowing water down the channel
    zs = np.linspace(zc - 45.0, zc + 45.0, 40)
    for z0, z1 in zip(zs[:-1], zs[1:]):
        xa, xb = L.BRIDGE_X + 3.0 * math.sin(z0 / 25.0), L.BRIDGE_X + 3.0 * math.sin(z1 / 25.0)
        q = [(xa - 3.0, y - 1.15, z0), (xa + 3.0, y - 1.15, z0), (xb + 3.0, y - 1.15, z1), (xb - 3.0, y - 1.15, z1)]
        for idx in ((0, 2, 1), (0, 3, 2)):
            rows.append(np.array([[*q[j], 0.0, 1.0, 0.0, WATER, 1.0] for j in idx], np.float32))
    lv.platforms.append((x, zc, 6.5, 3.4, 0.0, y))
    lv.bridge_y = y
    lv.spots["bridge"] = (x + 10.0, y + 1.0, zc)
    return np.concatenate(rows)


# ------------------------------------------------------------------------------------ round the cabin
def shed(lv):
    x, z = L.SHED
    g = T.pad_height(x, z)
    rows = [_obox((x, g + 1.0, z), (2.4, 2.0, 2.0), 5),
            _obox((x, g + 2.15, z), (2.8, 0.09, 2.5), RUST, pitch=-0.14),
            _obox((x, g + 0.92, z + 1.02), (0.9, 1.8, 0.05), 15),
            _obox((x, g + 1.0, z + 1.06), (1.2, 0.05, 0.03), 10, roll=0.12),
            _obox((x, g + 1.0, z + 1.06), (1.2, 0.05, 0.03), 10, roll=-0.12)]
    lv.models.append(("kit:padlock", x, g + 0.98, z + 1.1, 0.0, 1.0))
    lv.boxes.append((x, z, 1.2, 1.0, 0.0))
    lv.spots["shed"] = (x, g + 1.0, z + 1.2)
    tx, tz, tyaw = L.TRUCK
    lv.truck = (tx, lv.gy(tx, tz), tz, tyaw)
    # the telephone pole and the line to the cabin, hanging cut a metre from the wall
    px, pz = L.POLE
    pg = lv.gy(px, pz)
    rows.append(_post((px, pg - 0.2, pz), 6.2, 0.13))
    rows.append(_obox((px, pg + 5.6, pz), (0.1, 0.1, 1.4), 15))
    lv.circles.append((px, pz, 0.18))
    cx, cz = L.CABIN
    cg = T.pad_height(cx, cz)
    ax = np.array([px, pg + 5.5, pz])
    bx = np.array([cx - 3.6, cg + 2.75, cz + 1.4])
    lv.wire_end = tuple(bx)
    pts = [ax + (bx - ax) * t + np.array([0.0, -0.5 * math.sin(math.pi * t), 0.0]) for t in np.linspace(0, 0.86, 10)]
    for a, b in zip(pts[:-1], pts[1:]):
        d = b - a
        ln = float(np.linalg.norm(d))
        rows.append(_obox((a + b) / 2, (0.025, 0.025, ln), 10, yaw=math.atan2(d[0], d[2]), pitch=-math.asin(d[1] / ln)))
    e = pts[-1]
    rows.append(_obox(e + [0.0, -0.75, 0.0], (0.025, 1.5, 0.025), 10))               # the loose end, hanging
    lv.models.append(("kit:wire_cut", cx - 3.64, cg + 1.35, cz + 1.4, -math.pi / 2, 1.0))
    lv.spots["wire"] = (cx - 3.75, cg + 1.4, cz + 1.4)
    return np.concatenate(rows)


def cabin_inside(lv):
    cx, cz = L.CABIN
    W, D = L.CABIN_SIZE
    hw, hd = W / 2, D / 2
    fy = lv.cabin_floor
    rows = [_obox((cx, fy - 0.03, cz), (W - 0.1, 0.06, D - 0.1), 5),
            _obox((cx, fy + 2.58, cz), (W - 0.1, 0.05, D - 0.1), 15)]
    for x in (cx - 2.2, cx, cx + 2.2):                                                # ceiling beams
        rows.append(_obox((x, fy + 2.48, cz), (0.14, 0.18, D - 0.1), 15))
    inner_s, inner_w, inner_e = cz - hd + 0.1, cx - hw + 0.1, cx + hw - 0.1
    M = lv.models
    # the desk with the register, under the east window
    dx, dz = inner_e - 0.42, cz + 1.1
    M += [("kit:desk", dx + 0.06, fy, dz, 0.0, 1.0), ("wooden_stool_01", dx - 0.6, fy, dz + 0.25, 0.9, 1.0), ("kit:calendar", inner_e - 0.02, fy + 1.5, cz + 1.95, -math.pi / 2, 1.0),
          ("kit:photo_corner", inner_e - 0.03, fy + 1.34, cz + 2.14, -math.pi / 2, 1.0),
          ]
    lv.boxes.append((dx, dz, 0.4, 0.78, 0.0))
    lv.spots["register"] = (dx - 0.05, fy + 0.83, dz - 0.1)
    # the stove corner, kitchen shelf
    M += [("barrel_stove", cx - 2.4, fy, cz - 1.55, 0.5, 1.0), ("wooden_bucket_01", cx - 1.6, fy, inner_s + 0.35, 0.0, 0.9),
          ("pot_enamel_01", cx - 2.35, fy + 0.86, cz - 1.5, 0.4, 0.8)]
    lv.circles.append((cx - 2.4, cz - 1.55, 0.5))
    # the bed, the rocking chair is on the porch, a chair by the stove
    M += [("vintage_day_bed", inner_w + 0.55, fy, cz + 1.65, math.pi / 2, 0.85), ("wooden_stool_01", cx - 1.2, fy, cz - 0.6, 2.2, 1.0),
          ("mantel_clock_01", inner_w + 0.3, fy + 0.95, cz - 0.15, math.pi / 2, 1.0)]
    lv.boxes.append((inner_w + 0.5, cz + 1.65, 0.5, 0.95, 0.0))
    M += [("painted_wooden_cabinet", inner_w + 0.33, fy, cz + 0.05, math.pi / 2, 0.8), ("fishermans_hat", inner_w + 0.35, fy + 0.95, cz + 0.2, 0.6, 1.0),
          ("postcard_set_01", inner_w + 0.04, fy + 1.35, cz + 0.5, math.pi / 2, 0.7), ("vintage_binocular", dx - 0.1, fy + 0.8, dz + 0.5, 0.4, 1.0)]
    lv.boxes.append((inner_w + 0.33, cz + 0.05, 0.28, 0.5, 0.0))
    lv.circles.append((cx - 1.2, cz - 0.6, 0.3))
    # the wall of photographs (south wall, east half), and the tape recorder under it
    wx = cx + 1.5
    M += [("kit:photo_wall", wx, fy + 1.5, inner_s + 0.01, 0.0, 1.0), ("side_table_01", cx + 2.9, fy, inner_s + 0.4, 0.0, 0.8),
          ("cassette_player", cx + 2.9, fy + 0.53, inner_s + 0.4, 0.2, 1.0), ("kit:tapes", cx + 2.6, fy + 0.53, inner_s + 0.5, 0.5, 1.0),
          ("kit:wedding", inner_w + 0.03, fy + 1.55, cz + 1.2, math.pi / 2, 1.0)]
    lv.boxes.append((cx + 2.9, inner_s + 0.35, 0.35, 0.35, 0.0))
    lv.spots["photo_wall"] = (wx, fy + 1.5, inner_s + 0.1)
    lv.spots["tapes"] = (cx + 2.75, fy + 0.65, inner_s + 0.45)
    lv.spots["wedding"] = (inner_w + 0.08, fy + 1.55, cz + 1.2)
    lv.spots["drawer"] = (dx - 0.2, fy + 0.6, dz + 0.45)
    # the phone and the empty gun rack by the door, the key hook
    M += [("kit:phone", cx - 0.35, fy + 1.45, cz + hd - 0.1, math.pi, 1.0), ("kit:gun_rack", inner_e - 0.03, fy + 1.75, cz - 1.7, -math.pi / 2, 1.0),
          ("kit:keys", cx + 1.7, fy + 1.5, cz + hd - 0.1, math.pi, 1.0)]
    lv.spots["phone"] = (cx - 0.35, fy + 1.45, cz + hd - 0.2)
    lv.spots["keys"] = (cx + 1.7, fy + 1.5, cz + hd - 0.2)
    # the back window and the crate to climb on
    bx = cx - 1.0
    M.append(("wooden_crate_01", bx - 1.6, lv.gy(bx - 1.6, cz - hd - 1.2), cz - hd - 1.0, 0.3, 1.0))
    lv.spots["crate"] = (bx - 1.6, lv.gy(bx, cz - hd - 1.0) + 0.4, cz - hd - 1.0)
    lv.spots["back_window"] = (bx, fy + 1.35, cz - hd - 0.1)
    lv.platforms.append((cx, cz, hw, hd, 0.0, fy + 0.01))
    lv.lights["cabin_in"] = (cx + 0.6, fy + 2.1, cz + 0.2)
    M.append(("vintage_oil_lamp", dx + 0.12, fy + 0.8, dz + 0.1, 0.0, 1.0))
    return np.concatenate(rows)


# ------------------------------------------------------------------------------------ site 9 and signs
def camp_gear(lv):
    cx, cz = L.CAMP
    g = T.camp_height()
    rows = []
    M = lv.models
    wx, wz = L.CAMP_WOOD
    M += [("tree_stump_01", wx, g - 0.05, wz, 0.3, 0.55), ("wooden_axe", wx - 0.03, g + 0.28, wz - 0.03, 0.9, 1.0)]
    lv.circles.append((wx, wz, 0.42))
    lv.spots["camp_wood"] = (wx, g + 0.4, wz)
    # chairs round the fire, the cooler, the clothesline, the bear locker, a bin
    M += [("kit:camp_chair_blue", cx - 2.0, g, cz + 2.6, 2.5, 1.0), ("kit:camp_chair_red", cx + 2.3, g, cz - 1.3, -1.1, 1.0),
          ("kit:food_locker", cx - 5.4, g, cz + 7.2, 0.5, 1.0), ("kit:mugs", L.TABLE[0] + 0.1, g + 0.75, L.TABLE[1] - 0.2, 0.4, 1.0),
          ("kit:grill_pan", cx - 0.95, g + 0.02, cz + 0.8, 0.4, 1.0)]
    lv.circles += [(cx - 2.0, cz + 2.6, 0.35), (cx + 2.3, cz - 1.3, 0.35)]
    lv.boxes.append((cx - 5.4, cz + 7.2, 0.6, 0.35, 0.5))
    lv.spots["cooler"] = (L.TABLE[0] + 2.0, g + 0.35, L.TABLE[1] + 0.9)
    ax, az, bx, bz = cx + 7.0, cz - 6.5, cx + 9.5, cz - 2.5                    # the clothesline
    for px, pz in ((ax, az), (bx, bz)):
        rows.append(_post((px, g - 0.2, pz), 2.1, 0.06))
        lv.circles.append((px, pz, 0.1))
    yaw = math.atan2(bx - ax, bz - az)
    ln = math.hypot(bx - ax, bz - az)
    rows.append(_obox(((ax + bx) / 2, g + 1.72, (az + bz) / 2), (0.015, 0.015, ln), ROPE, yaw=yaw))
    M += [("kit:towels", (ax + bx) / 2, g + 1.71, (az + bz) / 2, yaw, 1.0)]
    # Dad's rock, at the water's edge
    rx, rz = L.DADS_ROCK
    rock = T.rock_mesh(2, seed=41)
    p = rock[:, :3] * [1.15, 0.62, 0.9] + [rx, lv.gy(rx, rz) + 0.12, rz]
    rows.append(np.concatenate([p, rock[:, 3:]], 1).astype(np.float32))
    lv.circles.append((rx, rz, 0.95))
    M += [("wicker_basket_01", cx - 3.4, g + 0.0, cz - 1.4, 0.5, 1.0), ("brass_pan_01", cx + 1.1, g + 0.02, cz + 1.2, 2.2, 1.0)]
    lv.spots["dads_rock"] = (rx, lv.gy(rx, rz) + 0.6, rz)
    # a fallen trunk and lily pads in the shallows
    M.append(("kit:lilypads", -56.5, 0.015, 91.0, 0.2, 1.0))
    M.append(("kit:lilypads", -55.0, 0.015, 106.5, 1.2, 1.2))
    return np.concatenate(rows)


def signs(lv):
    M = lv.models
    # the entrance board's lettering (on the painted board level.py builds), the trail signs, the site post
    sx, sy, sz = lv.spots["sign"]
    M.append(("kit:sign_entrance", sx, sy + 0.05, sz - 0.45, 0.0, 1.0))
    for name, x, z, yaw in (("kit:sign_tower", L.TOWER_TRAIL[0][0] - 1.4, L.TOWER_TRAIL[0][1] - 1.2, 1.0),
                            ("kit:sign_sites", L.TRAIL[0][0] + 2.2, L.TRAIL[0][1] + 5.0, -2.4),
                            ("kit:sign_loop", L.DOCK[0] - 2.5, L.DOCK_Z - 2.6, -0.4),
                            ("kit:sign_nine", L.CAMP[0] + 4.0, L.CAMP[1] - 9.5, math.pi),
                            ("kit:sign_ten", -246.0, L.road_z(-246.0) + 4.6, -math.pi / 2)):
        M.append((name, x, lv.gy(x, z), z, yaw, 1.0))
        lv.circles.append((x, z, 0.12))
    M.append(("kit:mailbox", L.GATE_X - 3.0, lv.gy(L.GATE_X - 3.0, L.road_z(L.GATE_X) + 5.0), L.road_z(L.GATE_X - 3.0) + 5.0, math.pi, 1.0))
    return np.zeros((0, 8), np.float32)
