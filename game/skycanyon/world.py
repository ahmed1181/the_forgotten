"""Endless street canyon: road, sidewalks, buildings with windows, sky and fog.

World space: +X is right, +Y is up, the plane flies towards -Z.
Game logic uses a positive "distance" along the street; z = -distance.
"""
import math
import random

from OpenGL.GL import *

import config as C


def _mul(color, f):
    return (min(1.0, color[0] * f), min(1.0, color[1] * f), min(1.0, color[2] * f))


def _quad(color, a, b, c, d):
    glColor3f(*color)
    glVertex3f(*a)
    glVertex3f(*b)
    glVertex3f(*c)
    glVertex3f(*d)


class Segment:
    """One SEGMENT_LENGTH long piece of street, compiled into a display list."""

    def __init__(self, index, rng):
        self.index = index
        self.start = index * C.SEGMENT_LENGTH
        self.end = self.start + C.SEGMENT_LENGTH
        self.list_id = glGenLists(1)
        glNewList(self.list_id, GL_COMPILE)
        glBegin(GL_QUADS)
        self._build_street()
        for side in (-1, 1):
            self._build_side(side, rng)
        glEnd()
        glEndList()

    def delete(self):
        glDeleteLists(self.list_id, 1)

    # ------------------------------------------------------------ street ---
    def _build_street(self):
        z0, z1 = -self.start, -self.end
        r, s, h = C.ROAD_HALF_WIDTH, C.STREET_HALF_WIDTH, C.SIDEWALK_HEIGHT
        y = C.LINE_HEIGHT
        _quad(C.ROAD_COLOR, (-r, 0, z0), (r, 0, z0), (r, 0, z1), (-r, 0, z1))
        for side in (-1, 1):
            xa, xb = side * r, side * s
            lo, hi = min(xa, xb), max(xa, xb)
            _quad(C.SIDEWALK_COLOR, (lo, h, z0), (hi, h, z0), (hi, h, z1), (lo, h, z1))
            _quad(C.CURB_COLOR, (xa, 0, z0), (xa, h, z0), (xa, h, z1), (xa, 0, z1))
            ex, w = side * (r - 0.5), 0.12
            _quad(C.EDGE_LINE_COLOR, (ex - w, y, z0), (ex + w, y, z0), (ex + w, y, z1), (ex - w, y, z1))
            # paving joints
            d = self.start
            while d < self.end:
                zj = -d
                _quad(C.SIDEWALK_JOINT_COLOR, (lo, h + 0.02, zj), (hi, h + 0.02, zj),
                      (hi, h + 0.02, zj - 0.12), (lo, h + 0.02, zj - 0.12))
                d += 3.0
        # double yellow dashed centre line
        d = self.start
        while d < self.end:
            d_end = min(d + C.DASH_LENGTH, self.end)
            for cx in (-0.3, 0.3):
                _quad(C.DASH_COLOR, (cx - 0.1, y, -d), (cx + 0.1, y, -d),
                      (cx + 0.1, y, -d_end), (cx - 0.1, y, -d_end))
            d += C.DASH_LENGTH + C.DASH_GAP

    # ---------------------------------------------------------- buildings --
    def _build_side(self, side, rng):
        d = self.start
        while d < self.end - 0.01:
            remaining = self.end - d
            w = rng.uniform(C.BUILDING_MIN_WIDTH, C.BUILDING_MAX_WIDTH)
            if remaining - w < C.BUILDING_MIN_WIDTH:
                w = remaining
            self._building(side, d, d + w, rng)
            d += w

    def _building(self, side, d0, d1, rng):
        height = rng.uniform(C.BUILDING_MIN_HEIGHT, C.BUILDING_MAX_HEIGHT)
        depth = rng.uniform(C.BUILDING_MIN_DEPTH, C.BUILDING_MAX_DEPTH)
        base = rng.choice(C.BUILDING_COLORS)
        tint = rng.uniform(0.92, 1.05)
        color = _mul(base, tint)
        inner = side * C.STREET_HALF_WIDTH
        outer = side * (C.STREET_HALF_WIDTH + depth)
        z0, z1 = -d0, -d1
        wall_shade = C.SHADE_LEFT_WALL if side < 0 else C.SHADE_RIGHT_WALL
        wall = _mul(color, wall_shade)

        # street-facing wall, near face (towards the camera) and roof
        _quad(wall, (inner, 0, z0), (inner, height, z0), (inner, height, z1), (inner, 0, z1))
        _quad(_mul(color, C.SHADE_FRONT), (inner, 0, z0), (outer, 0, z0), (outer, height, z0), (inner, height, z0))
        _quad(_mul(color, C.SHADE_TOP), (inner, height, z0), (outer, height, z0), (outer, height, z1), (inner, height, z1))

        ox = inner - side * 0.05                       # just in front of the wall
        # dark storefront band and a light cornice
        _quad(_mul(wall, C.STOREFRONT_SHADE), (ox, 0.3, z0), (ox, 3.2, z0), (ox, 3.2, z1), (ox, 0.3, z1))
        _quad(_mul(wall, 1.15), (ox, height - 1.0, z0), (ox, height, z0), (ox, height, z1), (ox, height - 1.0, z1))

        # window grids
        win_w = rng.choice((1.2, 1.6, 2.2))
        lit_chance = C.LIT_WINDOW_CHANCE * rng.uniform(0.5, 1.5)
        for a, b, y in self._window_grid(d1 - d0, height, win_w):
            col = self._window_color(rng, lit_chance)
            _quad(col, (ox, y, -(d0 + a)), (ox, y + C.WINDOW_HEIGHT_3D, -(d0 + a)),
                  (ox, y + C.WINDOW_HEIGHT_3D, -(d0 + b)), (ox, y, -(d0 + b)))
        fz = z0 + 0.05
        for a, b, y in self._window_grid(depth, height, win_w):
            col = self._window_color(rng, lit_chance)
            xa, xb = inner + side * a, inner + side * b
            _quad(col, (xa, y, fz), (xb, y, fz), (xb, y + C.WINDOW_HEIGHT_3D, fz), (xa, y + C.WINDOW_HEIGHT_3D, fz))

        # rooftop box (AC unit / water tank)
        if rng.random() < C.ROOF_DETAIL_CHANCE:
            bw = rng.uniform(3.0, 6.0)
            bd = rng.uniform(3.0, min(8.0, d1 - d0 - 2.0))
            bh = rng.uniform(1.5, 4.0)
            cx = inner + side * rng.uniform(bw / 2 + 1.5, depth - bw / 2 - 1.0)
            cd = rng.uniform(d0 + bd / 2 + 1.0, d1 - bd / 2 - 1.0)
            self._box(cx - bw / 2, cx + bw / 2, height, height + bh, cd - bd / 2, cd + bd / 2,
                      _mul(rng.choice(C.BUILDING_COLORS), 0.75))

    @staticmethod
    def _window_grid(length, height, win_w):
        """Yield (start, end, y) for each window on a face of the given length."""
        step = win_w + C.WINDOW_GAP_X
        cols = int((length - 2 * C.WINDOW_MARGIN + C.WINDOW_GAP_X) / step)
        if cols < 1:
            return
        used = cols * win_w + (cols - 1) * C.WINDOW_GAP_X
        first = (length - used) / 2
        y = C.WINDOW_START_Y
        while y + C.WINDOW_HEIGHT_3D < height - 2.0:
            for c in range(cols):
                a = first + c * step
                yield a, a + win_w, y
            y += C.WINDOW_HEIGHT_3D + C.WINDOW_GAP_Y

    @staticmethod
    def _window_color(rng, lit_chance):
        if rng.random() < lit_chance:
            return rng.choice(C.WINDOW_LIT_COLORS)
        return C.WINDOW_DARK_COLOR

    @staticmethod
    def _box(x0, x1, y0, y1, d0, d1, color):
        z0, z1 = -d0, -d1
        _quad(_mul(color, C.SHADE_TOP), (x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1))
        _quad(_mul(color, C.SHADE_LEFT_WALL), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))
        _quad(_mul(color, C.SHADE_RIGHT_WALL), (x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1))
        _quad(_mul(color, C.SHADE_FRONT), (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0))


