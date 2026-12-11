"""The three places LAST ROUND is played in, built once as merged static meshes.

    range     indoor range: concrete, rubber floor with lane lines, flickering neon, pipes,
              distance signs, a red emergency lamp, a sand backstop
    junkyard  dusk: an orange sky, stacked wrecks, rusty barrels, tyre piles, a crane, long shadows
    forest    night: fog, pines, a wet road, the moon, a far-off gas-station sign glowing

The booth is at the origin and you look down the range toward -z; targets stand between
z = -8 and z = -25, x = -5..5, so nothing is built there.
"""
import math
import random

import numpy as np

from ..meshing import box_mesh

BOOTH_Z = -0.6                        # the front edge of the booth's counter


class Builder:
    def __init__(self):
        self.parts = {}                # material -> [arrays]
        self.lights = []               # dict(pos, color, flicker)

    def box(self, material, c, s, tint=(1.0, 1.0, 1.0)):
        self.parts.setdefault(material, []).append(box_mesh(c, s, tint))

    def tris(self, material, verts):
        if len(verts):
            self.parts.setdefault(material, []).append(np.asarray(verts, np.float32))

    def light(self, pos, color, flicker=None):
        self.lights.append(dict(pos=np.array(pos, np.float32), color=np.array(color, np.float32),
                                flicker=flicker))

    def text(self, material, text, c, px, tint, depth=0.02, facing=0.0):
        """Pixel letters (the game font), standing upright; facing = yaw (0 = toward +z, the booth)."""
        from ..road import text_boxes
        ca, sa = math.cos(facing), math.sin(facing)
        for (x, y, _), (w, h, d) in text_boxes(text, px, depth):
            wx, wz = c[0] + x * ca, c[2] - x * sa
            sw, sd = abs(w * ca) + abs(d * sa), abs(w * sa) + abs(d * ca)
            self.box(material, (wx, c[1] + y, wz), (sw, h, sd), tint)

    def meshes(self):
        return {m: np.concatenate(v) for m, v in self.parts.items()}


def _bands(b, z, x0, x1, y0, y1, colours, depth=1.0, axis="z"):
    """A sky backdrop: horizontal bands of unlit colour, bottom to top."""
    n = len(colours)
    h = (y1 - y0) / n
    for i, col in enumerate(colours):
        y = y0 + h * (i + 0.5)
        if axis == "z":
            b.box("sky", ((x0 + x1) / 2, y, z), (x1 - x0, h + 0.02, depth), col)
        else:
            b.box("sky", (z, y, (x0 + x1) / 2), (depth, h + 0.02, x1 - x0), col)


def _cylinder(b, material, cx, cz, y0, y1, r, tint, sides=10):
    from ..house import cone
    b.tris(material, cone(cx, cz, y0, y1, r, r, sides, tint))
    b.box(material, (cx, y1, cz), (r * 1.6, 0.01, r * 1.6), tint)            # (a cap)


def _booth(b, wood, metal, roof=None):
    """The shooting booth: a counter in front of you, side partitions, a shelf."""
    b.box(wood, (0.0, 0.52, BOOTH_Z), (1.9, 1.04, 0.12), (0.6, 0.45, 0.35))
    b.box(wood, (0.0, 1.06, BOOTH_Z - 0.12), (1.95, 0.05, 0.42), (0.7, 0.55, 0.42))   # the counter top
    b.box(metal, (0.0, 1.09, BOOTH_Z - 0.3), (1.95, 0.02, 0.04), (0.9, 0.75, 0.2))    # yellow edge
    for x in (-0.98, 0.98):
        b.box(wood, (x, 1.2, 0.1), (0.06, 2.4, 1.6), (0.45, 0.4, 0.38))
    b.box(wood, (0.0, 0.0, 0.3), (2.0, 0.04, 2.0), (0.4, 0.38, 0.36))                 # booth floor
    if roof:
        b.box(roof, (0.0, 2.45, 0.1), (2.1, 0.06, 1.7), (0.6, 0.6, 0.62))


