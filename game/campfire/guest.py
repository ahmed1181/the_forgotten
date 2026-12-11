"""THE LAST CAMPFIRE - the Guest: the thing that hunts by sound (pure logic, no OpenGL).

States: off (the director is waiting), lurk (wanders nearby, stopping when you stop), hunt (walks to the
last sound it heard), chase (it knows where you are), leave (gives up and goes back to the water).
Rules it never breaks: it hears well and sees poorly (a crouching, still player more than 3 m away does
not exist); it is fast near the lake and slow in the deep woods; it will not enter firelight or the
circle of a lit kerosene lantern; by day it does not exist.
"""
import math
import random

from . import layout as L

FIRE_SAFE = 11.0
LANTERN_SAFE = 5.0
SPEED = {"lurk": 1.25, "hunt": 2.2, "chase": 3.7, "leave": 3.0}
CATCH = 1.25
CHASE_TIME = 16.0


class Guest:
    def __init__(self, world, seed=7):
        self.world = world
        self.rng = random.Random(seed)
        self.reset()

    def reset(self):
        self.active = False
        self.state = "off"
        self.x = self.z = 0.0
        self.y = 0.0
        self.yaw = 0.0
        self.moving = 0.0
        self.target = None
        self.t = 0.0
        self.wait = 12.0                 # the director: seconds until it comes
        self.pressure = 1.0              # < 1 = gentler (escort), > 1 = harder
        self.drip = 0.0
        self.events = []                 # ("drip", vol) ("heard",) ("chase",) ("caught",) ("gone",)
        self.reason = ""

    def start(self, wait=12.0, pressure=1.0):
        self.reset()
        self.active, self.wait, self.pressure = True, wait, pressure

    def stop(self):
        self.reset()

    @property
    def visible(self):
        return self.active and self.state != "off"

    def set(self, state, reason):
        if state != self.state:
            self.state, self.reason, self.t = state, reason, 0.0

    def hear(self, x, z, reason="noise"):
        """Told where you are (a loud noise, the walkie)."""
        if self.active:
            if self.state == "off":
                self.wait = min(self.wait, 1.0)
            self.target = (x, z)
            if self.state != "chase":
                self.set("hunt", reason)
                self.events.append(("heard",))

    def spawn(self, p):
        """Come up somewhere out of sight, on the lake side of you, 28 to 38 m away."""
        base = math.atan2(L.LAKE_C[0] - p.x, L.LAKE_C[1] - p.z)
        best = None
        for _ in range(24):
            a = base + self.rng.uniform(-1.9, 1.9)
            d = self.rng.uniform(28.0, 38.0)
            x, z = p.x + math.sin(a) * d, p.z + math.cos(a) * d
            if self.world.ground_y(x, z) < -0.5 or abs(x) > L.HALF - 10 or abs(z) > L.HALF - 10:
                continue
            if p.view_angle(x, z) < 50 and not self.world.sight_blocked(p.x, p.z, x, z):
                continue
            best = (x, z)
            break
        if best is None:
            return False
        self.x, self.z, _ = self.world.collide(*best, 0.3)
        self.y = self.world.ground_y(self.x, self.z)
        self.set("lurk", "spawned")
        return True

    def update(self, dt, p, fire_size, lantern_lit, hidden=False):
        self.events = []
        self.moving = 0.0
        if not self.active:
            return
        if self.state == "off":
            self.wait -= dt
            if self.wait <= 0.0 and not self.spawn(p):
                self.wait = 1.0
            return
        self.t += dt
        d = p.distance(self.x, self.z)
        still = p.speed < 0.2
        audible = p.noise * self.pressure > d and not hidden
        blind = hidden or (still and p.crouch > 0.5 and d > 3.0)
        if self.state in ("lurk", "hunt") and audible:
            self.target = (p.x, p.z)
            self.set("hunt", "heard a step")
        if self.state in ("lurk", "hunt") and not blind and d < 7.5 * self.pressure \
                and not self.world.sight_blocked(self.x, self.z, p.x, p.z):
            self.set("chase", "close enough to see")
            self.events.append(("chase",))
        if self.state == "lurk":
            if self.target is None or self._near(self.target, 2.0):
                a = self.rng.uniform(0, 6.283)
                r = self.rng.uniform(9.0, 17.0)
                self.target = (p.x + math.sin(a) * r, p.z + math.cos(a) * r)
            if not still:                                   # its steps stop when yours do
                self._go(self.target, SPEED["lurk"], dt, p, fire_size, lantern_lit)
            if self.t > 55.0:
                self.set("leave", "bored")
        elif self.state == "hunt":
            self._go(self.target or (p.x, p.z), SPEED["hunt"] * self.pressure, dt, p, fire_size, lantern_lit)
            if self.target is None or self._near(self.target, 1.5) or self.t > 25.0:
                self.target = None
                self.set("lurk", "nobody there")
        elif self.state == "chase":
            if audible or (not blind and d < 12.0):
                self.target = (p.x, p.z)
                if audible:
                    self.t = min(self.t, CHASE_TIME * 0.6)
            blocked = self._go(self.target or (p.x, p.z), SPEED["chase"] * self.pressure, dt, p, fire_size, lantern_lit)
            if d < CATCH and not hidden and not blocked:
                self.events.append(("caught",))
                return
            if self.t > CHASE_TIME or blocked and self.t > 4.0:
                self.set("leave", "lost you")
        elif self.state == "leave":
            a = math.atan2(self.x - p.x, self.z - p.z)
            self._go((self.x + math.sin(a) * 8.0, self.z + math.cos(a) * 8.0), SPEED["leave"], dt, p, fire_size, lantern_lit)
            if d > 45.0 or self.t > 9.0:
                self.set("off", "gone")
                self.wait = self.rng.uniform(14.0, 30.0) / max(self.pressure, 0.3)
                self.events.append(("gone",))
        self.drip -= dt
        if self.drip <= 0.0:
            self.drip = 0.55 if d < 9.0 else self.rng.uniform(0.8, 1.7)
            self.events.append(("drip", max(0.0, min(1.0, 1.15 - d / 30.0))))

    def _near(self, t, r):
        return math.hypot(t[0] - self.x, t[1] - self.z) < r

    def _go(self, target, speed, dt, p, fire_size, lantern_lit):
        """Step toward a point; True if light is holding it back."""
        lake = math.hypot((self.x - L.LAKE_C[0]) / L.LAKE_R[0], (self.z - L.LAKE_C[1]) / L.LAKE_R[1])
        speed *= 1.15 if lake < 1.12 else (0.9 if lake > 1.45 else 1.0)
        dx, dz = target[0] - self.x, target[1] - self.z
        d = math.hypot(dx, dz)
        if d < 1e-4:
            return False
        step = min(d, speed * dt)
        nx, nz, hit = self.world.collide(self.x + dx / d * step, self.z + dz / d * step, 0.3)
        if hit and math.hypot(nx - self.x, nz - self.z) < step * 0.3:
            s = 1.0 if int(self.t) % 4 < 2 else -1.0
            nx, nz, _ = self.world.collide(self.x - dz / d * step * s, self.z + dx / d * step * s, 0.3)
        held = False
        safe = []
        if fire_size > 0.12:
            safe.append((*L.FIRE, FIRE_SAFE * min(1.0, 0.45 + 0.55 * fire_size)))
        if lantern_lit:
            safe.append((p.x, p.z, LANTERN_SAFE))
        for sx, sz, r in safe:
            q = math.hypot(nx - sx, nz - sz)
            if q < r:
                held = True
                q = max(q, 1e-3)
                nx, nz = sx + (nx - sx) / q * r, sz + (nz - sz) / q * r
        self.moving = math.hypot(nx - self.x, nz - self.z) / max(dt, 1e-6)
        self.x, self.z = nx, nz
        self.y = self.world.ground_y(nx, nz)
        self.yaw = math.atan2(dx, dz)
        return held
