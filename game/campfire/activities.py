"""THE LAST CAMPFIRE - things you do with your hands: drive the road, paddle the canoe, fish.

Each one takes the walking keys while it runs (`Campfire.activity`), has `done`, and can place the camera.
Pure logic; the episode draws them (episode.Campfire.view).
"""
import math
import random

import numpy as np

from . import layout as L


def _rot(yaw, x, z):
    """Local (x, z) of something facing +z turned by yaw -> world offset."""
    c, s = math.cos(yaw), math.sin(yaw)
    return c * x + s * z, -s * x + c * z


class Drive:
    """Episode 1's driving (episodes/drive.py), on this road: W gas, S brake and reverse, A/D turn the wheel,
    the mouse turns your head. Nothing steers for you; you bump off trees and slow down off the road."""
    kind = "drive"

    def __init__(self, ep, x0, x1, speed=0.0):
        from ..episodes import drive as E1                  # one set of numbers for both episodes
        self.E1 = E1
        self.ep, self.x, self.x0, self.x1 = ep, float(x0), float(x0), float(x1)
        self.dir = 1.0 if x1 > x0 else -1.0
        self.z = L.road_z(self.x)
        self.y = ep.world.ground_y(self.x, self.z)
        self.yaw = math.atan2(self.dir, self.dir * (L.road_z(self.x + 0.5) - L.road_z(self.x - 0.5)))
        self.v = speed                                      # metres a second, negative = backwards
        self.steer = self.t = self.bump_t = self.shake = 0.0
        self.look = 0.0
        self.done = False
        self.ahead = None
        ep.player.pitch = -4.0
        self._seat()

    @property
    def pos(self):
        return self.x, self.y, self.z

    @property
    def left(self):
        return (self.x1 - self.x) * self.dir

    @property
    def on_road(self):
        return abs(self.z - L.road_z(self.x)) < L.ROAD_HALF + 0.3

    def blocked(self, x, z, yaw):
        """Would the car hit something? Three circles down its length, against the trees, rocks and walls."""
        W = self.ep.world
        if abs(x - L.BRIDGE_C) < 9.0 and abs(z - L.road_z(x)) > 1.9:            # the bridge and its banks
            return True
        if (x - self.x0) * -self.dir > 12.0:                                    # not back into the campground
            return True
        for k in (-1.3, 0.0, 1.3):
            cx, cz = x + math.sin(yaw) * k, z + math.cos(yaw) * k
            if max(abs(cx), abs(cz)) > L.HALF - 4.0 or W.level.gy(cx, cz) < -0.2 or W.overlaps(cx, cz, 0.8):
                return True
        return False

    def update(self, dt, fwd, side):
        E = self.E1
        self.t += dt
        self.steer += (side - self.steer) * min(1.0, dt * E.STEER_RATE)
        if fwd > 0:
            if self.v < 0.0:
                self.v = min(0.0, self.v + E.BRAKE * dt)
            else:
                self.v += E.ACCEL * (1.0 - self.v / E.MAX_SPEED) * dt
        elif fwd < 0:
            if self.v > 0.05:
                self.v = max(0.0, self.v - E.BRAKE * dt)
            else:
                self.v = max(-E.MAX_REVERSE, self.v - E.ACCEL * 0.6 * dt)
        else:
            self.v -= math.copysign(min(abs(self.v), (E.DRAG + 0.01 * self.v * self.v) * dt), self.v)
        if not self.on_road and abs(self.v) > 7.0:
            self.v -= math.copysign(3.0 * dt, self.v)
        angle = self.steer * E.MAX_STEER / (1.0 + abs(self.v) / 9.0)
        yaw = self.yaw - self.v * math.tan(angle) / E.WHEELBASE * dt
        nx, nz = self.x + math.sin(yaw) * self.v * dt, self.z + math.cos(yaw) * self.v * dt
        if self.blocked(nx, nz, yaw) and not self.blocked(self.x, self.z, self.yaw):
            if abs(self.v) > 2.5 and self.bump_t <= 0.0:
                self.ep.sound("thump", min(1.0, 0.3 + abs(self.v) / 12.0))
                self.shake = min(0.4, abs(self.v) / 25.0)
                self.bump_t = 0.5
            self.v *= -0.15
            if not self.blocked(self.x, self.z, yaw):
                self.yaw = yaw
        else:
            self.x, self.z, self.yaw = nx, nz, yaw
        self.y += (self.ep.world.ground_y(self.x, self.z) - self.y) * min(1.0, dt * 12.0)
        self.bump_t = max(0.0, self.bump_t - dt)
        self.shake = max(0.0, self.shake - dt * 1.5)
        self._seat()
        if self.left <= 0.3:
            self.done = True

    def _seat(self):
        """Your head turns with the mouse, the car with the wheel."""
        p = self.ep.player
        ahead = 180.0 - math.degrees(self.yaw)
        if self.ahead is not None:
            self.look = max(-110.0, min(110.0, (p.yaw - self.ahead + 180.0) % 360.0 - 180.0))
        p.yaw = (ahead + self.look) % 360.0
        p.pitch = max(-40.0, min(35.0, p.pitch))
        self.ahead = ahead
        p.x, p.y, p.z = self.x, self.y, self.z

    def loops(self):
        v = abs(self.v)
        out = {"engine_loop": 0.55, "engine_drive": min(0.8, v / self.E1.MAX_SPEED * 1.1)}
        if not self.on_road and v > 0.8:
            out["tires_gravel"] = min(0.7, 0.2 + v / 12.0)
        return out

    def eye(self):
        ox, oz = _rot(self.yaw, 0.36, -0.02)
        bump = math.sin(self.t * 40.0) * self.shake * 0.05 + 0.006 * math.sin(self.x * 5.1) * min(1.0, abs(self.v) / 5.0)
        return np.array([self.x + ox, self.y + 1.16 + bump, self.z + oz])