def _floodlights(b, colour):
    """A gantry over the range with lamps that light the targets' painted faces (outdoor ranges)."""
    for z in (-9.0, -16.5):
        for x in (-5.4, 5.4):
            b.box("metal", (x, 2.5, z), (0.14, 5.0, 0.14), (0.22, 0.22, 0.24))
        b.box("metal", (0.0, 5.0, z), (11.0, 0.16, 0.16), (0.22, 0.22, 0.24))
        for x in (-2.6, 2.6):
            b.box("metal", (x, 4.85, z + 0.1), (0.5, 0.25, 0.3), (0.1, 0.1, 0.1))
            b.box("glow", (x, 4.72, z + 0.2), (0.42, 0.03, 0.22), tuple(c * 1.7 for c in colour))
        b.light((0.0, 4.2, z + 4.0), colour)


# ---------------------------------------------------------------------------------------- range
def build_range():
    b = Builder()
    L, W, H = 31.0, 12.0, 4.2
    zc = -L / 2 + 1.5
    b.box("floor", (0.0, -0.05, zc), (W, 0.1, L), (0.32, 0.32, 0.36))                # rubber floor
    for x in (-4.8, -2.4, 0.0, 2.4, 4.8):                                             # lane lines
        b.box("wall", (x, 0.004, -15.0), (0.06, 0.01, 28.0), (1.3, 1.25, 0.9))
    for d in (5, 10, 15, 20, 25):
        b.box("wall", (0.0, 0.006, -float(d)), (W - 0.4, 0.012, 0.1), (1.4, 0.9, 0.2))
        # distance signs hanging from the ceiling, facing the booth
        b.box("metal", (0.0, 3.35, -float(d)), (1.3, 0.42, 0.04), (0.08, 0.08, 0.09))
        b.box("metal", (0.0, 3.85, -float(d)), (0.02, 0.6, 0.02), (0.3, 0.3, 0.3))
        b.text("glow", f"{d} M", (0.0, 3.35, -float(d) + 0.03), 0.045, (1.6, 1.0, 0.25))
    wall = (0.42, 0.42, 0.46)
    b.box("concrete", (-W / 2 - 0.1, H / 2, zc), (0.2, H, L), wall)
    b.box("concrete", (W / 2 + 0.1, H / 2, zc), (0.2, H, L), wall)
    b.box("concrete", (0.0, H / 2, -L + 1.5), (W, H, 0.2), wall)
    b.box("concrete", (0.0, H / 2, 1.6), (W, H, 0.2), wall)
    b.box("ceiling", (0.0, H + 0.05, zc), (W, 0.1, L), (0.3, 0.3, 0.33))
    # the sand backstop: steps of sand up the back wall
    for k in range(5):
        b.box("dirt", (0.0, 0.35 + k * 0.5, -28.8 + k * 0.18 - 0.4), (W, 0.7 + k * 0.0, 1.6 - k * 0.3),
              (0.75, 0.62, 0.45))
    # baffles across the ceiling and pipes along it
    for z in (-6.0, -12.0, -18.0, -24.0):
        b.box("wood", (0.0, H - 0.35, z), (W, 0.6, 0.12), (0.3, 0.27, 0.25))
    for x, r, col in ((-4.6, 0.09, (0.5, 0.18, 0.12)), (-4.2, 0.06, (0.55, 0.55, 0.6)), (4.4, 0.12, (0.35, 0.4, 0.45))):
        b.box("metal", (x, H - 0.25, zc), (r * 2, r * 2, L), col)
    for z in (-3.0, -15.0, -27.0):
        b.box("metal", (-4.6, H / 2, z), (0.14, H, 0.14), (0.5, 0.18, 0.12))        # a pipe down the wall
    # neon strips on the ceiling (the lights flicker in the gallery)
    for i, z in enumerate((-4.0, -9.5, -15.0, -20.5, -26.0)):
        for x, col in ((-3.0, (0.45, 1.25, 1.45)), (3.0, (1.4, 0.35, 1.2))):
            b.box("glow", (x, H - 0.08, z), (0.08, 0.05, 3.6), col)
            b.box("metal", (x, H - 0.03, z), (0.16, 0.04, 3.7), (0.1, 0.1, 0.1))
        b.light((0.0, H - 0.6, z), (0.95, 0.85, 1.0) if i % 2 else (0.8, 0.95, 1.05), flicker=i)
    # the red emergency lamp in the corner, by the booth
    b.box("glow", (5.85, 3.5, -1.2), (0.12, 0.22, 0.22), (1.8, 0.1, 0.06))
    b.box("metal", (5.95, 3.5, -1.2), (0.06, 0.3, 0.3), (0.1, 0.1, 0.1))
    b.light((5.2, 3.3, -1.3), (1.2, 0.08, 0.05), flicker="pulse")
    # booth area: a rack with ear defenders, a "NO LIVE ROUNDS PAST THE LINE" sign
    _booth(b, "wood", "metal", roof="metal")
    b.box("metal", (-3.0, 1.4, 1.45), (1.6, 0.6, 0.05), (0.12, 0.12, 0.13))
    b.text("glow", "LAST ROUND", (-3.0, 1.5, 1.42), 0.03, (1.6, 0.3, 0.9), facing=math.pi)
    b.text("glow", "STAY BEHIND THE LINE", (3.0, 2.4, -0.5), 0.02, (1.6, 1.4, 0.4), facing=0.0)
    b.light((0.0, 2.3, 0.6), (0.55, 0.5, 0.5))                                         # over the booth
    return b


