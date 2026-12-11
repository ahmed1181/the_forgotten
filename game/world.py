"""The house: geometry, collision, doors, stairs, lights, items, visibility and picking.

Everything is generated from the tables in layout.py. Static geometry is merged into
one mesh per (room, material); animated things (door leaves, flames, items) are kept
as separate "dynamic" objects. All of this is pure NumPy - no OpenGL - so it is
unit-testable.
"""
import math
import random
from collections import defaultdict

import numpy as np

from . import config as C
from . import homekit as _homekit
from . import house as _house
from . import layout
from .furniture import build_piece
from .items import item_boxes
from . import models
from .mathutil import box_model, rot_x, rot_y, rot_z, scale_matrix, translate
from .models import place as place_model
from .meshing import merge
from .textures import MATERIALS

H = C.ROOM_HEIGHT
T = C.WALL_T
EPS = 1e-6
YARD_ID = "yard"


# --------------------------------------------------------------------------- helpers
def rect_minus(rect, holes):
    """Split a rectangle into rectangles that exclude `holes` (all (x0, z0, x1, z1))."""
    parts = [tuple(rect)]
    for hx0, hz0, hx1, hz1 in holes:
        nxt = []
        for x0, z0, x1, z1 in parts:
            if hx1 <= x0 or hx0 >= x1 or hz1 <= z0 or hz0 >= z1:
                nxt.append((x0, z0, x1, z1))
                continue
            if hz0 > z0:
                nxt.append((x0, z0, x1, hz0))
            if hz1 < z1:
                nxt.append((x0, hz1, x1, z1))
            mz0, mz1 = max(z0, hz0), min(z1, hz1)
            if hx0 > x0:
                nxt.append((x0, mz0, hx0, mz1))
            if hx1 < x1:
                nxt.append((hx1, mz0, x1, mz1))
        parts = nxt
    return [p for p in parts if p[2] - p[0] > EPS and p[3] - p[1] > EPS]


def subtract_intervals(base, covered):
    """1-D interval subtraction: base (a, b) minus a list of (c, d)."""
    out = [base]
    for c, d in covered:
        nxt = []
        for a, b in out:
            if d <= a or c >= b:
                nxt.append((a, b))
                continue
            if c > a:
                nxt.append((a, c))
            if d < b:
                nxt.append((d, b))
        out = nxt
    return [(a, b) for a, b in out if b - a > EPS]


def pad_columns(a, n):
    if a.shape[1] >= n:
        return a
    out = np.zeros((len(a), n), np.float32)
    out[:, :a.shape[1]] = a
    return out


EXTRA_PIECES = {}          # more furniture kinds registered by other modules (game/house.py)
_house.register(EXTRA_PIECES)
_homekit.register(EXTRA_PIECES)             # detailed versions of the house pieces


def _rot(rot, lx, lz):
    r = rot % 4
    return ((lx, lz), (-lz, lx), (-lx, -lz), (lz, -lx))[r]


# --------------------------------------------------------------------------- data classes
class Room:
    def __init__(self, d):
        self.id, self.name, self.level = d["id"], d["name"], d["level"]
        self.rect = tuple(float(v) for v in d["rect"])
        self.wall, self.floor = d["wall"], d["floor"]
        self.ceiling = d.get("ceiling", "ceiling")
        self.tint = d.get("tint", (1.0, 1.0, 1.0))
        self.footsteps = d.get("footsteps", "wood")
        self.wainscot = d.get("wainscot")                # tint of the panelling on the lower wall (None = none)
        self.furniture = d.get("furniture", [])
        self.y0 = C.LEVEL_Y[self.level]

    def contains(self, x, z):
        x0, z0, x1, z1 = self.rect
        return x0 <= x <= x1 and z0 <= z <= z1

    @property
    def center(self):
        x0, z0, x1, z1 = self.rect
        return ((x0 + x1) / 2, (z0 + z1) / 2)


class Door:
    SPEED = 2.4                      # radians per second

    def __init__(self, d, world):
        self.id, self.name = d["id"], d["name"]
        self.a, self.b = d["a"], d["b"]
        self.x, self.z, self.axis = float(d["x"]), float(d["z"]), d["axis"]
        self.kind = d.get("kind", "door")
        self.width = float(d.get("width", C.DOOR_W))
        self.height = float(d.get("height", C.ARCH_H if self.kind == "arch" else C.DOOR_H))
        self.swing = d.get("swing")
        self.hinge = d.get("hinge", -1)
        self.locked_by = d.get("locked_by")
        self.locked = bool(self.locked_by)
        self.level = world.rooms[self.a].level
        self.y0 = C.LEVEL_Y[self.level]
        self.angle = 0.0
        self.target = 0.0
        self.fast = False                # True while a door is being slammed shut
        self.material = d.get("material", "door")
        self.leaf_tint = tuple(d.get("tint", (1.0, 1.0, 1.0)))
        if self.kind == "door":
            self._setup_leaf(world)

    # -- geometry of the swinging leaf
    def _toward(self, world, room_id, other_id):
        """+1/-1: which side of the wall (along the perpendicular axis) a room lies on."""
        if room_id == YARD_ID:
            room_id, flip = other_id, -1
        else:
            flip = 1
        cx, cz = world.rooms[room_id].center
        diff = (cz - self.z) if self.axis == "x" else (cx - self.x)
        return flip * (1 if diff >= 0 else -1)

    def _setup_leaf(self, world):
        other = self.b if self.swing == self.a else self.a
        s = self._toward(world, self.swing, other)
        w = self.width
        if self.axis == "x":
            self.hinge_pt = (self.x + self.hinge * w / 2, self.z)
            self.u0 = (-self.hinge, 0.0)
            self.u1 = (0.0, float(s))
        else:
            self.hinge_pt = (self.x, self.z + self.hinge * w / 2)
            self.u0 = (0.0, -self.hinge)
            self.u1 = (float(s), 0.0)

    def leaf_object(self):
        """Dynamic render object for the door leaf at its current angle."""
        a = self.angle
        ux = math.cos(a) * self.u0[0] + math.sin(a) * self.u1[0]
        uz = math.cos(a) * self.u0[1] + math.sin(a) * self.u1[1]
        lw, lh = self.width - 0.04, self.height - 0.04
        cx = self.hinge_pt[0] + ux * lw / 2
        cz = self.hinge_pt[1] + uz * lw / 2
        yaw = math.atan2(-uz, ux)
        model = translate(cx, self.y0 + lh / 2, cz) @ rot_y(yaw) @ scale_matrix(lw, lh, 0.05)
        return {"model": model.astype(np.float32), "scale": np.array([lw, lh, 0.05], np.float32),
                "material": self.material, "tint": self.leaf_tint, "emissive": False, "dynamic": True}

    def leaf_parts(self):
        """Everything to draw for the leaf (panelled door, knob, hinges): see game/homekit.py."""
        return _homekit.door_objects(self)

    # -- state
    @property
    def is_open(self):
        return self.kind == "arch" or self.target > 0.0

    @property
    def open_amount(self):
        return 1.0 if self.kind == "arch" else self.angle / (math.pi / 2)

    @property
    def blocking(self):
        return self.kind != "arch" and self.angle < 0.6

    @property
    def pos(self):
        return (self.x, self.z)

    def rect(self):
        """Closed-door collision rectangle (x0, z0, x1, z1)."""
        hw, ht = self.width / 2, 0.10
        if self.axis == "x":
            return (self.x - hw, self.z - ht, self.x + hw, self.z + ht)
        return (self.x - ht, self.z - hw, self.x + ht, self.z + hw)

    def update(self, dt):
        speed = self.SPEED * (4.0 if self.fast else 1.0)
        if self.angle < self.target:
            self.angle = min(self.target, self.angle + speed * dt)
        elif self.angle > self.target:
            self.angle = max(self.target, self.angle - speed * dt)
        if self.angle <= 0.0:
            self.fast = False


class Stair:
    def __init__(self, d):
        self.id, self.name = d["id"], d["name"]
        self.lower, self.upper = d["lower"], d["upper"]
        self.lower_room, self.upper_room = d["lower_room"], d["upper_room"]
        self.rect = tuple(float(v) for v in d["rect"])
        self.axis = d["axis"]
        self.bottom, self.top = float(d["bottom"]), float(d["top"])
        self.sides = d.get("sides", [])
        self.y_low, self.y_high = C.LEVEL_Y[self.lower], C.LEVEL_Y[self.upper]

    def contains(self, x, z):
        x0, z0, x1, z1 = self.rect
        return x0 <= x <= x1 and z0 <= z <= z1

    def t_at(self, x, z):
        coord = x if self.axis == "x" else z
        return min(1.0, max(0.0, (coord - self.bottom) / (self.top - self.bottom)))

    def end_side(self, which):
        """Compass letter of the 'bottom' or 'top' end of the staircase rectangle."""
        x0, z0, x1, z1 = self.rect
        coord = self.bottom if which == "bottom" else self.top
        if self.axis == "z":
            return "S" if abs(coord - z1) < abs(coord - z0) else "N"
        return "E" if abs(coord - x1) < abs(coord - x0) else "W"


