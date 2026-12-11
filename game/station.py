"""The gas station at the start of the intro, built from boxes with photo textures.

    build(scene) adds everything through the intro's scene builder:
        scene.box(material, centre, size, tint, solid=False)   textured box (solid = you bump into it)
        scene.glow(centre, size, tint)                          unlit, always-bright box (lamps, signs)
        scene.lights.append((position, colour))                 point light
        scene.tris(material, (N, 9) vertices)                   any other triangles

Layout (metres): the road runs north-south at x = 0, the forecourt is x 3..16, the canopy x 5.7..14.3,
the pump islands at x = 10 (z = -3 and +3, pump 2 is the +3 one), the shop x 16..25, z -6..6 with
its door in the middle of the west wall. Positions the intro's hotspots and tests use are unchanged.
"""
import math
import random

import numpy as np

from .road import oriented_box, text_boxes

CONCRETE = (0.95, 0.95, 0.92)
WHITE = (1.6, 1.6, 1.55)
RED = (2.0, 0.28, 0.22)
STEEL = (0.55, 0.56, 0.6)
DARK = (0.08, 0.08, 0.09)
YELLOW = (1.9, 1.5, 0.25)

SHOP = (16.0, -6.0, 25.0, 6.0)
CANOPY = (5.7, -6.8, 14.3, 6.8)
CANOPY_LIGHTS = [(x, z) for x in (7.8, 12.2) for z in (-4.6, 0.0, 4.6)]
FLICKER = 5                         # this canopy tube flickers (index into CANOPY_LIGHTS)


def sign_text(scene, text, centre, facing, px, tint, depth=0.03):
    """Glowing pixel letters on a sign. facing: yaw of the direction the letters face."""
    cs, sn = math.cos(facing), math.sin(facing)
    for (x, y, _), (w, h, d) in text_boxes(text, px, depth):
        # the sign's local x (the reader's right) is (cos f, -sin f) in the world
        c = (centre[0] + cs * x, centre[1] + y, centre[2] - sn * x)
        scene.tris("glow", oriented_box(c, (w, h, d), facing, tint))


def build(scene):
    rng = random.Random(7)
    _ground(scene)
    _canopy(scene)
    for iz in (-3.0, 3.0):
        _pump_island(scene, iz, rng)
    _shop(scene, rng)
    _sign_pole(scene)
    _yard(scene, rng)


def _ground(scene):
    scene.box("asphalt", (9.6, -0.03, 0.0), (13.2, 0.06, 30.0), (0.85, 0.85, 0.85))          # forecourt
    scene.box("concrete", (10.0, -0.005, 0.0), (8.6, 0.02, 13.6), (0.75, 0.75, 0.72))       # slab under the canopy
    scene.box("concrete", (15.6, 0.07, 0.0), (1.2, 0.14, 13.0), CONCRETE)                   # walkway along the shop
    scene.box("concrete", (15.0, 0.07, 0.0), (0.12, 0.16, 13.0), (1.2, 1.2, 1.15))          # kerb
    for z in (-12.0, -10.0, -8.0, 8.0, 10.0, 12.0):                                         # parking bays
        scene.box("tile", (14.0, 0.002, z), (3.0, 0.004, 0.08), (1.3, 1.3, 1.25))


