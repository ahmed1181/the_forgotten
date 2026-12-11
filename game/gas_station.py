"""The GAS-N-GO at the west end of the forest road (Episode 1): the prologue and the night-2 shopping trip.

The forecourt, canopy, pumps, sign pole and back yard are the original intro's (game/station.py), built in
that module's own frame: the road along local z at local x = 0, the forecourt toward +x, the shop at
local x 16..25, z -6..6 with its door in the wall that faces the road. Here that frame is turned so it sits
on the north side of the episode's east-west road:

    world x = X0 - local z        world z = road_z + local x        (a quarter turn: props add 90 degrees)

The shop inside is new: a counter with the clerk, gondola shelves, an open dairy case, drink coolers, a
coffee corner and a fruit stand, stocked with Poly Haven groceries. The things you can buy on night 2
(milk, bread, eggs, coffee, batteries) are ordinary layout items, listed by `items()`; the pump, the counter
and the coffee machine are hotspots (`hotspots()`).
"""
import math
import random

import numpy as np

from . import items as _items
from . import station
from .road import oriented_box

DEFAULT = dict(x=-120.0)
BUCKET = "station"                            # its own draw batch: only drawn within VIEW metres (Game)
VIEW = 85.0                                   # (outdoor fog is ~99% at 80 m: no visible pop-in)
SHOP = station.SHOP                           # (16, -6, 25, 6) local
SHOP_DOOR = (16.0, 0.0)                       # local (x, z): the open doorway in the front wall
PUMP = (10.0, 3.0)                            # pump 2 (local), the one you use
CAR_AT_PUMP = (7.6, 3.0)                      # where your car stands at pump 2 (local x, z)
CLERK = (21.6, 3.2)
COUNTER = (20.6, 1.4, 5.85)                   # local x, z from, z to (up to the side wall)
TILE = (1.15, 1.15, 1.1)
SHELF = (0.95, 0.96, 1.0)
COFFEE_TINT = (0.75, 0.5, 0.38)               # Kenney's tin can, made into a coffee tin

# what you can buy on night 2: id -> (name, local position (x, y, z), local yaw degrees)
GOODS = {
    "milk":      ("MILK",      (24.28, 1.37, -5.0), 90.0),
    "eggs":      ("EGGS",      (24.3, 0.92, -4.2), 90.0),
    "bread":     ("BREAD",     (18.9, 1.42, -1.62), 0.0),
    "coffee":    ("COFFEE",    (19.6, 0.99, -5.62), 0.0),
    "batteries": ("BATTERIES", (20.38, 1.32, 4.75), -90.0),
}
SHOPPING_LIST = ("milk", "bread", "eggs", "coffee", "batteries")
# goods drawn as Kenney Food Kit models: id -> (model, height in metres[, tint]); the rest are boxes
GOODS_MODELS = {"milk": ("carton", 0.25), "bread": ("loaf", 0.13), "coffee": ("can", 0.15, COFFEE_TINT)}
# LAST ROUND, the arcade cabinet by the front window (game/minigame), facing into the shop (local +x)
ARCADE = (16.53, 3.35)                        # local x, z of its middle
ARCADE_D, ARCADE_W = 0.75, 0.72               # depth (local x), width (local z)
SCREEN = (ARCADE[0] + 0.19, 1.45)             # local x of the glass, height of its middle
# SKY CANYON, the plane game (game/skycanyon), next to it
SKY = (16.53, 4.4)
POSTER = (24.86, 0.95, 1.65)                  # on the back wall behind the counter: local x, z, height
TOKEN = (20.42, 1.045, 2.12)                  # an arcade token left on the counter


def spec(style):
    return dict(DEFAULT, **(style.get("station") or {}))


def to_world(st, road_z, lx, lz):
    return st["x"] - lz, road_z + lx


def world_rect(st, road_z, margin=0.0):
    """(x0, z0, x1, z1) of the whole station lot in the world (for keeping trees out)."""
    x = st["x"]
    return (x - 15.0 - margin, road_z + 3.0 - margin, x + 15.0 + margin, road_z + 30.0 + margin)


def forecourt(st, road_z):
    """Where you may stop the car and get out (world rect)."""
    x = st["x"]
    return (x - 13.0, road_z + 3.2, x + 13.0, road_z + 16.0)


def shop_rect(st, road_z):
    x0, z0 = to_world(st, road_z, SHOP[0], SHOP[3])
    x1, z1 = to_world(st, road_z, SHOP[2], SHOP[1])
    return (min(x0, x1), min(z0, z1), max(x0, x1), max(z0, z1))


# ---------------------------------------------------------------------------------------------- the frame
class _Scene:
    """The intro station's scene interface (box / glow / tris / lights), turned into the episode world."""

    def __init__(self, world, yid, st, road_z):
        self.world, self.yid = world, yid
        self.x0, self.road_z = st["x"], road_z
        self.lights = []

    def pos(self, c):
        return (self.x0 - c[2], c[1], self.road_z + c[0])

    @staticmethod
    def size(s):
        return (s[2], s[1], s[0])

    def box(self, material, c, s, tint=(1.0, 1.0, 1.0), solid=False):
        self.world._add(self.yid, material, self.pos(c), self.size(s), tint)
        if solid:
            self.world._collide(0, self.pos(c), self.size(s))

    def glow(self, c, s, tint):
        self.world._add(self.yid, "glow", self.pos(c), self.size(s), tint)

    def tris(self, material, verts):
        v = np.array(verts, np.float32)
        out = v.copy()
        out[:, 0] = self.x0 - v[:, 2]
        out[:, 2] = self.road_z + v[:, 0]
        out[:, 3] = -v[:, 5]
        out[:, 5] = v[:, 3]
        self.world._tris[self.yid][material].append(out)

    def prop(self, asset, lx, lz, yaw=0.0, y=0.0, **kw):
        """A Poly Haven model at a local position; yaw in degrees in the local frame."""
        wx, wz = self.x0 - lz, self.road_z + lx
        try:
            self.world._place_in(self.yid, 0, 0.0, "prop", wx, wz, 0, dict(asset=asset, yaw=yaw + 90.0, y=y, **kw))
        except Exception as exc:                                  # a missing model must not stop the game
            print(f"[station] {asset}: {exc}")

    def food(self, name, lx, lz, y, h, yaw=0.0, tint=(1.0, 1.0, 1.0)):
        """A Kenney Food Kit model (props "kenney:<name>"), scaled so it stands `h` metres tall."""
        from . import props
        size = props.size_of("kenney:" + name)
        if size is None:                                          # no model: a plain little box
            self.box("wall", (lx, y + h / 2, lz), (h * 0.6, h, h * 0.6), tint)
            return
        self.prop("kenney:" + name, lx, lz, yaw, y=y, scale=h / max(float(size[1]), 1e-3), solid=False, tint=tint)

    def fitted(self, name, lx, lz, y, size, looks, yaw=0.0, solid=False):
        """A Kenney furniture .obj stretched to a box (w, h, d) standing at local (lx, y, lz), turned yaw
        degrees (0 = its front faces local +z). Falls back to one box."""
        from .models import furniture_model
        meshes = furniture_model(name, size, looks)
        if solid:
            self.world._collide(0, self.pos((lx, y + size[1] / 2, lz)), self.size(size if yaw % 180 == 0 else
                                                                               (size[2], size[1], size[0])))
        if not meshes:
            self.box(looks.get("*", ("metal", (1, 1, 1)))[0], (lx, y + size[1] / 2, lz), size,
                     looks.get("*", ("metal", (1, 1, 1)))[1])
            return
        a = math.radians(yaw)
        ca, sa = math.cos(a), math.sin(a)
        for mat, tint, arr in meshes:
            v = np.zeros((len(arr), 9), np.float32)
            x, z = arr[:, 0], arr[:, 2]
            v[:, 0], v[:, 1], v[:, 2] = lx + x * ca + z * sa, y + arr[:, 1], lz - x * sa + z * ca
            nx, nz = arr[:, 3], arr[:, 5]
            v[:, 3], v[:, 4], v[:, 5] = nx * ca + nz * sa, arr[:, 4], -nx * sa + nz * ca
            v[:, 6:9] = tint
            self.tris(mat, v)

    def light(self, c, colour):
        """A point light at a local position (converted with the intro's own lights in build())."""
        self.lights.append((np.array(c, np.float32), np.array(colour, np.float32)))