# ---------------------------------------------------------------------------------------- junkyard
CAR_COLOURS = [(0.55, 0.2, 0.12), (0.2, 0.3, 0.42), (0.5, 0.45, 0.3), (0.3, 0.35, 0.25), (0.45, 0.42, 0.4),
               (0.6, 0.35, 0.15)]


def _wreck(b, x, y, z, yaw_flip, rng):
    col = rng.choice(CAR_COLOURS)
    w, d = (1.8, 4.2) if not yaw_flip else (4.2, 1.8)
    b.box("corrugated", (x, y + 0.45, z), (w, 0.7, d), col)                           # body, crushed
    cw, cd = (1.5, 2.0) if not yaw_flip else (2.0, 1.5)
    b.box("corrugated", (x, y + 1.0, z), (cw, 0.42, cd), tuple(c * 0.8 for c in col))   # cabin
    b.box("glass", (x, y + 1.0, z), (cw + 0.02, 0.3, cd - 0.3) if not yaw_flip else (cw - 0.3, 0.3, cd + 0.02))
    b.box("metal", (x, y + 0.1, z), (w * 0.95, 0.2, d * 0.95), (0.08, 0.08, 0.08))    # underside


def build_junkyard():
    b = Builder()
    rng = random.Random(21)
    b.box("dirt", (0.0, -0.05, -40.0), (160.0, 0.1, 110.0), (0.7, 0.55, 0.42))
    b.box("gravel", (0.0, -0.04, -14.0), (11.0, 0.1, 30.0), (0.75, 0.68, 0.6))       # the lane
    # the sky: dusk, orange at the horizon to violet overhead (unlit bands), and the low sun
    dusk = [(0.95, 0.42, 0.16), (0.9, 0.35, 0.16), (0.75, 0.28, 0.2), (0.55, 0.22, 0.26), (0.38, 0.17, 0.3),
            (0.24, 0.12, 0.28), (0.15, 0.09, 0.22), (0.09, 0.06, 0.16)]
    _bands(b, -90.0, -120.0, 120.0, -2.0, 70.0, dusk)
    _bands(b, -100.0, -95.0, 10.0, -2.0, 70.0, dusk, axis="x")
    _bands(b, 100.0, -95.0, 10.0, -2.0, 70.0, dusk, axis="x")
    b.box("sky", (0.0, 75.0, -40.0), (240.0, 1.0, 200.0), (0.07, 0.05, 0.13))
    b.box("sky", (0.0, 70.0, 12.0), (240.0, 150.0, 1.0), (0.12, 0.08, 0.2))
    from ..house import disc
    b.tris("sky", disc(-22.0, 6.0, -89.0, 6.5, 2, 24, (1.6, 0.85, 0.3)))               # the sun, setting
    # stacked wrecks along both sides (two and three high)
    for side in (-1, 1):
        for k, z in enumerate((-4.0, -10.5, -17.0, -23.5, -30.0)):
            x = side * (8.0 + rng.uniform(0.0, 1.5))
            flip = rng.random() < 0.3
            levels = rng.randint(1, 3)
            for lv in range(levels):
                _wreck(b, x + rng.uniform(-0.3, 0.3), lv * 1.25, z + rng.uniform(-0.4, 0.4), flip, rng)
            # a long shadow thrown toward the booth (the sun is low behind the range)
            b.box("wall", (x + 1.5, 0.006, z + 4.0), (2.2, 0.01, 7.5), (0.03, 0.02, 0.02))
    # far wrecks and a wall of crushed cubes at the back
    for i in range(14):
        x = -16.0 + i * 2.4 + rng.uniform(-0.3, 0.3)
        for lv in range(rng.randint(1, 3)):
            col = rng.choice(CAR_COLOURS)
            b.box("corrugated", (x, 0.6 + lv * 1.2, -34.0 + rng.uniform(-0.5, 0.5)), (2.2, 1.2, 1.6), col)
    # rusty barrels and tyre piles by the lane
    for x, z, col in ((-5.6, -6.0, (0.55, 0.22, 0.12)), (-5.2, -6.8, (0.2, 0.3, 0.45)), (5.5, -10.4, (0.5, 0.4, 0.15)),
                      (5.9, -11.1, (0.55, 0.22, 0.12)), (-5.8, -19.0, (0.3, 0.35, 0.25)), (5.6, -21.5, (0.55, 0.22, 0.12)),
                      (-5.0, -26.5, (0.5, 0.4, 0.15))):
        _cylinder(b, "metal", x, z, 0.0, 0.9, 0.3, col)
        b.box("metal", (x, 0.6, z), (0.62, 0.04, 0.62), tuple(c * 0.7 for c in col))   # the rib
        b.box("wall", (x + 0.5, 0.006, z + 1.3), (0.6, 0.01, 2.4), (0.03, 0.02, 0.02))  # shadow
    for x, z, n in ((6.2, -14.0, 5), (-6.4, -13.0, 4), (6.0, -27.0, 6)):
        for k in range(n):
            _cylinder(b, "metal", x + rng.uniform(-0.08, 0.08), z, k * 0.24, k * 0.24 + 0.22, 0.42,
                      (0.06, 0.06, 0.06), sides=12)
    # the crane: a lattice tower and a boom over the yard
    tx, tz = -14.0, -42.0
    for c in ((-0.6, -0.6), (0.6, -0.6), (-0.6, 0.6), (0.6, 0.6)):
        b.box("metal", (tx + c[0], 9.0, tz + c[1]), (0.18, 18.0, 0.18), (0.75, 0.55, 0.12))
    for y in range(1, 18, 2):
        b.box("metal", (tx, float(y), tz - 0.6), (1.3, 0.1, 0.1), (0.75, 0.55, 0.12))
        b.box("metal", (tx, float(y), tz + 0.6), (1.3, 0.1, 0.1), (0.75, 0.55, 0.12))
    for k in range(12):                                                               # the boom
        b.box("metal", (tx + 1.2 + k * 1.3, 17.6 - k * 0.12, tz + 2.0 + k * 0.55), (1.4, 0.35, 0.35),
              (0.75, 0.55, 0.12))
    hx, hz = tx + 1.2 + 11 * 1.3, tz + 2.0 + 11 * 0.55
    b.box("metal", (hx, 12.0, hz), (0.03, 11.0, 0.03), (0.1, 0.1, 0.1))               # the cable
    b.box("metal", (hx, 6.4, hz), (1.4, 0.4, 1.0), (0.2, 0.2, 0.22))                  # the magnet
    b.box("metal", (tx + 0.8, 1.5, tz - 1.6), (2.5, 3.0, 2.5), (0.6, 0.5, 0.2))       # the cab
    # chain-link fence posts and a top rail at the back
    for x in range(-14, 15, 3):
        b.box("metal", (float(x), 1.2, -37.5), (0.08, 2.4, 0.08), (0.4, 0.4, 0.42))
    b.box("metal", (0.0, 2.35, -37.5), (28.0, 0.06, 0.06), (0.4, 0.4, 0.42))
    # work lamps on poles (sodium orange)
    for x, z in ((-6.5, -3.0), (6.5, -11.0), (-6.5, -19.0), (6.5, -25.0)):
        b.box("metal", (x, 2.6, z), (0.12, 5.2, 0.12), (0.2, 0.2, 0.2))
        b.box("glow", (x - math.copysign(0.4, x), 5.1, z), (0.5, 0.12, 0.3), (1.8, 1.1, 0.4))
        b.light((x - math.copysign(1.0, x), 4.6, z), (1.2, 0.7, 0.3))
    _floodlights(b, (1.0, 0.85, 0.7))
    _booth(b, "planks", "metal", roof="corrugated")
    for x in (-1.05, 1.05):
        b.box("metal", (x, 1.25, 0.9), (0.06, 2.5, 0.06), (0.3, 0.3, 0.3))
    b.text("glow", "LAST ROUND", (0.0, 2.65, -0.65), 0.035, (1.8, 0.9, 0.2))
    b.light((0.0, 2.2, 0.3), (0.6, 0.45, 0.35))
    return b