def _canopy(scene):
    x0, z0, x1, z1 = CANOPY
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    w, d = x1 - x0, z1 - z0
    scene.box("ceiling", (cx, 4.42, cz), (w, 0.06, d), (1.2, 1.2, 1.2))                     # underside
    scene.box("metal", (cx, 4.80, cz), (w, 0.7, d), WHITE)                                  # deck
    # fascia: white corrugated band with a glowing red stripe all round
    for c, s in (((cx, 4.75, z0), (w + 0.2, 0.95, 0.12)), ((cx, 4.75, z1), (w + 0.2, 0.95, 0.12)),
                 ((x0, 4.75, cz), (0.12, 0.95, d + 0.2)), ((x1, 4.75, cz), (0.12, 0.95, d + 0.2))):
        scene.box("corrugated", c, s, (1.9, 1.9, 1.85))
    for c, s in (((cx, 4.48, z0 - 0.07), (w + 0.2, 0.16, 0.02)), ((cx, 4.48, z1 + 0.07), (w + 0.2, 0.16, 0.02)),
                 ((x0 - 0.07, 4.48, cz), (0.02, 0.16, d + 0.2)), ((x1 + 0.07, 4.48, cz), (0.02, 0.16, d + 0.2))):
        scene.glow(c, s, (1.7, 0.18, 0.12))
    sign_text(scene, "GAS", (x0 - 0.08, 4.86, cz), -math.pi / 2, 0.085, (1.8, 1.8, 1.7))    # toward the road
    sign_text(scene, "24 HRS", (cx, 4.86, z0 - 0.08), math.pi, 0.06, (1.8, 1.8, 1.7))
    # columns: concrete with yellow crash guards
    for px in (6.4, 13.6):
        for pz in (-6.2, 6.2):
            scene.box("concrete", (px, 2.2, pz), (0.42, 4.4, 0.42), CONCRETE, solid=True)
            scene.box("metal", (px, 0.5, pz), (0.5, 1.0, 0.5), YELLOW)
            for y in (0.25, 0.75):
                scene.box("metal", (px, y, pz), (0.52, 0.12, 0.52), DARK)
    for k, (lx, lz) in enumerate(CANOPY_LIGHTS):
        scene.box("metal", (lx, 4.375, lz), (1.6, 0.05, 0.5), STEEL)                        # light housing
        if k != FLICKER:                                                                    # (the flickering one is dynamic)
            scene.glow((lx, 4.345, lz), (1.4, 0.02, 0.36), (1.25, 1.25, 1.18))
        scene.lights.append((np.array([lx, 4.0, lz], np.float32), np.array((1.35, 1.35, 1.25), np.float32)))


def _pump_island(scene, iz, rng):
    scene.box("concrete", (10.0, 0.09, iz), (1.1, 0.18, 3.4), CONCRETE, solid=True)
    for sz in (-1, 1):                                                                      # rounded ends + bollards
        scene.box("concrete", (10.0, 0.09, iz + sz * 1.85), (0.8, 0.18, 0.3), CONCRETE)
        scene.box("metal", (10.0, 0.6, iz + sz * 1.9), (0.16, 1.0, 0.16), YELLOW, solid=True)
        scene.box("metal", (10.0, 1.12, iz + sz * 1.9), (0.18, 0.04, 0.18), DARK)
    # the pump: plinth, cabinet, glowing displays, brand lightbox on top
    scene.box("metal", (10.0, 0.30, iz), (0.62, 0.24, 1.05), DARK, solid=True)
    scene.box("metal", (10.0, 1.08, iz), (0.56, 1.32, 0.98), (1.7, 1.7, 1.65), solid=True)
    scene.box("metal", (10.0, 0.62, iz), (0.58, 0.18, 1.0), RED)                           # red kick panel
    for sx in (-1, 1):
        fx = 10.0 + sx * 0.285
        scene.box("metal", (fx, 1.42, iz), (0.02, 0.42, 0.62), DARK)                        # display bezel
        scene.glow((fx + sx * 0.006, 1.52, iz), (0.01, 0.11, 0.48), (0.25, 0.95, 0.45))    # sale
        scene.glow((fx + sx * 0.006, 1.34, iz), (0.01, 0.08, 0.48), (0.25, 0.95, 0.45))    # litres
        for k in range(3):                                                                  # grade buttons
            scene.glow((fx + sx * 0.006, 1.02, iz - 0.25 + k * 0.25), (0.01, 0.07, 0.16), (1.6, 0.9, 0.15))
        scene.box("metal", (fx, 0.95, iz + 0.42), (0.05, 0.2, 0.1), DARK)                  # holster
        scene.box("metal", (fx + sx * 0.04, 0.98, iz + 0.42), (0.06, 0.06, 0.18), (0.12, 0.12, 0.12))  # nozzle
        # the hose hangs in a loop from the top of the pump down to the nozzle
        for k in range(7):
            t = k / 6.0
            y = 1.55 - 0.9 * math.sin(math.pi * t) * 0.85 - 0.55 * t
            z = iz + 0.35 + 0.08 * t
            scene.box("wall", (fx + sx * 0.06, y, z), (0.04, 0.16, 0.04), (0.06, 0.06, 0.06))
    scene.box("metal", (10.0, 1.86, iz), (0.62, 0.34, 1.06), WHITE)
    for sx in (-1, 1):
        scene.glow((10.0 + sx * 0.316, 1.86, iz), (0.01, 0.26, 0.96), (1.7, 0.25, 0.18))
        sign_text(scene, "GAS", (10.0 + sx * 0.325, 1.86, iz), sx * math.pi / 2, 0.035, (1.9, 1.9, 1.8))
    sign_text(scene, "2" if iz > 0 else "1", (10.0, 2.17, iz), -math.pi / 2, 0.03, (1.8, 1.8, 1.7))
    scene.box("metal", (10.0, 2.17, iz), (0.03, 0.26, 0.26), DARK)
    # trash can and a windscreen bucket at the island's north end
    scene.box("metal", (10.0, 0.55, iz - 1.45), (0.42, 0.74, 0.42), (0.25, 0.4, 0.3))
    scene.box("metal", (10.0, 0.93, iz - 1.45), (0.46, 0.04, 0.46), DARK)
    scene.box("metal", (10.25, 0.33, iz + 1.4), (0.26, 0.3, 0.26), (0.25, 0.35, 0.9))


