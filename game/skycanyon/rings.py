"""Glowing rings to fly through, scoring and combo multiplier.

Rings are spawned a few at a time ahead of the plane. A missed ring is
replaced by a new one further down the street, so the run is won once
RING_COUNT rings have been collected.
"""
import math
import random

from OpenGL.GL import *

import config as C

# (x as a fraction of RING_X_RANGE, y as a fraction between RING_Y_MIN and RING_Y_MAX)
PATTERNS = [
    (-1.0, 0.35), (1.0, 0.35),     # left, right
    (0.0, 1.0), (0.0, 0.0),        # high, low
    (0.0, 0.45),                   # centre
    (-0.8, 0.9), (0.8, 0.9),       # high left / right
    (-0.8, 0.05), (0.8, 0.05),     # low left / right
]


def _build_torus(major, minor, n_major=40, n_minor=10):
    """Torus in the XY plane (facing the plane), with normals, no colour."""
    lid = glGenLists(1)
    glNewList(lid, GL_COMPILE)
    for i in range(n_major):
        a0 = 2 * math.pi * i / n_major
        a1 = 2 * math.pi * (i + 1) / n_major
        glBegin(GL_QUAD_STRIP)
        for j in range(n_minor + 1):
            b = 2 * math.pi * j / n_minor
            for a in (a0, a1):
                ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
                glNormal3f(cb * ca, cb * sa, sb)
                glVertex3f((major + minor * cb) * ca, (major + minor * cb) * sa, minor * sb)
        glEnd()
    glEndList()
    return lid


class Ring:
    __slots__ = ("dist", "x", "y", "state", "anim")

    def __init__(self, dist, x, y):
        self.dist = dist
        self.x = x
        self.y = y
        self.state = "active"     # active / collected / missed
        self.anim = 0.0


class RingManager:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.torus = _build_torus(C.RING_RADIUS, C.RING_TUBE)
        self.glow = _build_torus(C.RING_RADIUS, C.RING_TUBE * 2.6, 40, 8)
        self.reset()

    def reset(self):
        self.rings = []
        self.collected = 0
        self.streak = 0
        self.best_streak = 0
        self.score = 0
        self.next_dist = C.FIRST_RING_DISTANCE
        self.last_pattern = None

    @property
    def multiplier(self):
        return min(1 + self.streak, C.MAX_MULTIPLIER)

    def next_ring(self):
        for r in self.rings:
            if r.state == "active":
                return r
        return None

    def _spawn(self):
        pattern = self.rng.choice([p for p in PATTERNS if p != self.last_pattern])
        self.last_pattern = pattern
        x = pattern[0] * C.RING_X_RANGE + self.rng.uniform(-1.2, 1.2)
        y = C.RING_Y_MIN + pattern[1] * (C.RING_Y_MAX - C.RING_Y_MIN) + self.rng.uniform(-1.0, 1.0)
        x = max(-C.RING_X_RANGE, min(C.RING_X_RANGE, x))
        y = max(C.RING_Y_MIN, min(C.RING_Y_MAX, y))
        self.rings.append(Ring(self.next_dist, x, y))
        self.next_dist += C.RING_SPACING

    def update(self, dt, plane):
        """Spawn rings, test the plane against them. Returns a list of events:
        ("collect", points, multiplier) or ("miss",)."""
        events = []
        while True:
            active = sum(1 for r in self.rings if r.state == "active")
            if active >= C.RINGS_AHEAD or active >= C.RING_COUNT - self.collected:
                break
            self._spawn()

        for r in self.rings:
            if r.state == "active":
                if plane.dist >= r.dist:
                    if math.hypot(plane.x - r.x, plane.y - r.y) <= C.RING_HIT_RADIUS:
                        mult = self.multiplier
                        points = C.RING_POINTS * mult
                        self.score += points
                        self.collected += 1
                        self.streak += 1
                        self.best_streak = max(self.best_streak, self.streak)
                        r.state = "collected"
                        events.append(("collect", points, mult))
                    else:
                        r.state = "missed"
                        self.streak = 0
                        events.append(("miss",))
            else:
                r.anim += dt

        self.rings = [r for r in self.rings
                      if not (r.state == "collected" and r.anim > C.RING_POP_SEC)
                      and not (r.state == "missed" and r.dist < plane.dist - 30)]
        return events

    def animate(self, dt):
        """Keep pop animations running while the game is not being played."""
        for r in self.rings:
            if r.state == "collected":
                r.anim += dt
        self.rings = [r for r in self.rings if not (r.state == "collected" and r.anim > C.RING_POP_SEC)]

    def draw(self, plane_dist, t):
        nxt = self.next_ring()
        pulse = 0.5 + 0.5 * math.sin(t * 6.0)

        # solid rings, lit so the tube looks round
        glEnable(GL_LIGHTING)
        glLightfv(GL_LIGHT0, GL_POSITION, (0.3, 1.0, 0.6, 0.0))
        for r in self.rings:
            if r.state == "collected":
                continue
            if r.state == "missed":
                color = C.RING_MISSED_COLOR
            elif r is nxt:
                color = tuple(c * (0.85 + 0.3 * pulse) for c in C.RING_NEXT_COLOR)
            else:
                color = C.RING_COLOR
            glColor3f(*color)
            glPushMatrix()
            glTranslatef(r.x, r.y, -r.dist)
            glCallList(self.torus)
            glPopMatrix()
        glDisable(GL_LIGHTING)

        # additive glow (fog is off here, so fade by distance by hand)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE)
        glDepthMask(GL_FALSE)
        glDisable(GL_FOG)
        for r in self.rings:
            if r.state == "missed":
                continue
            d = r.dist - plane_dist
            fade = 1.0 - (d - C.FOG_START) / (C.FOG_END - C.FOG_START)
            fade = max(0.0, min(1.0, fade))
            glPushMatrix()
            glTranslatef(r.x, r.y, -r.dist)
            if r.state == "collected":
                k = r.anim / C.RING_POP_SEC
                s = 1.0 + k * 1.2
                glScalef(s, s, s)
                glColor4f(1.0, 0.95, 0.6, (1.0 - k) * 0.9)
                glCallList(self.torus)
                glColor4f(*C.RING_GLOW_COLOR, (1.0 - k) * 0.5)
            else:
                strength = (0.28 + 0.2 * pulse) if r is nxt else 0.18
                glColor4f(*C.RING_GLOW_COLOR, strength * fade)
            glCallList(self.glow)
            glPopMatrix()
        glEnable(GL_FOG)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)
