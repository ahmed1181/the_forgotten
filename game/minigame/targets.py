"""Targets: cardboard silhouettes on metal stands, and how they move, get hit and fall.

A target's face is a thin box W x H (H = art.ASPECT * W) standing on a post; its frame has x to
the right, y up and z toward the shooter (+z), with the origin in the middle of the face. The
painted side faces +z: a spinning target only scores on that side.
"""
import math

import numpy as np

from ..mathutil import rot_x, scale_matrix, translate
from . import art

BASE_Y = 0.75                    # bottom edge of a face standing up (the top of its post)
FACE_W = 0.6                     # metres per unit of size
FALL_TIME = 0.35
SINK_AFTER = 0.7
SINK_TIME = 0.5
METAL = (0.32, 0.33, 0.36)


def _rot_y(a):
    c, s = math.cos(a), math.sin(a)
    m = np.identity(4, dtype=np.float32)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def _obj(model, scale, tint, material, emissive=False):
    return {"model": model.astype(np.float32), "scale": tuple(float(s) for s in scale), "material": material,
            "tint": tuple(float(c) for c in tint), "emissive": emissive, "dynamic": True}


class Target:
    def __init__(self, spec):
        self.spec = spec
        self.kind = spec.get("kind", "target")               # target | decoy | boss | bonus
        self.motion = spec.get("motion") or None
        self.x0, self.z = float(spec["x"]), float(spec["z"])
        size = float(spec.get("size", 1.0))
        if self.kind == "bonus":
            self.w = self.h = 0.55 * size
        else:
            self.w = FACE_W * size
            self.h = self.w * art.ASPECT
        self.hits_needed = int(spec.get("hits", 1))
        self.base = float(spec.get("y", BASE_Y))
        self.reset()

    def reset(self):
        self.t = 0.0
        self.hits = 0
        self.cleared = False          # went down (scored) - or, for a decoy, never
        self.gone = False             # fell and sank out of sight
        self.down_t = -1.0            # seconds since it started falling
        self.fall_time = FALL_TIME
        self.rock, self.rock_v = 0.0, 0.0      # spring: lean back (radians)
        self.shake = 0.0
        self.flash = 0.0
        self.holes = []               # (x, y) on the face, metres from its centre
        self.up = 1.0                 # pop-ups: 0 hidden behind the cover .. 1 up
        self.spin = 0.0
        self.x = self.x0
        self.y = self.base + self.h / 2
        self._update_pose()

    # ------------------------------------------------------------------ motion
    @property
    def required(self):
        return self.kind in ("target", "boss")

    @property
    def popup(self):
        return bool(self.motion) and self.motion.get("type") == "popup"

    def _popup_up(self, t):
        m = self.motion
        up, down, rise = m["up"], m["down"], 0.22
        cycle = up + down + 2 * rise
        k = (t + m.get("phase", 0.0)) % cycle
        if k < down:
            return 0.0
        k -= down
        if k < rise:
            return k / rise
        k -= rise
        if k < up:
            return 1.0
        return max(0.0, 1.0 - (k - up) / rise)

    def update(self, dt):
        """One fixed step."""
        self.t += dt
        m = self.motion or {}
        if not self.cleared:
            slide = m if m.get("type") == "slide" else m.get("slide")
            if slide:
                self.x = self.x0 + slide["amp"] * math.sin(self.t * slide["speed"] + slide.get("phase", 0.0))
            if m.get("type") == "popup":
                u = self._popup_up(self.t)
                self.up = u * u * (3 - 2 * u)
            if m.get("type") == "spin":
                self.spin = self.t * m["speed"] + m.get("phase", 0.0)
            if self.kind == "bonus":
                self.x = self.x0 + self.t * m.get("speed", 2.8)
                self.spin = math.sin(self.t * 3.0) * 0.5
                if abs(self.x) > 9.0 and self.t > 1.0:
                    self.gone = True
        # a damped spring for the lean-back (critically damped-ish, stable at any step <= 1/30 s)
        k, c = 140.0, 14.0
        self.rock_v += (-k * self.rock - c * self.rock_v) * dt
        self.rock += self.rock_v * dt
        self.shake = max(0.0, self.shake - dt * 3.5)
        self.flash = max(0.0, self.flash - dt)
        if self.down_t >= 0.0:
            self.down_t += dt
            if self.down_t > SINK_AFTER + SINK_TIME:
                self.gone = True
        self._update_pose()

    def fall_angle(self):
        if self.down_t < 0.0:
            return 0.0
        f = min(1.0, self.down_t / self.fall_time)
        return (math.pi / 2) * (f * f * (3 - 2 * f))

    def _update_pose(self):
        drop = (1.0 - self.up) * (self.h + 0.15)
        sink = 0.0
        if self.down_t > SINK_AFTER:
            sink = min(1.0, (self.down_t - SINK_AFTER) / SINK_TIME) * 0.6
        shake = math.sin(self.t * 70.0) * 0.035 * self.shake
        lean = self.rock + self.fall_angle()
        hy = self.h / 2
        self.matrix = (translate(self.x + shake, self.base + hy - drop - sink, self.z)
                       @ translate(0.0, -hy, 0.0) @ rot_x(-lean) @ translate(0.0, hy, 0.0)
                       @ _rot_y(self.spin))
        self.y = self.base + hy - drop

    # ------------------------------------------------------------------ shooting
    def hittable(self):
        if self.gone or self.down_t >= 0.0:
            return False
        return not self.popup or self.up > 0.45

    def ray_hit(self, origin, direction, drift_x=0.0):
        """Where a shot meets this face: (distance, zone code, (lx, ly), front) or None.
        drift_x: the wind's sideways push on the bullet by the time it gets this far."""
        if not self.hittable():
            return None
        inv = np.linalg.inv(self.matrix.astype(np.float64))
        o = inv @ np.array([origin[0] - drift_x, origin[1], origin[2], 1.0])
        d = inv[:3, :3] @ np.asarray(direction, np.float64)
        if abs(d[2]) < 1e-9:
            return None
        t = -o[2] / d[2]
        if t <= 0.0:
            return None
        lx, ly = o[0] + d[0] * t, o[1] + d[1] * t
        u, v = lx / self.w + 0.5, ly / self.h + 0.5
        if not (0.0 <= u <= 1.0 and 0.0 <= v <= 1.0):
            return None
        if self.kind == "bonus":
            z = art.BULL if bool(art.star_inside(u, v)) else art.MISS
        else:
            z = art.zone(u, v)
        if z == art.MISS:
            return None
        return float(t), z, (float(lx), float(ly)), bool(d[2] < 0.0)

    def cover_hit(self, origin, direction):
        """Pop-up targets hide behind a low wall; the distance to it along the shot, or None."""
        if not self.popup:
            return None
        c, s = self.cover_box()
        lo = np.array(c) - np.array(s) / 2
        hi = np.array(c) + np.array(s) / 2
        o, d = np.asarray(origin, np.float64), np.asarray(direction, np.float64)
        with np.errstate(divide="ignore", invalid="ignore"):
            t1, t2 = (lo - o) / d, (hi - o) / d
        tmin = np.nanmax(np.minimum(t1, t2))
        tmax = np.nanmin(np.maximum(t1, t2))
        if tmax >= max(tmin, 0.0):
            return float(max(tmin, 0.0))
        return None

    def cover_box(self):
        m = self.motion or {}
        slide = m.get("slide")
        span = (slide["amp"] * 2 if slide else 0.0) + self.w + 0.35
        return (self.x0, (self.base + 0.08) / 2, self.z + 0.45), (span, self.base + 0.08, 0.3)

    def register_hit(self, zone, local, front):
        """React to a hit. Returns 'cleared', 'hit' (boss: more to go), 'back' or 'decoy'."""
        self.flash = 0.12
        self.holes.append(local)
        if len(self.holes) > 12:
            self.holes.pop(0)
        if self.kind == "decoy":
            self.shake = 1.0
            self.rock_v -= 3.0
            return "decoy"
        if not front:                                           # the plain back of a spinning target
            self.rock_v += 5.0
            return "back"
        self.hits += 1
        if self.kind == "boss" and self.hits < self.hits_needed:
            self.rock_v += 7.0
            self.shake = 0.6
            return "hit"
        self.cleared = True
        if zone == art.BULL:                                    # flips straight down
            self.fall_time = 0.16
            self.down_t = 0.0
        elif zone in (art.INNER, art.OUTER):                    # shakes, then goes
            self.shake = 1.0
            self.fall_time = 0.3
            self.down_t = 0.0
        else:                                                   # rocks back, then goes
            self.rock_v += 9.0
            self.fall_time = 0.45
            self.down_t = 0.0
        return "cleared"

    # ------------------------------------------------------------------ drawing
    def objects(self):
        if self.gone:
            return []
        out = []
        M = self.matrix
        boost = 1.0 + self.flash * 14.0
        if self.kind == "bonus":
            s = (self.w, self.h, 0.02)
            glow = 0.9 + 0.3 * math.sin(self.t * 12.0)
            out.append(_obj(M @ scale_matrix(*s), s, (1.6 * glow, 1.3 * glow, 0.4), "gal_bonus", emissive=True))
            return out
        face = {"decoy": "gal_decoy"}.get(self.kind, "gal_target")
        tint = (1.45, 0.55, 0.42) if self.kind == "boss" else (1.0, 1.0, 1.0)
        s = (self.w, self.h, 0.012)
        out.append(_obj(M @ scale_matrix(*s), s, tuple(c * boost for c in tint), face))
        out.append(_obj(M @ translate(0, 0, -0.016) @ scale_matrix(*s), s, (1.0, 1.0, 1.0), "gal_back"))
        for hx, hy in self.holes:                               # bullet holes: torn paper, dark middle
            out.append(_obj(M @ translate(hx, hy, 0.0075) @ scale_matrix(0.032, 0.032, 0.003),
                            (0.032, 0.032, 0.003), (0.75, 0.7, 0.62), "wall"))
            out.append(_obj(M @ translate(hx, hy, 0.0095) @ scale_matrix(0.016, 0.016, 0.003),
                            (0.016, 0.016, 0.003), (0.0, 0.0, 0.0), "wall", emissive=True))
        # the stand: a hinge bar and a post (hidden behind the cover for pop-ups)
        sink = max(0.0, (self.down_t - SINK_AFTER) / SINK_TIME) * 0.6 if self.down_t > SINK_AFTER else 0.0
        post_h = self.base - sink
        if not self.popup and post_h > 0.05:
            px = self.x
            out.append(_obj(translate(px, post_h / 2, self.z - 0.03) @ scale_matrix(0.05, post_h, 0.05),
                            (0.05, post_h, 0.05), METAL, "metal"))
            hw = min(self.w * 0.7, 0.9)
            out.append(_obj(translate(px, post_h, self.z - 0.03) @ scale_matrix(hw, 0.04, 0.05),
                            (hw, 0.04, 0.05), METAL, "metal"))
            out.append(_obj(translate(px, 0.02, self.z - 0.03) @ scale_matrix(0.45, 0.04, 0.32),
                            (0.45, 0.04, 0.32), (0.2, 0.2, 0.22), "metal"))
        m = self.motion or {}
        slide = m if m.get("type") == "slide" else m.get("slide")
        if slide and not self.popup:                            # the rail it runs on
            span = slide["amp"] * 2 + 0.6
            out.append(_obj(translate(self.x0, 0.03, self.z - 0.03) @ scale_matrix(span, 0.06, 0.08),
                            (span, 0.06, 0.08), (0.25, 0.25, 0.27), "metal"))
        if self.popup:
            c, s = self.cover_box()
            out.append(_obj(translate(*c) @ scale_matrix(*s), s, (0.42, 0.36, 0.3), "wood"))
            out.append(_obj(translate(c[0], s[1] + 0.01, c[2] + 0.1) @ scale_matrix(s[0], 0.02, 0.08),
                            (s[0], 0.02, 0.08), (1.6, 1.2, 0.2), "wall", emissive=True))   # hazard strip
        return out


def make(specs):
    return [Target(s) for s in specs]


def bonus_target(z=-14.0, y=3.0, direction=1.0):
    """The bonus star that flies across the range now and then."""
    spec = dict(x=-8.5 * direction, z=z, size=1.0, kind="bonus", y=y,
                motion={"type": "fly", "speed": 2.9 * direction})
    t = Target(spec)
    t.base = y
    t.reset()
    return t