class World:
    """Streams street segments: builds new ones ahead, deletes old ones behind."""

    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.segments = []
        self.next_index = -1

    def reset(self):
        for s in self.segments:
            s.delete()
        self.segments = []
        self.next_index = -1

    def update(self, dist):
        while self.next_index * C.SEGMENT_LENGTH < dist + C.VIEW_DISTANCE:
            self.segments.append(Segment(self.next_index, self.rng))
            self.next_index += 1
        while self.segments and self.segments[0].end < dist - C.KEEP_BEHIND:
            self.segments.pop(0).delete()

    def draw(self):
        for s in self.segments:
            glCallList(s.list_id)


def setup_fog():
    glFogi(GL_FOG_MODE, GL_LINEAR)
    glFogfv(GL_FOG_COLOR, (*C.FOG_COLOR, 1.0))
    glFogf(GL_FOG_START, C.FOG_START)
    glFogf(GL_FOG_END, C.FOG_END)
    glHint(GL_FOG_HINT, GL_NICEST)


def draw_sky(w, h):
    """Screen-space sunset gradient and sun. Call first; leaves depth testing enabled."""
    glDisable(GL_DEPTH_TEST)
    glDisable(GL_FOG)
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    glOrtho(0, w, h, 0, -1, 1)
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()

    hy = h * C.HORIZON_SCREEN_Y
    stops = [(0.0, C.SKY_TOP), (hy * 0.5, C.SKY_MID), (hy * 0.85, C.SKY_LOW), (hy, C.FOG_COLOR), (h, C.FOG_COLOR)]
    glBegin(GL_QUADS)
    for (y0, c0), (y1, c1) in zip(stops, stops[1:]):
        glColor3f(*c0)
        glVertex2f(0, y0)
        glVertex2f(w, y0)
        glColor3f(*c1)
        glVertex2f(w, y1)
        glVertex2f(0, y1)
    glEnd()

    # sun with a soft halo, sitting on the horizon at the end of the street
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    cx, cy, r = w * 0.5, hy - h * 0.02, h * 0.075
    for radius, alpha in ((r * 2.4, 0.12), (r * 1.6, 0.22), (r, 1.0)):
        glBegin(GL_TRIANGLE_FAN)
        glColor4f(*C.SUN_COLOR, alpha)
        glVertex2f(cx, cy)
        glColor4f(*C.SUN_COLOR, alpha if radius == r else 0.0)
        for i in range(41):
            a = 2 * math.pi * i / 40
            glVertex2f(cx + math.cos(a) * radius, cy + math.sin(a) * radius)
        glEnd()
    glDisable(GL_BLEND)

    glPopMatrix()
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glEnable(GL_DEPTH_TEST)
