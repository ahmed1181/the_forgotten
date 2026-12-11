"""The forest road of the intro: a winding two-lane road you drive yourself.

The road is a centre line made of straight pieces and bends (PLAN), sampled every STEP metres.
Positions along it are (s, d): s = metres along the road, d = metres to the right of the centre
line in the driving direction (your lane is d = +LANE, oncoming traffic d = -LANE).

Everything here is plain geometry and maths (no OpenGL), so it is easy to test.
"""
import math

import numpy as np

from .meshing import CUBE

STEP = 2.0
HALF = 3.5                   # asphalt half width
SHOULDER = 5.0               # gravel out to here
LANE = 1.75
START = (0.0, 80.0)          # the road begins south of the gas station, heading north (-z)
DRIVE_START_S = 104.0        # where your drive begins: just north of the station (z = -24)

# (length in metres, change of heading in degrees: + bends left, - bends right)
PLAN = [
    (DRIVE_START_S + 120, 0), (90, 28), (70, 0), (110, -42), (130, 0), (120, 24), (100, -34),
    (180, 0),                                   # the truck comes along here
    (110, 36), (120, 0), (90, -30), (160, 0),   # the figure between the trees
    (110, 22), (120, -26), (60, 0),
    (220, 0),                                   # the lay-by
    (260, 0),
]
TRUCK_S = DRIVE_START_S + 820.0
FIGURE_S = DRIVE_START_S + 1290.0
LAYBY = (DRIVE_START_S + 1700.0, DRIVE_START_S + 1790.0)   # gravel parking strip on the right
LAYBY_WIDTH = 9.5            # d out to here inside the lay-by


class Road:
    def __init__(self, plan=PLAN, start=START, step=STEP):
        pts, yaws = [np.array(start, float)], [math.pi]          # yaw: forward = (sin, cos); pi = north
        yaw = math.pi
        for length, turn in plan:
            n = max(1, int(round(length / step)))
            dyaw = math.radians(turn) / n
            for _ in range(n):
                yaw += dyaw / 2
                pts.append(pts[-1] + step * np.array([math.sin(yaw), math.cos(yaw)]))
                yaw += dyaw / 2
                yaws.append(yaw)
        self.pts = np.array(pts)
        self.yaw = np.array(yaws)
        self.s = np.arange(len(pts)) * step
        self.step = step
        self.length = float(self.s[-1])
        self.fwd = np.stack([np.sin(self.yaw), np.cos(self.yaw)], 1)
        self.right = np.stack([-np.cos(self.yaw), np.sin(self.yaw)], 1)

    # ------------------------------------------------------------------ queries
    def frame(self, s):
        """(centre point, forward, right, yaw) at distance s (linear between samples)."""
        s = min(max(s, 0.0), self.length)
        i = min(int(s / self.step), len(self.pts) - 2)
        f = (s - self.s[i]) / self.step
        p = self.pts[i] * (1 - f) + self.pts[i + 1] * f
        yaw = self.yaw[i] * (1 - f) + self.yaw[i + 1] * f
        fwd = np.array([math.sin(yaw), math.cos(yaw)])
        right = np.array([-math.cos(yaw), math.sin(yaw)])
        return p, fwd, right, yaw

    def point(self, s, d=0.0):
        p, _, right, _ = self.frame(s)
        return p + right * d

    def locate(self, x, z, hint=None):
        """(s, d) of a world point: nearest centre-line point (searched near `hint` if given)."""
        q = np.array([x, z])
        if hint is None:
            lo, hi = 0, len(self.pts)
        else:
            i = int(hint / self.step)
            lo, hi = max(0, i - 40), min(len(self.pts), i + 41)
        k = lo + int(np.argmin(np.sum((self.pts[lo:hi] - q) ** 2, axis=1)))
        best = None
        for a in (k - 1, k):                                     # project onto the two segments around k
            if a < 0 or a + 1 >= len(self.pts):
                continue
            seg = self.pts[a + 1] - self.pts[a]
            t = float(np.clip(np.dot(q - self.pts[a], seg) / np.dot(seg, seg), 0.0, 1.0))
            c = self.pts[a] + seg * t
            dist = float(np.sum((q - c) ** 2))
            if best is None or dist < best[0]:
                best = (dist, self.s[a] + t * self.step, a)
        _, s, a = best
        _, _, right, _ = self.frame(s)
        return float(s), float(np.dot(q - self.point(s), right))

    def in_layby(self, s, d):
        a, b = LAYBY
        return a <= s <= b and HALF - 0.3 <= d <= LAYBY_WIDTH

    def edge(self, s):
        """How far right you may drive at s before hitting the trees (left side: -SHOULDER)."""
        a, b = LAYBY
        if a - 15 <= s <= b + 15:                                # taper in and out of the lay-by
            ramp = min(1.0, (s - (a - 15)) / 15, ((b + 15) - s) / 15)
            return SHOULDER + (LAYBY_WIDTH - SHOULDER) * max(0.0, ramp)
        return SHOULDER

    # ------------------------------------------------------------------ geometry
    def strip(self, d0, d1, y, tint, s0=0.0, s1=None, dash=None):
        """Flat quads between offsets d0..d1 (y up), (N, 9) world vertices. dash=(on, period) for a dashed line."""
        s1 = self.length if s1 is None else s1
        i0, i1 = int(s0 / self.step), min(int(math.ceil(s1 / self.step)), len(self.pts) - 1)
        out = []
        for i in range(i0, i1):
            if dash and (self.s[i] % dash[1]) >= dash[0]:
                continue
            a0, a1 = self.pts[i] + self.right[i] * d0, self.pts[i] + self.right[i] * d1
            b0, b1 = self.pts[i + 1] + self.right[i + 1] * d0, self.pts[i + 1] + self.right[i + 1] * d1
            quad = [(a0, b0, b1), (a0, b1, a1)]
            for tri in quad:
                for p in tri:
                    out.append((p[0], y, p[1], 0.0, 1.0, 0.0, *tint))
        arr = np.array(out, np.float32).reshape(-1, 9)
        return _face_up(arr)


