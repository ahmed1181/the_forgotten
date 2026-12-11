"""Rats: small enemies that show up now and then, scurry toward you and bite.

One stomp (left mouse without the gun) or one bullet kills a rat. They cannot open doors and
lose interest when you hide. Pure NumPy / Python (no OpenGL), so it is unit-testable.

update() returns events for the game: ("spawn", rat), ("squeak", rat), ("bite", rat).
"""
import math
import random

import numpy as np

from . import config as C
from .mathutil import rot_x, rot_y, scale_matrix, translate

RADIUS = 0.12
FUR = (0.42, 0.36, 0.33)
PINK = (1.6, 0.95, 0.9)


class Rat:
    def __init__(self, x, z, level, foot_y):
        self.x, self.z, self.level, self.foot_y = x, z, level, foot_y
        self.yaw = 0.0
        self.hp = C.RAT_HP
        self.state = "run"                   # run, bite, flee, dead
        self.timer = 0.0
        self.life = C.RAT_LIFETIME
        self.path, self.search = [], None
        self.repath = 0.0
        self.cooldown = 0.0
        self.anim = random.random() * 6.0
        self.squeak = random.uniform(1.0, 4.0)
        self.gone = False

    @property
    def alive(self):
        return self.state != "dead"

    def hit_box(self):
        return (np.array([self.x - 0.17, self.foot_y, self.z - 0.17]),
                np.array([self.x + 0.17, self.foot_y + 0.24, self.z + 0.17]))