# ---------------------------------------------------------------------------------------------- build
def build(world, yid, style, road_z):
    """Add the whole station to the world: geometry in the "station" batch (drawn only when you are near,
    see Game._build_draws), collision on level 0, lights in the yard (room `yid`)."""
    from .world import LightSource
    st = spec(style)
    sc = _Scene(world, BUCKET, st, road_z)          # geometry in its own batch; the lights stay in the yard
    rng = random.Random(7)
    station._ground(sc)
    sc.box("asphalt", (6.0, -0.03, 0.0), (6.4, 0.06, 26.0), (0.8, 0.8, 0.8))     # apron down to the road
    station._canopy(sc)
    lx, lz = station.CANOPY_LIGHTS[station.FLICKER]
    sc.glow((lx, 4.345, lz), (1.4, 0.02, 0.36), (1.0, 1.0, 0.95))                  # (the intro flickered it)
    for iz in (-3.0, 3.0):
        station._pump_island(sc, iz, rng)
    _shop_shell(sc)
    _shop_inside(sc, rng)
    station._sign_pole(sc)
    station._yard(sc, rng)
    for pos, col in sc.lights:
        src = LightSource(sc.pos(pos), col, yid, "electric")
        src.electric = True
        world.lights.append(src)
    return sc


def _shop_shell(sc):
    """Walls, windows (with glass), roof, the name over the windows, the door light; outside: ice, propane,
    a trash can, a payphone on the wall, a fire extinguisher by the door."""
    x0, z0, x1, z1 = SHOP
    h, wt = 3.3, 0.22
    wall = (1.05, 1.0, 0.92)

    def wall_piece(c, s, solid=True):
        y0, y1 = c[1] - s[1] / 2, c[1] + s[1] / 2
        if y0 < 0.9:
            b1 = min(0.9, y1)
            sc.box("brick", (c[0], (y0 + b1) / 2, c[2]), (s[0], b1 - y0, s[2]), (0.9, 0.8, 0.75), solid)
            y0 = b1
        if y1 > y0:
            sc.box("concrete", (c[0], (y0 + y1) / 2, c[2]), (s[0], y1 - y0, s[2]), wall, solid)

    wall_piece(((x0 + x1) / 2, h / 2, z0), (x1 - x0, h, wt))
    wall_piece(((x0 + x1) / 2, h / 2, z1), (x1 - x0, h, wt))
    wall_piece((x1, h / 2, 0), (wt, h, z1 - z0))
    for a, b in ((z0, -5.0), (-2.0, -0.65), (0.65, 2.0), (5.0, z1)):
        wall_piece((x0, h / 2, (a + b) / 2), (wt, h, b - a))
    for a, b in ((-5.0, -2.0), (2.0, 5.0)):
        wall_piece((x0, 0.45, (a + b) / 2), (wt, 0.9, b - a))
        sc.box("concrete", (x0, 2.85, (a + b) / 2), (wt, 0.9, b - a), wall, solid=True)
        sc.world._collide(0, sc.pos((x0, 1.65, (a + b) / 2)), sc.size((wt, 1.5, b - a)))   # the glass
        sc.box("glass", (x0, 1.65, (a + b) / 2), (0.02, 1.5, b - a))
        for y in (0.92, 2.38):
            sc.box("metal", (x0, y, (a + b) / 2), (0.1, 0.06, b - a), station.DARK)
        for zz in (a + 0.03, (a + b) / 2, b - 0.03):
            sc.box("metal", (x0, 1.65, zz), (0.1, 1.5, 0.06), station.DARK)
    # over the door (not solid: collision is 2D, a solid lintel would close the doorway)
    sc.box("concrete", (x0, 2.9, 0), (wt, 0.8, 1.3), wall)
    for zz in (-0.68, 0.68):
        sc.box("metal", (x0, 1.25, zz), (0.12, 2.5, 0.06), station.DARK)
    sc.box("metal", (x0, 2.52, 0), (0.12, 0.06, 1.42), station.DARK)
    sc.box("concrete", ((x0 + x1) / 2, h + 0.08, 0), (x1 - x0 + 0.3, 0.16, z1 - z0 + 0.3), (0.5, 0.5, 0.52))
    sc.box("corrugated", (x0 - 0.12, h - 0.1, 0), (0.08, 0.75, z1 - z0 + 0.3), (1.0, 0.32, 0.25))
    station.sign_text(sc, "GAS-N-GO   FOOD  COFFEE", (x0 - 0.17, h - 0.1, 0), -math.pi / 2, 0.07,
                      (1.9, 1.75, 1.35))
    sc.box("metal", (21.5, h + 0.55, 2.5), (1.4, 0.8, 1.0), station.STEEL)          # AC unit on the roof
    sc.box("metal", (21.5, h + 0.96, 2.5), (1.0, 0.04, 0.7), station.DARK)
    sc.box("ceiling", ((x0 + x1) / 2, h - 0.02, 0), (x1 - x0, 0.04, z1 - z0))
    sc.box("tile", ((x0 + x1) / 2, 0.005, 0), (x1 - x0, 0.01, z1 - z0), TILE)
    sc.box("metal", (x0 + 0.15, 2.15, -3.5), (0.03, 0.42, 1.25), (0.05, 0.05, 0.06))
    station.sign_text(sc, "OPEN", (x0 + 0.12, 2.15, -3.5), -math.pi / 2, 0.055, (2.0, 0.25, 0.2))
    sc.glow((x0 - 0.2, 2.62, 0), (0.18, 0.06, 0.3), (1.6, 1.5, 1.2))
    sc.light((x0 - 0.8, 2.5, 0.0), (0.9, 0.85, 0.7))
    # outside: ice chest, propane cage, trash can, payphone, extinguisher
    sc.box("metal", (15.5, 0.55, 1.6), (1.0, 1.1, 0.65), (1.7, 1.7, 1.8), solid=True)
    station.sign_text(sc, "ICE", (14.99, 0.8, 1.6), -math.pi / 2, 0.06, (0.6, 1.1, 1.9))
    sc.box("metal", (15.5, 0.7, -2.6), (0.75, 1.4, 1.1), (0.5, 0.5, 0.52), solid=True)
    for k in range(6):
        sc.box("metal", (15.1, 0.7, -3.1 + k * 0.2), (0.02, 1.38, 0.02), station.DARK)
    for k in range(3):
        sc.box("metal", (15.5, 0.25 + k * 0.4, -2.6), (0.32, 0.36, 0.32), (0.9, 0.9, 0.95))
    sc.prop("metal_trash_can", 15.4, -1.05, 90.0, scale=0.55,
            only=["metal_trash_can", "metal_trash_can_lid"])
    sc.prop("korean_public_payphone_01", 15.72, 5.5, 90.0, y=0.95, solid=False)    # (faces the forecourt)
    sc.box("metal", (15.55, 0.48, 5.5), (0.3, 0.95, 0.5), (0.3, 0.3, 0.33), solid=True)