def _face_up(arr):
    """Make every triangle wind counter-clockwise seen from above (back-face culling keeps them)."""
    t = arr.reshape(-1, 3, 9)
    e1 = t[:, 1, [0, 2]] - t[:, 0, [0, 2]]
    e2 = t[:, 2, [0, 2]] - t[:, 0, [0, 2]]
    cross_y = e1[:, 1] * e2[:, 0] - e1[:, 0] * e2[:, 1]          # y of (e1 x e2) with x, z axes
    flip = cross_y < 0
    t[flip] = t[flip][:, ::-1]
    return t.reshape(-1, 9)


def oriented_box(c, s, yaw, tint):
    """A box turned by `yaw` about y: (36, 9) world vertices (for road signs that face the road)."""
    v = np.asarray(CUBE, np.float32).reshape(-1, 6)
    p = v[:, :3] * np.asarray(s, np.float32)
    n = v[:, 3:6]
    cs, sn = math.cos(yaw), math.sin(yaw)
    out = np.empty((len(v), 9), np.float32)
    out[:, 0] = cs * p[:, 0] + sn * p[:, 2] + c[0]
    out[:, 1] = p[:, 1] + c[1]
    out[:, 2] = -sn * p[:, 0] + cs * p[:, 2] + c[2]
    out[:, 3] = cs * n[:, 0] + sn * n[:, 2]
    out[:, 4] = n[:, 1]
    out[:, 5] = -sn * n[:, 0] + cs * n[:, 2]
    out[:, 6:9] = tint
    return out


def text_boxes(text, px, depth=0.02):
    """Pixel letters from the game's bitmap font as boxes in a sign's own frame: x to the right,
    y up, centred on (0, 0). Returns [(centre, size)]."""
    from .font import GLYPHS
    adv = 6
    width = (len(text) * adv - 1) * px
    out = []
    for k, ch in enumerate(text):
        rows = GLYPHS.get(ch) or GLYPHS.get(ch.upper())
        if not rows:
            continue
        rows = rows.split("/")
        for y, row in enumerate(rows):
            x = 0
            while x < len(row):
                if row[x] != "#":
                    x += 1
                    continue
                run = 1
                while x + run < len(row) and row[x + run] == "#":
                    run += 1
                cx = (k * adv + x + run / 2) * px - width / 2
                cy = (len(rows) / 2 - y - 0.5) * px
                out.append(((cx, cy, 0.0), (run * px, px, depth)))
                x += run
    return out
