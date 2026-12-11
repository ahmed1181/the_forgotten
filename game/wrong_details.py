"""Wrong details (Episode 1): each night a few small things in the house are not how you left them.

DATA (house_sitter_nights.DETAILS), one dict per changed thing:
    dict(id, night, room, asset, only=None, scale=1.0, before=(x, y, z, yaw), after=(x, y, z, yaw),
         herring=False, kind="prop")
    before/after: where the object is before that night / from that night on (y above the room's
    floor, yaw in degrees); None = not there at all. kind "light": a room's light was left on
    (no object; `room` is the room). herring=True: a harmless change (a dripping tap, the cat knocked
    something over) - it is not counted, so the game stays fair.

The changes are never explained. You "notice" one by looking at it for DETAIL_NOTICE seconds from up
close (a soft tick); the epilogue says how many you noticed.
"""
import math

import numpy as np

from . import config as C
from . import models
from .mathutil import rot_y, scale_matrix, translate

NOTICE_DIST = 4.5
NOTICE_DOT = 0.93


class Details:
    def __init__(self, world, table):
        self.world = world
        self.table = [d for d in table]
        self.noticed = set()              # ids (saved across nights)
        self.night = 1
        self._look = {}                   # id -> seconds looked at
        self._parts = {}                  # id -> [(key, material, tint)] model pieces (loaded once)

    @property
    def real(self):
        return [d for d in self.table if not d.get("herring")]

    def set_night(self, night):
        self.night = night
        self._look = {}

    def changed(self, d):
        return self.night >= d["night"]

    def pose(self, d):
        return d["after"] if self.changed(d) else d["before"]

    def lights_on(self):
        """Rooms whose light was left on (switched on when the night begins)."""
        return {d["room"] for d in self.table if d.get("kind") == "light" and self.night == d["night"]}

    # ------------------------------------------------------------------ models
    def _pieces(self, d):
        hit = self._parts.get(d["id"])
        if hit is not None:
            return hit
        out = []
        from . import props
        parts = props.load(d["asset"], d.get("only")) if d.get("asset") else None
        for i, (mat, col, tris) in enumerate(parts or ()):
            key = f"detail/{d['id']}/{i}"
            if key not in models.MESHES:
                models.register_mesh(key, tris)
            out.append((key, mat, tuple(c * t for c, t in zip(col, d.get("tint", (1.0, 1.0, 1.0))))))
        self._parts[d["id"]] = out
        return out

    def _floor(self, room):
        r = self.world.rooms.get(room)
        return r.y0 if r is not None else 0.0

    def objects(self, room):
        """Dynamic objects for one room bucket."""
        out = []
        for d in self.table:
            if d["room"] != room or d.get("kind") == "light":
                continue
            p = self.pose(d)
            if p is None:
                continue
            x, y, z, yaw = p
            s = float(d.get("scale", 1.0))
            # yaw in the layout's convention (quarter turns * 90 + extra yaw: 90 = +z becomes -x)
            m = translate(x, y + self._floor(room), z) @ rot_y(-math.radians(yaw)) @ scale_matrix(s, s, s)
            tilt = d.get("tilt_after") if self.changed(d) else None
            if tilt:                                        # knocked over / turned face down
                c, sn = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
                m = m @ np.array([[1, 0, 0, 0], [0, c, -sn, 0], [0, sn, c, 0], [0, 0, 0, 1]], np.float32)
            pieces = self._pieces(d)
            if pieces:
                out += [models.mesh_object(key, m, mat, tint) for key, mat, tint in pieces]
            else:                                           # no model file: a plain box stands in
                size = d.get("box", (0.3, 0.3, 0.3))
                bm = m @ translate(0.0, size[1] / 2, 0.0) @ scale_matrix(*size)
                out.append({"model": bm.astype(np.float32), "scale": tuple(size), "material": "wood",
                            "tint": d.get("tint", (0.6, 0.5, 0.4)), "emissive": False, "dynamic": True})
        return out

    def collision_boxes(self):
        """Solid footprints (chairs) at their current pose: [(level, centre, size)]."""
        out = []
        for d in self.table:
            if not d.get("solid") or d.get("kind") == "light":
                continue
            p = self.pose(d)
            if p is None:
                continue
            r = self.world.rooms[d["room"]]
            w, dd = d["solid"]
            out.append((r.level, (p[0], r.y0 + 0.4, p[2]), (w, 0.8, dd)))
        return out

    # ------------------------------------------------------------------ noticing
    def update(self, dt, eye, front, level, room):
        """Returns the id of a detail you just noticed (and it was a real one), else None."""
        for d in self.table:
            if d["id"] in self.noticed or not self.changed(d):
                continue
            if d.get("kind") == "light":
                if room == d["room"] and d["night"] == self.night:
                    self.noticed.add(d["id"])
                    return None if d.get("herring") else d["id"]
                continue
            r = self.world.rooms.get(d["room"])
            if r is None or r.level != level or room != d["room"]:
                continue
            p = self.pose(d)
            if p is None:
                p = d["before"]
            if p is None:
                continue
            c = np.array([p[0], r.y0 + p[1] + d.get("look_y", 0.3), p[2]], np.float32)
            to = c - eye
            dist = float(np.linalg.norm(to))
            if dist > NOTICE_DIST:
                continue
            if float(np.dot(to / max(dist, 1e-6), front)) > NOTICE_DOT:
                self._look[d["id"]] = self._look.get(d["id"], 0.0) + dt
                if self._look[d["id"]] >= C.DETAIL_NOTICE:
                    self.noticed.add(d["id"])
                    return None if d.get("herring") else d["id"]
        return None

    def count(self):
        return sum(1 for d in self.real if d["id"] in self.noticed)