def _shelf_unit(sc, x0, x1, zc, depth, height, levels, two_sided=True):
    """Metal store shelving along local x: base, back panel, shelf boards at `levels` (top surfaces)."""
    cx, length = (x0 + x1) / 2, x1 - x0
    sc.box("wall", (cx, 0.06, zc), (length, 0.12, depth), (0.25, 0.26, 0.28), solid=True)
    sc.box("wall", (cx, height / 2, zc), (length, height, 0.04), SHELF)
    sc.world._collide(0, sc.pos((cx, height / 2, zc)), sc.size((length, height, depth)))
    for y in levels:
        sc.box("wall", (cx, y - 0.015, zc), (length, 0.03, depth), SHELF)
        for side in ((-1, 1) if two_sided else (1,)):
            sc.box("wall", (cx, y + 0.03, zc + side * depth / 2), (length, 0.06, 0.012), (0.9, 0.2, 0.15))  # price strip
    for x in (x0, x1):
        sc.box("wall", (x, height / 2, zc), (0.04, height, depth), SHELF)


def _row(sc, rng, x0, x1, y, z, names, h, step):
    """A row of Kenney food models along local x on a shelf at height y (a jar, a bag, a bottle...)."""
    x = x0 + step / 2
    k = 0
    while x <= x1 - step / 2:
        sc.food(names[k % len(names)], x, z, y, h, yaw=rng.uniform(-12, 12))
        x += step
        k += 1


def _products(sc, rng, x0, x1, y, z_front, facing, palette, size=(0.16, 0.24, 0.12), gap=0.03, skip=()):
    """A row of plain product boxes on a shelf (cereal, snacks, cans): front edge at z_front, facing +-z."""
    w, h, d = size
    x = x0 + w / 2
    while x + w / 2 <= x1:
        if not any(a <= x <= b for a, b in skip):
            hh = h * rng.uniform(0.85, 1.1)
            col = rng.choice(palette)
            zc = z_front - facing * d / 2
            sc.box("wall", (x, y + hh / 2, zc), (w, hh, d), col)
            sc.box("wall", (x, y + hh * 0.62, z_front + facing * 0.002), (w * 0.8, hh * 0.28, 0.004),
                   (1.5, 1.45, 1.35) if rng.random() < 0.6 else (0.2, 0.2, 0.22))       # the label
        x += w + gap


PALETTE = [(1.5, 0.35, 0.25), (0.35, 0.65, 1.4), (1.5, 1.25, 0.3), (0.35, 1.1, 0.45), (1.3, 1.3, 1.3),
           (1.2, 0.5, 1.0), (0.9, 0.55, 0.25)]