class Canoe:
    """W paddle, S back, A/D turn. Stays in deep water and off the dock."""
    kind = "canoe"

    def __init__(self, ep, x, z, yaw, target, radius=4.0):
        self.ep = ep
        self.x, self.z, self.yaw, self.v = x, z, yaw, 0.0
        self.target, self.radius = target, radius
        self.stroke = 0.0
        self.done = False
        self.far = math.hypot(target[0] - x, target[1] - z)
        ep.player.yaw, ep.player.pitch = 180.0 - math.degrees(yaw), -4.0
        self.update(0.0, 0.0, 0.0)

    @property
    def left(self):
        return math.hypot(self.target[0] - self.x, self.target[1] - self.z)

    def _ok(self, x, z):
        if self.ep.world.level.gy(x, z) > -0.35:
            return False
        if L.DOCK[0] - 1 < x < L.DOCK[1] + 0.8 and abs(z - L.DOCK_Z) < L.DOCK_HALF + 0.7:
            return False
        return not (L.DOCK[1] - 4.6 < x < L.DOCK[1] + 0.8 and abs(z - L.DOCK_Z) < 3.2)

    def update(self, dt, fwd, side):
        self.v += (fwd * (2.9 if fwd > 0 else 1.2) - self.v) * min(1.0, dt * 0.9)
        turn = side * 0.75 * dt
        self.yaw -= turn
        self.ep.player.yaw = (self.ep.player.yaw + math.degrees(turn)) % 360.0
        if fwd:
            before = self.stroke
            self.stroke += dt / 1.5
            if int(before) != int(self.stroke):
                self.ep.sound("paddle", 0.5, 0.4 if int(self.stroke) % 2 else -0.4)
        nx, nz = self.x + math.sin(self.yaw) * self.v * dt, self.z + math.cos(self.yaw) * self.v * dt
        for x, z in ((nx, nz), (nx, self.z), (self.x, nz)):
            if self._ok(x, z):
                self.x, self.z = x, z
                break
        else:
            self.v *= 0.2
        p = self.ep.player
        p.x, p.z = self.x, self.z
        if self.left < self.radius:
            self.done = True

    def eye(self):
        ox, oz = _rot(self.yaw, 0.0, -1.1)
        return np.array([self.x + ox, 0.82 + 0.02 * math.sin(self.ep.t * 1.7), self.z + oz])

    def seat(self, front=1.15):
        ox, oz = _rot(self.yaw, 0.0, front)
        return self.x + ox, self.z + oz


class Fishing:
    """Cast (E), watch the float, pull (E) while it is under."""
    kind = "fish"

    def __init__(self, ep, need=2, seed=3):
        self.ep, self.need, self.caught = ep, need, 0
        self.rng = random.Random(seed)
        self.state = "idle"
        self.t = 0.0
        self.misses = 0
        self.float = (L.DOCK_END[0] + 4.2, L.DOCK_Z - 2.0)

    @property
    def done(self):
        return self.caught >= self.need

    @property
    def prompt(self):
        return {"idle": "Cast the line", "wait": "...", "bite": "PULL!"}[self.state]

    def press(self):
        ep = self.ep
        if self.state == "idle":
            self.state, self.t = "wait", self.rng.uniform(3.0, 6.0)
            ep.sound("cast", 0.6)
        elif self.state == "bite":
            self.caught += 1
            self.state = "idle"
            ep.sound("splash", 0.8)
        elif self.state == "wait":                       # too early: it swims off
            self.state = "idle"
            self._lost()

    def _lost(self):
        self.misses += 1
        if self.misses == 1:
            self.ep.barks("2.fish_lost")

    def update(self, dt):
        if self.state == "wait":
            self.t -= dt
            if self.t <= 0.0:
                self.state, self.t = "bite", 1.6
                self.ep.sound("splash_small", 0.7)
        elif self.state == "bite":
            self.t -= dt
            if self.t <= 0.0:
                self.state = "idle"
                self._lost()
