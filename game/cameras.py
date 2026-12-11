"""Cheap home cameras (Episode 1, Night 5 onward).

You buy a 3-pack at the gas station, mount them on spots around the house (E on a mount spot shows a
ghost preview first; right mouse takes one down again) and watch them on the phone (TAB, then Q to
the CAMERAS tab). The phone shows a live 160x120 feed (rendered only while that tab is open, ~10 FPS)
with grain, and recorded clips of what happened while you slept.

DATA (house_sitter_nights): MOUNTS [dict(id, name, room, pos=(x, y, z), yaw, pitch)] - y above the
room's floor, yaw in the player's convention (degrees, 0 = +x, 90 = +z). CLIPS = FOOTAGE: the night-5
route. It is walked once and logged at 10 Hz (stalker.record); every camera's clip is cut from that ONE
log - the stretch where he is really in that camera's view, plus two seconds either side - so the clips
agree with each other (same man, same clock). Old-style clip tables {clip id: dict(path=...)} still work.
"""
import math

import numpy as np

from . import models
from .mathutil import rot_y, scale_matrix, translate

FOV = 72.0
PAD = 2.0                                   # seconds of empty hallway before and after him in a clip


class Cameras:
    def __init__(self, world, mounts, clips):
        self.world = world
        self.mounts = {m["id"]: m for m in mounts}
        self.order = [m["id"] for m in mounts]
        self.footage = clips if isinstance(clips, dict) and "route" in clips else None
        self._clips = None if self.footage is not None else clips
        self.log, self.door_times = [], {}
        self.reset()
        self._parts = None

    # ------------------------------------------------------------------ the night-5 recording
    @property
    def clips(self):
        if self._clips is None:
            self._clips = self.cut()
        return self._clips

    def record(self):
        """Walk the route and log it (deterministic: the same log every time)."""
        from .stalker import record
        self.log, self.door_times = record(self.world, self.footage)
        return self.log

    def in_view_times(self, mid, log=None):
        """Log rows (indices) in which a camera at its mounted spot really sees him (head, chest or feet)."""
        log = self.log if log is None else log
        eye, front, lvl, _ = self.pose(mid, default=True)
        rows = [i for i, r in enumerate(log) if r[5] == lvl]
        if not rows:
            return []
        from .stalker import sight_many
        pts = []
        for i in rows:
            _, x, y, z = log[i][:4]
            pts += [(x, y + 1.65, z), (x, y + 1.2, z), (x, y + 0.15, z)]
        pts = np.array(pts, float)
        to = pts - eye
        d = np.linalg.norm(to, axis=1)
        inside = (d < 12.0) & (d > 0.2) & ((to @ front) / np.maximum(d, 1e-6) > math.cos(math.radians(FOV * 0.62)))
        saved = self._open_route_doors()
        try:
            clear = sight_many(self.world, eye[None, :], pts, lvl)
        finally:
            self._restore_doors(saved)
        ok = (inside & clear).reshape(-1, 3).any(axis=1)
        return [rows[k] for k in np.nonzero(ok)[0]]

    def cut(self):
        """{"n5:<mount>": dict(mount, night, start, length, time)} - one clip per camera that saw him."""
        if self.footage is None:
            return {}
        if not self.log:
            self.record()
        f = self.footage
        rate = 10.0
        end = self.log[-1][0] if self.log else 0.0
        out = {}
        for mid in self.order:
            rows = self.in_view_times(mid)
            if not rows:
                continue
            t0 = max(0.0, self.log[rows[0]][0] - PAD)
            t1 = min(end, self.log[rows[-1]][0] + PAD)
            out[f"n{f['night']}:{mid}"] = dict(mount=mid, night=f["night"], start=round(t0, 2),
                                               length=round(t1 - t0, 2), time=tuple(f["start"]),
                                               level=self.mounts_level(mid), rate=rate)
        return out

    def mounts_level(self, mid):
        return self.world.rooms[self.mounts[mid]["room"]].level

    def _open_route_doors(self):
        saved = []
        for did in self.door_times:
            for d in self.world.doors:
                if d.id == did:
                    saved.append((d, d.angle, d.target))
                    d.angle = d.target = 1.1
        return saved

    @staticmethod
    def _restore_doors(saved):
        for d, a, t in saved:
            d.angle, d.target = a, t

    def clip_time(self):
        """Seconds into the night-5 log at the current point of the playing clip (None: no clip)."""
        if self.clip is None:
            return None
        c = self.clips[self.clip[0]]
        return c.get("start", 0.0) + self.clip[1]

    def doors_at(self, t):
        """{door id: angle} of the doors he opened, as they were `t` seconds into the recording."""
        return {did: (1.1 if t >= t0 else 0.0) for did, t0 in self.door_times.items()}

    def reset(self):
        self.carrying = 0                  # cameras in your hands, not yet mounted
        self.bought = False
        self.placed = {}                   # mount id -> dict(yaw, pitch, tampered)
        self.view = 0                      # which placed camera the phone shows
        self.clip = None                   # [clip id, seconds into it] while a recording plays
        self.unlocked = []                 # clip ids you can watch
        self.watched = set()
        self.online = True
        self.feed_t = 0.0                  # seconds until the next feed frame

    # ------------------------------------------------------------------ state for saves
    def state(self):
        out = {"carrying": self.carrying, "bought": self.bought, "unlocked": list(self.unlocked),
               "watched": sorted(self.watched),
               "placed": {k: dict(v) for k, v in self.placed.items()}}
        if self.unlocked and self.log:                     # the recording itself (replayed from this log)
            out["log"] = [list(r) for r in self.log]
            out["doors"] = dict(self.door_times)
        return out

    def load(self, data):
        self.reset()
        if not isinstance(data, dict):
            return
        log = data.get("log")
        if self.footage is not None and isinstance(log, list) and log and \
                all(isinstance(r, list) and len(r) == 7 for r in log):
            self.log = [[float(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), int(r[5]), str(r[6])]
                        for r in log]
            self.door_times = {str(k): float(v) for k, v in (data.get("doors") or {}).items()}
            self._clips = None
        self.carrying = int(data.get("carrying", 0))
        self.bought = bool(data.get("bought", False))
        self.unlocked = [c for c in data.get("unlocked", []) if c in self.clips]
        self.watched = set(data.get("watched", []))
        for k, v in (data.get("placed") or {}).items():
            if k in self.mounts and isinstance(v, dict):
                self.placed[k] = {"yaw": float(v.get("yaw", self.mounts[k]["yaw"])),
                                  "pitch": float(v.get("pitch", self.mounts[k].get("pitch", -12.0))),
                                  "tampered": bool(v.get("tampered", False))}

    # ------------------------------------------------------------------ mounting
    def can_mount(self, mid):
        return self.carrying > 0 and mid in self.mounts and mid not in self.placed

    def mount(self, mid):
        if not self.can_mount(mid):
            return False
        m = self.mounts[mid]
        self.placed[mid] = {"yaw": float(m["yaw"]), "pitch": float(m.get("pitch", -12.0)), "tampered": False}
        self.carrying -= 1
        return True

    def unmount(self, mid):
        if mid not in self.placed:
            return False
        del self.placed[mid]
        self.carrying += 1
        self.view = 0
        return True

    def placed_ids(self):
        return [m for m in self.order if m in self.placed]

    def tamper(self, mid):
        """He turned it to face the wall."""
        if mid in self.placed:
            p = self.placed[mid]
            p["tampered"] = True
            p["yaw"] = (p["yaw"] + 180.0) % 360.0
            p["pitch"] = -2.0

    def fix(self, mid):
        if mid in self.placed and self.placed[mid]["tampered"]:
            m = self.mounts[mid]
            self.placed[mid] = {"yaw": float(m["yaw"]), "pitch": float(m.get("pitch", -12.0)), "tampered": False}
            return True
        return False

    # ------------------------------------------------------------------ viewing
    def current(self):
        ids = self.placed_ids()
        if not ids:
            return None
        if self.clip is not None:
            return self.clips[self.clip[0]]["mount"] if self.clips[self.clip[0]]["mount"] in self.placed else ids[0]
        return ids[self.view % len(ids)]

    def next_view(self):
        ids = self.placed_ids()
        if ids:
            self.view = (self.view + 1) % len(ids)

    def pose(self, mid, default=False):
        """(eye, front, level, room) of a mounted camera (default=True: as mounted, not turned)."""
        m = self.mounts[mid]
        p = {"yaw": m["yaw"], "pitch": m.get("pitch", -12.0)}
        if not default:
            p = self.placed.get(mid, p)
        r = self.world.rooms[m["room"]]
        x, y, z = m["pos"]
        yaw, pitch = math.radians(p["yaw"]), math.radians(p["pitch"])
        front = np.array([math.cos(yaw) * math.cos(pitch), math.sin(pitch), math.sin(yaw) * math.cos(pitch)],
                         np.float32)
        eye = np.array([x, r.y0 + y, z], np.float32) + front * 0.12
        return eye, front, r.level, m["room"]

    def sees(self, mid, x, y, z, level):
        """Is a point inside a camera's view (for MOTION alerts)?"""
        eye, front, lvl, _ = self.pose(mid)
        if lvl != level:
            return False
        to = np.array([x, y, z], np.float32) - eye
        d = float(np.linalg.norm(to))
        if d > 12.0 or d < 0.2:
            return False
        if float(np.dot(to / d, front)) < math.cos(math.radians(FOV * 0.62)):
            return False
        return self.world.has_sight(eye, np.array([x, y, z], np.float32), lvl)

    def play(self, clip_id):
        if clip_id in self.clips:
            self.clip = [clip_id, 0.0]
            self.watched.add(clip_id)

    def update(self, dt):
        if self.clip is not None:
            self.clip[1] += dt
            if self.clip[1] > self.clips[self.clip[0]]["length"]:
                self.clip = None

    def clip_figure(self):
        """(x, y, z, yaw, level, animation) of him in the playing recording, or None."""
        if self.clip is None:
            return None
        c = self.clips[self.clip[0]]
        if "path" in c:                                    # an old-style clip table
            t = self.clip[1]
            pts = c["path"]
            if t < pts[0][0] or t > pts[-1][0]:
                return None
            for (t0, x0, z0), (t1, x1, z1) in zip(pts, pts[1:]):
                if t0 <= t <= t1:
                    k = (t - t0) / max(1e-6, t1 - t0)
                    return (x0 + (x1 - x0) * k, 0.0, z0 + (z1 - z0) * k, math.atan2(x1 - x0, z1 - z0),
                            c["level"], "walk")
            return None
        return self.log_pose(self.clip_time())

    def log_pose(self, t):
        """His logged pose `t` seconds into the recording (None before/after)."""
        if not self.log and self.footage is not None:
            self.record()
        if not self.log or t is None or t < self.log[0][0] or t > self.log[-1][0]:
            return None
        rate = 10.0
        i = min(len(self.log) - 1, max(0, int(round((t - self.log[0][0]) * rate))))
        _, x, y, z, yaw, lvl, anim = self.log[i]
        return x, y, z, yaw, lvl, anim

    def clip_clock(self):
        """The recording's time stamp text (the same clock on every camera)."""
        if self.clip is None:
            return ""
        c = self.clips[self.clip[0]]
        h, m, s = c["time"]
        total = h * 3600 + m * 60 + s + int(c.get("start", 0.0) + self.clip[1])
        return f"{total // 3600 % 12 or 12}:{total // 60 % 60:02d}:{total % 60:02d} AM"

    # ------------------------------------------------------------------ drawing the cameras themselves
    def _pieces(self):
        if self._parts is None:
            self._parts = []
            from . import props
            parts = props.load("security_camera_01")
            for i, (mat, col, tris) in enumerate(parts or ()):
                key = f"cam/model/{i}"
                if key not in models.MESHES:
                    models.register_mesh(key, tris)
                self._parts.append((key, mat, col))
        return self._parts

    def _model(self, mid, yaw_deg, ghost=False):
        m = self.mounts[mid]
        r = self.world.rooms[m["room"]]
        x, y, z = m["pos"]
        # the model looks along its +z; our yaw is 0 = +x, 90 = +z  ->  turn by (90 - yaw)
        base = translate(x, r.y0 + y - 0.06, z) @ rot_y(math.radians(90.0 - yaw_deg))
        pieces = self._pieces()
        if pieces:
            s = 0.55
            mm = base @ scale_matrix(s, s, s)
            tint = (0.5, 0.9, 0.6) if ghost else None
            return [models.mesh_object(k, mm, mat, tint or col, emissive=ghost) for k, mat, col in pieces]
        out = []
        for c, size, col in (((0.0, 0.0, 0.0), (0.09, 0.07, 0.13), (0.85, 0.85, 0.82)),
                             ((0.0, 0.0, 0.07), (0.05, 0.05, 0.02), (0.05, 0.05, 0.06))):
            mm = base @ translate(*c) @ scale_matrix(*size)
            out.append({"model": mm.astype(np.float32), "scale": size, "material": "metal",
                        "tint": (0.5, 0.9, 0.6) if ghost else col, "emissive": ghost, "dynamic": True})
        return out

    def objects(self, room, ghost_mount=None):
        out = []
        for mid, p in self.placed.items():
            if self.mounts[mid]["room"] == room:
                out += self._model(mid, p["yaw"])
                if self.online:                                   # the little red recording light
                    eye, front, _, _ = self.pose(mid)
                    c = eye + front * 0.02 + np.array([0.0, 0.03, 0.0], np.float32)
                    out.append({"model": (translate(*c) @ scale_matrix(0.012, 0.012, 0.012)).astype(np.float32),
                                "scale": (0.012, 0.012, 0.012), "material": "wood", "tint": (1.6, 0.1, 0.08),
                                "emissive": True, "dynamic": True})
        if ghost_mount is not None and ghost_mount not in self.placed and self.mounts[ghost_mount]["room"] == room:
            out += self._model(ghost_mount, self.mounts[ghost_mount]["yaw"], ghost=True)
        return out