def _shop(scene, rng):
    x0, z0, x1, z1 = SHOP
    h, wt = 3.3, 0.22
    wall = (1.05, 1.0, 0.92)
    # walls (concrete above a brick skirt), west wall with door and two big windows
    def wall_piece(c, s, solid=True):
        y0, y1 = c[1] - s[1] / 2, c[1] + s[1] / 2
        if y0 < 0.9:
            b1 = min(0.9, y1)
            scene.box("brick", (c[0], (y0 + b1) / 2, c[2]), (s[0], b1 - y0, s[2]), (0.9, 0.8, 0.75), solid)
            y0 = b1
        if y1 > y0:
            scene.box("concrete", (c[0], (y0 + y1) / 2, c[2]), (s[0], y1 - y0, s[2]), wall, solid)

    wall_piece(((x0 + x1) / 2, h / 2, z0), (x1 - x0, h, wt))
    wall_piece(((x0 + x1) / 2, h / 2, z1), (x1 - x0, h, wt))
    wall_piece((x1, h / 2, 0), (wt, h, z1 - z0))
    for a, b in ((z0, -5.0), (-2.0, -0.65), (0.65, 2.0), (5.0, z1)):
        wall_piece((x0, h / 2, (a + b) / 2), (wt, h, b - a))
    for a, b in ((-5.0, -2.0), (2.0, 5.0)):
        wall_piece((x0, 0.45, (a + b) / 2), (wt, 0.9, b - a))
        scene.box("concrete", (x0, 2.85, (a + b) / 2), (wt, 0.9, b - a), wall)
        for y in (0.92, 2.38):                                                              # window frames
            scene.box("metal", (x0, y, (a + b) / 2), (0.1, 0.06, b - a), DARK)
        for zz in (a + 0.03, (a + b) / 2, b - 0.03):
            scene.box("metal", (x0, 1.65, zz), (0.1, 1.5, 0.06), DARK)
    scene.box("concrete", (x0, 2.9, 0), (wt, 0.8, 1.3), wall)                              # over the door
    for zz in (-0.68, 0.68):
        scene.box("metal", (x0, 1.25, zz), (0.12, 2.5, 0.06), DARK)                        # door frame
    scene.box("metal", (x0, 2.52, 0), (0.12, 0.06, 1.42), DARK)
    # roof: corrugated fascia with the shop's name, an AC unit
    scene.box("concrete", ((x0 + x1) / 2, h + 0.08, 0), (x1 - x0 + 0.3, 0.16, z1 - z0 + 0.3), (0.5, 0.5, 0.52))
    scene.box("corrugated", (x0 - 0.12, h - 0.1, 0), (0.08, 0.75, z1 - z0 + 0.3), (1.0, 0.32, 0.25))
    sign_text(scene, "FOOD  COFFEE", (x0 - 0.17, h - 0.1, 0), -math.pi / 2, 0.075, (1.9, 1.75, 1.35))
    scene.box("metal", (21.5, h + 0.55, 2.5), (1.4, 0.8, 1.0), STEEL)
    scene.box("metal", (21.5, h + 0.96, 2.5), (1.0, 0.04, 0.7), DARK)
    scene.box("ceiling", ((x0 + x1) / 2, h - 0.02, 0), (x1 - x0, 0.04, z1 - z0))
    scene.box("tile", ((x0 + x1) / 2, 0.005, 0), (x1 - x0, 0.01, z1 - z0), (1.1, 1.1, 1.05))
    # neon OPEN sign hanging in the window, a lamp over the door
    scene.box("metal", (x0 + 0.15, 2.15, -3.5), (0.03, 0.42, 1.25), (0.05, 0.05, 0.06))
    sign_text(scene, "OPEN", (x0 + 0.12, 2.15, -3.5), -math.pi / 2, 0.055, (2.0, 0.25, 0.2))
    scene.glow((x0 - 0.2, 2.62, 0), (0.18, 0.06, 0.3), (1.6, 1.5, 1.2))
    scene.lights.append((np.array([x0 - 0.8, 2.5, 0.0], np.float32), np.array((0.9, 0.85, 0.7), np.float32)))
    # inside: ceiling lights, counter, register, coffee machine
    for lz in (-2.5, 2.5):
        scene.glow((20.0, h - 0.05, lz), (2.4, 0.03, 0.35), (1.25, 1.25, 1.2))
        scene.lights.append((np.array([20.0, 2.9, lz], np.float32), np.array((1.4, 1.4, 1.3), np.float32)))
    scene.box("wood", (21.4, 0.5, 0.5), (0.7, 1.0, 4.0), (0.8, 0.6, 0.5), solid=True)
    scene.box("tile", (21.4, 1.02, 0.5), (0.8, 0.04, 4.1), (1.2, 1.2, 1.2))
    scene.box("metal", (21.45, 1.17, 1.9), (0.4, 0.26, 0.35), (0.3, 0.3, 0.32))
    scene.glow((21.24, 1.26, 1.9), (0.01, 0.06, 0.2), (0.4, 1.0, 0.5))
    scene.box("metal", (21.5, 1.27, -1.0), (0.4, 0.46, 0.35), (0.25, 0.25, 0.28))
    scene.box("wall", (21.35, 1.12, -1.0), (0.14, 0.16, 0.14), (0.4, 0.25, 0.15))
    scene.glow((21.28, 1.42, -1.1), (0.01, 0.03, 0.03), (2.0, 0.2, 0.1))
    scene.box("wood", (24.7, 1.9, 0.5), (0.2, 0.6, 3.0), (0.5, 0.4, 0.35))                 # cigarettes behind the counter
    for k in range(10):
        scene.box("wall", (24.55, 1.75 + (k % 2) * 0.28, -0.7 + (k // 2) * 0.5), (0.12, 0.2, 0.42),
                  rng.choice([(1.6, 1.5, 1.4), (1.5, 0.4, 0.3), (0.4, 0.6, 1.4)]))
    palette = [(1.6, 0.4, 0.3), (0.4, 0.8, 1.6), (1.6, 1.4, 0.3), (0.4, 1.4, 0.5), (1.4, 1.4, 1.4)]
    for sz in (-3.2, 3.2):
        scene.box("metal", (18.6, 0.8, sz), (0.6, 1.6, 2.6), (0.6, 0.6, 0.62), solid=True)
        for y in (0.45, 0.9, 1.35):
            for k in range(7):
                scene.box("wall", (18.6 + rng.choice((-0.2, 0.2)), y + 0.13, sz - 1.1 + k * 0.36),
                          (0.18, 0.26, 0.26), rng.choice(palette))
    scene.box("metal", (24.55, 1.0, -2.0), (0.7, 2.0, 5.0), (0.7, 0.7, 0.75), solid=True)  # drink coolers
    scene.glow((24.19, 1.05, -2.0), (0.01, 1.7, 4.6), (0.22, 0.28, 0.34))
    for k in range(4):
        scene.box("metal", (24.18, 1.05, -4.0 + k * 1.33), (0.02, 1.75, 0.05), STEEL)
    scene.lights.append((np.array([23.3, 1.4, -2.0], np.float32), np.array((0.35, 0.45, 0.6), np.float32)))
    # outside the shop: ice chest, propane cage, a payphone
    scene.box("metal", (15.5, 0.55, 1.6), (1.0, 1.1, 0.65), (1.7, 1.7, 1.8), solid=True)
    sign_text(scene, "ICE", (14.99, 0.8, 1.6), -math.pi / 2, 0.06, (0.6, 1.1, 1.9))
    scene.box("metal", (15.5, 0.7, -2.6), (0.75, 1.4, 1.1), (0.5, 0.5, 0.52), solid=True)
    for k in range(6):
        scene.box("metal", (15.1, 0.7, -3.1 + k * 0.2), (0.02, 1.38, 0.02), DARK)
    for k in range(3):
        scene.box("metal", (15.5, 0.25 + k * 0.4, -2.6), (0.32, 0.36, 0.32), (0.9, 0.9, 0.95))
    scene.box("metal", (15.5, 0.6, -1.0), (0.4, 1.2, 0.35), (0.3, 0.45, 0.3), solid=True)  # trash
    scene.box("metal", (15.6, 1.1, 4.8), (0.1, 2.2, 0.1), STEEL, solid=True)               # payphone
    scene.box("metal", (15.45, 1.45, 4.8), (0.25, 0.6, 0.45), (0.35, 0.35, 0.4))
    scene.glow((15.32, 1.75, 4.8), (0.01, 0.08, 0.3), (0.5, 0.7, 1.2))


def _sign_pole(scene):
    x, z = 4.6, -11.5
    scene.box("metal", (x, 3.9, z), (0.35, 7.8, 0.35), (0.55, 0.55, 0.58), solid=True)
    scene.box("concrete", (x, 0.25, z), (0.9, 0.5, 0.9), CONCRETE, solid=True)
    scene.box("metal", (x, 8.0, z), (0.5, 1.9, 3.2), (0.45, 0.45, 0.48))                   # lightbox
    for sx in (-1, 1):
        fx = x + sx * 0.26
        f = sx * math.pi / 2
        scene.glow((fx, 8.45, z), (0.01, 0.9, 3.0), (1.8, 1.75, 1.65))
        sign_text(scene, "GAS", (fx + sx * 0.02, 8.45, z), f, 0.11, (1.9, 0.22, 0.16))
        scene.glow((fx, 7.5, z), (0.01, 0.75, 3.0), (0.05, 0.05, 0.06))
        sign_text(scene, "REG 2.89", (fx + sx * 0.02, 7.5, z), f, 0.065, (1.9, 1.5, 0.3))
    scene.lights.append((np.array([x - 1.0, 7.6, z], np.float32), np.array((1.3, 0.6, 0.5), np.float32)))


def _yard(scene, rng):
    # behind the shop: a dumpster, a stack of tyres, an air pump, crates
    scene.box("corrugated", (26.8, 0.75, -3.5), (1.6, 1.5, 2.8), (0.25, 0.42, 0.28), solid=True)
    scene.box("metal", (26.8, 1.53, -3.5), (1.7, 0.06, 2.9), (0.18, 0.3, 0.2))
    for k in range(4):
        scene.box("wall", (26.4, 0.11 + k * 0.22, 3.5 + (k % 2) * 0.06), (0.7, 0.2, 0.7), (0.07, 0.07, 0.07))
    scene.box("metal", (14.8, 0.6, -9.5), (0.5, 1.2, 0.4), RED, solid=True)
    sign_text(scene, "AIR", (14.54, 0.95, -9.5), -math.pi / 2, 0.04, (1.9, 1.9, 1.8))
    for k in range(3):
        scene.box("wood", (26.6, 0.3 + k * 0.6 if k < 2 else 0.3, 1.0 + (k == 2) * 0.7), (0.6, 0.6, 0.6), (0.8, 0.6, 0.45))