class Gate(Door):
    """The padlocked iron gate at the end of the driveway: two leaves that swing into the yard."""

    def __init__(self, d):
        self.id, self.name = d["id"], d["name"]
        self.a = self.b = YARD_ID
        self.x, self.z, self.axis = float(d["x"]), float(d["z"]), "x"
        self.kind = "gate"
        self.width, self.height = float(d["width"]), float(d["height"])
        self.swing, self.hinge = YARD_ID, -1
        self.locked_by = d.get("locked_by")
        self.locked = bool(self.locked_by)
        self.level, self.y0 = 0, 0.0
        self.angle = self.target = 0.0
        self.fast = False

    def leaf_objects(self):
        """Both leaves (frame + bars) at the current angle, plus the chain and padlock while locked."""
        out = []
        half = self.width / 2
        iron = (0.42, 0.40, 0.42)
        for side in (-1, 1):                                   # left leaf hinges at x - half, right at x + half
            hx = self.x + side * half
            yaw = side * self.angle                            # both swing toward -z (into the yard)
            base = translate(hx, 0.0, self.z) @ rot_y(yaw)
            parts = [((-side * half / 2, 0.15, 0.0), (half, 0.05, 0.05)),
                     ((-side * half / 2, self.height - 0.05, 0.0), (half, 0.05, 0.05)),
                     ((-side * (half - 0.03), self.height / 2, 0.0), (0.06, self.height, 0.06))]
            for i in range(6):
                bx = -side * (0.12 + i * (half - 0.15) / 5)
                parts.append(((bx, self.height / 2, 0.0), (0.03, self.height - 0.1, 0.03)))
            for (cx, cy, cz), s in parts:
                m = base @ translate(cx, cy, cz) @ scale_matrix(*s)
                out.append({"model": m.astype(np.float32), "scale": np.array(s, np.float32),
                            "material": "metal", "tint": iron, "emissive": False, "dynamic": True})
        if self.locked:
            for c, s, t in (((self.x, 1.0, self.z - 0.05), (0.5, 0.22, 0.03), (0.35, 0.33, 0.3)),
                            ((self.x, 0.86, self.z - 0.07), (0.09, 0.11, 0.05), (1.4, 1.1, 0.5))):
                out.append({"model": box_model(c, s), "scale": np.array(s, np.float32),
                            "material": "metal", "tint": t, "emissive": False, "dynamic": True})
        return out


class Item:
    """Anything you can pick up: keys, car parts, the pistol, bullets, first aid, notes."""

    def __init__(self, d, floor_y):
        self.id, self.name, self.kind = d["id"], d["name"], d["kind"]
        self.spec = d
        self.room = d["room"]
        x, y, z = (float(v) for v in d["pos"])           # layout y is relative to the room's floor
        self.pos = (x, y + floor_y, z)
        self.tint = d.get("tint", (1.0, 1.0, 1.0))
        self.ammo = int(d.get("ammo", 0))
        self.note = d.get("note")
        self.taken = False
        self.read = False
        self.hidden = False                              # an episode can keep an item out of the world
        self.level = 0
        y = self.pos[1]
        self.objects = []
        lo = np.array([x - 0.15, y - 0.02, z - 0.15])
        hi = np.array([x + 0.15, y + 0.14, z + 0.15])
        pieces = models.mesh_pieces("pistol") if self.kind == "pistol" else None
        kit = None if pieces or d.get("prop") else _homekit.item_kit(d)
        if pieces:                                       # the real pistol model, lying on its side
            m = translate(x, y + 0.017, z) @ rot_y(0.5) @ rot_z(math.pi / 2)
            self.objects = [models.mesh_object(key, m, mat, tint) for key, mat, tint in pieces]
        elif d.get("prop"):                              # a Poly Haven model (Episode 1 items)
            from . import props
            parts = props.load(d["prop"], d.get("only"))
            if parts:
                scale = float(d.get("scale", 1.0))
                m = translate(x, y, z) @ rot_y(math.radians(d.get("yaw", 0.0))) @ scale_matrix(scale, scale, scale)
                for i, (mat, col, tris) in enumerate(parts):
                    key = f"item/{self.id}/{i}"
                    if key not in models.MESHES:
                        models.register_mesh(key, tris)
                    tint = tuple(c * t for c, t in zip(col, self.tint))    # the item's tint recolours the model
                    self.objects.append(models.mesh_object(key, m, mat, tint))
                allv = np.concatenate([t[:, :3] for _, _, t in parts])
                pts = np.c_[allv, np.ones(len(allv))] @ m.T
                lo = pts[:, :3].min(0) - 0.04
                hi = pts[:, :3].max(0) + 0.04
                pieces = True
        if kit is not None:                              # a detailed model (keys, notes, padlock, fuse)
            self.objects = kit.objects("item/" + self.id, translate(x, y, z) @ rot_y(math.radians(d.get("yaw", 0.0))))
            for (cx, cy, cz), s, _, _ in item_boxes(d):      # (picked up by the same volume as before)
                c = (x + cx, y + cy, z + cz)
                lo = np.minimum(lo, np.array(c) - np.array(s) / 2 - 0.04)
                hi = np.maximum(hi, np.array(c) + np.array(s) / 2 + 0.04)
            pieces = True
        for (cx, cy, cz), s, material, tint in (() if pieces else item_boxes(d)):
            c = (x + cx, y + cy, z + cz)
            self.objects.append({"model": box_model(c, s), "scale": np.array(s, np.float32),
                                 "material": material, "tint": tint, "emissive": False, "dynamic": True})
            lo = np.minimum(lo, np.array(c) - np.array(s) / 2 - 0.04)
            hi = np.maximum(hi, np.array(c) + np.array(s) / 2 + 0.04)
        self.aabb = (lo, hi)

    def move_to(self, x, z):
        """Put the item somewhere else on the same floor (e.g. your bag by wherever you parked)."""
        dx, dz = x - self.pos[0], z - self.pos[2]
        self.pos = (x, self.pos[1], z)
        for o in self.objects:
            m = np.array(o["model"], np.float32)
            m[0, 3] += dx
            m[2, 3] += dz
            o["model"] = m
        self.aabb = (self.aabb[0] + np.array([dx, 0.0, dz]), self.aabb[1] + np.array([dx, 0.0, dz]))

    @property
    def keeps(self):
        """Notes stay where they are after you read them."""
        return self.kind == "note"


