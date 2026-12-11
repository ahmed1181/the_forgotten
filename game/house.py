"""Building blocks for the lived-in house of Episode 1 (and future episodes):
pine trees, the forest clearing around the house, the porch, ceiling lamps, light switches.

Registers extra furniture kinds in world.EXTRA_PIECES, so layouts can use them like any piece:
    ("ceiling_lamp", x, z, 0, {"style": "dome"}), ("switch", x, z, rot, {}), ...
"""
import math
import random

import numpy as np

from . import config as C
from .furniture import Piece, _b
from .props import prop

WARM = (1.0, 0.78, 0.52)


# ---------------------------------------------------------------------------- triangle helpers
def _tri_block(p, n, tint):
    """(K, 3) positions + (K, 3) normals -> (K, 9) vertices."""
    out = np.empty((len(p), 9), np.float32)
    out[:, 0:3] = p
    out[:, 3:6] = n
    out[:, 6:9] = tint
    return out


def cone(cx, cz, y0, y1, r0, r1, sides, tint, jitter=0.0, rng=None, open_bottom=True):
    """A (truncated) cone from radius r0 at y0 to r1 at y1, outward normals."""
    verts = []
    phase = rng.uniform(0, math.tau) if rng else 0.0
    for i in range(sides):
        a0 = phase + math.tau * i / sides
        a1 = phase + math.tau * (i + 1) / sides
        j0 = 1.0 + (rng.uniform(-jitter, jitter) if rng else 0.0)
        p00 = (cx + math.cos(a0) * r0 * j0, y0, cz + math.sin(a0) * r0 * j0)
        p01 = (cx + math.cos(a1) * r0, y0, cz + math.sin(a1) * r0)
        p10 = (cx + math.cos(a0) * r1, y1, cz + math.sin(a0) * r1)
        p11 = (cx + math.cos(a1) * r1, y1, cz + math.sin(a1) * r1)
        slope = (r0 - r1) / max(y1 - y0, 1e-6)
        for a in (a0, a1):
            pass
        n0 = np.array([math.cos(a0), slope, math.sin(a0)])
        n1 = np.array([math.cos(a1), slope, math.sin(a1)])
        n0 /= np.linalg.norm(n0)
        n1 /= np.linalg.norm(n1)
        # counter-clockwise seen from outside
        verts += [(p00, n0), (p10, n0), (p01, n1), (p01, n1), (p10, n0), (p11, n1)]
    p = np.array([v[0] for v in verts], np.float32)
    n = np.array([v[1] for v in verts], np.float32)
    return _tri_block(p, n, tint)


def pine(x, z, height, rng):
    """(bark verts, needle verts) of one spruce-like pine."""
    trunk_r = height * 0.028 + 0.06
    bark = cone(x, z, -0.2, height * 0.92, trunk_r, trunk_r * 0.25, 7, (0.9, 0.85, 0.8))
    needles = []
    layers = rng.randint(5, 7)
    base = height * rng.uniform(0.12, 0.22)
    top = height
    for k in range(layers):
        f = k / layers
        y0 = base + (top - base) * f * 0.92
        y1 = min(top, y0 + (top - base) * 0.34)
        r0 = (1.0 - f * 0.85) * height * rng.uniform(0.22, 0.27)
        g = rng.uniform(0.75, 1.05)
        needles.append(cone(x, z, y0, y1, r0, r0 * 0.08, rng.randint(8, 10), (g * 0.8, g, g * 0.85),
                            jitter=0.18, rng=rng))
        # the underside of each layer (so you see branches looking up)
        needles.append(cone(x, z, y0 - 0.25, y0 + 0.05, r0 * 0.95, r0 * 0.3, 8, (g * 0.5, g * 0.6, g * 0.5),
                            rng=rng)[::-1])
    return bark, np.concatenate(needles)


def disc(cx, cy, cz, radius, normal_axis, sides, tint):
    """A flat disc facing -z (for the moon, seen from the house)."""
    pts = []
    for i in range(sides):
        a0, a1 = math.tau * i / sides, math.tau * (i + 1) / sides
        pts += [(cx, cy, cz), (cx + math.cos(a1) * radius, cy + math.sin(a1) * radius, cz),
                (cx + math.cos(a0) * radius, cy + math.sin(a0) * radius, cz)]
    p = np.array(pts, np.float32)
    n = np.tile(np.array([0, 0, 1], np.float32), (len(p), 1))
    return _tri_block(p, n, tint)


