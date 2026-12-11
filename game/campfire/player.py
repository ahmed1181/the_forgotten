"""THE LAST CAMPFIRE - Leah in first person: walk, run (stamina), crouch, footsteps by surface, noise.

Pure Python + NumPy (no OpenGL). The episode feeds it the keys held this frame and the mouse motion;
it asks the world for the ground height, collisions and what is underfoot.
"""
import math

import numpy as np

from . import terrain as T

WALK, RUN, CROUCH = 2.4, 4.9, 1.25          # m/s (outdoors, uneven ground: a little slower than a pavement)
EYE, EYE_CROUCH = 1.62, 1.0
RADIUS = 0.3
WADE = -0.4                                 # the lake bed this far under the water is as deep as you go
STAMINA = 7.0                               # seconds of running
STAMINA_REGEN = 0.6                         # per second (walking); double standing still
STRIDE = {"walk": 0.78, "run": 1.25, "crouch": 0.55}
# how far a footstep carries (metres) before the surface multiplier (terrain.SURFACE_NOISE)
NOISE = {"walk": 9.0, "run": 20.0, "crouch": 3.0}


class Player:
    def __init__(self, world, x, z, yaw_deg=0.0):
        self.world = world
        self.x, self.z = float(x), float(z)
        self.y = world.ground_y(self.x, self.z)
        self.yaw, self.pitch = float(yaw_deg), 0.0
        self.vx = self.vz = 0.0
        self.speed = 0.0
        self.crouch = 0.0                    # 0 standing .. 1 crouched (smoothed)
        self.stamina = STAMINA
        self.winded = False
        self.mode = "walk"
        self.step_dist = 0.0
        self.bob = 0.0
        self.bob_amp = 0.0
        self.surface = "grass"
        self.noise = 0.0                     # radius of the last footstep's sound (m), decays
        self.events = []                     # ("step", surface, radius) this frame
        self.frozen = False                  # scripted moments: no walking (looking is still allowed)
        self.look_locked = False
        self.allow_water = False             # may walk into the lake (the last night)

    # ------------------------------------------------------------------ view
    @property
    def eye(self):
        h = EYE + (EYE_CROUCH - EYE) * self.crouch
        return np.array([self.x, self.y + h + math.sin(self.bob * 2.0) * 0.025 * self.bob_amp, self.z])

    @property
    def front(self):
        y, p = math.radians(self.yaw), math.radians(self.pitch)
        return np.array([math.sin(y) * math.cos(p), math.sin(p), -math.cos(y) * math.cos(p)])

    @property
    def flat_front(self):
        y = math.radians(self.yaw)
        return np.array([math.sin(y), 0.0, -math.cos(y)])

    @property
    def right(self):
        y = math.radians(self.yaw)
        return np.array([math.cos(y), 0.0, math.sin(y)])

    def look(self, dx, dy):
        if self.look_locked:
            return
        self.yaw = (self.yaw + dx) % 360.0
        self.pitch = max(-85.0, min(85.0, self.pitch + dy))

    def face(self, x, z, y=None):
        """Turn to look at a point (scripted moments)."""
        dx, dz = x - self.x, z - self.z
        self.yaw = math.degrees(math.atan2(dx, -dz)) % 360.0
        if y is not None:
            d = math.hypot(dx, dz)
            self.pitch = math.degrees(math.atan2(y - self.eye[1], max(d, 0.01)))

    # ------------------------------------------------------------------ movement
    def update(self, dt, fwd, side, run, crouch):
        """fwd/side in -1..1 (W/S, D/A), run and crouch held."""
        self.events = []
        self.crouch += ((1.0 if crouch else 0.0) - self.crouch) * min(1.0, dt * 8.0)
        moving = (fwd or side) and not self.frozen
        if run and moving and not crouch and not self.winded and self.stamina > 0.0:
            self.mode, target = "run", RUN
            self.stamina = max(0.0, self.stamina - dt)
            if self.stamina <= 0.0:
                self.winded = True
        else:
            self.mode = "crouch" if crouch else "walk"
            target = CROUCH if crouch else WALK
            regen = STAMINA_REGEN * (2.0 if not moving else 1.0)
            self.stamina = min(STAMINA, self.stamina + dt * regen)
            if self.winded and self.stamina > STAMINA * 0.4:
                self.winded = False
        if moving:
            n = math.hypot(fwd, side)
            f, r = self.flat_front, self.right
            wx = (f[0] * fwd + r[0] * side) / n * target
            wz = (f[2] * fwd + r[2] * side) / n * target
        else:
            wx = wz = 0.0
        k = min(1.0, dt * (9.0 if moving else 7.0))              # accelerate / stop over ~0.1-0.15 s
        self.vx += (wx - self.vx) * k
        self.vz += (wz - self.vz) * k
        ox, oz = self.x, self.z
        nx, nz = self.x + self.vx * dt, self.z + self.vz * dt
        # uphill is slower, steep ground stops you
        y0 = self.y
        y1 = self.world.ground_y(nx, nz, self.y)
        climb = (y1 - y0) / max(math.hypot(nx - ox, nz - oz), 1e-6)
        if climb > 0.2 and y1 - y0 < 0.45 and self.world.level.platform_at(nx, nz, self.y) is not None:
            pass                                             # a step up onto a porch or a dock
        elif climb > 0.9:
            nx, nz = ox, oz
        elif climb > 0.25:
            s = 1.0 - (climb - 0.25) * 0.8
            nx, nz = ox + (nx - ox) * s, oz + (nz - oz) * s
        nx, nz, hit = self.world.collide(nx, nz, RADIUS)
        if hit and (nx, nz) != (ox, oz) and self.world.overlaps(nx, nz, RADIUS - 0.02) \
                and not self.world.overlaps(ox, oz, RADIUS - 0.02):
            nx, nz = ox, oz                                  # a corner with no room: stop, do not shake
        # the lake: you wade to the shins and no further (the story may let you: allow_water)
        if not self.allow_water and self.world.ground_y(nx, nz, self.y) < WADE \
                and self.world.ground_y(nx, nz, self.y) < self.world.ground_y(ox, oz, self.y) - 1e-4:
            if self.world.ground_y(nx, oz, self.y) >= WADE:
                nz = oz
            elif self.world.ground_y(ox, nz, self.y) >= WADE:
                nx = ox
            else:
                nx, nz = ox, oz
        self.x, self.z = nx, nz
        gy = self.world.ground_y(nx, nz, self.y)
        self.y += (gy - self.y) * min(1.0, dt * 14.0) if gy < self.y else (gy - self.y)
        moved = math.hypot(nx - ox, nz - oz)
        self.speed = moved / max(dt, 1e-6)
        self.bob_amp += ((min(1.0, self.speed / WALK) if moved > 1e-4 else 0.0) - self.bob_amp) * min(1.0, dt * 6.0)
        self.bob += moved / STRIDE[self.mode] * math.pi
        self.step_dist += moved
        if self.step_dist >= STRIDE[self.mode]:
            self.step_dist -= STRIDE[self.mode]
            self.surface = self.world.surface(self.x, self.z, self.y)
            radius = NOISE[self.mode] * T.SURFACE_NOISE.get(self.surface, 1.0)
            self.noise = max(self.noise, radius)
            self.events.append(("step", self.surface, radius))
        self.noise = max(0.0, self.noise - dt * 12.0)

    def place(self, x, z, yaw=None, pitch=None, y=None):
        self.x, self.z = float(x), float(z)
        self.y = self.world.ground_y(self.x, self.z, y)
        self.vx = self.vz = 0.0
        if yaw is not None:
            self.yaw = yaw
        if pitch is not None:
            self.pitch = pitch

    def distance(self, x, z):
        return math.hypot(x - self.x, z - self.z)

    def looking_at(self, x, y, z, cone_deg=12.0, max_dist=3.0):
        """True if (x, y, z) is within `cone_deg` of the view centre and within `max_dist`."""
        e = self.eye
        d = np.array([x, y, z]) - e
        dist = float(np.linalg.norm(d))
        if dist > max_dist or dist < 1e-6:
            return False
        return float(np.dot(d / dist, self.front)) > math.cos(math.radians(cone_deg))

    def view_angle(self, x, z):
        """Horizontal angle (degrees) between where you face and the direction to (x, z)."""
        f = self.flat_front
        dx, dz = x - self.x, z - self.z
        d = math.hypot(dx, dz)
        if d < 1e-6:
            return 0.0
        c = max(-1.0, min(1.0, (f[0] * dx + f[2] * dz) / d))
        return math.degrees(math.acos(c))

    def side_of(self, x, z):
        """-1 = left .. 1 = right of where you face (for stereo panning)."""
        r = self.right
        dx, dz = x - self.x, z - self.z
        d = math.hypot(dx, dz)
        return 0.0 if d < 1e-6 else (r[0] * dx + r[2] * dz) / d