# ---------------------------------------------------------------------------------------- forest
def build_forest():
    b = Builder()
    rng = random.Random(31)
    b.box("forest", (0.0, -0.06, -40.0), (160.0, 0.1, 120.0), (0.45, 0.5, 0.42))
    # the wet road you shoot along, with a dashed centre line and white edges
    b.box("asphalt", (0.0, -0.02, -40.0), (7.0, 0.06, 100.0), (0.35, 0.36, 0.4))
    for k in range(25):
        b.box("wall", (0.0, 0.012, -2.0 - k * 4.0), (0.12, 0.01, 2.0), (1.4, 1.3, 0.7))
    for x in (-3.3, 3.3):
        b.box("wall", (x, 0.012, -40.0), (0.1, 0.01, 100.0), (1.2, 1.2, 1.2))
    # guard rails
    for side in (-1, 1):
        x = side * 4.6
        b.box("metal", (x, 0.62, -40.0), (0.06, 0.25, 100.0), (0.55, 0.57, 0.6))
        for k in range(34):
            b.box("metal", (x, 0.35, -k * 3.0), (0.1, 0.7, 0.1), (0.4, 0.4, 0.42))
    # the night sky and the moon
    night = [(0.05, 0.07, 0.11), (0.04, 0.055, 0.09), (0.03, 0.04, 0.07), (0.02, 0.03, 0.05), (0.015, 0.02, 0.04)]
    _bands(b, -110.0, -150.0, 150.0, -2.0, 80.0, night)
    _bands(b, -110.0, -110.0, 10.0, -2.0, 80.0, night, axis="x")
    _bands(b, 110.0, -110.0, 10.0, -2.0, 80.0, night, axis="x")
    b.box("sky", (0.0, 82.0, -40.0), (300.0, 1.0, 200.0), (0.012, 0.016, 0.03))
    b.box("sky", (0.0, 70.0, 14.0), (300.0, 150.0, 1.0), (0.02, 0.03, 0.05))
    from ..house import disc
    b.tris("sky", disc(18.0, 34.0, -108.0, 4.0, 2, 24, (1.3, 1.3, 1.15)))
    for _ in range(90):                                                                # stars
        x, y = rng.uniform(-140, 140), rng.uniform(25, 78)
        b.box("sky", (x, y, -109.0), (0.18, 0.18, 0.1), (1.2, 1.2, 1.3))
    # pines on both sides, thicker further out
    from ..house import pine
    bark, needles = [], []
    for _ in range(120):
        side = rng.choice((-1, 1))
        x = side * rng.uniform(6.0, 40.0)
        z = rng.uniform(-75.0, 6.0)
        if abs(x) < 7.5 and z > -30.0:
            x = side * rng.uniform(7.5, 12.0)
        h = rng.uniform(9.0, 17.0)
        bk, nd = pine(x, z, h, rng)
        bark.append(bk)
        needles.append(nd)
    for k in range(10):                                                               # a wall of trees far back
        x = -30.0 + k * 6.5 + rng.uniform(-1, 1)
        bk, nd = pine(x, -55.0 + rng.uniform(-3, 3), rng.uniform(12, 18), rng)
        bark.append(bk)
        needles.append(nd)
    b.tris("pinebark", np.concatenate(bark))
    b.tris("needles", np.concatenate(needles))
    # far down the road: the GAS-N-GO sign glowing through the fog (where this story began).
    # Its lit faces use "sky" (unlit, no fog), so it shines out of the murk like a real sign.
    sx, sz = 6.5, -50.0
    b.box("metal", (sx, 4.0, sz), (0.3, 8.0, 0.3), (0.25, 0.25, 0.27))
    b.box("metal", (sx, 8.6, sz), (4.4, 1.5, 0.3), (0.1, 0.1, 0.12))
    b.box("sky", (sx, 8.6, sz + 0.16), (4.2, 1.3, 0.02), (0.45, 0.09, 0.07))
    b.text("sky", "GAS-N-GO", (sx, 8.62, sz + 0.2), 0.11, (0.85, 0.8, 0.65))
    b.box("sky", (sx, 7.4, sz + 0.16), (2.4, 0.6, 0.02), (0.55, 0.48, 0.14))
    b.text("sky", "OPEN 24H", (sx, 7.4, sz + 0.2), 0.07, (0.12, 0.04, 0.02))
    # a street lamp by the booth and two over the range
    for x, z in ((-4.2, 1.0), (4.0, -10.0), (-4.0, -19.0)):
        b.box("metal", (x, 3.0, z), (0.12, 6.0, 0.12), (0.2, 0.2, 0.22))
        b.box("metal", (x - math.copysign(0.6, x), 5.95, z), (1.2, 0.08, 0.12), (0.2, 0.2, 0.22))
        b.box("glow", (x - math.copysign(1.1, x), 5.85, z), (0.4, 0.06, 0.25), (1.6, 1.5, 1.2))
        b.light((x - math.copysign(1.1, x), 5.2, z), (1.15, 1.05, 0.85))
    _floodlights(b, (0.95, 0.95, 1.0))
    _booth(b, "planks", "metal", roof="corrugated")
    b.text("glow", "LAST ROUND", (0.0, 2.65, -0.65), 0.035, (0.5, 1.3, 1.8))
    b.light((0.0, 2.2, 0.3), (0.5, 0.45, 0.4))
    return b