# ---------------------------------------------------------------------------- pieces
def ceiling_lamp(style="dome", strength=2.4, color=WARM, drop=0.0):
    """A ceiling light: the model hangs from the ceiling (2.8 m), the light sits under it.
    Place it with y=0 (the piece measures from the floor)."""
    H = C.ROOM_HEIGHT
    if style == "bulb":                                    # a bare bulb on a cord (basement, attic)
        p = prop("lightbulb_01", solid=False, fallback=(0.06, 0.1, 0.06))
        y = H - 0.45 - drop
        for _, _, t in p.meshes:
            t[:, 1] += y
        p.boxes.append(_b((0, H - 0.2 - drop / 2, 0), (0.012, 0.4 + drop, 0.012), "metal", (0.1, 0.1, 0.1)))
        p.glow.append({"c": (0, y + 0.035, 0), "s": (0.045, 0.05, 0.045), "t": (1.2, 0.9, 0.55), "kind": "bulb"})
        p.lights.append((0, y - 0.05, 0, color, strength, "electric"))
        p.height, p.solid = H, False
        return p
    if style == "chandelier":
        p = prop("Chandelier_02", solid=False, height=0.75, fallback=(0.6, 0.75, 0.6))
        for _, _, t in p.meshes:
            t[:, 1] += H - 0.75
        p.glow.append({"c": (0, H - 0.5, 0), "s": (0.14, 0.05, 0.14), "t": (1.2, 0.9, 0.55), "kind": "bulb"})
        p.lights.append((0, H - 0.6, 0, color, strength, "electric"))
        p.height, p.solid = H, False
        return p
    if style == "industrial":
        p = prop("hanging_industrial_lamp", solid=False, height=1.0, fallback=(0.5, 1.0, 0.5))
        top = H
        for _, _, t in p.meshes:
            t[:, 1] += top - 1.0
        p.glow.append({"c": (0, top - 0.97, 0), "s": (0.12, 0.03, 0.12), "t": (1.2, 0.95, 0.6), "kind": "bulb"})
        p.lights.append((0, top - 1.1, 0, color, strength, "electric"))
        p.height, p.solid = H, False
        return p
    # dome: modern ceiling lamp, about 0.95 m tall in the file; hang it so its top touches the ceiling
    p = prop("modern_ceiling_lamp_01", solid=False, height=0.62, fallback=(0.4, 0.6, 0.4))
    for _, _, t in p.meshes:
        t[:, 1] += H - 0.62
    p.glow.append({"c": (0, H - 0.52, 0), "s": (0.335, 0.25, 0.335), "t": (1.25, 1.0, 0.7), "kind": "bulb"})
    p.lights.append((0, H - 0.75, 0, color, strength, "electric"))
    p.height, p.solid = H, False
    return p


def switch():
    """A light switch plate on a wall (faces +z at rotation 0; place it against the wall)."""
    return Piece([_b((0, 1.25, 0.01), (0.08, 0.12, 0.02), "ceiling", (1.6, 1.55, 1.45)),
                  _b((0, 1.25, 0.024), (0.02, 0.04, 0.012), "ceiling", (1.4, 1.35, 1.3))],
                 (0.08, 0.03), 1.32, solid=False)


def rug_piece(w=2.0, d=3.0, tint=(1.0, 1.0, 1.0)):
    return Piece([_b((0, 0.006, 0), (w, 0.012, d), "carpet", tint)], (w, d), 0.012, solid=False)


def cabinet_run(l=2.0, top="counter", body=(0.95, 0.93, 0.88), d=0.62):
    """Kitchen base cabinets with a worktop and door seams."""
    boxes = [_b((0, 0.44, 0), (l, 0.88, d), "wood", body),
             _b((0, 0.905, 0.01), (l + 0.02, 0.05, d + 0.04), top, (1.0, 1.0, 1.0)),
             _b((0, 0.05, d / 2 - 0.04), (l, 0.1, 0.02), "darkwood", (0.3, 0.3, 0.3))]
    n = max(1, int(round(l / 0.6)))
    for i in range(n):
        x = -l / 2 + (i + 0.5) * l / n
        boxes.append(_b((x + l / n / 2 - 0.01, 0.48, d / 2 + 0.003), (0.01, 0.72, 0.006), "darkwood", (0.25, 0.25, 0.25)))
        boxes.append(_b((x + 0.18, 0.72, d / 2 + 0.02), (0.1, 0.015, 0.02), "metal", (1.4, 1.4, 1.4)))
    return Piece(boxes, (l, d), 0.93)