class Rats:
    def __init__(self, world, nav, seed=None):
        self.world, self.nav = world, nav
        self.rng = random.Random(seed)
        self.reset()

    def reset(self):
        self.rats = []
        self.timer = C.RAT_FIRST_DELAY
        self.killed = 0

    @property
    def alive(self):
        return [r for r in self.rats if r.alive]

    # ------------------------------------------------------------------ spawning
    def spawn_near(self, px, pz, level, eye=None, near=6.0, far=13.0):
        """Put a rat somewhere out of sight 6-13 m from you on your floor, in a room it can actually
        reach you from (your room, or one joined to it by an open doorway). Returns it (or None)."""
        walk = self.nav.walk[level]
        here = self.world.room_at(px, pz, level)
        rooms = self.world.visible_rooms(here, depth=2)
        for _ in range(80):
            ang = self.rng.uniform(0, 2 * math.pi)
            dist = self.rng.uniform(near, far)
            x, z = px + math.cos(ang) * dist, pz + math.sin(ang) * dist
            i, j = self.nav.cell_of(x, z)
            if not walk[i, j]:
                continue
            x, z = self.nav.pos_of(i, j)
            y, lvl = self.world.surface(x, z, level)
            if lvl != level or self.world.on_stairs(x, z, level):
                continue
            if self.world.room_at(x, z, level) not in rooms:
                continue
            if eye is not None and self.world.has_sight(eye, (x, y + 0.15, z), level):
                continue                                         # never pops into view
            rat = Rat(x, z, level, y)
            self.rats.append(rat)
            return rat
        return None

    # ------------------------------------------------------------------ update
    def update(self, dt, p, allow_spawn=True):
        """p: the killer.player_view() struct (x, z, level, eye, hidden)."""
        ev = []
        if allow_spawn:
            self.timer -= dt
            if self.timer <= 0.0:
                self.timer = self.rng.uniform(*C.RAT_SPAWN_EVERY)
                if len(self.alive) < C.RAT_MAX and p.hidden is None:
                    rat = self.spawn_near(p.x, p.z, p.level, p.eye)
                    if rat:
                        ev.append(("spawn", rat))
        for rat in self.rats:
            self._update_rat(rat, dt, p, ev)
        self.rats = [r for r in self.rats if not r.gone]
        return ev

    def _update_rat(self, rat, dt, p, ev):
        if rat.state == "dead":
            rat.timer -= dt
            if rat.timer <= 0:
                rat.gone = True
            return
        rat.life -= dt
        rat.cooldown = max(0.0, rat.cooldown - dt)
        rat.squeak -= dt
        same_floor = p.level == rat.level
        d = math.hypot(p.x - rat.x, p.z - rat.z)
        if rat.squeak <= 0.0:
            rat.squeak = self.rng.uniform(2.5, 6.0)
            if same_floor and d < 12.0:
                ev.append(("squeak", rat))
        if rat.life <= 0.0 or (p.hidden is not None and rat.state != "flee"):
            if rat.state != "flee":
                rat.state, rat.timer = "flee", 6.0
                self._goal(rat, self._away_point(rat, p))
        if rat.state == "flee":
            rat.timer -= dt
            self._move(rat, dt, C.RAT_SPEED * 1.2)
            if rat.timer <= 0.0 and not self.world.has_sight(p.eye, (rat.x, rat.foot_y + 0.15, rat.z), rat.level):
                rat.gone = True                                      # slipped into a hole in the wall
            return
        if rat.state == "bite":
            rat.timer -= dt
            self._face(rat, p.x - rat.x, p.z - rat.z, dt, 16.0)
            if rat.timer <= 0.0:
                if same_floor and d < C.RAT_BITE_RANGE + 0.25 and p.hidden is None:
                    ev.append(("bite", rat))
                rat.state, rat.cooldown = "run", C.RAT_BITE_COOLDOWN
            return
        # run toward the player
        if same_floor and d < C.RAT_BITE_RANGE and rat.cooldown <= 0.0:
            rat.state, rat.timer = "bite", C.RAT_BITE_WINDUP
            return
        rat.repath -= dt
        if rat.repath <= 0.0:
            rat.repath = 0.8
            self._goal(rat, (p.x, p.z, p.level))
        if same_floor and d < 1.6 and self.world.segment_clear(rat.level, (rat.x, rat.z), (p.x, p.z), RADIUS):
            rat.path = [(p.x, p.z, p.level)]                       # close and nothing in between: go straight
        if not (same_floor and d < RADIUS + C.PLAYER_RADIUS + 0.05):
            self._move(rat, dt, C.RAT_SPEED)

    def _away_point(self, rat, p):
        dx, dz = rat.x - p.x, rat.z - p.z
        n = math.hypot(dx, dz) or 1.0
        return (rat.x + dx / n * 6.0, rat.z + dz / n * 6.0, rat.level)

    def _goal(self, rat, goal):
        rat.search = self.nav.begin_search((rat.x, rat.z, rat.level), goal, self.nav.closed_cells(), partial=True)

    def _move(self, rat, dt, speed):
        if rat.search is not None and rat.search.run(250):
            path = rat.search.path or []
            rat.path = list(path)[1:] if len(path) > 1 else list(path)
            rat.search = None
        while rat.path and math.hypot(rat.path[0][0] - rat.x, rat.path[0][1] - rat.z) < 0.15:
            rat.path.pop(0)
        if not rat.path:
            return
        wx, wz, _ = rat.path[0]
        dx, dz = wx - rat.x, wz - rat.z
        d = math.hypot(dx, dz)
        step = min(speed * dt, d)
        mx, mz = dx / d * step, dz / d * step
        for tx, tz in ((rat.x + mx, rat.z + mz), (rat.x + mx, rat.z), (rat.x, rat.z + mz)):
            if not self.world.blocked(tx, tz, RADIUS, rat.level):
                rat.x, rat.z = tx, tz
                rat.anim += dt * speed * 9.0
                self._face(rat, dx, dz, dt, 12.0)
                break
        y, lvl = self.world.surface(rat.x, rat.z, rat.level)
        rat.level = lvl
        rat.foot_y += (y - rat.foot_y) * min(1.0, 15.0 * dt)

    @staticmethod
    def _face(rat, dx, dz, dt, rate):
        if abs(dx) + abs(dz) < 1e-6:
            return
        want = math.atan2(dx, dz)
        diff = (want - rat.yaw + math.pi) % (2 * math.pi) - math.pi
        rat.yaw += diff * min(1.0, rate * dt)

    # ------------------------------------------------------------------ combat
    def kill(self, rat):
        rat.hp = 0
        rat.state, rat.timer = "dead", 12.0
        rat.path, rat.search = [], None
        self.killed += 1

    def damage(self, rat, amount=1):
        if not rat.alive:
            return False
        rat.hp -= amount
        if rat.hp <= 0:
            self.kill(rat)
            return True
        return False

    def ray_hit(self, origin, direction, level, max_t):
        """Nearest living rat hit by a ray before max_t: (rat, t) or None."""
        from .world import World
        best = None
        for rat in self.alive:
            if rat.level != level:
                continue
            mn, mx = rat.hit_box()
            t = float(World._ray_aabb(np.asarray(origin, float), np.asarray(direction, float), mn, mx))
            if t < max_t and (best is None or t < best[1]):
                best = (rat, t)
        return best

    def in_front(self, x, z, level, fx, fz, reach, cos_half=math.cos(math.radians(40))):
        """Living rats within `reach` metres in front of (x, z) facing (fx, fz) - for a stomp/kick."""
        n = math.hypot(fx, fz) or 1.0
        fx, fz = fx / n, fz / n
        out = []
        for rat in self.alive:
            if rat.level != level:
                continue
            dx, dz = rat.x - x, rat.z - z
            d = math.hypot(dx, dz)
            if d <= reach and (d < 0.45 or (dx * fx + dz * fz) / d >= cos_half):
                out.append((d, rat))
        return [r for _, r in sorted(out, key=lambda e: e[0])]

    # ------------------------------------------------------------------ model
    def render_parts(self, rat):
        parts = []
        root = translate(rat.x, rat.foot_y, rat.z) @ rot_y(rat.yaw)
        if rat.state == "dead":
            root = root @ translate(0, 0.12, 0) @ rot_x(math.pi)          # belly up
        crouch = -0.03 if rat.state == "bite" and rat.timer > 0.15 else 0.0
        lunge = 0.08 if rat.state == "bite" and rat.timer <= 0.15 else 0.0
        run = rat.state in ("run", "flee")

        def add(c, s, tint, material="carpet", emissive=False):
            m = root @ translate(*c) @ scale_matrix(*s)
            parts.append({"model": m.astype(np.float32), "scale": np.array(s, np.float32),
                          "material": material, "tint": tint, "emissive": emissive, "dynamic": True})

        add((0, 0.075 + crouch, 0.0 + lunge), (0.13, 0.10, 0.27), FUR)                 # body
        add((0, 0.08 + crouch, 0.17 + lunge), (0.085, 0.075, 0.10), FUR)               # head
        add((0, 0.07 + crouch, 0.235 + lunge), (0.04, 0.04, 0.05), PINK, "wall")       # snout
        for sx in (-1, 1):
            add((sx * 0.035, 0.125 + crouch, 0.15 + lunge), (0.035, 0.04, 0.012), PINK, "wall")   # ears
            add((sx * 0.03, 0.095 + crouch, 0.215 + lunge), (0.012, 0.012, 0.012),
                (0.5, 0.02, 0.02), "wall", emissive=True)                                        # eyes
        sway = math.sin(rat.anim * 0.7) * 0.06
        add((sway, 0.05, -0.30), (0.018, 0.018, 0.30), PINK, "wall")                    # tail
        for i, (sx, sz) in enumerate(((-1, 1), (1, 1), (-1, -1), (1, -1))):
            step = math.sin(rat.anim + i * math.pi / 2) * 0.03 if run else 0.0
            add((sx * 0.06, 0.02, sz * 0.08 + step), (0.03, 0.04, 0.04), PINK, "wall")  # feet
        return parts