def _shop_inside(sc, rng):
    x0, z0, x1, z1 = SHOP
    h = 3.3
    # ceiling lights
    for lx in (17.8, 20.9):                      # (the second row in front of the clerk: lights his face)
        for lz in (-2.6, 2.6):
            sc.glow((lx, h - 0.05, lz), (2.2, 0.03, 0.32), (1.25, 1.25, 1.2))
            sc.light((lx, 2.85, lz), (1.15, 1.15, 1.1))

    # --- the counter, the register, the clerk's side
    cx, ca, cb = COUNTER
    zc, length = (ca + cb) / 2, cb - ca
    sc.box("wood", (cx, 0.5, zc), (0.7, 1.0, length), (0.75, 0.55, 0.45), solid=True)
    sc.box("tile", (cx, 1.02, zc), (0.8, 0.04, length + 0.1), (1.2, 1.2, 1.2))
    sc.box("metal", (cx - 0.36, 0.5, zc), (0.02, 0.9, length - 0.2), (0.55, 0.12, 0.1))  # front panel
    sc.box("wood", (22.95, 0.5, 1.25), (3.9, 1.0, 0.3), (0.6, 0.45, 0.38), solid=True)    # closes the back
    sc.prop("CashRegister_01", cx + 0.05, 2.65, -90.0, y=1.04, scale=0.55, solid=False)
    sc.box("metal", (cx - 0.15, 1.08, 3.45), (0.22, 0.04, 0.3), (0.12, 0.12, 0.13))     # card reader
    sc.glow((cx - 0.16, 1.105, 3.45), (0.12, 0.005, 0.08), (0.3, 0.9, 0.5))
    # battery / gum rack on the counter (the batteries you buy stand here)
    sc.box("metal", (20.38, 1.18, 4.75), (0.3, 0.28, 0.5), (0.2, 0.2, 0.22))
    for k in range(4):
        sc.box("wall", (20.25, 1.11 + (k % 2) * 0.14, 4.6 + (k // 2) * 0.22), (0.03, 0.1, 0.16),
               (1.6, 0.7, 0.2) if k % 2 else (0.3, 0.9, 1.4))
    # behind the clerk: cigarettes and a back counter
    sc.box("wood", (24.7, 1.9, 3.4), (0.3, 1.4, 3.6), (0.5, 0.4, 0.35), solid=True)
    for k in range(18):
        sc.box("wall", (24.53, 1.4 + (k % 3) * 0.42, 1.9 + (k // 3) * 0.55), (0.04, 0.3, 0.45),
               rng.choice([(1.6, 1.5, 1.4), (1.5, 0.4, 0.3), (0.4, 0.6, 1.4), (1.3, 1.2, 0.4)]))
    sc.box("wood", (24.55, 0.45, 3.4), (0.6, 0.9, 3.6), (0.55, 0.42, 0.36), solid=True)
    sc.prop("korean_fire_extinguisher_01", 24.6, 5.6, -90.0, solid=False)

    # --- coffee corner by the side wall
    sc.box("wood", (18.0, 0.45, 5.62), (1.6, 0.9, 0.6), (0.4, 0.3, 0.26), solid=True)
    sc.box("tile", (18.0, 0.92, 5.62), (1.65, 0.04, 0.64), (0.3, 0.3, 0.32))
    # the coffee machine (Kenney Furniture Kit, CC0), facing into the shop; a carafe warmer beside it
    machine = {"metalMedium": ("wall", (0.16, 0.16, 0.17)), "metal": ("wall", (0.1, 0.1, 0.11)),
               "carpetWhite": ("wall", (1.6, 1.55, 1.5)), "*": ("metal", (0.3, 0.3, 0.32))}
    sc.fitted("kitchenCoffeeMachine", 17.45, 5.68, 0.94, (0.42, 0.52, 0.38), machine, yaw=180.0)
    sc.glow((17.45, 1.36, 5.485), (0.16, 0.04, 0.005), (1.6, 0.4, 0.15))                # the "ready" light
    sc.box("metal", (18.0, 0.96, 5.7), (0.36, 0.04, 0.26), (0.12, 0.12, 0.13))          # warmer plate
    for k in range(2):                                                                   # two glass carafes
        sc.box("glass", (17.92 + k * 0.17, 1.05, 5.68), (0.12, 0.14, 0.12))
        sc.box("wall", (17.92 + k * 0.17, 1.02, 5.68), (0.11, 0.07, 0.11), (0.12, 0.06, 0.03))   # the coffee
        sc.box("metal", (17.92 + k * 0.17, 1.13, 5.68), (0.1, 0.03, 0.1), (0.1, 0.1, 0.1) if k else (1.2, 0.4, 0.1))
    for k in range(3):                                                                   # lidded paper cups
        sc.food("cup-coffee", 18.4 + k * 0.13, 5.5, 0.94, 0.1, yaw=k * 40.0)
    for k in range(2):
        sc.box("wall", (18.62 + k * 0.1, 1.04, 5.75), (0.085, 0.2, 0.085), (1.5, 1.45, 1.4))   # cup stacks
    station.sign_text(sc, "COFFEE", (18.0, 1.9, 5.88), math.pi, 0.04, (1.9, 1.3, 0.5))
    sc.box("metal", (18.0, 1.9, 5.9), (1.0, 0.25, 0.02), (0.08, 0.06, 0.05))

    # --- gondola A in the middle (both sides) and wall shelving B along the side wall
    levels = (0.14, 0.56, 0.98, 1.4)
    _shelf_unit(sc, 17.6, 21.2, -2.0, 0.9, 1.55, levels)
    # front (aisle) side: cereal boxes at the bottom, bags of chips, then jars and spreads
    _products(sc, rng, 17.65, 21.15, levels[0], -1.56, 1, PALETTE)
    _row(sc, rng, 17.7, 21.1, levels[1], -1.72, ("bag",), 0.26, 0.2)
    _row(sc, rng, 17.7, 21.1, levels[2], -1.68, ("peanut-butter", "honey", "peanut-butter"), 0.12, 0.13)
    # back side: cleaning stuff at the bottom, oil / ketchup / mustard, then tinned food
    _products(sc, rng, 17.65, 21.15, levels[0], -2.44, -1, PALETTE, size=(0.12, 0.2, 0.1))
    _row(sc, rng, 17.7, 21.1, levels[1], -2.3, ("bottle-oil", "bottle-ketchup", "bottle-musterd"), 0.24, 0.11)
    _row(sc, rng, 17.7, 21.1, levels[2], -2.3, ("can", "can-small", "can"), 0.11, 0.13)
    # top shelf, aisle side: loaves of bread (one is the one you buy) and candy
    for k in range(6):
        bx = 17.85 + k * 0.5
        if abs(bx - GOODS["bread"][1][0]) < 0.2:
            continue
        sc.food("loaf", bx, -1.66, levels[3], 0.13, yaw=90.0 + rng.uniform(-6, 6))
    for k in range(3):                                                                   # cans, back side top
        sc.prop("russian_food_cans_01", 18.0 + k * 1.1, -2.2, 0.0, y=1.4, solid=False)
    sc.prop("bleach_bottle", 20.6, -2.3, 180.0, y=1.4, solid=False)
    sc.prop("multi_cleaner_bottle", 20.9, -2.3, 180.0, y=1.4, solid=False)
    _shelf_unit(sc, 17.0, 21.6, -5.67, 0.45, 1.95, (0.14, 0.56, 0.98, 1.4, 1.8), two_sided=False)
    for y in (0.14, 0.56, 1.4):
        _products(sc, rng, 17.05, 21.55, y, -5.46, 1, PALETTE, size=(0.2, 0.3, 0.08))
    # coffee tins on the 0.98 shelf (one is yours)
    for k in range(14):
        tx = 17.15 + k * 0.32
        if abs(tx - GOODS["coffee"][1][0]) < 0.18:
            continue
        sc.food("can", tx, -5.6, 0.98, 0.15, yaw=rng.uniform(-20, 20), tint=COFFEE_TINT)
    for k in range(5):
        sc.prop("plastic_bottle_gallon", 17.3 + k * 0.4, -5.65, 0.0, y=1.8, solid=False, tint=(1.1, 1.15, 1.3))
    sc.prop("long_life_food", 19.9, -5.68, 0.0, y=1.8, solid=False)
    sc.prop("long_life_food", 20.9, -5.68, 0.0, y=1.8, solid=False)
    # candy at the counter
    for k in range(6):
        sc.food("candy-bar" if k % 2 else "chocolate", 20.45, 3.9 + k * 0.1, 1.04, 0.03, yaw=90.0)

    # --- the back wall: an open dairy case (milk, eggs, cheese) and glass-door drink coolers
    dz0, dz1 = -5.8, -3.6
    dzc, dw = (dz0 + dz1) / 2, dz1 - dz0
    case = (0.82, 0.84, 0.88)
    sc.world._collide(0, sc.pos((24.5, 1.0, dzc)), sc.size((0.8, 2.0, dw)))
    sc.box("metal", (24.87, 1.0, dzc), (0.06, 2.0, dw), (0.3, 0.32, 0.36))             # back
    sc.glow((24.83, 1.15, dzc), (0.01, 1.3, dw - 0.12), (0.55, 0.65, 0.72))            # lit back panel
    for zz in (dz0 + 0.03, dz1 - 0.03):                                                  # side panels
        sc.box("wall", (24.5, 1.0, zz), (0.8, 2.0, 0.06), case)
    sc.box("wall", (24.55, 1.96, dzc), (0.7, 0.08, dw), case)                           # canopy
    sc.box("wall", (24.5, 0.2, dzc), (0.8, 0.4, dw - 0.06), (0.25, 0.27, 0.3))          # base
    sc.box("metal", (24.1, 0.22, dzc), (0.04, 0.4, dw), (0.2, 0.3, 0.5))                # kick plate
    sc.box("metal", (24.12, 1.93, dzc), (0.06, 0.14, dw), (0.2, 0.3, 0.5))              # name strip
    station.sign_text(sc, "DAIRY", (24.08, 1.93, dzc), -math.pi / 2, 0.025, (1.9, 1.9, 1.8))
    sc.glow((24.2, 1.86, dzc), (0.04, 0.015, dw - 0.2), (1.3, 1.35, 1.4))              # strip light
    for y in (0.45, 0.9, 1.35):
        d = 0.7 - (y - 0.45) * 0.15                                                       # shelves step back
        sc.box("metal", (24.84 - d / 2, y - 0.01, dzc), (d, 0.02, dw - 0.1), SHELF)
        sc.box("metal", (24.84 - d + 0.01, y + 0.03, dzc), (0.015, 0.06, dw - 0.1), (0.95, 0.2, 0.15))
    sc.light((23.6, 1.3, dzc), (0.45, 0.55, 0.65))
    # milk (Kenney cartons, two sizes) on the top shelf; the one you buy is an item
    for k in range(8):
        mz = dz0 + 0.2 + k * 0.26
        if abs(mz - GOODS["milk"][1][2]) < 0.15:
            continue
        for row in range(2):
            sc.food("carton" if k % 3 else "carton-small", 24.4 + row * 0.2, mz, 1.35,
                    0.25 if k % 3 else 0.17, yaw=rng.uniform(-8, 8))
    # eggs in the middle: open cartons with eggs in them
    for k in range(6):
        ez = dz0 + 0.22 + k * 0.36
        if abs(ez - GOODS["eggs"][1][2]) < 0.17:
            continue
        for row in range(2):
            ex = 24.36 + row * 0.22
            for (cx, cy, cz), s, mat, t in _items.GOODS_BOXES["eggs"][:1 if row == 0 else 3]:
                sc.box(mat, (ex + cz, 0.9 + cy, ez + cx), (s[2], s[1], s[0]), t)
            if row == 0:
                for j in range(6):
                    sc.food("egg", ex + (j % 2 - 0.5) * 0.05, ez - 0.11 + (j // 2) * 0.11, 0.94, 0.05)
    # cheese and butter at the bottom
    for k in range(4):
        sc.prop("CheeseBox_01", 24.3, dz0 + 0.35 + k * 0.5, 90.0, y=0.45, solid=False)
        sc.food("cheese", 24.62, dz0 + 0.35 + k * 0.5, 0.45, 0.07, yaw=rng.uniform(0, 360))

    # drink coolers: a steel cabinet with three glass doors, lit inside, full of bottles and cans
    cz0, cz1 = -3.4, 0.4
    czc, cw = (cz0 + cz1) / 2, cz1 - cz0
    steel = (0.55, 0.57, 0.6)
    sc.world._collide(0, sc.pos((24.55, 1.0, czc)), sc.size((0.7, 2.0, cw)))
    sc.box("metal", (24.88, 1.0, czc), (0.04, 2.0, cw), (0.35, 0.37, 0.4))             # back
    sc.glow((24.85, 1.05, czc), (0.01, 1.7, cw - 0.12), (0.4, 0.48, 0.55))             # lit back
    for zz in (cz0 + 0.03, cz1 - 0.03):
        sc.box("metal", (24.55, 1.0, zz), (0.7, 2.0, 0.06), steel)
    sc.box("metal", (24.55, 2.04, czc), (0.7, 0.12, cw), steel)                         # top
    sc.box("metal", (24.55, 0.07, czc), (0.7, 0.14, cw), (0.15, 0.15, 0.16))            # base grille
    sc.box("wall", (24.22, 2.04, czc), (0.02, 0.1, cw - 0.2), (1.6, 0.35, 0.25))        # brand strip
    station.sign_text(sc, "COLD DRINKS", (24.2, 2.04, czc), -math.pi / 2, 0.03, (1.9, 1.9, 1.8))
    shelves = (0.15, 0.62, 1.09, 1.56)
    for y in shelves[1:]:
        sc.box("metal", (24.55, y - 0.01, czc), (0.6, 0.02, cw - 0.1), (0.7, 0.72, 0.75))  # wire shelves
    doors = 3
    dwid = (cw - 0.12) / doors
    for k in range(doors):
        zc = cz0 + 0.06 + dwid * (k + 0.5)
        sc.box("glass", (24.21, 1.06, zc), (0.02, 1.86, dwid - 0.06))
        for zz in (zc - dwid / 2 + 0.02, zc + dwid / 2 - 0.02):                          # door frames
            sc.box("metal", (24.21, 1.06, zz), (0.05, 1.9, 0.04), (0.2, 0.2, 0.22))
        for yy in (0.13, 1.99):
            sc.box("metal", (24.21, yy, zc), (0.05, 0.05, dwid), (0.2, 0.2, 0.22))
        sc.box("metal", (24.15, 1.1, zc + dwid / 2 - 0.1), (0.04, 0.6, 0.03), station.STEEL)   # handle
    sc.glow((24.27, 1.98, czc), (0.02, 0.015, cw - 0.2), (1.2, 1.3, 1.4))              # strip light
    for r, y in enumerate(shelves):
        if r == 0:                                                                        # 2-litre bottles
            names, h, step = ("soda-bottle",), 0.3, 0.13
        elif r == 3:
            names, h, step = ("soda-can",), 0.12, 0.085
        else:
            names, h, step = ("soda", "soda-bottle", "soda"), 0.2, 0.1
        z = cz0 + 0.14
        while z < cz1 - 0.1:                                                              # (one row: behind
            sc.food(rng.choice(names), 24.45, z, y, h, yaw=rng.uniform(-15, 15))             #  glass, enough)
            z += step
    sc.light((23.4, 1.4, (cz0 + cz1) / 2), (0.35, 0.45, 0.6))

    # --- fruit stand near the door, a wet floor sign
    sc.box("wood", (17.0, 0.38, -3.95), (0.8, 0.76, 1.6), (0.5, 0.38, 0.3), solid=True)
    for k, fruit in enumerate(("food_apple_01", "food_avocado_01", "food_lime_01", "food_pears_asian_01")):
        fz = -4.5 + (k % 2) * 0.75
        fx = 16.8 + (k // 2) * 0.42
        sc.prop("plastic_crate_02", fx, fz, 90.0, y=0.76, solid=False, scale=0.75)
        for j in range(6):
            sc.prop(fruit, fx + rng.uniform(-0.1, 0.1), fz + rng.uniform(-0.15, 0.15), rng.uniform(0, 360),
                    y=0.8, solid=False)
    sc.prop("bananas", 17.0, -3.2, 0.0, y=0.76, solid=False, scale=0.6)
    sc.prop("WetFloorSign_01", 22.4, -0.9, 30.0, solid=False)
    _arcade(sc)
    _sky_cabinet(sc)


def _sky_cabinet(sc):
    """The SKY CANYON cabinet: orange and teal, a flight stick, a sunset painted on its sides. Its screen is
    drawn live (arcade_objects)."""
    cx, cz = SKY
    D, W = ARCADE_D, ARCADE_W
    body, dark, neon = (0.09, 0.24, 0.3), (0.05, 0.04, 0.06), (1.8, 0.75, 0.2)
    sc.box("wood", (cx, 0.45, cz), (D, 0.9, W), body, solid=True)
    sc.box("wood", (cx - 0.12, 1.5, cz), (D - 0.24, 1.2, W - 0.04), body)
    sc.box("metal", (cx + 0.24, 0.97, cz), (0.32, 0.12, W - 0.02), dark)
    sc.box("metal", (cx + 0.36, 0.97, cz), (0.06, 0.06, W - 0.04), (0.5, 0.5, 0.55))
    for side in (-1, 1):
        zz = cz + side * (W / 2 + 0.02)
        sc.box("wood", (cx, 1.05, zz), (D + 0.02, 2.1, 0.04), (0.05, 0.14, 0.18))
        for k, col in enumerate(((0.45, 0.2, 0.5), (0.8, 0.3, 0.4), (1.0, 0.5, 0.25), (1.0, 0.72, 0.3))):      # the sunset
            sc.box("wood", (cx, 1.75 - 0.14 * k, zz + side * 0.0215), (D - 0.1, 0.13, 0.003), col)
        sc.glow((cx + D / 2 + 0.005, 1.05, zz), (0.015, 2.0, 0.05), neon)
        sc.glow((cx, 2.105, zz), (D, 0.012, 0.05), neon)
        sc.glow((cx + 0.3, 1.034, cz + side * 0.2), (0.035, 0.012, 0.035), (1.9, 0.3, 0.2))              # boost buttons
    sc.box("metal", (cx + 0.26, 1.04, cz), (0.11, 0.03, 0.11), (0.12, 0.12, 0.13))                         # the flight stick
    sc.box("metal", (cx + 0.26, 1.12, cz), (0.028, 0.16, 0.028), (0.3, 0.3, 0.33))
    sc.box("metal", (cx + 0.27, 1.23, cz), (0.05, 0.1, 0.045), (0.75, 0.14, 0.1))
    sx = cx + 0.19
    sc.box("metal", (sx - 0.01, SCREEN[1], cz), (0.03, 0.66, W - 0.06), dark)
    sc.box("wood", (cx + 0.02, 2.2, cz), (0.5, 0.3, W), dark)
    sc.glow((cx + 0.275, 2.2, cz), (0.01, 0.24, W - 0.06), (0.36, 0.14, 0.04))
    station.sign_text(sc, "SKY CANYON", (cx + 0.285, 2.2, cz), math.pi / 2, 0.011, (2.0, 1.6, 0.7))
    sc.box("metal", (cx + D / 2 + 0.006, 0.55, cz), (0.012, 0.32, 0.26), (0.32, 0.32, 0.35))
    station.sign_text(sc, "FREE PLAY", (cx + D / 2 + 0.014, 0.55, cz), math.pi / 2, 0.0045, (0.5, 1.6, 0.6), 0.004)
    sc.box("metal", (cx + D / 2 + 0.005, 0.06, cz), (0.01, 0.12, W), (0.2, 0.2, 0.22))
    sc.light((cx + 0.9, 1.5, cz), (0.5, 0.3, 0.18))


def _arcade(sc):
    """The LAST ROUND cabinet: a tall purple cabinet with neon edges, a marquee, a CRT, two light-gun
    pistols on the control panel and a coin door. Its screen and the poster are drawn live
    (arcade_objects)."""
    cx, cz = ARCADE
    D, W = ARCADE_D, ARCADE_W
    body, dark, neon = (0.24, 0.1, 0.3), (0.05, 0.04, 0.06), (1.7, 0.3, 1.25)
    sc.box("wood", (cx, 0.45, cz), (D, 0.9, W), body, solid=True)                      # lower cabinet
    sc.box("wood", (cx - 0.12, 1.5, cz), (D - 0.24, 1.2, W - 0.04), body)               # the monitor housing
    sc.box("metal", (cx + 0.24, 0.97, cz), (0.32, 0.12, W - 0.02), dark)                # control panel
    sc.box("metal", (cx + 0.36, 0.97, cz), (0.06, 0.06, W - 0.04), (0.5, 0.5, 0.55))    # its front edge
    for side in (-1, 1):
        zz = cz + side * (W / 2 + 0.02)
        sc.box("wood", (cx, 1.05, zz), (D + 0.02, 2.1, 0.04), (0.14, 0.06, 0.2))        # side panels
        sc.glow((cx + D / 2 + 0.005, 1.05, zz), (0.015, 2.0, 0.05), neon)                # neon edges
        sc.glow((cx, 2.105, zz), (D, 0.012, 0.05), neon)
        # a light-gun pistol in its holster (blue, orange), with its cable
        gz = cz + side * 0.19
        col = (0.2, 0.45, 1.4) if side < 0 else (1.6, 0.6, 0.15)
        sc.box("metal", (cx + 0.26, 1.08, gz), (0.2, 0.05, 0.045), col)
        sc.box("metal", (cx + 0.2, 1.04, gz), (0.05, 0.1, 0.04), col)
        sc.box("metal", (cx + 0.14, 1.06, gz), (0.1, 0.012, 0.012), (0.05, 0.05, 0.05))
    sc.box("metal", (SCREEN[0] - 0.01, SCREEN[1], cz), (0.03, 0.66, W - 0.06), dark)   # bezel
    sc.glow((SCREEN[0], SCREEN[1], cz), (0.006, 0.54, W - 0.18), (0.03, 0.04, 0.09))    # the dark glass
    # marquee with the name, lit from inside
    sc.box("wood", (cx + 0.02, 2.2, cz), (0.5, 0.3, W), dark)
    sc.glow((cx + 0.275, 2.2, cz), (0.01, 0.24, W - 0.06), (0.32, 0.05, 0.28))
    station.sign_text(sc, "LAST ROUND", (cx + 0.285, 2.2, cz), math.pi / 2, 0.011, (2.0, 1.5, 1.9))
    # coin door, two coin slots, a kick plate
    sc.box("metal", (cx + D / 2 + 0.006, 0.55, cz), (0.012, 0.32, 0.26), (0.32, 0.32, 0.35))
    for zz in (cz - 0.06, cz + 0.06):
        sc.glow((cx + D / 2 + 0.014, 0.6, zz), (0.004, 0.045, 0.014), (1.9, 0.25, 0.12))
    station.sign_text(sc, "25C", (cx + D / 2 + 0.014, 0.48, cz), math.pi / 2, 0.006, (1.6, 1.3, 0.4), 0.004)
    sc.box("metal", (cx + D / 2 + 0.005, 0.06, cz), (0.01, 0.12, W), (0.2, 0.2, 0.22))
    sc.light((cx + 0.9, 1.5, cz), (0.55, 0.22, 0.5))                                    # the screen's glow
    # the poster behind the counter (its picture is drawn live: it changes when you beat the record)
    px, pz, py = POSTER
    sc.box("wood", (px + 0.02, py, pz), (0.02, 0.86, 0.62), (0.08, 0.08, 0.08))


_ARCADE_BAKED = {}                                   # (where, what is shown) -> merged unlit meshes


def _bake_unlit(key, boxes):
    """Many small unlit boxes [(model matrix, tint)] -> one registered mesh per tint (one draw call each
    instead of one per box: the pixel letters on the cabinet and the poster were ~400 draws a frame)."""
    from . import models
    from .meshing import CUBE
    cube = CUBE.reshape(36, 6)
    groups = {}
    for m, tint in boxes:
        groups.setdefault(tuple(tint), []).append(m)
    out = []
    for i, (tint, mats) in enumerate(groups.items()):
        mkey = f"arcade/{key}/{i}"
        if mkey not in models.MESHES:
            parts = []
            for m in mats:
                pos = cube[:, :3] @ m[:3, :3].T + m[:3, 3]
                parts.append(np.hstack([pos, cube[:, 3:6]]))
            models.register_mesh(mkey, np.vstack(parts).astype(np.float32))
        out.append(models.mesh_object(mkey, np.identity(4, np.float32), "wall", tint, emissive=True))
    return out


def arcade_objects(style, road_z, t, high_score=0, record=False, playing=False):
    """Live parts of the cabinet (its attract-mode screen) and of the poster behind the counter, as
    dynamic world objects. Text and the poster are baked into a few meshes (cached); only the moving
    target and crosshair are separate boxes."""
    from .mathutil import scale_matrix, translate
    from .road import text_boxes
    st = spec(style)
    out = []
    baked = []
    blink = (not playing) and int(t * 1.6) % 2 == 0
    origin = tuple(round(float(v), 3) for v in to_world(st, road_z, 0.0, 0.0))
    cache_key = (origin, int(high_score), bool(record), blink, bool(playing))
    cached = _ARCADE_BAKED.get(cache_key)

    def add(lx, y, lz, s, tint, static=False):      # an unlit box at a local position, local size s
        if static and cached is not None:
            return
        wx, wz = to_world(st, road_z, lx, lz)
        size = (s[2], s[1], s[0])
        model = (translate(wx, y, wz) @ scale_matrix(*size)).astype(np.float32)
        if static:
            baked.append((model, tint))
            return
        out.append({"model": model, "scale": size,
                    "material": "wall", "tint": tint, "emissive": True, "dynamic": True})

    def text(msg, lx, y, lz, px, tint, back_wall=False):
        """Letters facing local +x (reader's right = local -z), or -x on the back wall (right = +z)."""
        if cached is not None:
            return
        sign = 1.0 if back_wall else -1.0
        for (x, yy, _), (w, h, d) in text_boxes(msg, px, 0.002):
            add(lx, y + yy, lz + sign * x, (d, h, w), tint, static=True)

    sx, sy = SCREEN
    cz = ARCADE[1]
    x = sx + 0.004
    if not playing:
        # attract mode: a target slides across, its rings pulse, a crosshair hunts it, the high score
        slide = math.sin(t * 0.9) * 0.14
        ring = 0.75 + 0.25 * math.sin(t * 6.0)
        add(x, sy - 0.02, cz + slide, (0.002, 0.24, 0.13), (0.4, 0.4, 0.46))         # body
        add(x, sy + 0.135, cz + slide, (0.002, 0.07, 0.06), (0.4, 0.4, 0.46))        # head
        for r, col in ((0.05, (1.6 * ring, 1.6 * ring, 1.5 * ring)), (0.032, (0.06, 0.06, 0.07)),
                       (0.016, (1.8, 0.4 * ring, 1.2))):
            add(x + 0.0005, sy - 0.0, cz + slide, (0.002, r * 2, r * 2), col)
        hx = math.sin(t * 1.3 + 1.0) * 0.18
        hy = math.sin(t * 1.7) * 0.1
        for c, s in (((0, 0), (0.002, 0.004, 0.05)), ((0, 0), (0.002, 0.05, 0.004))):
            add(x + 0.001, sy + hy, cz + hx, s, (0.4, 1.6, 1.8))
        text(f"HI {high_score:06d}", x + 0.001, sy + 0.22, cz, 0.0065, (1.8, 1.5, 0.4))
        if blink:
            text("INSERT COIN", x + 0.001, sy - 0.22, cz, 0.0065, (1.9, 1.9, 1.9))
    else:
        add(x, sy, cz, (0.002, 0.5, 0.52), (0.5, 0.15, 0.45))
    # SKY CANYON's screen: the sunset street, a ring coming at you, the little plane banking through it
    kx, kz, w2 = SKY[0] + 0.2, SKY[1], (ARCADE_W - 0.18) / 2
    for k, col in enumerate(((0.3, 0.17, 0.5), (0.65, 0.3, 0.55), (1.0, 0.5, 0.45), (1.0, 0.5, 0.45))):
        add(kx, sy + 0.235 - 0.07 * k, kz, (0.002, 0.07, 2 * w2), col, static=True)
    add(kx, sy - 0.135, kz, (0.002, 0.27, 2 * w2), (0.14, 0.14, 0.18), static=True)
    for side in (-1, 1):
        for k, col in enumerate(((0.95, 0.75, 0.3), (0.8, 0.3, 0.26), (0.95, 0.75, 0.3))):
            ww = 0.1 - 0.025 * k
            off = w2 - 0.05 - (0.0875 * k if k < 2 else 0.15)
            add(kx + 0.0005, sy + 0.04 - 0.02 * k, kz + side * off, (0.002, 0.4 - 0.11 * k, ww), col, static=True)
    for k in range(2):                                  # the dashes of the road run toward you
        u = (t * 0.8 + k / 2.0) % 1.0
        add(kx + 0.001, sy - 0.03 - 0.23 * u * u, kz, (0.002, 0.008 + 0.03 * u, 0.004 + 0.012 * u), (1.5, 1.2, 0.2))
    u = (t * 0.35) % 1.0
    rr = 0.015 + 0.11 * u * u
    rz = kz + math.sin(math.floor(t * 0.35) * 2.4) * 0.06
    for k in range(4):
        a = k * math.pi / 2
        up = k % 2
        add(kx + 0.0015, sy + 0.02 + rr * math.sin(a), rz + rr * math.cos(a),
            (0.002, rr * (0.3 if up else 1.6), rr * (1.6 if up else 0.3)), (1.9, 1.3, 0.25))
    pz = kz + math.sin(t * 1.1) * 0.06
    py2 = sy - 0.06 + 0.02 * math.sin(t * 1.7)
    add(kx + 0.002, py2, pz, (0.002, 0.012, 0.15), (1.5, 1.5, 1.5))
    add(kx + 0.0025, py2, pz, (0.002, 0.034, 0.034), (1.5, 0.25, 0.25))
    add(kx + 0.002, py2 + 0.03, pz, (0.002, 0.04, 0.008), (1.5, 1.5, 1.5))
    # the poster (the big flat panels stay boxes: same look; only the letters get baked)
    px, pz, py = POSTER
    if record:
        add(px, py, pz, (0.004, 0.8, 0.56), (0.9, 0.55, 0.08))
        text("NEW", px - 0.003, py + 0.28, pz, 0.016, (0.3, 0.05, 0.05), True)
        text("RECORD", px - 0.003, py + 0.16, pz, 0.012, (0.3, 0.05, 0.05), True)
        add(px - 0.003, py - 0.06, pz, (0.002, 0.18, 0.18), (1.9, 1.7, 0.6))
        text(f"{high_score:06d}", px - 0.003, py - 0.27, pz, 0.011, (0.3, 0.05, 0.05), True)
    else:
        add(px, py, pz, (0.004, 0.8, 0.56), (0.12, 0.03, 0.14))
        text("LAST", px - 0.003, py + 0.28, pz, 0.016, (1.7, 0.35, 1.2), True)
        text("ROUND", px - 0.003, py + 0.16, pz, 0.016, (1.7, 0.35, 1.2), True)
        add(px - 0.003, py - 0.06, pz, (0.002, 0.2, 0.12), (0.08, 0.08, 0.08))
        add(px - 0.004, py - 0.06, pz, (0.002, 0.05, 0.05), (1.6, 1.6, 1.5))
        text("BEAT THE HI SCORE", px - 0.003, py - 0.27, pz, 0.0048, (1.6, 1.4, 0.5), True)
    if cached is None:
        cached = _bake_unlit("%d_%d_%d_%d_%d" % (hash(origin) & 0xffffff, cache_key[1], cache_key[2],
                                                 cache_key[3], cache_key[4]), baked)
        if len(_ARCADE_BAKED) > 64:                   # (a new high score makes a new set; keep it small)
            _ARCADE_BAKED.clear()
        _ARCADE_BAKED[cache_key] = cached
    return out + list(cached)


# ---------------------------------------------------------------------------------------------- data
def items(style, road_z):
    """Layout ITEMS for the goods you buy on night 2 (world positions)."""
    st = spec(style)
    out = []
    for gid, (name, (lx, ly, lz), yaw) in GOODS.items():
        wx, wz = to_world(st, road_z, lx, lz)
        d = dict(id="buy_" + gid, name=name, kind="shop", goods=gid, room="yard", pos=(wx, ly, wz),
                 yaw=yaw + 90.0)
        model = GOODS_MODELS.get(gid)                         # Kenney Food Kit models where there is one
        if model:
            from . import props
            size = props.size_of("kenney:" + model[0])
            if size is not None:
                d.update(prop="kenney:" + model[0], scale=model[1] / float(size[1]))
                if len(model) > 2:
                    d["tint"] = model[2]
        out.append(d)
    wx, wz = to_world(st, road_z, TOKEN[0], TOKEN[2])           # a token for the arcade, by the register
    out.append(dict(id="arcade_token", name="ARCADE TOKEN", kind="token", room="yard", pos=(wx, TOKEN[1], wz),
                    box=(0.045, 0.008, 0.045), tint=(1.7, 1.35, 0.5)))
    return out


def hotspots(style, road_z):
    st = spec(style)

    def at(lx, ly, lz, size):
        wx, wz = to_world(st, road_z, lx, lz)
        return (wx, ly, wz), (size[2], size[1], size[0])

    out = []
    for hid, name, (lx, ly, lz), size in (
            ("pump", "PUMP 2", (PUMP[0], 1.1, PUMP[1]), (0.7, 1.4, 1.0)),
            ("counter", "COUNTER", (COUNTER[0] - 0.1, 1.15, 2.9), (0.5, 0.3, 1.3)),
            ("coffee", "COFFEE", (17.65, 1.2, 5.65), (0.6, 0.6, 0.5)),
            ("arcade", "LAST ROUND", (ARCADE[0] + 0.15, 1.35, ARCADE[1]), (0.5, 1.3, ARCADE_W)),
            ("skycanyon", "SKY CANYON", (SKY[0] + 0.15, 1.35, SKY[1]), (0.5, 1.3, ARCADE_W))):
        pos, s = at(lx, ly, lz, size)
        out.append(dict(id=hid, name=name, room="yard", pos=pos, size=s))
    return out


def clerk_pose(style, road_z):
    """(x, z, yaw) of the clerk behind the counter, facing the customers."""
    st = spec(style)
    x, z = to_world(st, road_z, *CLERK)
    return x, z, math.pi                                    # local -x (toward the door) is world -z


def car_at_pump(style, road_z):
    st = spec(style)
    x, z = to_world(st, road_z, *CAR_AT_PUMP)
    return x, z, math.pi / 2                                # facing east, toward the Hallorans'


def player_start(style, road_z):
    """Night 1 begins here: beside your car at pump 2, looking at the pump."""
    st = spec(style)
    x, z = to_world(st, road_z, 9.0, -1.4)
    return x, z, 195.0


def centre(style, road_z):
    """World (x, z) of the middle of the station lot."""
    x0, z0, x1, z1 = world_rect(spec(style), road_z)
    return (x0 + x1) / 2, (z0 + z1) / 2


def in_shop(style, road_z, x, z):
    x0, z0, x1, z1 = shop_rect(spec(style), road_z)
    return x0 < x < x1 and z0 < z < z1