def wall_cabinets(l=2.0, body=(0.95, 0.93, 0.88)):
    """Upper kitchen cabinets (hang them on the wall: y = 0, they sit at 1.45 - 2.2 m)."""
    boxes = [_b((0, 1.83, 0), (l, 0.72, 0.34), "wood", body)]
    n = max(1, int(round(l / 0.6)))
    for i in range(n):
        x = -l / 2 + (i + 0.5) * l / n
        boxes.append(_b((x + l / n / 2 - 0.01, 1.83, 0.172), (0.01, 0.7, 0.006), "darkwood", (0.25, 0.25, 0.25)))
        boxes.append(_b((x + 0.18, 1.55, 0.18), (0.1, 0.015, 0.02), "metal", (1.4, 1.4, 1.4)))
    return Piece(boxes, (l, 0.34), 2.2, solid=False)


def kitchen_sink(l=1.0):
    p = cabinet_run(l)
    p.boxes.append(_b((0, 0.9, 0.0), (0.6, 0.06, 0.42), "metal", (1.1, 1.1, 1.15)))
    p.boxes.append(_b((0, 1.05, -0.24), (0.04, 0.3, 0.04), "metal", (1.4, 1.4, 1.45)))
    p.boxes.append(_b((0, 1.18, -0.14), (0.04, 0.04, 0.22), "metal", (1.4, 1.4, 1.45)))
    return p


def fridge_tall():
    return Piece([_b((0, 0.9, 0), (0.75, 1.8, 0.7), "metal", (2.2, 2.2, 2.15)),
                  _b((0, 1.25, 0.351), (0.73, 0.01, 0.005), "darkwood", (0.2, 0.2, 0.2)),
                  _b((-0.3, 1.45, 0.37), (0.03, 0.35, 0.03), "metal", (1.0, 1.0, 1.0)),
                  _b((-0.3, 0.8, 0.37), (0.03, 0.3, 0.03), "metal", (1.0, 1.0, 1.0))], (0.75, 0.7), 1.8)


def poster(w=0.5, h=0.7, y=1.5, material="painting_a"):
    return Piece([_b((0, y, 0.012), (w, h, 0.02), material, (1, 1, 1))], (w, 0.03), y + h / 2, solid=False)


def sleeping_bag(w=0.8, l=2.0, tint=(0.35, 0.4, 0.3)):
    return Piece([_b((0, 0.05, 0), (w, 0.1, l), "fabric", tint),
                  _b((0, 0.12, -l / 2 + 0.25), (w * 0.6, 0.12, 0.35), "fabric", (0.6, 0.55, 0.5))], (w, l), 0.2,
                 solid=False)


