"""Biscuit, the Hallorans' cat (Episode 1). A small procedural model (boxes) with a walk cycle.

The cat is an early-warning system: she follows you about, stares up at the ceiling when he is above
you, hisses and runs when he is near, refuses to go into some rooms and hides under the guest bed when
she is scared (the storm, the finale). She is never hurt for a cheap scare.

States: idle, wander, follow, stare, flee, hide, eat, carried (the finale: you can pick her up).
`update()` returns events for the episode: ("meow",), ("purr",), ("hiss",), ("growl",).
"""
import math
import random

import numpy as np

from .mathutil import rot_y, scale_matrix, translate

FUR = (0.62, 0.42, 0.24)          # a ginger tabby
FUR_DARK = (0.38, 0.24, 0.13)
BELLY = (0.86, 0.78, 0.66)
EYE = (0.85, 0.75, 0.2)
SPEED = {"follow": 1.6, "wander": 0.7, "flee": 3.4, "hide": 3.0, "eat": 1.2}
RADIUS = 0.14


class Cat:
    def __init__(self, world, nav, home=(3.2, 5.0, 0), seed=3):
        self.world, self.nav = world, nav
        self.rng = random.Random(seed)
        self.home = home
        self.hide_spot = (1.4, 4.1, 1)          # under the guest bed
        self.reset()

    def reset(self, x=None, z=None, level=None):
        hx, hz, hl = self.home
        self.x, self.z, self.level = (hx if x is None else x), (hz if z is None else z), (hl if level is None else level)
        self.yaw = 0.0
        self.state = "idle"
        self.timer = 2.0
        self.path = []
        self.goal = None
        self.repath = 0.0
        self.phase = 0.0
        self.speed = 0.0
        self.visible = True
        self.calm = False                         # easy difficulty: fewer false alarms
        self.stare_at = None                      # (x, y, z) she is staring at
        self.fed = False
        self.carried = False
        self.voice_t = self.rng.uniform(20.0, 50.0)
        self.scared = 0.0

    # ------------------------------------------------------------------ helpers
    @property
    def room(self):
        return self.world.room_at(self.x, self.z, self.level)

    def distance(self, x, z, level):
        return math.hypot(self.x - x, self.z - z) + 4.0 * abs(self.level - level)

    def place(self, x, z, level, state="idle"):
        self.x, self.z, self.level = x, z, level
        self.path, self.goal, self.state, self.timer = [], None, state, 2.0

    def _go(self, x, z, level):
        self.goal = (x, z, level)
        if level != self.level or not self.world.segment_clear(self.level, (self.x, self.z), (x, z), RADIUS):
            path = self.nav.find_path((self.x, self.z, self.level), (x, z, level),
                                      self.nav.closed_cells(), partial=True)
            self.path = list(path or [])
        else:
            self.path = [(x, z, level)]
        self.repath = 2.0

    def _walk(self, dt, speed):
        """Follow the path. Returns True when there."""
        if not self.path:
            self.speed = 0.0
            return True
        tx, tz, tl = self.path[0]
        dx, dz = tx - self.x, tz - self.z
        d = math.hypot(dx, dz)
        if d < 0.12:
            self.x, self.z = tx, tz
            self.level = tl
            self.path.pop(0)
            return not self.path
        step = min(d, speed * dt)
        self.x += dx / d * step
        self.z += dz / d * step
        _, self.level = self.world.surface(self.x, self.z, self.level)     # (stairs switch floors)
        want = math.atan2(dx, dz)
        diff = (want - self.yaw + math.pi) % (2 * math.pi) - math.pi
        self.yaw += diff * min(1.0, dt * 9.0)
        self.speed = speed
        return False

    def foot_y(self):
        return self.world.surface(self.x, self.z, self.level)[0]

    # ------------------------------------------------------------------ brain
    def update(self, dt, player, killer=None, scare=0.0):
        """player: (x, z, level); killer: (x, z, level, active) or None; scare: 0..1 (thunder...)."""
        ev = []
        if not self.visible or self.carried:
            return ev
        px, pz, pl = player
        self.phase += dt * (self.speed * 9.0 + 0.5)
        self.timer -= dt
        self.repath -= dt
        self.scared = max(0.0, self.scared - dt * 0.2) + scare
        near_him = None
        if killer is not None and killer[3]:
            dk = self.distance(killer[0], killer[1], killer[2])
            if dk < (6.0 if self.calm else 9.0):
                near_him = dk
        # danger first: he is close -> hiss and run for the bed
        if near_him is not None and self.state not in ("flee", "hide"):
            self.state = "flee"
            ev.append(("hiss",))
            hx, hz, hl = self.hide_spot
            self._go(hx, hz, hl)
        elif self.scared > 1.0 and self.state not in ("flee", "hide"):
            self.state = "flee"
            self.scared = 0.0
            hx, hz, hl = self.hide_spot
            self._go(hx, hz, hl)

        st = self.state
        if st == "flee":
            if self._walk(dt, SPEED["flee"]):
                self.state, self.timer = "hide", self.rng.uniform(25.0, 45.0)
        elif st == "hide":
            self.speed = 0.0
            if self.timer <= 0.0 and near_him is None:
                self.state, self.timer = "idle", 3.0
        elif st == "stare":
            self.speed = 0.0
            if self.stare_at is not None:
                want = math.atan2(self.stare_at[0] - self.x, self.stare_at[2] - self.z)
                diff = (want - self.yaw + math.pi) % (2 * math.pi) - math.pi
                self.yaw += diff * min(1.0, dt * 4.0)
            if self.timer <= 0.0:
                self.state, self.stare_at, self.timer = "idle", None, 4.0
                ev.append(("growl",))
        elif st == "eat":
            if self._walk(dt, SPEED["eat"]):
                self.speed = 0.0
                if self.timer <= 0.0:
                    self.state, self.timer = "idle", 5.0
                    ev.append(("purr",))
        elif st == "follow":
            d = self.distance(px, pz, pl)
            if d < 1.6 or d > 18.0:
                self.state, self.timer = "idle", self.rng.uniform(3.0, 7.0)
            else:
                if self.repath <= 0.0 or not self.path:
                    self._go(px, pz, pl)
                self._walk(dt, SPEED["follow"])
        elif st == "wander":
            if self._walk(dt, SPEED["wander"]) or self.timer <= 0.0:
                self.state, self.timer = "idle", self.rng.uniform(3.0, 8.0)
        else:                                              # idle: sit, wash, then decide
            self.speed = 0.0
            if self.timer <= 0.0:
                d = self.distance(px, pz, pl)
                r = self.rng.random()
                if 2.5 < d < 14.0 and r < 0.55:
                    self.state = "follow"
                    self._go(px, pz, pl)
                else:
                    self.state, self.timer = "wander", 6.0
                    room = self.room
                    if room and room in self.world.rooms:
                        x0, z0, x1, z1 = self.world.rooms[room].rect
                        tx, tz = self.rng.uniform(x0 + 0.5, x1 - 0.5), self.rng.uniform(z0 + 0.5, z1 - 0.5)
                        if not self.world.blocked(tx, tz, RADIUS, self.level):
                            self._go(tx, tz, self.level)
                self.timer = max(self.timer, 2.0)
        self.voice_t -= dt
        if self.voice_t <= 0.0 and st in ("idle", "follow", "wander"):
            self.voice_t = self.rng.uniform(35.0, 80.0)
            if self.distance(px, pz, pl) < 8.0:
                ev.append(("meow",))
        return ev

    def stare(self, at, seconds=6.0):
        """Look at something nobody else can see (the ceiling under the attic, a closed door)."""
        if self.state in ("flee", "hide"):
            return
        self.state, self.stare_at, self.timer, self.path = "stare", at, seconds, []

    def feed(self, bowl):
        """The bowls were filled: trot over and eat."""
        self.fed = True
        if self.state in ("flee", "hide"):
            return
        self.state, self.timer = "eat", 8.0
        self._go(bowl[0], bowl[1], bowl[2])

    def hiding(self):
        return self.state == "hide"

    # ------------------------------------------------------------------ drawing
    def objects(self):
        if not self.visible or self.carried:
            return []
        y = self.foot_y()
        base = translate(self.x, y, self.z) @ rot_y(self.yaw)
        crouch = 0.05 if self.state == "hide" else 0.0
        walk = math.sin(self.phase) if self.speed > 0.05 else 0.0
        out = []

        def box(c, s, tint, m=None, mat="cloth"):
            mm = (m if m is not None else base) @ translate(*c) @ scale_matrix(*s)
            out.append({"model": mm.astype(np.float32), "scale": tuple(s), "material": mat, "tint": tint,
                        "emissive": False, "dynamic": True})

        body_y = 0.2 - crouch
        sitting = self.state in ("idle", "stare", "eat") and self.speed < 0.05
        if sitting:                                        # sitting up: the body tilts back
            box((0.0, 0.17, -0.03), (0.15, 0.2, 0.22), FUR)
            box((0.0, 0.12, 0.05), (0.11, 0.14, 0.05), BELLY)
            hx, hy, hz = 0.0, 0.33, 0.07
        else:
            box((0.0, body_y, 0.0), (0.15, 0.13, 0.36), FUR)
            box((0.0, body_y - 0.05, 0.0), (0.11, 0.04, 0.28), BELLY)
            box((0.0, body_y + 0.068, -0.02), (0.07, 0.006, 0.3), FUR_DARK)       # a darker stripe
            hx, hy, hz = 0.0, body_y + 0.07, 0.21
            for i, (lx, lz) in enumerate(((-0.05, 0.13), (0.05, 0.13), (-0.05, -0.13), (0.05, -0.13))):
                swing = walk * (0.05 if i in (0, 3) else -0.05)
                box((lx, (body_y - 0.06) / 2, lz + swing), (0.04, body_y - 0.06, 0.04), FUR)
        stare_up = self.state == "stare" and self.stare_at is not None and self.stare_at[1] > y + 1.0
        head = base @ translate(hx, hy, hz) @ _pitch(-0.5 if stare_up else 0.0)
        box((0.0, 0.0, 0.0), (0.12, 0.1, 0.1), FUR, head)
        box((0.0, -0.02, 0.055), (0.06, 0.045, 0.03), BELLY, head)                # muzzle
        for ex in (-0.03, 0.03):
            box((ex, 0.015, 0.051), (0.022, 0.016, 0.006), EYE, head)
            box((ex, 0.015, 0.054), (0.006, 0.014, 0.004), (0.02, 0.02, 0.02), head)
            box((ex * 1.4, 0.065, -0.005), (0.035, 0.045, 0.02), FUR_DARK, head)  # ears
        # the tail: two segments, swishing (up and twitching when she is scared)
        swish = math.sin(self.phase * 0.35) * 0.4
        up = 1.1 if self.state in ("flee", "stare") else 0.35
        tail = base @ translate(0.0, (0.12 if sitting else body_y + 0.03), -0.18) @ rot_y(swish) @ _pitch(up)
        box((0.0, 0.0, -0.1), (0.035, 0.035, 0.2), FUR, tail)
        box((0.0, 0.0, -0.22), (0.032, 0.032, 0.08), FUR_DARK, tail)
        return out


def _pitch(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]], np.float32)