BUILDERS = {"range": build_range, "junkyard": build_junkyard, "forest": build_forest}
# per theme: fog density, fog colour, sky/moon light colour, ambient boost, outdoors
LOOK = {
    "range":    dict(fog=0.012, fog_color=(0.02, 0.02, 0.03), moon=(0.0, 0.0, 0.0), ambient=1.6, outdoor=False),
    "junkyard": dict(fog=0.009, fog_color=(0.32, 0.17, 0.14), moon=(1.25, 0.62, 0.32), ambient=2.4, outdoor=True),
    "forest":   dict(fog=0.022, fog_color=(0.045, 0.055, 0.08), moon=(0.32, 0.4, 0.62), ambient=1.6, outdoor=True),
}


def build(theme):
    """(meshes {material: (N, 9)}, lights [dict]) for a theme."""
    b = BUILDERS[theme]()
    return b.meshes(), b.lights


def miss_point(theme, origin, direction):
    """Where a missed shot ends: the floor, the back wall (indoors) or nothing (the sky)."""
    o, d = np.asarray(origin, np.float64), np.asarray(direction, np.float64)
    best = None
    if d[1] < -1e-6:
        t = -o[1] / d[1]
        best = t
    back = -29.0 if theme == "range" else -36.0
    if d[2] < -1e-6:
        t = (back - o[2]) / d[2]
        if best is None or t < best:
            p = o + d * t
            if theme == "range" or p[1] < 3.0:
                best = t
    if best is None or best > 120.0:
        return None
    return o + d * best