def photos(n=9, seed=3):
    """Polaroids pinned to the wall (the stranger's photos of you)."""
    rng = random.Random(seed)
    boxes = []
    for i in range(n):
        bx = (i % 3 - 1) * 0.16 + rng.uniform(-0.03, 0.03)
        by = 1.45 - (i // 3) * 0.17 + rng.uniform(-0.02, 0.02)
        boxes.append(_b((bx, by, 0.006), (0.1, 0.12, 0.006), "ceiling", (2.0, 1.95, 1.85)))
        boxes.append(_b((bx, by + 0.01, 0.01), (0.085, 0.085, 0.004), "darkwood", (0.35, 0.3, 0.28)))
    return Piece(boxes, (0.5, 0.02), 1.6, solid=False)


def porch(w=4.0, d=2.0):
    """Front porch: deck, two steps, posts, a little roof (local: house wall at z = 0, porch toward +z)."""
    boxes = [_b((0, -0.03, d / 2), (w, 0.18, d), "planks", (0.8, 0.72, 0.62)),
             _b((0, -0.12, d + 0.17), (1.6, 0.1, 0.34), "planks", (0.75, 0.68, 0.6))]
    for sx in (-1, 1):
        boxes.append(_b((sx * (w / 2 - 0.1), 1.25, d - 0.1), (0.12, 2.5, 0.12), "wood", (1.6, 1.55, 1.45)))
        boxes.append(_b((sx * (w / 2 - 0.6), 0.5, d - 0.08), (0.95, 0.06, 0.05), "wood", (1.6, 1.55, 1.45)))
        for k in range(6):
            boxes.append(_b((sx * (w / 2 - 0.2 - k * 0.16), 0.27, d - 0.08), (0.04, 0.48, 0.04), "wood",
                            (1.5, 1.45, 1.35)))
    boxes.append(_b((0, 2.55, d / 2), (w + 0.3, 0.1, d + 0.3), "shingle", (0.9, 0.9, 0.9)))
    boxes.append(_b((0, 2.47, d - 0.08), (w, 0.08, 0.1), "wood", (1.5, 1.45, 1.35)))
    return Piece(boxes, (w, d), 2.6, solid=False)


def mailbox_post():
    return Piece([_b((0, 0.55, 0), (0.09, 1.1, 0.09), "wood", (0.7, 0.62, 0.55)),
                  _b((0, 1.18, 0), (0.24, 0.24, 0.48), "metal", (0.5, 0.52, 0.55)),
                  _b((0.13, 1.3, 0.1), (0.02, 0.18, 0.04), "metal", (1.6, 0.2, 0.15))], (0.3, 0.5), 1.3)


def curtains(w=1.2, top=2.1, tint=(0.55, 0.32, 0.28), long=True):
    """A curtain rod and two drawn-back panels framing a window (faces +z at rotation 0, wall at z = 0)."""
    y0 = 0.04 if long else max(0.5, top - 1.5)
    h = top + 0.12 - y0
    boxes = [_b((0, top + 0.16, 0.09), (w + 0.7, 0.035, 0.035), "metal", (0.35, 0.3, 0.25))]
    for sx in (-1, 1):
        boxes.append(_b((sx * (w / 2 + 0.16), y0 + h / 2, 0.08), (0.34, h, 0.05), "cloth", tint))
        boxes.append(_b((sx * (w / 2 + 0.06), y0 + h / 2, 0.1), (0.06, h, 0.04), "cloth",
                        tuple(c * 0.75 for c in tint)))                     # a fold
        boxes.append(_b((sx * (w / 2 + 0.36), top + 0.16, 0.09), (0.05, 0.05, 0.05), "metal", (0.35, 0.3, 0.25)))
    return Piece(boxes, (w + 0.7, 0.12), top + 0.2, solid=False)


def vanity(l=1.2):
    """A bathroom vanity: cabinet, white basin, tap, and a mirror cabinet on the wall above it."""
    boxes = [_b((0, 0.42, 0), (l, 0.84, 0.5), "wood", (1.25, 1.22, 1.15)),
             _b((0, 0.865, 0.01), (l + 0.02, 0.05, 0.54), "counter", (1.5, 1.48, 1.42)),
             _b((0, 0.9, 0.04), (0.5, 0.05, 0.36), "ceiling", (1.7, 1.7, 1.7)),
             _b((0, 1.0, -0.17), (0.04, 0.2, 0.04), "metal", (1.4, 1.4, 1.45)),
             _b((0, 1.08, -0.1), (0.04, 0.04, 0.16), "metal", (1.4, 1.4, 1.45)),
             _b((0, 1.62, -0.17), (l * 0.7, 0.7, 0.14), "wood", (1.25, 1.22, 1.15)),
             _b((0, 1.62, -0.095), (l * 0.66, 0.64, 0.01), "glass", (1.2, 1.3, 1.35)),
             _b((0, 2.02, -0.12), (l * 0.6, 0.05, 0.1), "ceiling", (2.4, 2.3, 2.0))]
    for sx in (-1, 1):
        boxes.append(_b((sx * l / 4, 0.62, 0.255), (0.1, 0.015, 0.02), "metal", (1.4, 1.4, 1.4)))
    return Piece(boxes, (l, 0.55), 0.9)


def shower(w=1.0, d=1.0):
    """A shower stall in a corner: tiled tray, glass sides, chrome pipe and head."""
    boxes = [_b((0, 0.06, 0), (w, 0.12, d), "tile", (1.4, 1.42, 1.45)),
             _b((0, 1.06, d / 2 - 0.01), (w, 1.9, 0.02), "glass", (1.1, 1.2, 1.25)),
             _b((w / 2 - 0.01, 1.06, 0), (0.02, 1.9, d), "glass", (1.1, 1.2, 1.25)),
             _b((w / 2 - 0.02, 1.06, d / 2 - 0.02), (0.04, 1.9, 0.04), "metal", (1.3, 1.3, 1.35)),
             _b((-w / 2 + 0.06, 1.2, -d / 2 + 0.06), (0.03, 1.6, 0.03), "metal", (1.4, 1.4, 1.45)),
             _b((-w / 2 + 0.16, 2.0, -d / 2 + 0.12), (0.18, 0.03, 0.18), "metal", (1.4, 1.4, 1.45)),
             _b((-w / 2 + 0.06, 1.05, -d / 2 + 0.1), (0.05, 0.1, 0.05), "metal", (1.4, 1.4, 1.45))]
    return Piece(boxes, (w, d), 2.0)


def towel_rail(w=0.7, tint=(0.4, 0.55, 0.7)):
    """A chrome rail on the wall with a towel over it (faces +z, wall at z = 0)."""
    boxes = [_b((0, 1.25, 0.08), (w, 0.03, 0.03), "metal", (1.4, 1.4, 1.45))]
    for sx in (-1, 1):
        boxes.append(_b((sx * w / 2, 1.25, 0.04), (0.03, 0.03, 0.08), "metal", (1.4, 1.4, 1.45)))
    boxes.append(_b((0, 0.98, 0.07), (w * 0.8, 0.55, 0.03), "cloth", tint))
    boxes.append(_b((0, 0.98, 0.1), (w * 0.8, 0.5, 0.02), "cloth", tuple(c * 0.8 for c in tint)))
    return Piece(boxes, (w, 0.12), 1.3, solid=False)


def radiator(l=1.0):
    """An old cast-iron radiator under a window (faces +z, wall at z = 0)."""
    boxes = [_b((0, 0.08, 0.1), (l, 0.04, 0.08), "metal", (1.1, 1.1, 1.05))]
    n = max(3, int(l / 0.07))
    for i in range(n):
        x = -l / 2 + (i + 0.5) * l / n
        boxes.append(_b((x, 0.42, 0.1), (l / n * 0.6, 0.62, 0.12), "metal", (1.1, 1.1, 1.05)))
    return Piece(boxes, (l, 0.18), 0.75)


def mattress(w=0.84, l=1.92, top=0.66, thick=0.18):
    """A mattress with a fitted sheet, laid on a bed frame model whose springs are at top - thick.
    (The covers and the pillow are drawn by the episode, made or messy - see `bedding`.)"""
    y = top - thick / 2
    boxes = [_b((0, y, 0), (w, thick, l), "cloth", (1.2, 1.18, 1.1)),
             _b((0, y - thick / 2 + 0.02, 0), (w + 0.01, 0.04, l + 0.01), "cloth", (0.45, 0.55, 0.7))]  # ticking
    return Piece(boxes, (w, l), top, solid=False)


QUILT = (0.42, 0.5, 0.68)
SHEET = (1.25, 1.22, 1.15)


def bedding(state, top=0.66, w=0.84, l=1.92):
    """The covers and pillow of a single bed, in the bed's frame (head end at -z, mattress top at `top`).
    state 'made': duvet pulled tight, sheet folded over, pillow centred. 'messy': slept in.
    Returns [(centre, size, yaw radians, tint)]."""
    hl = l / 2
    if state == "made":
        return [((0.0, top + 0.03, 0.22), (w + 0.06, 0.06, l - 0.45), 0.0, QUILT),
                ((-(w / 2 + 0.035), top - 0.1, 0.22), (0.02, 0.26, l - 0.45), 0.0, QUILT),
                (((w / 2 + 0.035), top - 0.1, 0.22), (0.02, 0.26, l - 0.45), 0.0, QUILT),
                ((0.0, top - 0.1, hl + 0.03), (w + 0.08, 0.26, 0.02), 0.0, QUILT),
                ((0.0, top + 0.065, -hl + 0.5), (w + 0.06, 0.05, 0.22), 0.0, SHEET),
                ((0.0, top + 0.075, -hl + 0.24), (0.6, 0.13, 0.34), 0.0, SHEET)]
    return [((0.06, top + 0.08, 0.5), (w * 0.95, 0.16, 0.62), 0.32, QUILT),
            ((-0.14, top + 0.06, 0.05), (0.62, 0.12, 0.5), -0.55, QUILT),
            (((w / 2 + 0.06), top - 0.12, 0.35), (0.04, 0.42, 0.75), 0.08, QUILT),
            ((-0.08, top + 0.012, -0.25), (0.5, 0.02, 0.45), 0.25, (1.05, 1.03, 0.98)),
            ((0.14, top + 0.06, -hl + 0.28), (0.58, 0.1, 0.34), 0.42, SHEET)]


def register(extra):
    extra.update({"ceiling_lamp": ceiling_lamp, "switch": switch, "rug2": rug_piece, "cabinets": cabinet_run,
                  "wall_cabinets": wall_cabinets, "kitchen_sink": kitchen_sink, "fridge_tall": fridge_tall,
                  "poster": poster, "sleeping_bag": sleeping_bag, "photos": photos, "porch": porch,
                  "mailbox_post": mailbox_post, "curtains": curtains, "vanity": vanity, "shower": shower,
                  "towel_rail": towel_rail, "radiator": radiator, "mattress": mattress})


# ---------------------------------------------------------------------------- the forest clearing
def build_forest_yard(world, yid):
    """Ground, driveway, road, porch, trees, rocks, stars and the moon around the house."""
    st = world.style
    yx0, yz0, yx1, yz1 = st.get("clearing", (-12.0, -12.0, 33.0, 30.0))
    holes = [r.rect for r in world.room_list if r.level == -1]
    from .world import rect_minus
    rx0, rz0, rx1, rz1 = st.get("roam", (yx0 - 40, yz0 - 30, yx1 + 40, st.get("road_z", 46.0) + 28))
    gx0, gz0, gx1, gz1 = min(yx0 - 70, rx0 - 12), min(yz0 - 70, rz0 - 12), max(yx1 + 70, rx1 + 12), max(yz1 + 90, rz1 + 12)
    for r in rect_minus((gx0, gz0, gx1, gz1), holes):
        world._slab(yid, "forest", r, -0.26, -0.06)
    # gravel driveway from the porch to the road, and a turning area in front of the house
    dx0, dx1 = st.get("driveway_x", (8.4, 11.6))
    road_z = st.get("road_z", 46.0)
    world._slab(yid, "gravel", (dx0, 17.6, dx1, road_z - 3.0), -0.06, -0.035)
    world._slab(yid, "gravel", (dx0 - 4.0, 18.5, dx1 + 1.0, 24.5), -0.06, -0.04)
    world._slab(yid, "asphalt", (gx0, road_z - 3.0, gx1, road_z + 3.0), -0.06, -0.03)
    world._slab(yid, "glow", (gx0, road_z - 0.06, gx1, road_z + 0.06), -0.03, -0.025, (0.22, 0.18, 0.05))

    # You may walk anywhere in the woods. The world ends at `roam` - far out, behind a dense wall of
    # trees and the fog, so the invisible edge is never in plain sight; the road ends at barricades.
    world.roam = (rx0, rz0, rx1, rz1)
    world.walk_only = []

    def wall(x0, z0, x1, z1):
        world._collide(0, ((x0 + x1) / 2, 1.0, (z0 + z1) / 2), (max(x1 - x0, 0.3), 2.0, max(z1 - z0, 0.3)))
    wall(rx0, rz0, rx1, rz0)
    wall(rx0, rz1, rx1, rz1)
    wall(rx0, rz0, rx0, rz1)
    wall(rx1, rz0, rx1, rz1)
    for bx in (rx0 + 2.0, rx1 - 2.0):                  # ROAD CLOSED: a striped barrier across the road
        for k in range(5):
            z = road_z - 2.6 + k * 1.3
            world._add(yid, "wood", (bx, 0.45, z - 0.5), (0.08, 0.9, 0.08), (0.5, 0.45, 0.4))
            world._add(yid, "wood", (bx, 0.45, z + 0.5), (0.08, 0.9, 0.08), (0.5, 0.45, 0.4))
            for s in range(4):
                world._add(yid, "wood", (bx, 0.82, z - 0.375 + s * 0.25), (0.06, 0.18, 0.25),
                           (1.1, 1.05, 1.0) if s % 2 == 0 else (0.9, 0.12, 0.08))
        world._collide(0, (bx, 0.6, road_z), (0.3, 1.2, 6.4))

    neighbors = st.get("neighbors", ())
    from .neighborhood import build_neighbors, plot_rect
    build_neighbors(world, yid, neighbors, road_z)
    lots = [plot_rect(nb, road_z) for nb in neighbors]
    if st.get("station") is not None:                   # the gas station at the far end of the road
        from . import gas_station
        gas_station.build(world, yid, st, road_z)
        lots.append(gas_station.world_rect(gas_station.spec(st), road_z))

    def free(tx, tz, margin=0.0):
        """No tree here: the clearing, the driveway, the road, the neighbours' yards."""
        if yx0 + 1.0 - margin < tx < yx1 - 1.0 + margin and yz0 + 1.0 - margin < tz < yz1 - 1.0 + margin:
            return False
        if dx0 - 2.5 < tx < dx1 + 2.5 and tz > yz1 - 2:
            return False
        if road_z - 5.0 < tz < road_z + 5.0:
            return False
        for x0, z0, x1, z1 in lots:
            if x0 - 2 < tx < x1 + 2 and z0 - 2 < tz < z1 + 2:
                return False
        return True

    rng = random.Random(st.get("seed", 9))
    bark, leaves = [], []
    placed = []
    while len(placed) < st.get("trees", 340):
        tx, tz = rng.uniform(rx0 + 2, rx1 - 2), rng.uniform(rz0 + 2, rz1 - 2)
        if free(tx, tz):
            placed.append((tx, tz))
    # a thick belt of trees just inside the edge of the world
    edge = []
    step = 4.2
    for x0, z0, x1, z1 in ((rx0, rz0, rx1, rz0), (rx0, rz1, rx1, rz1), (rx0, rz0, rx0, rz1), (rx1, rz0, rx1, rz1)):
        n = int(max(abs(x1 - x0), abs(z1 - z0)) / step)
        for i in range(n + 1):
            f = i / max(n, 1)
            ex, ez = x0 + (x1 - x0) * f, z0 + (z1 - z0) * f
            ex += rng.uniform(-1.2, 1.2) + (2.0 if ex <= rx0 + 0.1 else -2.0 if ex >= rx1 - 0.1 else 0.0)
            ez += rng.uniform(-1.2, 1.2) + (2.0 if ez <= rz0 + 0.1 else -2.0 if ez >= rz1 - 0.1 else 0.0)
            if not (road_z - 5.0 < ez < road_z + 5.0) and \
                    not any(a - 1 < ex < c + 1 and b - 1 < ez < d + 1 for a, b, c, d in lots):
                edge.append((ex, ez))
    placed += edge
    placed += [(x, z) for x, z in st.get("extra_trees", ())]
    world.trees = []                                   # (x, z, trunk radius at the ground, height): cover for him
    for tx, tz in placed:
        h = rng.uniform(9.0, 16.0)
        world.trees.append((tx, tz, h * 0.028 + 0.06, h))
        b, n = pine(tx, tz, h, rng)
        bark.append(b)
        leaves.append(n)
        world._collide(0, (tx, 1.0, tz), (0.5, 2.0, 0.5))          # every trunk is solid now
    # a few pines at the edge of the clearing for the man in the woods to stand behind (their own random
    # numbers, so every other tree and rock stays exactly where it was)
    crng = random.Random(st.get("seed", 9) * 31 + 7)
    for tx, tz in st.get("cover_trees", ()):
        h = crng.uniform(10.0, 14.0)
        world.trees.append((tx, tz, h * 0.028 + 0.06, h))
        b, n = pine(tx, tz, h, crng)
        bark.append(b)
        leaves.append(n)
        world._collide(0, (tx, 1.0, tz), (0.5, 2.0, 0.5))
    world._tris[yid]["pinebark"].append(np.concatenate(bark))
    world._tris[yid]["needles"].append(np.concatenate(leaves))

    # undergrowth: mossy rocks, stumps and fallen trunks scattered through the woods (Poly Haven models)
    kinds = [dict(asset="rock_moss_set_01", only="rock_moss_set_01_rock02"),
             dict(asset="rock_moss_set_01", only="rock_moss_set_01_rock04"),
             dict(asset="rock_moss_set_01", only="rock_moss_set_01_rock05"),
             dict(asset="tree_stump_01"), dict(asset="dead_tree_trunk", solid=False)]
    for _ in range(st.get("undergrowth", 36)):
        tx, tz = rng.uniform(rx0 + 4, rx1 - 4), rng.uniform(rz0 + 4, rz1 - 4)
        if not free(tx, tz, margin=-1.0):
            continue
        opts = dict(rng.choice(kinds), yaw=rng.uniform(0, 360), scale=rng.uniform(0.8, 1.3))
        try:
            world._place_in(yid, 0, 0.0, "prop", tx, tz, 0, opts)
        except Exception:                                   # (model missing: just leave the spot empty)
            pass

    # stars and a round moon (unlit 'sky' material, no fog)
    srng = random.Random(11)
    for _ in range(320):
        az = srng.uniform(0, 2 * math.pi)
        el = srng.uniform(math.radians(14), math.radians(85))
        r = 140.0
        x = 10 + r * math.cos(el) * math.cos(az)
        z = 8 + r * math.cos(el) * math.sin(az)
        y = r * math.sin(el)
        sz = srng.uniform(0.12, 0.3)
        b = srng.uniform(0.25, 0.8)
        world._add(yid, "sky", (x, y, z), (sz, sz, sz), (b, b, b * 1.1))
    world._tris[yid]["sky"].append(disc(-35.0, 70.0, -110.0, 5.5, 2, 28, (0.85, 0.9, 1.05)))

    for kind, px, pz, prot, popts in world.L.YARD_PROPS:
        world._place_in(yid, 0, 0.0, kind, px, pz, prot, popts)
    for roof in st.get("roofs", ()):
        gable(world, yid, roof["rect"], roof["base"], roof["rise"], roof["axis"], world.style.get("siding", "siding"),
              flush=roof.get("flush", ""))


def gable(world, yid, rect, base, rise, axis, wall_material, overhang=0.35, flush=""):
    """A pitched roof: two sloped shingle planes over `rect` with the ridge along `axis`,
    and triangular siding walls closing the two ends."""
    x0, z0, x1, z1 = rect
    # (no overhang on the `flush` sides, W E N S: they meet the wall of a higher room)
    oW, oE, oN, oS = (-0.02 if c in flush else overhang for c in "WENS")
    if axis == "z":                     # ridge runs north-south: slopes face east and west
        xm = (x0 + x1) / 2
        r = (xm, base + rise)
        w0, w1 = (x0 - oW, base - oW * rise / ((x1 - x0) / 2)), (x1 + oE, base - oE * rise / ((x1 - x0) / 2))
        quads = [((w0[0], w0[1], z0 - oN), (w0[0], w0[1], z1 + oS), (r[0], r[1], z1 + oS), (r[0], r[1], z0 - oN)),
                 ((r[0], r[1], z0 - oN), (r[0], r[1], z1 + oS), (w1[0], w1[1], z1 + oS), (w1[0], w1[1], z0 - oN))]
        ends = [((x0, base, z), (x1, base, z), (xm, base + rise, z), z) for z in (z0 + 0.0, z1)]
    else:                               # ridge runs east-west
        zm = (z0 + z1) / 2
        r = (zm, base + rise)
        w0, w1 = (z0 - oN, base - oN * rise / ((z1 - z0) / 2)), (z1 + oS, base - oS * rise / ((z1 - z0) / 2))
        quads = [((x1 + oE, w0[1], w0[0]), (x0 - oW, w0[1], w0[0]), (x0 - oW, r[1], r[0]), (x1 + oE, r[1], r[0])),
                 ((x1 + oE, r[1], r[0]), (x0 - oW, r[1], r[0]), (x0 - oW, w1[1], w1[0]), (x1 + oE, w1[1], w1[0]))]
        ends = [((x, base, z0), (x, base, z1), (x, base + rise, zm), x) for x in (x0, x1)]
    roof = []
    for q in quads:
        a, b, c, d = (np.array(v, np.float32) for v in q)
        n = np.cross(b - a, d - a)
        n /= np.linalg.norm(n)
        if n[1] < 0:                    # make the roof face up (and keep winding consistent)
            a, b, c, d = d, c, b, a
            n = -n
        tri = np.array([a, b, c, a, c, d], np.float32)
        for t in (tri, tri[[0, 2, 1, 3, 5, 4]]):          # both sides (seen from the attic too)
            nn = n if t is tri else -n
            roof.append(_tri_block(t, np.tile(nn, (6, 1)), (1.0, 1.0, 1.0)))
    world._tris[yid]["shingle"].append(np.concatenate(roof))
    gab = []
    for p, q, top, _ in ends:
        tri = np.array([p, q, top], np.float32)
        n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
        n /= np.linalg.norm(n)
        gab.append(_tri_block(tri, np.tile(n, (3, 1)), (1.0, 1.0, 1.0)))
        gab.append(_tri_block(tri[[0, 2, 1]], np.tile(-n, (3, 1)), (1.0, 1.0, 1.0)))
    world._tris[yid][wall_material].append(np.concatenate(gab))