class Car:
    """Your car in the garage. Missing parts must be put back before it starts."""
    FOOT = (1.8, 4.3)
    HEIGHT = 1.45

    # The drive-away: out of the garage, west along the front of the house, then south through the gate.
    DRIVE_WAYPOINTS = ((24.0, 11.75), (24.0, 16.5), (24.0, 18.8), (21.0, 19.1), (12.6, 19.1), (10.0, 20.5),
                       (10.0, 24.0), (10.0, 30.0), (10.0, 36.0))

    def __init__(self, d):
        self.home = (float(d["x"]), float(d["z"]))
        self.home_yaw = float(d.get("yaw", 0.0))          # radians; 0 = facing +z
        self.parts = tuple(d.get("parts", ()))
        self.room = d.get("room", "garage")
        self.waypoints = tuple(d.get("path", self.DRIVE_WAYPOINTS))
        fw, _, fd = self.foot_size()
        x, z = self.home
        self.aabb = (np.array([x - fw / 2, 0.0, z - fd / 2]), np.array([x + fw / 2, self.HEIGHT, z + fd / 2]))
        self._build_path()
        self.reset()

    def foot_size(self):
        """(x size, height, z size) of the parked car's collision box."""
        side = abs(math.sin(self.home_yaw)) > 0.7
        w, d = (self.FOOT[1], self.FOOT[0]) if side else self.FOOT
        return (w, self.HEIGHT, d)

    def _build_path(self):
        """Round the corners of the waypoint polyline (Chaikin) and measure it."""
        pts = [np.array(p, float) for p in self.waypoints]
        pts[0] = np.array(self.home, float)
        for _ in range(3):
            new = [pts[0]]
            for a, b in zip(pts[:-1], pts[1:]):
                new += [a * 0.75 + b * 0.25, a * 0.25 + b * 0.75]
            new.append(pts[-1])
            pts = new
        self.path = np.array(pts)
        seg = np.linalg.norm(np.diff(self.path, axis=0), axis=1)
        self.path_s = np.concatenate([[0.0], np.cumsum(seg)])
        self.path_length = float(self.path_s[-1])

    def drive_pose(self, dist):
        """(x, z, yaw) after driving `dist` metres along the escape path."""
        s = min(max(dist, 0.0), self.path_length - 1e-6)
        i = int(np.searchsorted(self.path_s, s, side="right")) - 1
        i = min(max(i, 0), len(self.path) - 2)
        a, b = self.path[i], self.path[i + 1]
        f = (s - self.path_s[i]) / max(self.path_s[i + 1] - self.path_s[i], 1e-9)
        x, z = a + (b - a) * f
        # look a little ahead so the car turns smoothly
        j = min(len(self.path) - 1, i + 3)
        dx, dz = self.path[j] - np.array([x, z])
        if abs(dx) + abs(dz) < 1e-6:
            dx, dz = b - a
        return float(x), float(z), math.atan2(dx, dz)

    def reset(self):
        self.x, self.z = self.home
        self.yaw = self.home_yaw
        self.installed = set()
        self.running = False
        self._cache_key = None
        self._cache = []

    def footprint_aabb(self, x=None, z=None, yaw=None):
        """Axis-aligned box around the car's (turned) footprint at a pose (default: where it is)."""
        x = self.x if x is None else x
        z = self.z if z is None else z
        yaw = self.yaw if yaw is None else yaw
        w, d = self.FOOT
        s, c = abs(math.sin(yaw)), abs(math.cos(yaw))
        hx, hz = (w * c + d * s) / 2, (w * s + d * c) / 2
        return np.array([x - hx, 0.0, z - hz]), np.array([x + hx, self.HEIGHT, z + hz])

    def park(self, x, z, yaw):
        """Leave the car here: it becomes the spot the pick ray and the drive-away path start from."""
        self.x, self.z, self.yaw = float(x), float(z), float(yaw)
        self.running = False
        self.aabb = self.footprint_aabb()
        self._cache_key = None

    def park_home(self):
        self.park(self.home[0], self.home[1], self.home_yaw)

    def to_world(self, lx, lz, x=None, z=None, yaw=None):
        """A point in the car's own frame (lx > 0 = the driver's side, lz > 0 = forward) -> world (x, z)."""
        x = self.x if x is None else x
        z = self.z if z is None else z
        yaw = self.yaw if yaw is None else yaw
        s, c = math.sin(yaw), math.cos(yaw)
        return x + lx * c + lz * s, z - lx * s + lz * c

    @property
    def missing(self):
        return [p for p in self.parts if p not in self.installed]

    @property
    def ready(self):
        return not self.missing

    def seat(self):
        """Driver's eye position in world space (left seat, looking forward)."""
        s, c = math.sin(self.yaw), math.cos(self.yaw)
        lx, ly, lz = 0.38, 1.18, -0.20
        return np.array([self.x + lx * c + lz * s, ly, self.z - lx * s + lz * c], np.float32)

    def forward(self):
        return np.array([math.sin(self.yaw), 0.0, math.cos(self.yaw)], np.float32)

    def render_objects(self):
        key = (round(self.x, 3), round(self.z, 3), round(self.yaw, 4), frozenset(self.installed), self.running)
        if key == self._cache_key:
            return self._cache
        from .vehicles import car_objects
        base = translate(self.x, 0.0, self.z) @ rot_y(self.yaw)
        out = car_objects(base, hood_open=not self.ready and not self.running, lights=self.running,
                          battery="battery" in self.installed)
        self._cache_key, self._cache = key, out
        return out


class HideSpot:
    """A place the player can hide (wardrobe, under a bed). Pieces with a hide spot are drawn as
    individual objects so the piece can be left out of the picture while you are inside it."""

    def __init__(self, hid, kind, name, room, level, enter, inside, yaw_deg, eye_h, aabb):
        self.id, self.kind, self.name = hid, kind, name
        self.room, self.level = room, level
        self.enter, self.inside = enter, inside          # (x, z)
        self.yaw, self.eye_h = yaw_deg, eye_h
        self.aabb = aabb
        self.occupied = False


class LightSource:
    def __init__(self, pos, color, room, kind="candle"):
        self.pos = np.asarray(pos, np.float32)
        self.color = np.asarray(color, np.float32)
        self.room = room
        self.kind = kind
        self.phase = random.random() * 100.0
        self.on = True                     # electric lamps can be switched off (Episode 1)
        self.electric = False


class Hotspot:
    """Something you can use that is not a door or an item: a light switch, the fridge, a bed..."""

    def __init__(self, d, floor_y, level):
        self.id, self.name = d["id"], d.get("name", d["id"].upper())
        self.room, self.level = d["room"], level
        x, y, z = (float(v) for v in d["pos"])
        w, h, dd = d.get("size", (0.3, 0.3, 0.3))
        self.pos = (x, y + floor_y, z)
        self.aabb = (np.array([x - w / 2, y + floor_y - h / 2, z - dd / 2]),
                     np.array([x + w / 2, y + floor_y + h / 2, z + dd / 2]))
        self.prompt = d.get("prompt")
        self.data = d
        self.enabled = True


class Window:
    """A window in an outside wall: a hole with a sill, a frame and a glass pane."""

    def __init__(self, d):
        self.room, self.side = d["room"], d["side"]
        self.at = float(d["at"])                  # centre along the wall
        self.width = float(d.get("width", 1.1))
        self.sill = float(d.get("sill", 0.9))
        self.top = float(d.get("top", 2.1))
        self.backdrop = None                      # (centre, size), set when the window is built


# --------------------------------------------------------------------------- the world
class World:
    def __init__(self, lay=None):
        L = self.L = lay or layout
        self.rooms = {d["id"]: Room(d) for d in L.ROOMS}
        self.room_list = list(self.rooms.values())
        self.doors = [Door(d, self) for d in L.DOORS]
        self.stairs = [Stair(d) for d in L.STAIRS]
        self.items = [Item(d, self._floor_y(d["room"])) for d in L.ITEMS]
        for it in self.items:
            it.level = self._level_of(it.room)
        self.windows = [Window(d) for d in getattr(L, "WINDOWS", ())]
        self.hotspots = [Hotspot(d, self._floor_y(d["room"]), self._level_of(d["room"]))
                         for d in getattr(L, "HOTSPOTS", ())]
        self.style = getattr(L, "STYLE", {})
        self.hide_spots = []
        self.player_start = L.PLAYER_START
        self.lights = []
        self.glow = defaultdict(list)           # bucket -> emissive animated boxes
        self._boxes = defaultdict(lambda: defaultdict(list))
        self._tris = defaultdict(lambda: defaultdict(list))    # model triangles, (N, 9) arrays
        self._objects = defaultdict(list)       # per-room unbatched static objects
        self._decals = defaultdict(list)        # per-room alpha-blended decals (blood)
        self._col = defaultdict(list)           # level -> [(min3, max3)]
        self._window_links = defaultdict(set)   # room <-> yard through a window (for drawing only)
        self._rng = random.Random(7)

        for room in self.room_list:
            self._build_room(room)
        for room in self.room_list:
            self._build_exterior(room)
        for door in self.doors:
            self._build_door_frame(door)
        for st in self.stairs:
            self._build_stairs(st)
        for win in self.windows:
            self._build_window(win)
        for room in self.room_list:
            for entry in room.furniture:
                self._place(room, *entry)
        self.car = Car(L.CAR)
        cx, cz = self.car.home
        self._car_col = len(self._col[0])                  # (moved by set_car_collision when you drive it)
        self._collide(0, (cx, Car.HEIGHT / 2, cz), self.car.foot_size())
        if self.style.get("yard") == "forest":
            self._build_forest_yard()
        else:
            self._build_yard()
        self.gate = Gate(L.GATE) if getattr(L, "GATE", None) else None
        if self.gate is not None:
            self.doors.append(self.gate)
        self._finalize()

    def _level_of(self, room_id):
        return 0 if room_id == YARD_ID else self.rooms[room_id].level

    def _floor_y(self, room_id):
        return 0.0 if room_id == YARD_ID else self.rooms[room_id].y0

    # ------------------------------------------------------------ low-level builders
    def _add(self, bucket, material, centre, size, tint=(1.0, 1.0, 1.0)):
        if material.startswith("blood") or material == "glass":     # see-through: drawn blended, last
            self._decals[bucket].append({
                "position": np.array(centre, np.float32), "scale": np.array(size, np.float32),
                "material": material, "tint": tuple(tint), "emissive": False, "dynamic": False})
            return
        if MATERIALS[material]["mode"] == 2:
            # object-space textures (paintings, ...) need each box's local coordinates,
            # so they are drawn as individual objects instead of being merged into the room mesh
            self._objects[bucket].append({
                "position": np.array(centre, np.float32), "scale": np.array(size, np.float32),
                "material": material, "tint": tuple(tint), "emissive": False, "dynamic": False})
            return
        self._boxes[bucket][material].append((tuple(centre), tuple(size), tuple(tint)))

    def _add_object(self, bucket, material, centre, size, tint, hide_id):
        self._objects[bucket].append({
            "position": np.array(centre, np.float32), "scale": np.array(size, np.float32),
            "material": material, "tint": tuple(tint), "emissive": False, "dynamic": False,
            "hide_id": hide_id})

    def _collide(self, level, centre, size):
        c, s = np.asarray(centre, float), np.asarray(size, float)
        self._col[level].append((c - s / 2, c + s / 2))

    def _slab(self, bucket, material, rect, y_lo, y_hi, tint=(1, 1, 1), collide_level=None):
        x0, z0, x1, z1 = rect
        c = ((x0 + x1) / 2, (y_lo + y_hi) / 2, (z0 + z1) / 2)
        s = (x1 - x0, y_hi - y_lo, z1 - z0)
        self._add(bucket, material, c, s, tint)
        if collide_level is not None:
            self._collide(collide_level, c, s)

    def _wall_box(self, bucket, material, tint, axis, a0, a1, p0, p1, y_lo, y_hi, level=None):
        rect = (a0, p0, a1, p1) if axis == "x" else (p0, a0, p1, a1)
        self._slab(bucket, material, rect, y_lo, y_hi, tint, level)

    @staticmethod
    def _side(room, side):
        """(axis, coord, (a, b) slab span, (p0, p1) slab thickness range, outward sign)."""
        x0, z0, x1, z1 = room.rect
        if side == "N":
            return "x", z0, (x0, x1), (z0, z0 + T), -1
        if side == "S":
            return "x", z1, (x0, x1), (z1 - T, z1), 1
        if side == "W":
            return "z", x0, (z0 + T, z1 - T), (x0, x0 + T), -1
        return "z", x1, (z0 + T, z1 - T), (x1 - T, x1), 1

    def _openings(self, room, axis, coord, span):
        """Holes in one wall: [(a0, a1, bottom, top)] heights above the floor (doors start at 0)."""
        out = []
        for d in self.doors:
            if d.axis != axis or room.id not in (d.a, d.b):
                continue
            dcoord, along = (d.z, d.x) if axis == "x" else (d.x, d.z)
            if abs(dcoord - coord) < EPS and span[0] - EPS <= along <= span[1] + EPS:
                out.append((along - d.width / 2, along + d.width / 2, 0.0, d.height))
        for w in self.windows:
            if w.room != room.id:
                continue
            waxis, wcoord, _, _, _ = self._side(room, w.side)
            if waxis == axis and abs(wcoord - coord) < EPS and span[0] - EPS <= w.at <= span[1] + EPS:
                out.append((w.at - w.width / 2, w.at + w.width / 2, w.sill, w.top))
        return sorted(out)

    def _wall_run(self, bucket, material, tint, axis, a, b, p0, p1, y0, y_lo, y_hi, openings, level):
        """A wall from a to b with holes: full-height pieces between holes, sills and lintels around them."""
        cur = a
        for o0, o1, bot, top in openings:
            if o1 <= a + EPS or o0 >= b - EPS:
                continue
            if o0 > cur + EPS:
                self._wall_box(bucket, material, tint, axis, cur, o0, p0, p1, y_lo, y_hi, level)
            if bot > 0.0:
                self._wall_box(bucket, material, tint, axis, o0, o1, p0, p1, y_lo, y0 + bot, level)
            if y0 + top < y_hi - EPS:          # (a low run - the skirting board - has no lintel over a door;
                self._wall_box(bucket, material, tint, axis, o0, o1, p0, p1, y0 + top, y_hi)   # it used to
            cur = o1                           # build an upside-down panel that filled the doorway)
        if b > cur + EPS:
            self._wall_box(bucket, material, tint, axis, cur, b, p0, p1, y_lo, y_hi, level)

    # ------------------------------------------------------------ rooms
    def _build_room(self, room):
        y0 = room.y0
        holes_floor = [s.rect for s in self.stairs if s.upper_room == room.id]
        holes_ceil = [s.rect for s in self.stairs if s.lower_room == room.id]
        for r in rect_minus(room.rect, holes_floor):
            self._slab(room.id, room.floor, r, y0 - 0.15, y0)
        for r in rect_minus(room.rect, holes_ceil):
            self._slab(room.id, room.ceiling, r, y0 + H, y0 + H + 0.15)

        for side in "NSWE":
            axis, coord, (a, b), (p0, p1), _ = self._side(room, side)
            ops = self._openings(room, axis, coord, (a, b))
            self._wall_run(room.id, room.wall, room.tint, axis, a, b, p0, p1, y0, y0, y0 + H, ops, room.level)
            if self.style.get("trim"):                     # skirting board along the bottom of the wall
                trim_ops = [(o0, o1, 0.0, top) for o0, o1, bot, top in ops if bot <= 0.0]
                tp0, tp1 = (p0 - 0.012, p1 + 0.012)
                self._wall_run(room.id, "darkwood", (0.8, 0.75, 0.7), axis, a, b, tp0, tp1, y0, y0, y0 + 0.11,
                               trim_ops, None)
                if room.wall not in ("cinder", "planks", "bathtile"):     # cornice, and panelling where it is asked for
                    cream = (0.92, 0.89, 0.8)
                    high = []                                # (no opening reaches up to it)
                    self._wall_run(room.id, "paint", cream, axis, a, b, p0 - 0.05, p1 + 0.05, y0, y0 + H - 0.05, y0 + H, high, None)
                    self._wall_run(room.id, "paint", cream, axis, a, b, p0 - 0.025, p1 + 0.025, y0, y0 + H - 0.1, y0 + H - 0.05, high, None)
                    if room.wainscot:
                        self._wall_run(room.id, "beadboard", room.wainscot, axis, a, b, p0 - 0.01, p1 + 0.01, y0, y0 + 0.11, y0 + 0.9, ops, None)
                        rail_ops = [(o0 - 0.08, o1 + 0.08, bot, top) for o0, o1, bot, top in ops]
                        self._wall_run(room.id, "paint", room.wainscot, axis, a, b, p0 - 0.032, p1 + 0.032, y0, y0 + 0.9, y0 + 0.945, rail_ops, None)

    def _build_exterior(self, room):
        """Siding on wall stretches that face outside, plus the roof."""
        if room.level < 0:
            return
        x0, z0, x1, z1 = room.rect
        y0 = room.y0
        y_lo = -0.5 if room.level == 0 else y0 - 0.15
        y_hi = y0 + H + 0.15
        for side in "NSWE":
            axis, coord, _, _, out = self._side(room, side)
            base = (x0, x1) if axis == "x" else (z0, z1)
            covered = []
            for o in self.room_list:
                if o is room or o.level != room.level:
                    continue
                ox0, oz0, ox1, oz1 = o.rect
                if side == "N" and abs(oz1 - z0) < EPS:
                    covered.append((max(x0, ox0), min(x1, ox1)))
                elif side == "S" and abs(oz0 - z1) < EPS:
                    covered.append((max(x0, ox0), min(x1, ox1)))
                elif side == "W" and abs(ox1 - x0) < EPS:
                    covered.append((max(z0, oz0), min(z1, oz1)))
                elif side == "E" and abs(ox0 - x1) < EPS:
                    covered.append((max(z0, oz0), min(z1, oz1)))
            ext = subtract_intervals(base, [c for c in covered if c[1] > c[0]])
            p0, p1 = (coord - 0.08, coord) if out < 0 else (coord, coord + 0.08)
            ops = self._openings(room, axis, coord, base)
            siding = self.style.get("siding", "siding")
            for ea, eb in ext:
                self._wall_run(YARD_ID, siding, (1, 1, 1), axis, ea, eb, p0, p1, y0, y_lo, y_hi, ops, room.level)
        above = [o.rect for o in self.room_list if o.level == room.level + 1]
        # (cut after the overhang is added: an overhang must not stick into a room one floor up)
        wide = (x0 - 0.25, z0 - 0.25, x1 + 0.25, z1 + 0.25)
        for piece in rect_minus(wide, [(a - 0.09, b - 0.09, c + 0.09, e + 0.09) for a, b, c, e in above]):
            self._slab(YARD_ID, self.style.get("roof", "shingle"), piece, y0 + H + 0.15, y0 + H + 0.30)

    # ------------------------------------------------------------ windows
    def _build_window(self, win):
        """Frame (inside and outside), sill board and the glass pane of one window."""
        room = self.rooms[win.room]
        axis, coord, _, _, out = self._side(room, win.side)
        y0 = room.y0
        w, bot, top = win.width, win.sill, win.top
        frame = (0.92, 0.9, 0.86)
        depth = T + 0.1
        mid = coord + out * (0.08 - T) / 2           # middle of the inner + outer wall layers
        pieces = [((win.at, y0 + bot - 0.03), (w + 0.16, 0.06)),       # sill
                  ((win.at, y0 + top + 0.03), (w + 0.16, 0.06)),       # head
                  ((win.at - w / 2 - 0.04, y0 + (bot + top) / 2), (0.08, top - bot)),
                  ((win.at + w / 2 + 0.04, y0 + (bot + top) / 2), (0.08, top - bot)),
                  ((win.at, y0 + (bot + top) / 2), (0.05, top - bot)),             # mullion
                  ((win.at, y0 + bot + (top - bot) * 0.55), (w, 0.05))]            # transom
        for bucket in (room.id, YARD_ID):
            for (along, cy), (sa, sy) in pieces:
                if axis == "x":
                    self._add(bucket, "wood", (along, cy, mid), (sa, sy, depth), frame)
                else:
                    self._add(bucket, "wood", (mid, cy, along), (depth, sy, sa), frame)
        # interior sill board sticking out a little into the room
        if axis == "x":
            self._add(room.id, "wood", (win.at, y0 + bot - 0.02, coord - out * (T + 0.06)), (w + 0.3, 0.04, 0.14), frame)
            gc, gs = (win.at, y0 + (bot + top) / 2, mid), (w, top - bot, 0.01)
        else:
            self._add(room.id, "wood", (coord - out * (T + 0.06), y0 + bot - 0.02, win.at), (0.14, 0.04, w + 0.3), frame)
            gc, gs = (mid, y0 + (bot + top) / 2, win.at), (0.01, top - bot, w)
        for bucket in (room.id, YARD_ID):
            self._decals[bucket].append({
                "position": np.array(gc, np.float32), "scale": np.array(gs, np.float32),
                "material": "glass", "tint": (1.0, 1.0, 1.0), "emissive": False, "dynamic": False})
        # a flat panel just inside the glass: drawn from the yard instead of the whole room when the
        # room is too far away to be worth rendering (lit = warm glow, dark = black)
        inset = coord - out * (T + 0.12)
        if axis == "x":
            win.backdrop = ((win.at, y0 + (bot + top) / 2, inset), (w + 0.1, top - bot + 0.1, 0.02))
        else:
            win.backdrop = ((inset, y0 + (bot + top) / 2, win.at), (0.02, top - bot + 0.1, w + 0.1))
        self._window_links[room.id].add(YARD_ID)
        self._window_links[YARD_ID].add(room.id)

    # ------------------------------------------------------------ doors
    def _build_door_frame(self, door):
        if door.kind != "door":
            return
        y0, w, h = door.y0, door.width, door.height
        depth = 2 * T + 0.04
        trim = (0.45, 0.33, 0.26)
        for bucket in (door.a, door.b):
            for sgn in (-1, 1):
                off = sgn * (w / 2 + 0.035)
                if door.axis == "x":
                    c, s = (door.x + off, y0 + h / 2, door.z), (0.07, h, depth)
                else:
                    c, s = (door.x, y0 + h / 2, door.z + off), (depth, h, 0.07)
                self._add(bucket, "wood", c, s, trim)
            if door.axis == "x":
                c, s = (door.x, y0 + h + 0.035, door.z), (w + 0.14, 0.07, depth)
            else:
                c, s = (door.x, y0 + h + 0.035, door.z), (depth, 0.07, w + 0.14)
            self._add(bucket, "wood", c, s, trim)

    # ------------------------------------------------------------ stairs
    @staticmethod
    def _side_rect(st, side, thick):
        x0, z0, x1, z1 = st.rect
        return {"N": (x0, z0 - thick, x1, z0), "S": (x0, z1, x1, z1 + thick),
                "W": (x0 - thick, z0, x0, z1), "E": (x1, z0, x1 + thick, z1)}[side]

    def _collide_rect(self, level, rect):
        x0, z0, x1, z1 = rect
        y = C.LEVEL_Y[level]
        self._collide(level, ((x0 + x1) / 2, y + 1.0, (z0 + z1) / 2), (x1 - x0, 2.0, z1 - z0))

    def _build_stairs(self, st):
        x0, z0, x1, z1 = st.rect
        rise = st.y_high - st.y_low
        n = max(2, round(rise / 0.19))
        step_len = abs(st.top - st.bottom) / n
        sign = 1 if st.top > st.bottom else -1
        buckets = (st.lower_room, st.upper_room)
        floor_y = st.y_low - 0.15

        for i in range(n):
            a = st.bottom + sign * i * step_len
            b = a + sign * step_len
            lo, hi = min(a, b), max(a, b)
            top_y = st.y_low + (i + 1) * rise / n
            rect = (lo, z0, hi, z1) if st.axis == "x" else (x0, lo, x1, hi)
            nice = self.style.get("trim")
            for bucket in buckets:
                if nice:                                     # painted risers, oak treads with a nosing
                    self._slab(bucket, "paint", rect, floor_y, top_y - 0.035, (0.8, 0.77, 0.69))
                    cx, cz = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
                    sx, sz = rect[2] - rect[0], rect[3] - rect[1]
                    if st.axis == "x":
                        cx, sx = cx - sign * 0.014, sx + 0.028
                    else:
                        cz, sz = cz - sign * 0.014, sz + 0.028
                    self._kit(bucket, "wood", _homekit.bev((cx, top_y - 0.0175, cz), (sx, 0.035, sz), 0.008), (0.95, 0.75, 0.55))
                else:
                    self._slab(bucket, "wood", rect, floor_y, top_y, (0.7, 0.55, 0.45))
            for side in st.sides:
                if nice:
                    self._banister(st, side, i, n, lo, hi, top_y, floor_y, rise, step_len, sign, buckets)
                    continue
                s = self._side_rect(st, side, 0.07)
                sr = (lo, s[1], hi, s[3]) if st.axis == "x" else (s[0], lo, s[2], hi)
                for bucket in buckets:
                    self._slab(bucket, "wood", sr, floor_y, top_y + 0.95, (0.5, 0.38, 0.3))

        for side in st.sides:                               # collision rails on both levels
            for lvl in (st.lower, st.upper):
                self._collide_rect(lvl, self._side_rect(st, side, 0.08))
        # you can only enter from the bottom (lower level) or the top (upper level)
        self._collide_rect(st.lower, self._side_rect(st, st.end_side("top"), 0.08))
        bottom_rect = self._side_rect(st, st.end_side("bottom"), 0.08)
        self._collide_rect(st.upper, bottom_rect)
        if self.style.get("trim"):                           # a landing rail with turned balusters
            x0, z0, x1, z1 = bottom_rect
            along_x = (x1 - x0) > (z1 - z0)
            L = (x1 - x0) if along_x else (z1 - z0)
            cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
            y = st.y_high
            m = max(3, int(L / 0.12))
            for j in range(m):
                o = -L / 2 + (j + 0.5) * L / m
                self._kit(st.upper_room, "paint", _homekit.xf(_homekit.baluster(0.9), translate(cx + (o if along_x else 0), y, cz + (0 if along_x else o))), (0.85, 0.82, 0.74))
            size = (L, 0.05, 0.07) if along_x else (0.07, 0.05, L)
            self._kit(st.upper_room, "wood", _homekit.bev((cx, y + 0.93, cz), size, 0.016), (0.6, 0.42, 0.28))
            for e in (-1, 1):
                self._kit(st.upper_room, "wood", _homekit.newel((cx + (e * L / 2 if along_x else 0), y, cz + (0 if along_x else e * L / 2))), (0.6, 0.42, 0.28))
        else:
            self._slab(st.upper_room, "wood", bottom_rect, st.y_high, st.y_high + 1.0, (0.5, 0.38, 0.3))

    def _kit(self, bucket, mat, tris, tint):
        """Add detailed (N, 6) triangles (game/homekit.py) to a room."""
        out = np.empty((len(tris), 9), np.float32)
        out[:, :6] = tris
        out[:, 6:9] = tint
        self._tris[bucket][mat].append(out)

    def _banister(self, st, side, i, n, lo, hi, top_y, floor_y, rise, step_len, sign, buckets):
        """One step's share of a stair rail: the closed string below, a baluster, a piece of handrail."""
        K = _homekit
        s = self._side_rect(st, side, 0.07)
        ax = st.axis == "x"
        sr = (lo, s[1], hi, s[3]) if ax else (s[0], lo, s[2], hi)
        c = ((s[1] + s[3]) / 2) if ax else ((s[0] + s[2]) / 2)
        mid = (lo + hi) / 2
        pitch = math.atan2(rise / n, step_len) * sign
        ln = math.hypot(rise / n, step_len) + 0.004
        rail_y = top_y + 0.9

        def at(o, y):
            return (o, y, c) if ax else (c, y, o)
        if ax:
            turn = rot_z(pitch)
            size = (ln, 0.05, 0.075)
        else:
            turn = rot_x(-pitch)
            size = (0.075, 0.05, ln)
        for b in buckets:
            self._slab(b, "paint", sr, floor_y, top_y + 0.05, (0.8, 0.77, 0.69))
            for k in (-0.25, 0.25):
                o = mid + k * step_len
                self._kit(b, "paint", K.xf(K.baluster(0.84 + sign * k * rise / n), translate(*at(o, top_y + 0.05))), (0.85, 0.82, 0.74))
            self._kit(b, "wood", K.xf(K.bev((0, 0, 0), size, 0.016), translate(*at(mid, rail_y)) @ turn), (0.6, 0.42, 0.28))
            if i in (0, n - 1):
                o = (st.bottom - sign * 0.02) if i == 0 else st.top
                base = st.y_low if i == 0 else st.y_high
                self._kit(b, "wood", K.newel(at(o, base)), (0.6, 0.42, 0.28))

    # ------------------------------------------------------------ furniture
    def _place(self, room, kind, x, z, rot, opts):
        self._place_in(room.id, room.level, room.y0, kind, x, z, rot, opts)

    def _place_in(self, bucket, level, floor_y, kind, x, z, rot, opts):
        opts = dict(opts)
        yoff = opts.pop("y", 0.0)
        if kind == "prop":
            from .props import prop
            piece = prop(**opts)
        elif kind in EXTRA_PIECES:
            piece = EXTRA_PIECES[kind](**opts)
        else:
            piece = build_piece(kind, **opts)
        y0 = floor_y + yoff
        hide_id = f"hide_{len(self.hide_spots)}" if piece.hide else None
        for b in list(piece.boxes) + list(piece.decals):
            cx, cy, cz = b["c"]
            rx, rz = _rot(rot, cx, cz)
            sx, sy, sz = b["s"]
            if rot % 2:
                sx, sz = sz, sx
            centre = (x + rx, y0 + cy, z + rz)
            if hide_id and b["m"] != "blood":
                self._add_object(bucket, b["m"], centre, (sx, sy, sz), b["t"], hide_id)
            else:
                self._add(bucket, b["m"], centre, (sx, sy, sz), b["t"])
        for mat, tint, tris in piece.meshes:
            self._tris[bucket][mat].append(place_model(tris, rot, (x, y0, z), tint))
        if piece.hide:
            h = piece.hide
            fw, fd = piece.foot
            if rot % 2:
                fw, fd = fd, fw
            ex, ez = _rot(rot, *h["enter"])
            ix, iz = _rot(rot, *h["inside"])
            fx, fz = _rot(rot, *h["face"])
            aabb = (np.array([x - fw / 2, floor_y, z - fd / 2]), np.array([x + fw / 2, floor_y + piece.height, z + fd / 2]))
            self.hide_spots.append(HideSpot(
                hide_id, h["kind"], h["name"], bucket, level, (x + ex, z + ez), (x + ix, z + iz),
                math.degrees(math.atan2(fz, fx)), h["eye"], aabb))
        if piece.solid:
            fw, fd = piece.foot
            if rot % 2:
                fw, fd = fd, fw
            self._collide(level, (x, y0 + piece.height / 2, z), (fw, piece.height, fd))
        for light in piece.lights:
            lx, ly, lz, color, strength = light[:5]
            rx, rz = _rot(rot, lx, lz)
            src = LightSource((x + rx, y0 + ly, z + rz), np.array(color) * strength,
                              bucket, light[5] if len(light) > 5 else ("lamp" if strength > 1 else "candle"))
            src.electric = src.kind == "electric"
            self.lights.append(src)
        for g in piece.glow:
            cx, cy, cz = g["c"]
            rx, rz = _rot(rot, cx, cz)
            self.glow[bucket].append({
                "pos": np.array([x + rx, y0 + cy, z + rz], np.float32),
                "size": np.array(g["s"], np.float32), "tint": g["t"], "kind": g["kind"],
                "phase": self._rng.random() * 100.0})

    # ------------------------------------------------------------ the yard and forest
    def _build_yard(self):
        yx0, yz0, yx1, yz1 = C.YARD
        g0, g1 = C.GATE_X
        holes = [r.rect for r in self.room_list if r.level == -1]
        for r in rect_minus((yx0 - 60, yz0 - 60, yx1 + 60, yz1 + 80), holes):
            self._slab(YARD_ID, "dirt", r, -0.26, -0.06)
        self._slab(YARD_ID, "woodfloor", (8.2, 16.0, 11.8, 17.8), -0.06, 0.0)          # porch
        self._slab(YARD_ID, "dirt", (8.5, 17.8, 11.5, 40.0), -0.06, -0.03, (2.0, 1.9, 1.7))  # driveway

        pickets = []
        x = yx0
        while x <= yx1:
            for z in (yz0, yz1):
                if not (z == yz1 and g0 - 0.3 < x < g1 + 0.3):
                    pickets.append((x, z))
            x += 0.55
        z = yz0 + 0.55
        while z < yz1:
            pickets += [(yx0, z), (yx1, z)]
            z += 0.55
        metal = (0.5, 0.5, 0.55)
        for px, pz in pickets:
            self._add(YARD_ID, "metal", (px, 0.8, pz), (0.05, 1.6, 0.05), metal)
        mx, mz = (yx0 + yx1) / 2, (yz0 + yz1) / 2
        for yy in (0.4, 1.3):
            self._add(YARD_ID, "metal", (mx, yy, yz0), (yx1 - yx0, 0.06, 0.04), metal)
            self._add(YARD_ID, "metal", (yx0, yy, mz), (0.04, 0.06, yz1 - yz0), metal)
            self._add(YARD_ID, "metal", (yx1, yy, mz), (0.04, 0.06, yz1 - yz0), metal)
            self._add(YARD_ID, "metal", ((yx0 + g0) / 2, yy, yz1), (g0 - yx0, 0.06, 0.04), metal)
            self._add(YARD_ID, "metal", ((g1 + yx1) / 2, yy, yz1), (yx1 - g1, 0.06, 0.04), metal)
        for gx in (g0 - 0.15, g1 + 0.15):
            self._add(YARD_ID, "brick", (gx, 1.2, yz1), (0.3, 2.4, 0.3), (0.8, 0.8, 0.8))

        # invisible fence / road-end collision
        self._collide(0, (mx, 1, yz0), (yx1 - yx0 + 1, 2, 0.4))
        self._collide(0, (yx0, 1, mz), (0.4, 2, yz1 - yz0 + 1))
        self._collide(0, (yx1, 1, mz), (0.4, 2, yz1 - yz0 + 1))
        self._collide(0, ((yx0 + g0) / 2, 1, yz1), (g0 - yx0, 2, 0.4))
        self._collide(0, ((g1 + yx1) / 2, 1, yz1), (yx1 - g1, 2, 0.4))
        self._collide(0, (10.0, 1, yz1 + 8), (6.0, 2, 0.4))
        self._collide(0, (g0 - 1.5, 1, yz1 + 4), (0.4, 2, 8))
        self._collide(0, (g1 + 1.5, 1, yz1 + 4), (0.4, 2, 8))

        rng = random.Random(5)
        trees = []
        while len(trees) < 230:
            tx, tz = rng.uniform(-48, 68), rng.uniform(-48, 70)
            if yx0 - 1.5 < tx < yx1 + 1.5 and yz0 - 1.5 < tz < yz1 + 1.5:
                continue
            if g0 - 2.5 < tx < g1 + 2.5 and tz > yz1 - 1:
                continue
            trees.append((tx, tz))
        trees += [(-7.0, -6.5), (27.5, -7.5), (-7.5, 22.0), (27.0, 23.0), (24.0, 4.0), (-6.0, 10.0)]
        for tx, tz in trees:
            h, w = rng.uniform(7.0, 11.0), rng.uniform(0.35, 0.65)
            self._add(YARD_ID, "bark", (tx, h / 2, tz), (w, h, w))
            if yx0 - 1 < tx < yx1 + 1 and yz0 - 1 < tz < yz1 + 1:
                self._collide(0, (tx, 1, tz), (w, 2, w))

        for kind, px, pz, prot, popts in self.L.YARD_PROPS:
            self._place_in(YARD_ID, 0, 0.0, kind, px, pz, prot, popts)
        self._build_sky()
        self.lights.append(LightSource((10.0, 2.3, 16.7), np.array((1.0, 0.62, 0.25)), YARD_ID, "lamp"))
        self.glow[YARD_ID].append({"pos": np.array([10.0, 2.15, 16.7], np.float32),
                                   "size": np.array([0.1, 0.18, 0.1], np.float32),
                                   "tint": (0.55, 0.32, 0.10), "kind": "lamp", "phase": 3.0})

    def _build_forest_yard(self):
        _house.build_forest_yard(self, YARD_ID)

    def _build_sky(self):
        """Stars and a blocky moon: unlit boxes far away (material 'sky')."""
        rng = random.Random(11)
        for _ in range(280):
            az = rng.uniform(0, 2 * math.pi)
            el = rng.uniform(math.radians(12), math.radians(85))
            r = 115.0
            x = 10 + r * math.cos(el) * math.cos(az)
            z = 8 + r * math.cos(el) * math.sin(az)
            y = r * math.sin(el)
            sz = rng.uniform(0.12, 0.34)
            b = rng.uniform(0.3, 0.9)
            self._add(YARD_ID, "sky", (x, y, z), (sz, sz, sz), (b, b, b * 1.1))
        mx, my, mz = -40.0, 92.0, -92.0
        moon = (0.8, 0.86, 1.0)
        for size in ((9.0, 5.4, 0.6), (5.4, 9.0, 0.6), (7.2, 7.2, 0.6)):
            self._add(YARD_ID, "sky", (mx, my, mz), size, moon)

    # ------------------------------------------------------------ finalize
    def _finalize(self):
        self.meshes = {b: {m: merge(boxes) for m, boxes in mats.items()}
                       for b, mats in self._boxes.items()}
        for b, mats in self._tris.items():
            for m, arrs in mats.items():
                have = self.meshes.setdefault(b, {}).get(m)
                parts = ([have] if have is not None else []) + list(arrs)
                if len({a.shape[1] for a in parts}) > 1:       # boxes (9 columns) + textured models (11)
                    parts = [pad_columns(a, 11) for a in parts]
                self.meshes[b][m] = np.concatenate(parts)
        self.cmin, self.cmax, self.cmin3, self.cmax3 = {}, {}, {}, {}
        for lvl in C.LEVEL_Y:
            boxes = self._col[lvl] or [(np.array([1e6, 0, 1e6]), np.array([1e6 + 1, 1, 1e6 + 1]))]
            mn = np.array([b[0] for b in boxes])
            mx = np.array([b[1] for b in boxes])
            self.cmin3[lvl], self.cmax3[lvl] = mn, mx
            self.cmin[lvl], self.cmax[lvl] = mn[:, [0, 2]], mx[:, [0, 2]]
        self.static_objects = dict(self._objects)
        self.static_decals = dict(self._decals)
        self.doors_by_level = defaultdict(list)
        for d in self.doors:
            if d.kind != "arch":
                self.doors_by_level[d.level].append(d)
        self.items_by_id = {it.id: it for it in self.items}
        self._static_links = defaultdict(set)
        for st in self.stairs:
            self._static_links[st.lower_room].add(st.upper_room)
            self._static_links[st.upper_room].add(st.lower_room)

    # ------------------------------------------------------------ state
    def reset(self):
        for d in self.doors:
            d.angle = d.target = 0.0
            d.fast = False
            d.locked = bool(d.locked_by)
        for it in self.items:
            it.taken = False
            it.read = False
        for hs in self.hide_spots:
            hs.occupied = False
        for hs in self.hotspots:
            hs.enabled = True
        for light in self.lights:
            light.on = True
        self.car.reset()

    def update(self, dt):
        for d in self.doors:
            d.update(dt)

    def set_car_collision(self, aabb=None):
        """Move the car's collision box (aabb = (lo, hi) 3D), or take it out of the world (None) while
        you drive. The nav grid is not rebuilt: the car is back at its home spot before the man is awake."""
        self.move_collider(0, self._car_col, aabb)

    def move_collider(self, level, i, aabb=None):
        """Move collision box number i on a level (aabb = (lo, hi) 3D), or take it away (None):
        the car, the hospital gate. The nav grid is not rebuilt."""
        if aabb is None:
            lo, hi = np.array([1e6, 0.0, 1e6]), np.array([1e6 + 1, 1.0, 1e6 + 1])
        else:
            lo, hi = np.asarray(aabb[0], float), np.asarray(aabb[1], float)
        self.cmin3[level][i], self.cmax3[level][i] = lo, hi
        self.cmin[level][i], self.cmax[level][i] = lo[[0, 2]], hi[[0, 2]]

    # ------------------------------------------------------------ collision
    def blocked(self, x, z, radius, level, ignore_doors=False):
        """True if a circle of `radius` at (x, z) on `level` overlaps a wall, prop or closed door."""
        mn, mx = self.cmin[level], self.cmax[level]
        cx = np.clip(x, mn[:, 0], mx[:, 0])
        cz = np.clip(z, mn[:, 1], mx[:, 1])
        if np.any((x - cx) ** 2 + (z - cz) ** 2 < radius * radius):
            return True
        if not ignore_doors:
            for d in self.doors_by_level[level]:
                if d.blocking:
                    x0, z0, x1, z1 = d.rect()
                    dx = x - min(max(x, x0), x1)
                    dz = z - min(max(z, z0), z1)
                    if dx * dx + dz * dz < radius * radius:
                        return True
        return False

    def blocked_mask(self, level, X, Z, radius, closed_doors=()):
        """Vectorised `blocked` for grids of points (doors are open unless listed)."""
        mn, mx = self.cmin[level], self.cmax[level]
        out = np.zeros(X.shape, dtype=bool)
        r = radius
        near = np.nonzero((mn[:, 0] < X.max() + r) & (mx[:, 0] > X.min() - r) &
                          (mn[:, 1] < Z.max() + r) & (mx[:, 1] > Z.min() - r))[0]
        for i in near:                                      # (boxes outside the grid cannot touch it)
            cx = np.clip(X, mn[i, 0], mx[i, 0])
            cz = np.clip(Z, mn[i, 1], mx[i, 1])
            out |= (X - cx) ** 2 + (Z - cz) ** 2 < radius * radius
        for d in self.doors:
            if d.id in closed_doors and d.level == level and d.kind != "arch":
                x0, z0, x1, z1 = d.rect()
                cx, cz = np.clip(X, x0, x1), np.clip(Z, z0, z1)
                out |= (X - cx) ** 2 + (Z - cz) ** 2 < radius * radius
        return out

    def surface(self, x, z, level):
        """(floor height, level) at a point; staircases blend heights and switch levels."""
        for st in self.stairs:
            if level in (st.lower, st.upper) and st.contains(x, z):
                t = st.t_at(x, z)
                return st.y_low + t * (st.y_high - st.y_low), (st.upper if t > 0.5 else st.lower)
        return C.LEVEL_Y[level], level

    def on_stairs(self, x, z, level):
        return any(level in (s.lower, s.upper) and s.contains(x, z) for s in self.stairs)

    # ------------------------------------------------------------ rooms and visibility
    def room_at(self, x, z, level):
        for r in self.room_list:
            if r.level == level and r.contains(x, z):
                return r.id
        return YARD_ID if level == 0 else None

    def links(self, room_id):
        """Rooms you can see/light into from `room_id` right now (open doors, arches, stairs)."""
        out = set(self._static_links.get(room_id, ()))
        for d in self.doors:
            if d.is_open and d.open_amount > 0.04:
                if d.a == room_id:
                    out.add(d.b)
                elif d.b == room_id:
                    out.add(d.a)
        return out

    def visible_rooms(self, room_id, depth=2):
        """Rooms worth drawing from `room_id`: itself plus rooms seen through open doors/stairs.
        Outdoors only the yard (house shell, roof, trees) and what the open front door shows."""
        if room_id is None:
            room_id = YARD_ID
        seen = {room_id}
        frontier = [room_id]
        for _ in range(depth):
            nxt = []
            for r in frontier:
                for n in self.links(r):
                    if n not in seen:
                        seen.add(n)
                        nxt.append(n)
            frontier = nxt
        for r in list(seen):                               # what you can see through windows
            seen |= self._window_links.get(r, set())
        return seen

    def affecting(self, room_id):
        return {room_id} | self.links(room_id)

    def room_name(self, room_id):
        if room_id == YARD_ID:
            return self.style.get("yard_name", "THE YARD")
        return self.rooms[room_id].name if room_id in self.rooms else ""

    def footstep_kind(self, x, z, level):
        if self.on_stairs(x, z, level):
            return "stairs"
        rid = self.room_at(x, z, level)
        if rid is None or rid == YARD_ID:
            return "dirt"
        return self.rooms[rid].footsteps

    def segment_clear(self, level, a, b, radius):
        """True if a circle of `radius` can slide from a to b (x, z) without touching anything.
        Doors are ignored (the killer opens them)."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        n = max(1, int(math.hypot(d[0], d[1]) / 0.2))
        t = np.linspace(0.0, 1.0, n + 1)[1:]
        px = a[0] + d[0] * t[:, None]
        pz = a[1] + d[1] * t[:, None]
        mn, mx = self.cmin[level], self.cmax[level]
        lo, hi = np.minimum(a, b) - radius, np.maximum(a, b) + radius      # only boxes near the line
        near = (mx[:, 0] >= lo[0]) & (mn[:, 0] <= hi[0]) & (mx[:, 1] >= lo[1]) & (mn[:, 1] <= hi[1])
        if not near.any():
            return True
        mn, mx = mn[near], mx[near]
        cx = np.clip(px, mn[None, :, 0], mx[None, :, 0])
        cz = np.clip(pz, mn[None, :, 1], mx[None, :, 1])
        return not np.any((px - cx) ** 2 + (pz - cz) ** 2 < radius * radius)

    def segments_clear(self, level, a, bs, radius):
        """Vectorised segment_clear from one point `a` to many points `bs` (K, 2) -> bool array (K,)."""
        a = np.asarray(a, float)
        bs = np.asarray(bs, float).reshape(-1, 2)
        d = bs - a                                                       # (K, 2)
        n = max(1, int(np.max(np.hypot(d[:, 0], d[:, 1])) / 0.2))
        t = np.linspace(0.0, 1.0, n + 1)[1:]                             # (n,)
        px = (a[0] + d[:, 0:1] * t).reshape(-1, 1)                       # (K*n, 1)
        pz = (a[1] + d[:, 1:2] * t).reshape(-1, 1)
        mn, mx = self.cmin[level], self.cmax[level]
        lo = np.minimum(a, bs.min(axis=0)) - radius
        hi = np.maximum(a, bs.max(axis=0)) + radius
        near = (mx[:, 0] >= lo[0]) & (mn[:, 0] <= hi[0]) & (mx[:, 1] >= lo[1]) & (mn[:, 1] <= hi[1])
        if not near.any():
            return np.ones(len(bs), bool)
        mn, mx = mn[near], mx[near]
        cx = np.clip(px, mn[None, :, 0], mx[None, :, 0])
        cz = np.clip(pz, mn[None, :, 1], mx[None, :, 1])
        hit = np.any((px - cx) ** 2 + (pz - cz) ** 2 < radius * radius, axis=1).reshape(len(bs), n)
        return ~hit.any(axis=1)

    def has_sight(self, a, b, level):
        """Line of sight between two 3-D points on one level: blocked by walls, tall furniture and
        closed doors (low furniture does not block the view)."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        dist = float(np.linalg.norm(d))
        if dist < 1e-6:
            return True
        d = d / dist
        t = float(np.min(self._ray_aabb(a, d, self.cmin3[level], self.cmax3[level])))
        if t < dist - 0.05:
            return False
        for door in self.doors_by_level[level]:
            if door.kind == "door" and door.angle < 0.35:             # you can see through the gate bars
                x0, z0, x1, z1 = door.rect()
                mn = np.array([x0, door.y0, z0])
                mx = np.array([x1, door.y0 + door.height, z1])
                if float(self._ray_aabb(a, d, mn, mx)) < dist - 0.05:
                    return False
        return True

    # ------------------------------------------------------------ picking (interaction ray)
    @staticmethod
    def _ray_aabb(o, d, mn, mx):
        d = np.where(np.abs(d) < 1e-9, 1e-9, d)
        inv = 1.0 / d
        t1, t2 = (mn - o) * inv, (mx - o) * inv
        tmin = np.max(np.minimum(t1, t2), axis=-1)
        tmax = np.min(np.maximum(t1, t2), axis=-1)
        hit = tmax >= np.maximum(tmin, 0.0)
        return np.where(hit, np.maximum(tmin, 0.0), np.inf)

    def pick(self, origin, direction, level, max_dist=C.INTERACT_RANGE, skip_hide=False):
        """What is the player looking at? Returns ('door'|'item'|'hide'|'spot'|'car', object, distance)
        or None. skip_hide: ignore hiding places (to see what else is there, e.g. the bed's own use)."""
        o = np.asarray(origin, float)
        d = np.asarray(direction, float)
        wall_t = float(np.min(self._ray_aabb(o, d, self.cmin3[level], self.cmax3[level])))
        best = None
        for door in self.doors_by_level[level]:
            half = np.array([door.width / 2 + 0.05, door.height / 2, 0.3] if door.axis == "x"
                            else [0.3, door.height / 2, door.width / 2 + 0.05])
            c = np.array([door.x, door.y0 + door.height / 2, door.z])
            t = float(self._ray_aabb(o, d, c - half, c + half))
            if t <= max_dist and t < wall_t and (best is None or t < best[2]):
                best = ("door", door, t)
        for hs in self.hide_spots:
            if skip_hide or hs.level != level or hs.occupied:
                continue
            t = float(self._ray_aabb(o, d, hs.aabb[0], hs.aabb[1]))
            if t <= max_dist and (best is None or t < best[2]):
                centre = (hs.aabb[0] + hs.aabb[1]) / 2
                holds = np.all((self.cmin3[level] - 0.06 <= centre) & (centre <= self.cmax3[level] + 0.06), axis=1)
                keep = ~holds
                wt = float(np.min(self._ray_aabb(o, d, self.cmin3[level][keep], self.cmax3[level][keep]))) if keep.any() else np.inf
                if t < wt:
                    best = ("hide", hs, t)
        for it in self.items:
            if it.taken or it.hidden or it.level != level:
                continue
            t = float(self._ray_aabb(o, d, it.aabb[0], it.aabb[1]))
            if t <= max_dist and (best is None or t < best[2]):
                # ignore the furniture the item rests on when checking for occluders
                p = np.asarray(it.pos)
                holds = np.all((self.cmin3[level] - 0.06 <= p) & (p <= self.cmax3[level] + 0.06), axis=1)
                keep = ~holds
                wt = float(np.min(self._ray_aabb(o, d, self.cmin3[level][keep], self.cmax3[level][keep]))) if keep.any() else np.inf
                if t < wt:
                    best = ("item", it, t)
        for hs in self.hotspots:
            if not hs.enabled or hs.level != level:
                continue
            t = float(self._ray_aabb(o, d, hs.aabb[0], hs.aabb[1]))
            if t <= max_dist and (best is None or t < best[2]):
                centre = (hs.aabb[0] + hs.aabb[1]) / 2
                holds = np.all((self.cmin3[level] - 0.08 <= centre) & (centre <= self.cmax3[level] + 0.08), axis=1)
                keep = ~holds
                wt = float(np.min(self._ray_aabb(o, d, self.cmin3[level][keep], self.cmax3[level][keep]))) if keep.any() else np.inf
                if t < wt:
                    best = ("spot", hs, t)
        car = self.car
        if level == 0 and not car.running:
            t = float(self._ray_aabb(o, d, car.aabb[0], car.aabb[1]))
            if t <= max_dist + 0.4 and (best is None or t < best[2]):
                centre = (car.aabb[0] + car.aabb[1]) / 2
                holds = np.all((self.cmin3[level] - 0.06 <= centre) & (centre <= self.cmax3[level] + 0.06), axis=1)
                keep = ~holds
                wt = float(np.min(self._ray_aabb(o, d, self.cmin3[level][keep], self.cmax3[level][keep]))) if keep.any() else np.inf
                if t < wt:
                    best = ("car", car, t)
        return best

    def ray_blocked_at(self, origin, direction, level):
        """Distance along a ray to the first wall, piece of furniture or closed door (for bullets)."""
        o = np.asarray(origin, float)
        d = np.asarray(direction, float)
        t = float(np.min(self._ray_aabb(o, d, self.cmin3[level], self.cmax3[level])))
        for door in self.doors_by_level[level]:
            if door.kind == "door" and door.angle < 0.35:
                x0, z0, x1, z1 = door.rect()
                t = min(t, float(self._ray_aabb(o, d, np.array([x0, door.y0, z0]),
                                                np.array([x1, door.y0 + door.height, z1]))))
        return t

    def gate_reached(self, x, z):
        if self.gate is None:                    # houses without the gate (Episode 1) have no foot escape
            return False
        return C.GATE_X[0] <= x <= C.GATE_X[1] and z >= C.GATE_Z

    def item(self, item_id):
        return self.items_by_id[item_id]
