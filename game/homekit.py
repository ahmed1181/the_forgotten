"""Detailed procedural models for the house of Episode 1 (asset pass, 2026-12-10): no downloads, all geometry.

Shapes: bev (a box with bevelled edges), lathe, loft, tube, skin. Every shape is (N, 6) triangles
[pos normal], metres. The pieces replace the box versions in house.py / furniture.py with the same
footprint, so collision and layouts do not change. `register` adds them to world.EXTRA_PIECES.
"""
import math
import random
from functools import lru_cache

import numpy as np

from . import models
from .furniture import Piece, _b
from .mathutil import rot_x, rot_y, rot_z, translate

TAU = math.tau
CREAM = (0.86, 0.83, 0.74)
SAGE = (0.50, 0.56, 0.46)
OAK = (0.62, 0.42, 0.26)
WALNUT = (0.40, 0.25, 0.16)
WHITE = (0.95, 0.95, 0.93)
CHROME = (0.8, 0.82, 0.85)
BRASS = (0.78, 0.58, 0.25)
BLACK = (0.06, 0.06, 0.065)


# ---------------------------------------------------------------------------- shapes
@lru_cache(maxsize=4096)
def _bev(sx, sy, sz, r):
    h = np.array([sx, sy, sz]) / 2
    r = min(r, float(h.min()) * 0.9)

    def v(s, a):                                       # corner s, pushed out fully along axis a
        p = (h - r) * s
        p[a] = h[a] * s[a]
        return p
    out = []

    def tri(*p):
        n = np.cross(p[1] - p[0], p[2] - p[0])
        c = (p[0] + p[1] + p[2]) / 3
        if np.dot(n, c) < 0:
            p, n = (p[0], p[2], p[1]), -n
        n = n / (np.linalg.norm(n) or 1.0)
        for q in p:
            out.append(np.r_[q, n])
    S = (-1.0, 1.0)
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        for s in S:
            q = []
            for sb, sc in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                k = np.zeros(3)
                k[a], k[b], k[c] = s, sb, sc
                q.append(v(k, a))
            tri(q[0], q[1], q[2])
            tri(q[0], q[2], q[3])
        for sb in S:                                   # the edge between faces b and c
            for sc in S:
                q = []
                for sa in S:
                    k = np.zeros(3)
                    k[a], k[b], k[c] = sa, sb, sc
                    q.append((v(k, b), v(k, c)))
                tri(q[0][0], q[0][1], q[1][1])
                tri(q[0][0], q[1][1], q[1][0])
    for x in S:
        for y in S:
            for z in S:
                k = np.array([x, y, z])
                tri(v(k.copy(), 0), v(k.copy(), 1), v(k.copy(), 2))
    return np.array(out, np.float32)


def bev(c, s, r=0.008):
    t = _bev(round(s[0], 4), round(s[1], 4), round(s[2], 4), r).copy()
    t[:, :3] += np.array(c, np.float32)
    return t


def xf(t, m):
    """Triangles moved by a 4x4 matrix (rotation + translation + scale)."""
    out = t.copy()
    out[:, :3] = t[:, :3] @ m[:3, :3].T + m[:3, 3]
    n = t[:, 3:6] @ np.linalg.inv(m[:3, :3])
    out[:, 3:6] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    return out.astype(np.float32)


def skin(P, wrap=False, flip=False):
    """Smooth surface through a grid of points (n, m, 3); wrap: the columns close up into a tube."""
    P = np.asarray(P, np.float64)
    if wrap:
        P = np.concatenate([P, P[:, :1]], 1)
        Q = np.concatenate([P[:, -2:-1], P, P[:, 1:2]], 1)
        dj = Q[:, 2:] - Q[:, :-2]
    else:
        dj = np.gradient(P, axis=1)
    di = np.gradient(P, axis=0)
    N = np.cross(di, dj)
    ln = np.linalg.norm(N, axis=2, keepdims=True)
    bad = ln[..., 0] < 1e-12
    N = N / np.maximum(ln, 1e-12)
    if bad.any():                                      # poles (a ring that shrinks to a point)
        for i, j in zip(*np.nonzero(bad)):
            src = N[max(i - 1, 0)].mean(0) if i else N[min(i + 1, len(N) - 1)].mean(0)
            k = np.linalg.norm(src)
            N[i, j] = src / k if k > 1e-9 else (0, 1, 0)
    V = np.concatenate([P, N], 2).astype(np.float32)
    a, b, c, d = V[:-1, :-1], V[1:, :-1], V[1:, 1:], V[:-1, 1:]
    t = np.stack([a, b, c, a, c, d], 2).reshape(-1, 6)
    if flip:
        t = t.reshape(-1, 3, 6)[:, ::-1].reshape(-1, 6).copy()
        t[:, 3:6] *= -1
    return t


def ring(hw, hd, y, e=2.0, cx=0.0, cz=0.0, n=32):
    a = np.arange(n) * TAU / n
    c, s = np.cos(a), np.sin(a)
    return np.stack([cx + hw * np.sign(c) * np.abs(c) ** (2 / e), np.full(n, y),
                     cz + hd * np.sign(s) * np.abs(s) ** (2 / e)], 1)


def loft(rings):
    """Rings (hw, hd, y[, exponent[, cx, cz]]) from the outside bottom, up, and over to the inside."""
    return skin(np.array([ring(*r) for r in rings]), wrap=True)


def lathe(profile, n=20, hard=()):
    """(radius, y) points turned about +y."""
    out = []
    prof = list(profile)
    cuts = [0] + sorted(hard) + [len(prof) - 1]
    for a, b in zip(cuts[:-1], cuts[1:]):
        out.append(skin(np.array([ring(r, r, y, n=n) for r, y in prof[a:b + 1]]), wrap=True))
    return np.concatenate(out)


def cyl(r, y0, y1, n=20, r1=None):
    r1 = r if r1 is None else r1
    return lathe([(0, y0), (r, y0), (r1, y1), (0, y1)], n, hard=(1, 2))


def tube(pts, r, n=8):
    """A round pipe through the points."""
    p = np.array(pts, float)
    d = np.gradient(p, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    up = np.array([0.0, 1.0, 0.0]) if abs(d[0][1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    rows = []
    a = np.arange(n) * TAU / n
    for k in range(len(p)):
        side = np.cross(up, d[k])
        side /= np.linalg.norm(side) or 1.0
        up = np.cross(d[k], side)
        rows.append(p[k] + r * (np.cos(a)[:, None] * side + np.sin(a)[:, None] * up))
    body = skin(np.array(rows), wrap=True, flip=True)
    if np.dot(body[0, 3:6], body[0, :3] - p[0]) < 0:
        body = skin(np.array(rows), wrap=True)
    out = [body]
    for k, s in ((0, -1), (-1, 1)):
        q = rows[k]
        nrm = d[k] * s
        t = []
        for j in range(n):
            x, y = (q[j], q[(j + 1) % n])
            if np.dot(np.cross(x - p[k], y - p[k]), nrm) < 0:
                x, y = y, x
            t += [np.r_[p[k], nrm], np.r_[x, nrm], np.r_[y, nrm]]
        out.append(np.array(t, np.float32))
    return np.concatenate(out)


def arc(c, r, a0, a1, n=8, plane="yz"):
    """Points on a circle: plane "yz" (angle from +z up), "xy" (from +x up), "xz"."""
    out = []
    for k in range(n + 1):
        a = a0 + (a1 - a0) * k / n
        u, v = r * math.cos(a), r * math.sin(a)
        out.append({"yz": (c[0], c[1] + v, c[2] + u), "xy": (c[0] + u, c[1] + v, c[2]),
                    "xz": (c[0] + u, c[1], c[2] + v)}[plane])
    return out


def both(t):
    """Seen from both sides."""
    b = t.reshape(-1, 3, 6)[:, ::-1].reshape(-1, 6).copy()
    b[:, 3:6] *= -1
    return np.concatenate([t, b])


def uv(t, ax=0, ay=1, su=1.0, sv=1.0, u0=0.0, v0=0.0):
    """Planar texture coordinates: u = pos[ax] / su, v = pos[ay] / sv."""
    c = np.stack([t[:, ax] / su + u0, t[:, ay] / sv + v0], 1).astype(np.float32)
    return np.concatenate([t, c], 1)


class Kit:
    """Collects triangles by (material, tint)."""

    def __init__(self):
        self.parts = {}

    def add(self, mat, tint, *tris):
        self.parts.setdefault((mat, tuple(tint)), []).extend(tris)
        return self

    def meshes(self, m=None):
        out = []
        for (mat, tint), ts in self.parts.items():
            t = np.concatenate(ts).astype(np.float32)
            out.append((mat, tint, xf(t, m) if m is not None else t))
        return out

    def piece(self, foot, height, **kw):
        return Piece([], foot, height, meshes=self.meshes(), **kw)

    def objects(self, key, m):
        """Moving / dynamic objects (registered once under `key`)."""
        out = []
        for i, ((mat, tint), ts) in enumerate(self.parts.items()):
            k = f"kit/{key}/{i}"
            if k not in models.MESHES:
                models.register_mesh(k, np.concatenate(ts).astype(np.float32))
            out.append(models.mesh_object(k, m, mat, tint))
        return out


def bar_handle(c, length, vertical=True, r=0.006, off=0.028):
    """A bow handle standing off the +z face at c."""
    x, y, z = c
    h = length / 2
    e = (0, 1, 0) if vertical else (1, 0, 0)
    pts = [(x - e[0] * h, y - e[1] * h, z - 0.004), (x - e[0] * h, y - e[1] * h, z + off * 0.7),
           (x - e[0] * (h - 0.015), y - e[1] * (h - 0.015), z + off), (x + e[0] * (h - 0.015), y + e[1] * (h - 0.015), z + off),
           (x + e[0] * h, y + e[1] * h, z + off * 0.7), (x + e[0] * h, y + e[1] * h, z - 0.004)]
    return tube(pts, r, 7)


def knob(c, r=0.014):
    return xf(lathe([(0.004, 0), (0.005, 0.006), (0.006, 0.01), (r, 0.018), (r * 0.9, 0.026), (0, 0.029)], 12),
              translate(*c) @ rot_x(math.pi / 2))


def shaker(kit, cx, cy, z, w, h, tint, mat="paint", t=0.02, rail=0.055):
    """A cupboard door / drawer front: four rails round a sunk panel, its back at z."""
    kit.add(mat, tint, bev((cx, cy, z + t * 0.3), (w - 0.02, h - 0.02, t * 0.6), 0.001))
    rail = min(rail, h * 0.3)
    for s in (-1, 1):
        kit.add(mat, tint, bev((cx + s * (w / 2 - rail / 2), cy, z + t / 2), (rail, h, t), 0.004),
                bev((cx, cy + s * (h / 2 - rail / 2), z + t / 2), (w - 2 * rail + 0.004, rail, t), 0.004))


# ---------------------------------------------------------------------------- kitchen
def cabinet_run(l=2.0, top="counter", body=SAGE, d=0.62, hole=None):
    k = Kit()
    f = d / 2
    k.add("paint", tuple(c * 0.9 for c in body), bev((0, 0.49, -0.01), (l, 0.78, d - 0.02), 0.004))
    k.add("darkwood", (0.35, 0.33, 0.3), bev((0, 0.05, -0.04), (l, 0.1, d - 0.08), 0.002))
    n = max(1, int(round(l / 0.5)))
    w = l / n
    for i in range(n):
        x = -l / 2 + (i + 0.5) * w
        if hole and abs(x) < hole[0] / 2 + 0.1:
            shaker(k, x, 0.79, f - 0.02, w - 0.012, 0.14, body)
        else:
            shaker(k, x, 0.79, f - 0.02, w - 0.012, 0.14, body)
            k.add("chrome", BRASS, bar_handle((x, 0.79, f), 0.1, False))
        shaker(k, x, 0.41, f - 0.02, w - 0.012, 0.58, body)
        k.add("chrome", BRASS, bar_handle((x + (w / 2 - 0.05) * (-1 if i % 2 else 1), 0.6, f), 0.11))
    W, y = l + 0.02, 0.905
    if hole is None:
        k.add(top, (1, 1, 1), bev((0, y, 0.01), (W, 0.045, d + 0.03), 0.012))
    else:
        hw, hd = hole[0] / 2, hole[1] / 2
        side = (W / 2 - hw)
        for s in (-1, 1):
            k.add(top, (1, 1, 1), bev((s * (hw + side / 2), y, 0.01), (side, 0.045, d + 0.03), 0.012))
            dz = (d + 0.03) / 2 - hd
            k.add(top, (1, 1, 1), bev((0, y, 0.01 + s * (hd + dz / 2)), (2 * hw + 0.01, 0.045, dz), 0.012))
    k.add("splash", (0.95, 0.96, 0.95), bev((0, 1.19, -f + 0.008), (l, 0.53, 0.016), 0.002))
    return k, (l, d)


def cabinets(l=2.0, top="counter", body=SAGE, d=0.62):
    k, foot = cabinet_run(l, top, body, d)
    return k.piece(foot, 0.93)


def wall_cabinets(l=2.0, body=SAGE):
    k = Kit()
    k.add("paint", tuple(c * 0.9 for c in body), bev((0, 1.83, -0.01), (l, 0.72, 0.3), 0.004))
    k.add("paint", body, bev((0, 2.2, 0.0), (l + 0.03, 0.04, 0.36), 0.012))
    n = max(1, int(round(l / 0.5)))
    w = l / n
    for i in range(n):
        x = -l / 2 + (i + 0.5) * w
        shaker(k, x, 1.83, 0.14, w - 0.012, 0.69, body)
        k.add("chrome", BRASS, bar_handle((x + (w / 2 - 0.05) * (-1 if i % 2 else 1), 1.6, 0.16), 0.11))
    return k.piece((l, 0.34), 2.2, solid=False)


def gooseneck(k, x, y, z, reach=0.2, high=0.26):
    k.add("chrome", CHROME, xf(lathe([(0.03, 0), (0.03, 0.008), (0.018, 0.02), (0.014, 0.05)], 16), translate(x, y, z)),
          tube([(x, y, z), (x, y + high * 0.6, z)] + arc((x, y + high - reach / 2, z + reach / 2), reach / 2, math.pi, 0.0, 10)
               + [(x, y + high - reach / 2 - 0.05, z + reach)], 0.012, 10))
    for s in (-1, 1):
        k.add("chrome", CHROME, xf(lathe([(0.02, 0), (0.016, 0.02), (0.012, 0.04), (0, 0.045)], 12), translate(x + s * 0.11, y, z)),
              tube([(x + s * 0.11, y + 0.036, z), (x + s * 0.17, y + 0.048, z + 0.012)], 0.007, 8))


def kitchen_sink(l=1.0):
    k, foot = cabinet_run(l, hole=(0.6, 0.42))
    y = 0.93
    k.add("chrome", (0.62, 0.64, 0.66), loft([(0.325, 0.235, y - 0.004, 8, 0, 0.01), (0.32, 0.23, y + 0.004, 8, 0, 0.01),
                                             (0.295, 0.205, y + 0.003, 8, 0, 0.01), (0.285, 0.195, y - 0.01, 8, 0, 0.01),
                                             (0.27, 0.18, y - 0.15, 7, 0, 0.01), (0.22, 0.14, y - 0.175, 5, 0, 0.01),
                                             (0.03, 0.03, y - 0.18, 2, 0, 0.01)]))
    k.add("chrome", (0.2, 0.2, 0.2), xf(lathe([(0.03, 0.0), (0.02, 0.004), (0, 0.002)], 12), translate(0, y - 0.18, 0.01)))
    gooseneck(k, 0, y, -0.25)
    return k.piece(foot, 0.93)


def fridge_tall():
    k = Kit()
    cream = (0.80, 0.83, 0.78)
    k.add("enamel", cream, bev((0, 0.92, -0.04), (0.75, 1.72, 0.6), 0.05))
    k.add("enamel", tuple(c * 0.4 for c in cream), bev((0, 0.04, -0.03), (0.68, 0.07, 0.56), 0.01))
    for y, h in ((1.5, 0.53), (0.65, 1.1)):
        k.add("enamel", cream, bev((0, y, 0.3), (0.735, h, 0.07), 0.03))
        k.add("enamel", BLACK, bev((0, y, 0.262), (0.7, h - 0.03, 0.012), 0.002))
    k.add("chrome", CHROME, bar_handle((-0.31, 1.42, 0.333), 0.28, r=0.011, off=0.05),
          bar_handle((-0.31, 0.98, 0.333), 0.32, r=0.011, off=0.05),
          bev((0.2, 1.68, 0.337), (0.16, 0.022, 0.008), 0.003))
    for x, y, w, h, t, a in ((0.08, 1.47, 0.14, 0.19, (0.95, 0.93, 0.86), 0.05), (0.21, 1.05, 0.11, 0.08, (0.95, 0.85, 0.45), -0.1),
                             (0.02, 0.98, 0.1, 0.14, (0.75, 0.85, 0.9), 0.08)):
        k.add("enamel", t, xf(bev((0, 0, 0), (w, h, 0.002), 0.0005), translate(x, y, 0.338) @ rot_z(a)))
        k.add("enamel", (0.7, 0.15, 0.12), xf(cyl(0.013, 0, 0.008, 12), translate(x, y + h / 2 - 0.02, 0.338) @ rot_x(math.pi / 2)))
    return k.piece((0.75, 0.7), 1.8)


def table(w=1.2, d=0.8, h=0.75):
    """A farmhouse table: plank top, apron, four turned legs."""
    k = Kit()
    n = 5
    for i in range(n):
        x = -w / 2 + (i + 0.5) * w / n
        k.add("wood", (1.05, 0.95, 0.85), bev((x, h - 0.018, 0), (w / n - 0.003, 0.036, d), 0.006))
    k.add("wood", (0.8, 0.7, 0.62), bev((0, h - 0.085, d / 2 - 0.09), (w - 0.2, 0.1, 0.02), 0.003),
          bev((0, h - 0.085, -d / 2 + 0.09), (w - 0.2, 0.1, 0.02), 0.003),
          bev((w / 2 - 0.09, h - 0.085, 0), (0.02, 0.1, d - 0.2), 0.003),
          bev((-w / 2 + 0.09, h - 0.085, 0), (0.02, 0.1, d - 0.2), 0.003))
    leg = lathe([(0, 0), (0.018, 0), (0.024, 0.03), (0.02, 0.06), (0.03, 0.2), (0.035, 0.36), (0.024, 0.46), (0.034, 0.49),
                 (0.026, 0.52), (0.034, 0.54)], 12)
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (w / 2 - 0.09), sz * (d / 2 - 0.09)
            k.add("wood", (0.8, 0.7, 0.62), xf(leg, translate(x, 0, z)), bev((x, h - 0.125, z), (0.07, 0.18, 0.07), 0.005))
    return k.piece((w, d), h)


def washer(dryer=False):
    k = Kit()
    k.add("enamel", WHITE, bev((0, 0.44, 0), (0.6, 0.84, 0.6), 0.02))
    k.add("enamel", (0.82, 0.83, 0.84), bev((0, 0.9, -0.24), (0.6, 0.14, 0.12), 0.015))
    k.add("enamel", (0.25, 0.26, 0.28), bev((0, 0.905, -0.178), (0.5, 0.08, 0.006), 0.002))
    for x in (-0.18, -0.08, 0.16):
        k.add("chrome", CHROME, knob((x, 0.905, -0.176), 0.022))
    turn = rot_x(math.pi / 2)
    m = translate(0, 0.45, 0.3) @ turn
    k.add("chrome", CHROME, xf(lathe([(0.2, -0.005), (0.2, 0.02), (0.19, 0.035), (0.165, 0.035), (0.155, 0.02)], 32), m))
    k.add("enamel", (0.05, 0.06, 0.08) if not dryer else (0.75, 0.76, 0.78),
          xf(lathe([(0.157, 0.018), (0.12, 0.028), (0.06, 0.034), (0, 0.036)], 28), m))
    k.add("chrome", CHROME, bar_handle((0.18, 0.45, 0.325), 0.1))
    return k.piece((0.62, 0.64), 0.97)


# ---------------------------------------------------------------------------- bathroom
def tub():
    k = Kit()
    W, D = 0.85, 0.375
    k.add("porcelain", WHITE, loft([(W * 0.82, D * 0.78, 0.0, 5), (W * 0.9, D * 0.88, 0.1, 5), (W * 0.95, D * 0.93, 0.45, 4),
                                   (W, D, 0.5, 4), (W, D, 0.535, 4), (W * 0.985, D * 0.97, 0.555, 4), (W * 0.92, D * 0.86, 0.552, 4),
                                   (W * 0.89, D * 0.8, 0.53, 4), (W * 0.82, D * 0.7, 0.3, 3.5), (W * 0.72, D * 0.6, 0.16, 3),
                                   (W * 0.5, D * 0.4, 0.13, 2.5), (0.01, 0.01, 0.125, 2)]))
    k.add("chrome", CHROME, xf(cyl(0.028, 0, 0.006, 16), translate(0.45, 0.13, 0)),
          tube([(0.8, 0.54, 0), (0.8, 0.68, 0)] + arc((0.74, 0.68, 0), 0.06, 0, math.pi * 0.85, 8, "xy"), 0.016, 10))
    for z in (-0.09, 0.09):
        k.add("chrome", CHROME, xf(lathe([(0.022, 0), (0.016, 0.03), (0.026, 0.045), (0, 0.06)], 12), translate(0.8, 0.55, z)))
    return k.piece((1.7, 0.75), 0.56)


def toilet():
    k = Kit()
    k.add("porcelain", WHITE, loft([(0.11, 0.19, 0.0, 3, 0, 0.03), (0.105, 0.18, 0.06, 3, 0, 0.03), (0.09, 0.15, 0.16, 2.4, 0, 0.04),
                                   (0.15, 0.21, 0.3, 2.2, 0, 0.09), (0.185, 0.25, 0.38, 2.2, 0, 0.1), (0.185, 0.25, 0.4, 2.2, 0, 0.1),
                                   (0.14, 0.2, 0.4, 2.2, 0, 0.1), (0.1, 0.13, 0.28, 2.0, 0, 0.1), (0.01, 0.01, 0.25, 2, 0, 0.08)]),
          bev((0, 0.57, -0.24), (0.38, 0.36, 0.2), 0.03), bev((0, 0.77, -0.24), (0.4, 0.04, 0.22), 0.015),
          loft([(0.19, 0.245, 0.402, 2.2, 0, 0.1), (0.195, 0.25, 0.412, 2.2, 0, 0.1), (0.19, 0.245, 0.424, 2.2, 0, 0.1),
                (0.12, 0.17, 0.424, 2.2, 0, 0.12), (0.112, 0.162, 0.405, 2.2, 0, 0.12)]))
    lid = loft([(0.185, 0.235, 0, 2.3), (0.19, 0.24, 0.008, 2.3), (0.185, 0.235, 0.018, 2.3), (0.01, 0.01, 0.022, 2)])
    k.add("porcelain", WHITE, xf(lid, translate(0, 0.655, -0.1) @ rot_x(math.radians(-82))))
    k.add("chrome", CHROME, tube([(-0.13, 0.68, -0.13), (-0.13, 0.68, -0.115), (-0.07, 0.675, -0.112)], 0.008, 8))
    return k.piece((0.4, 0.7), 0.8)


def _basin(k, y, hw, hd, cz=0.0, deep=0.11, skirt=0.1, e=2.6):
    k.add("porcelain", WHITE, loft([(hw * 0.5, hd * 0.5, y - skirt - 0.04, e, 0, cz), (hw * 0.85, hd * 0.85, y - skirt * 0.6, e, 0, cz),
                                   (hw, hd, y - 0.02, e, 0, cz), (hw, hd, y, e, 0, cz), (hw * 0.96, hd * 0.95, y + 0.008, e, 0, cz),
                                   (hw * 0.82, hd * 0.76, y, e, 0, cz + 0.02), (hw * 0.7, hd * 0.6, y - deep * 0.6, 2.3, 0, cz + 0.02),
                                   (hw * 0.4, hd * 0.35, y - deep, 2, 0, cz + 0.02), (0.015, 0.015, y - deep - 0.005, 2, 0, cz + 0.02)]))
    k.add("chrome", (0.25, 0.25, 0.26), xf(cyl(0.018, 0, 0.004, 12), translate(0, y - deep - 0.004, cz + 0.02)))


def sink():
    k = Kit()
    k.add("porcelain", WHITE, loft([(0.12, 0.1, 0.0, 3), (0.115, 0.095, 0.03, 3), (0.075, 0.065, 0.1, 2.4), (0.07, 0.06, 0.5, 2.4),
                                   (0.1, 0.09, 0.68, 2.4), (0.14, 0.12, 0.76, 2.4)]))
    _basin(k, 0.87, 0.275, 0.225, 0.0, 0.12, 0.12)
    gooseneck(k, 0, 0.87, -0.17, 0.13, 0.15)
    return k.piece((0.55, 0.45), 0.9)


def vanity(l=1.2):
    k = Kit()
    body = (0.60, 0.66, 0.70)
    k.add("paint", tuple(c * 0.9 for c in body), bev((0, 0.46, -0.02), (l, 0.76, 0.46), 0.004))
    k.add("darkwood", (0.3, 0.3, 0.3), bev((0, 0.05, -0.04), (l - 0.02, 0.1, 0.42), 0.002))
    n = 3 if l > 1.2 else 2
    for i in range(n):
        x = -l / 2 + (i + 0.5) * l / n
        shaker(k, x, 0.44, 0.21, l / n - 0.012, 0.68, body)
        k.add("chrome", CHROME, bar_handle((x + l / n * 0.36 * (-1 if i == n - 1 else 1), 0.62, 0.23), 0.1))
    k.add("marble", (1, 1, 1), bev((0, 0.865, 0.01), (l + 0.02, 0.04, 0.53), 0.01), bev((0, 0.93, -0.24), (l, 0.1, 0.02), 0.005))
    _basin(k, 0.905, 0.26, 0.19, 0.02, 0.08, 0.03, 2.4)
    gooseneck(k, 0, 0.885, -0.17, 0.13, 0.2)
    w, h, y = l * 0.7, 0.72, 1.6
    k.add("paint", body, bev((0, y, -0.2), (w, h, 0.1), 0.004))
    for s in (-1, 1):
        k.add("paint", body, bev((s * (w / 2 - 0.02), y, -0.14), (0.05, h + 0.02, 0.03), 0.008),
              bev((0, y + s * (h / 2 - 0.01), -0.14), (w, 0.05, 0.03), 0.008))
    k.add("mirror", (1, 1, 1), bev((0, y, -0.147), (w - 0.06, h - 0.04, 0.01), 0.002))
    k.add("chrome", CHROME, tube([(-0.2, y + h / 2 + 0.06, -0.16), (0.2, y + h / 2 + 0.06, -0.16)], 0.012, 8))
    for x in (-0.18, 0, 0.18):
        k.add("enamel", (1.2, 1.15, 1.0), xf(lathe([(0.02, 0), (0.045, 0.03), (0.05, 0.06), (0.03, 0.09), (0, 0.095)], 14),
                                             translate(x, y + h / 2 + 0.06, -0.14)))
    for x, t, r, hh in ((-0.5, (0.2, 0.45, 0.4), 0.03, 0.16), (-0.43, (0.8, 0.75, 0.7), 0.022, 0.1), (0.47, (0.9, 0.9, 0.95), 0.035, 0.09)):
        if abs(x) < l / 2 - 0.05:
            k.add("enamel", t, xf(lathe([(0, 0), (r, 0), (r, hh * 0.7), (r * 0.4, hh * 0.82), (r * 0.4, hh), (0, hh)], 14),
                                  translate(x, 0.885, -0.1)))
    k.add("enamel", (0.3, 0.55, 0.8), xf(tube([(0, 0, 0), (0, 0.16, 0.02)], 0.005, 6), translate(0.47, 0.89, -0.1)))
    return k.piece((l, 0.55), 0.9)


def shower(w=1.0, d=1.0):
    k = Kit()
    k.add("porcelain", WHITE, loft([(w / 2, d / 2, 0.0, 12), (w / 2, d / 2, 0.1, 12), (w / 2 - 0.015, d / 2 - 0.015, 0.12, 12),
                                   (w / 2 - 0.06, d / 2 - 0.06, 0.115, 10), (w / 2 - 0.1, d / 2 - 0.1, 0.07, 8), (0.02, 0.02, 0.06, 2)]))
    k.add("chrome", (0.3, 0.3, 0.3), xf(cyl(0.04, 0, 0.006, 16), translate(0, 0.06, 0)))
    for x, z in ((w / 2 - 0.02, d / 2 - 0.02), (-w / 2 + 0.02, d / 2 - 0.02), (w / 2 - 0.02, -d / 2 + 0.02)):
        k.add("chrome", CHROME, bev((x, 1.06, z), (0.03, 1.9, 0.03), 0.006))
    for y in (0.13, 2.0):
        k.add("chrome", CHROME, bev((0, y, d / 2 - 0.02), (w - 0.04, 0.03, 0.03), 0.006), bev((w / 2 - 0.02, y, 0), (0.03, 0.03, d - 0.04), 0.006))
    k.add("chrome", CHROME, tube([(-w / 2 + 0.05, 0.9, -d / 2 + 0.06), (-w / 2 + 0.05, 2.0, -d / 2 + 0.06)], 0.012),
          tube([(-w / 2 + 0.05, 2.0, -d / 2 + 0.06), (-w / 2 + 0.12, 2.08, -d / 2 + 0.12), (-w / 2 + 0.22, 2.06, -d / 2 + 0.2)], 0.01),
          xf(lathe([(0.01, 0.03), (0.02, 0.02), (0.09, 0.0), (0.09, -0.012), (0, -0.012)][::-1], 20),
             translate(-w / 2 + 0.23, 2.03, -d / 2 + 0.21)), bar_handle((w / 2 - 0.3, 1.05, d / 2 - 0.005), 0.3, r=0.01, off=0.05),
          xf(lathe([(0.05, 0), (0.045, 0.02), (0.02, 0.03), (0.025, 0.06), (0, 0.065)], 16),
             translate(-w / 2 + 0.06, 1.1, -d / 2 + 0.02) @ rot_x(math.pi / 2)))
    k.add("towel", (0.75, 0.86, 0.85), _curtain_panel(0.0, 0.62, 0.22, 1.98, d / 2 - 0.06, 7))      # shower curtain
    boxes = [_b((w / 2 - 0.01, 1.06, 0), (0.012, 1.86, d - 0.06), "glass", (1.1, 1.2, 1.25))]
    return Piece(boxes, (w, d), 2.0, meshes=k.meshes())


def towel_rail(w=0.7, tint=(0.4, 0.55, 0.7)):
    k = Kit()
    k.add("chrome", CHROME, tube([(-w / 2, 1.25, 0.08), (w / 2, 1.25, 0.08)], 0.012, 10))
    for s in (-1, 1):
        k.add("chrome", CHROME, xf(lathe([(0.03, 0), (0.03, 0.01), (0.012, 0.02), (0.012, 0.08), (0, 0.095)], 14),
                                   translate(s * w / 2, 1.25, 0.0) @ rot_x(math.pi / 2)))
    u = np.linspace(-1, 1, 22)
    rows = []
    for y, z in ((0.82, 0.055), (1.0, 0.058), (1.2, 0.062), (1.255, 0.066), (1.268, 0.08), (1.255, 0.096), (1.2, 0.1),
                 (1.0, 0.106), (0.85, 0.11), (0.7, 0.112)):
        f = 1.0 - max(0.0, y - 1.0) * 0.1
        rows.append(np.stack([u * w * 0.38 * f, np.full(22, y), z + 0.006 * np.sin(u * 9 + y * 2) * (1.3 - y)], 1))
    k.add("towel", tint, both(skin(np.array(rows))))
    for y in (0.76, 0.79):
        k.add("towel", tuple(min(1, c * 1.6) for c in tint), bev((0, y, 0.117), (w * 0.755, 0.012, 0.004), 0.001))
    return k.piece((w, 0.12), 1.3, solid=False)


def radiator(l=1.0):
    k = Kit()
    n = max(4, int(l / 0.065))
    sec = loft([(0.02, 0.05, 0.1, 3), (0.026, 0.06, 0.13, 2.5), (0.022, 0.05, 0.2, 2.5), (0.02, 0.045, 0.45, 2.5), (0.022, 0.05, 0.64, 2.5),
                (0.026, 0.06, 0.7, 2.5), (0.02, 0.05, 0.735, 2.5), (0.004, 0.01, 0.745, 2)])
    for i in range(n):
        x = -l / 2 + (i + 0.5) * l / n
        k.add("enamel", (0.8, 0.8, 0.76), xf(sec, translate(x, 0, 0.1)))
    for x in (-l / 2 + 0.04, l / 2 - 0.04):
        k.add("enamel", (0.8, 0.8, 0.76), bev((x, 0.05, 0.1), (0.03, 0.1, 0.08), 0.01))
    k.add("chrome", (0.55, 0.45, 0.3), tube([(l / 2, 0.16, 0.1), (l / 2 + 0.07, 0.16, 0.1), (l / 2 + 0.07, 0.0, 0.1)], 0.012),
          xf(lathe([(0.02, 0), (0.025, 0.03), (0, 0.04)], 12), translate(l / 2 + 0.07, 0.17, 0.1)))
    return k.piece((l, 0.18), 0.75)


# ---------------------------------------------------------------------------- fabrics
def _curtain_panel(x0, x1, y0, y1, z, folds, tie=0.0):
    nu, nv = folds * 8 + 1, 12
    u, v = np.linspace(0, 1, nu), np.linspace(0, 1, nv)
    P = np.zeros((nv, nu, 3))
    for i, t in enumerate(v):                          # v = 0 the bottom, 1 the rod
        amp = 0.028 * (1.0 - 0.55 * t)
        shrink = 1.0 - tie * math.exp(-((t - 0.4) / 0.18) ** 2)
        P[i, :, 0] = x0 + (x1 - x0) * u * shrink
        P[i, :, 1] = y0 + (y1 - y0) * t
        P[i, :, 2] = z + amp * np.sin(u * folds * TAU + 0.4 * math.sin(t * 5)) + 0.004 * np.sin(u * 40 + t * 9)
    return both(skin(P, flip=True))


def curtains(w=1.2, top=2.1, tint=(0.55, 0.32, 0.28), long=True):
    k = Kit()
    y0 = 0.02 if long else max(0.5, top - 1.5)
    y1 = top + 0.15
    for s in (-1, 1):
        a, b = s * (w / 2 + 0.38), s * (w / 2 - 0.06)
        if s > 0:
            a, b = b, a
            t = _curtain_panel(-b, -a, y0, y1, 0.085, 6, 0.22)
            t = xf(t, np.diag([-1.0, 1.0, 1.0, 1.0]))
            t = t.reshape(-1, 3, 6)[:, ::-1].reshape(-1, 6)
        else:
            t = _curtain_panel(a, b, y0, y1, 0.085, 6, 0.22)
        k.add("drape", tint, t)
        k.add("chrome", BRASS, xf(lathe([(0, -0.03), (0.02, -0.025), (0.03, 0), (0.02, 0.025), (0.008, 0.03)], 12),
                                  translate(s * (w / 2 + 0.44), top + 0.17, 0.085) @ rot_z(s * math.pi / 2)),
              tube([(s * (w / 2 + 0.3), top + 0.17, 0.0), (s * (w / 2 + 0.3), top + 0.17, 0.085)], 0.008, 6))
    k.add("chrome", BRASS, tube([(-w / 2 - 0.43, top + 0.17, 0.085), (w / 2 + 0.43, top + 0.17, 0.085)], 0.012, 10))
    return k.piece((w + 0.7, 0.12), top + 0.2, solid=False)


def rug(w=2.0, d=3.0, tint=(1.0, 1.0, 1.0)):
    """A patterned rug (texture "rug": border + medallion) with a fringe on the short ends."""
    k = Kit()
    P = np.zeros((7, 9, 3))
    for i in range(7):
        for j in range(9):
            e = 0.0 if i in (0, 6) or j in (0, 8) else 0.011
            P[i, j] = (-w / 2 + w * i / 6, e + (0.002 * math.sin(i * 2 + j * 3) if e else 0.002), -d / 2 + d * j / 8)
    t = skin(P, flip=True)
    c = np.stack([t[:, 0] / w + 0.5, t[:, 2] / d + 0.5], 1).astype(np.float32)
    if w > d:
        c = c[:, ::-1]
    top = np.concatenate([t, c], 1)
    long_z = d >= w
    n = int((w if long_z else d) / 0.03)
    for i in range(n):
        s = -0.5 + (i + 0.5) / n
        for e in (-1, 1):
            ctr = (s * w, 0.004, e * (d / 2 + 0.025)) if long_z else (e * (w / 2 + 0.025), 0.004, s * d)
            size = (0.008, 0.004, 0.06) if long_z else (0.06, 0.004, 0.008)
            k.add("linen", (0.75, 0.7, 0.58), bev(ctr, size, 0.001))
    tone = tuple(0.35 + 0.65 * c for c in tint)
    return Piece([], (w, d), 0.012, solid=False, meshes=k.meshes() + [("rug" if tint[0] >= tint[2] else "rug_b", tone, top)])


def mattress(w=0.84, l=1.92, top=0.66, thick=0.18):
    k = Kit()
    y = top - thick / 2
    k.add("linen", (1.05, 1.03, 0.96), bev((0, y, 0), (w, thick, l), 0.045))
    for yy in (y - 0.06, y + 0.06):
        k.add("linen", (0.5, 0.58, 0.7), loft([(w / 2 + 0.004, l / 2 + 0.004, yy - 0.008, 14), (w / 2 + 0.01, l / 2 + 0.01, yy, 14),
                                               (w / 2 + 0.004, l / 2 + 0.004, yy + 0.008, 14)]))
    return k.piece((w, l), top, solid=False)


def _pillow(w=0.6, d=0.36, h=0.15):
    n = 17
    s = np.linspace(-1, 1, n)
    X, Z = np.meshgrid(s, s, indexing="ij")
    f = np.clip((1 - np.abs(X) ** 3.2) * (1 - np.abs(Z) ** 3.2), 0, 1) ** 0.5
    wr = 0.006 * np.sin(X * 11 + Z * 4) * f
    cx = X * w / 2 * (1 - 0.05 * (1 - Z ** 2)), Z * d / 2 * (1 - 0.07 * (1 - X ** 2))
    up = np.stack([cx[0], h * 0.62 * f + wr, cx[1]], 2)
    dn = np.stack([cx[0], -h * 0.38 * f, cx[1]], 2)
    return np.concatenate([skin(up, flip=True), skin(dn)])


_bed_cache = {}


def bedding(state, top=0.66, w=0.84, l=1.92):
    """Kit of the covers and pillow of a single bed (head end at -z): "made" or "messy"."""
    if state in _bed_cache:
        return _bed_cache[state]
    k, hl, hw = Kit(), l / 2, w / 2
    if state == "made":
        drop, nz, nx = 0.34, 40, 41
        s = np.linspace(-(hw + drop), hw + drop, nx)
        t = np.linspace(-hl + 0.42, hl + drop, nz)
        P = np.zeros((nx, nz, 3))
        for i, a in enumerate(s):
            for j, b in enumerate(t):
                ox, oz = max(0.0, abs(a) - hw), max(0.0, b - hl)
                fall = max(ox, oz)
                x = math.copysign(min(abs(a), hw) + 0.035 * (1 - math.exp(-ox * 20)), a)
                z = min(b, hl) + 0.035 * (1 - math.exp(-oz * 20))
                x += math.copysign(1, a) * 0.012 * math.sin(b * 16) * min(1, ox * 6)
                z += 0.012 * math.sin(a * 18) * min(1, oz * 6)
                P[i, j] = (x, top + 0.045 - max(0.0, fall - 0.02) + 0.004 * math.sin(a * 9 + b * 5) - 0.02 * (abs(a) / hw) ** 4 * (ox == 0), z)
        k.add("quilt", (0.62, 0.72, 0.95), both(skin(P, flip=True)))
        fold = np.array([[(x, top + 0.052 + 0.02 * math.sin(v * math.pi) - 0.02 * (abs(x) / (hw + 0.03)) ** 6 * 1.5, -hl + 0.38 + 0.24 * v)
                          for v in np.linspace(0, 1, 6)] for x in np.linspace(-hw - 0.03, hw + 0.03, 21)])
        k.add("linen", (1.1, 1.08, 1.02), both(skin(fold, flip=True)))
        k.add("linen", (1.12, 1.1, 1.05), xf(_pillow(), translate(0, top + 0.08, -hl + 0.22)))
    else:
        rng = random.Random(4)
        n = 46
        P = np.zeros((n, n, 3))
        for i in range(n):
            for j in range(n):
                u, v = i / (n - 1), j / (n - 1)
                z = -0.1 + 1.02 * v + 0.28 * u * (1 - v)                    # the top edge is pulled back slantwise
                a = -hw - 0.03 + (w + 0.42) * u
                over = max(0.0, a - hw)
                x = min(a, hw) + 0.07 * (1 - math.exp(-over * 8))
                y = top + 0.05 - over * 0.92
                e = math.sin(u * math.pi) ** 0.5
                y += (0.055 * abs(math.sin(u * 8 + v * 5)) + 0.04 * abs(math.sin(v * 11 - u * 4)) + 0.02 * math.sin(u * 23 + v * 17)) * e
                y += 0.12 * math.exp(-((v - 0.12) / 0.12) ** 2) * e            # the bunched-up roll near the top
                P[i, j] = (x + 0.02 * math.sin(v * 13), max(y, 0.05), z)
        k.add("quilt", (0.62, 0.72, 0.95), both(skin(P, flip=True)))
        S = np.array([[(x, top + 0.008 + 0.012 * abs(math.sin(x * 14 + z * 9)), z) for z in np.linspace(-hl + 0.05, 0.3, 24)]
                      for x in np.linspace(-hw, hw, 24)])
        k.add("linen", (1.08, 1.06, 1.0), skin(S, flip=True))
        k.add("linen", (1.12, 1.1, 1.05), xf(_pillow(), translate(0.1, top + 0.08, -hl + 0.27) @ rot_y(0.42) @ rot_x(-0.12)))
    _bed_cache[state] = k
    return k


def sleeping_bag(w=0.8, l=2.0, tint=(0.35, 0.4, 0.3)):
    k = Kit()
    n = 44
    rows = []
    for i in range(n):
        t = i / (n - 1)
        half = w / 2 * (0.95 - 0.35 * t ** 2) * (1 - 0.5 * max(0, t - 0.94) / 0.06)
        h = (0.085 + 0.02 * abs(math.sin(t * 34))) * (1 - 0.3 * t) * (1 - 0.6 * max(0, t - 0.95) / 0.05)
        rows.append([(half * math.cos(a), max(0.004, h * math.sin(a) + 0.01 * math.sin(a * 5 + t * 9)), -l / 2 + 0.3 + (l - 0.32) * t)
                     for a in np.linspace(0, math.pi, 22)])
    k.add("velvet", tint, skin(np.array(rows)))
    flap = np.array([[(x, 0.02 + 0.03 * abs(math.sin(x * 9 + z * 6)) + 0.03 * max(0, x / w), z) for z in np.linspace(-l / 2, -l / 2 + 0.55, 14)]
                     for x in np.linspace(-w / 2, w / 2 + 0.1, 20)])
    k.add("linen", (0.42, 0.25, 0.2), both(skin(flap, flip=True)))
    k.add("linen", (0.55, 0.5, 0.42), xf(_pillow(0.46, 0.3, 0.12), translate(0.03, 0.09, -l / 2 + 0.2) @ rot_y(0.25)))
    return k.piece((w, l), 0.2, solid=False)


# ---------------------------------------------------------------------------- the rest of the house
def switch():
    k = Kit()
    k.add("enamel", (0.9, 0.88, 0.8), bev((0, 1.25, 0.005), (0.078, 0.122, 0.01), 0.004))
    k.add("enamel", (0.98, 0.96, 0.9), xf(bev((0, 0, 0), (0.03, 0.055, 0.012), 0.003), translate(0, 1.25, 0.011) @ rot_x(0.14)))
    for y in (1.295, 1.205):
        k.add("chrome", CHROME, xf(cyl(0.004, 0, 0.002, 8), translate(0, y, 0.01) @ rot_x(math.pi / 2)))
    return k.piece((0.08, 0.03), 1.32, solid=False)


def photos(n=9, seed=3):
    """His photos of you, pinned to the wall (texture atlas "polaroids": 3 x 3 pictures)."""
    rng = random.Random(seed)
    k, pics = Kit(), []
    for i in range(n):
        m = translate((i % 3 - 1) * 0.16 + rng.uniform(-0.03, 0.03), 1.47 - (i // 3) * 0.17 + rng.uniform(-0.02, 0.02), 0.004) \
            @ rot_z(rng.uniform(-0.16, 0.16))
        k.add("enamel", (0.92, 0.9, 0.83), xf(bev((0, 0, 0), (0.1, 0.12, 0.003), 0.0008), m))
        k.add("enamel", (0.75, 0.1, 0.08), xf(lathe([(0.004, 0), (0.005, 0.006), (0, 0.009)], 8), m @ translate(0, 0.052, 0.001) @ rot_x(math.pi / 2)))
        q = np.array([(-0.042, -0.033, 0.0022, 0, 0, 1, 0, 1), (0.042, -0.033, 0.0022, 0, 0, 1, 1, 1), (0.042, 0.051, 0.0022, 0, 0, 1, 1, 0),
                      (-0.042, -0.033, 0.0022, 0, 0, 1, 0, 1), (0.042, 0.051, 0.0022, 0, 0, 1, 1, 0), (-0.042, 0.051, 0.0022, 0, 0, 1, 0, 0)], np.float32)
        t = xf(q[:, :6], m)
        c = (q[:, 6:8] + np.array([i % 3, i // 3])) / 3.0
        pics.append(np.concatenate([t, c.astype(np.float32)], 1))
    return Piece([], (0.5, 0.02), 1.6, solid=False, meshes=k.meshes() + [("polaroids", (1, 1, 1), np.concatenate(pics))])


def candle():
    k = Kit()
    k.add("chrome", BRASS, lathe([(0, 0), (0.05, 0), (0.06, 0.008), (0.062, 0.012), (0.045, 0.008), (0, 0.007)], 24),
          tube(arc((0.07, 0.012, 0), 0.016, 0, TAU, 12, "xy"), 0.003, 6))
    prof = [(0.024, 0.008), (0.023, 0.03), (0.022, 0.12), (0.021, 0.14), (0.018, 0.143), (0.012, 0.136), (0, 0.134)]
    k.add("enamel", (0.95, 0.88, 0.7), lathe(prof, 16))
    for a, y, ln in ((0.5, 0.135, 0.05), (2.1, 0.135, 0.07), (4.0, 0.135, 0.035), (5.2, 0.138, 0.09)):
        x, z = 0.022 * math.cos(a), 0.022 * math.sin(a)
        k.add("enamel", (0.95, 0.88, 0.7), tube([(x * 0.9, y, z * 0.9), (x * 1.04, y - ln * 0.5, z * 1.04), (x * 1.1, y - ln, z * 1.1)], 0.005, 6))
    k.add("enamel", BLACK, tube([(0, 0.134, 0), (0.001, 0.15, 0)], 0.0015, 5))
    return Piece([], (0.12, 0.12), 0.2, solid=False, meshes=k.meshes(),
                 glow=[{"c": (0, 0.17, 0), "s": (0.014, 0.036, 0.014), "t": (1.0, 0.45, 0.1), "kind": "flame"}],
                 lights=[(0, 0.2, 0, (1.0, 0.55, 0.22), 0.55)])


def trunk(w=1.0):
    k = Kit()
    d = 0.55
    k.add("darkwood", (0.9, 0.75, 0.6), bev((0, 0.2, 0), (w, 0.4, d), 0.01))
    a = np.linspace(0, math.pi, 14)
    for x0, x1, g, mat, t in ((-w / 2, w / 2, 0.0, "darkwood", (0.9, 0.75, 0.6)), (-w / 3 - 0.03, -w / 3 + 0.03, 0.008, "metal", (0.5, 0.45, 0.35)),
                              (w / 3 - 0.03, w / 3 + 0.03, 0.008, "metal", (0.5, 0.45, 0.35))):
        arch = np.array([[(x, 0.405 + (0.15 + g) * math.sin(q), (d / 2 + g) * math.cos(q)) for x in (x0, x1)] for q in a])
        k.add(mat, t, skin(arch, flip=False))
        if g:
            k.add(mat, t, bev(((x0 + x1) / 2, 0.2, 0), (x1 - x0, 0.402, d + 2 * g), 0.004))
    for s in (-1, 1):
        cap = []
        for q0, q1 in zip(a[:-1], a[1:]):
            p = [(s * w / 2, 0.405, 0), (s * w / 2, 0.405 + 0.15 * math.sin(q0), d / 2 * math.cos(q0)),
                 (s * w / 2, 0.405 + 0.15 * math.sin(q1), d / 2 * math.cos(q1))]
            for v in (p if s < 0 else (p[0], p[2], p[1])):
                cap.append(v + (s, 0, 0))
        k.add("darkwood", (0.8, 0.66, 0.52), np.array(cap, np.float32))
        k.add("hide", (0.5, 0.35, 0.22), tube([(s * (w / 2 + 0.002), 0.27, -0.08), (s * (w / 2 + 0.03), 0.22, -0.05), (s * (w / 2 + 0.03), 0.22, 0.05),
                                                  (s * (w / 2 + 0.002), 0.27, 0.08)], 0.01, 6))
    k.add("chrome", BRASS, bev((0, 0.4, d / 2 + 0.006), (0.09, 0.11, 0.014), 0.005), bev((0, 0.36, d / 2 + 0.016), (0.03, 0.04, 0.012), 0.004))
    k.add("metal", (0.5, 0.45, 0.35), bev((0, 0.405, 0), (w + 0.008, 0.018, d + 0.008), 0.004))
    return k.piece((w, d), 0.56)


def crib():
    k = Kit()
    t = (0.85, 0.8, 0.72)
    spin = lathe([(0.009, 0.0), (0.009, 0.06), (0.014, 0.1), (0.008, 0.16), (0.011, 0.26), (0.008, 0.36), (0.014, 0.42), (0.009, 0.46), (0.009, 0.5)], 8)
    for s in (-1, 1):
        k.add("paint", t, bev((s * 0.33, 0.92, 0), (0.035, 0.04, 1.16), 0.01), bev((s * 0.33, 0.4, 0), (0.035, 0.05, 1.16), 0.01))
        for i in range(11):
            k.add("paint", t, xf(spin, translate(s * 0.33, 0.42, -0.5 + i * 0.1)))
        for z in (-0.58, 0.58):
            k.add("paint", t, bev((s * 0.33, 0.5, z), (0.045, 1.0, 0.045), 0.01), xf(lathe([(0.02, 0), (0.028, 0.02), (0, 0.05)], 10), translate(s * 0.33, 1.0, z)))
    for z in (-0.58, 0.58):
        k.add("paint", t, bev((0, 0.93, z), (0.62, 0.06, 0.03), 0.01), bev((0, 0.65, z), (0.6, 0.45, 0.018), 0.006))
    k.add("linen", (0.75, 0.7, 0.6), bev((0, 0.43, 0), (0.6, 0.09, 1.1), 0.03))
    return k.piece((0.7, 1.2), 0.95)


def shoes():
    k = Kit()

    def boot(x, z, a, t):
        rows = []
        for y, f in ((0.0, 0.96), (0.012, 1.0), (0.025, 1.0)):
            rows.append(ring(0.047 * f, 0.135 * f, y, 2.6))
        k.add("hide", (0.12, 0.11, 0.1), xf(skin(np.array(rows), wrap=True), translate(x, 0, z) @ rot_y(a)))
        up = [ring(0.044, 0.13, 0.025, 2.4), ring(0.042, 0.122, 0.06, 2.3, 0, -0.004), ring(0.036, 0.085, 0.085, 2.2, 0, -0.04),
              ring(0.034, 0.06, 0.12, 2.0, 0, -0.062), ring(0.037, 0.062, 0.15, 2.0, 0, -0.066), ring(0.031, 0.055, 0.149, 2.0, 0, -0.066),
              ring(0.026, 0.05, 0.07, 2.0, 0, -0.06)]
        k.add("hide", t, xf(skin(np.array(up), wrap=True), translate(x, 0, z) @ rot_y(a)))
        for j in range(4):
            k.add("linen", (0.7, 0.65, 0.55), xf(bev((0, 0.083 + j * 0.013, 0.036 - j * 0.013), (0.05, 0.005, 0.006), 0.002), translate(x, 0, z) @ rot_y(a)))
    boot(-0.07, 0, 0.08, (0.4, 0.26, 0.15))
    boot(0.08, 0.04, -0.25, (0.4, 0.26, 0.15))
    return k.piece((0.3, 0.3), 0.16, solid=False)


def boiler():
    k = Kit()
    k.add("enamel", (0.42, 0.44, 0.42), lathe([(0, 0.12), (0.4, 0.12), (0.42, 0.15), (0.42, 1.45), (0.38, 1.55), (0.2, 1.65), (0.09, 1.68), (0.09, 2.3)], 32))
    for y in (0.35, 0.85, 1.35):
        k.add("chrome", (0.35, 0.33, 0.3), lathe([(0.421, y - 0.02), (0.43, y - 0.015), (0.43, y + 0.015), (0.421, y + 0.02)], 32))
    for i in range(3):
        a = i * TAU / 3 + 0.5
        k.add("metal", (0.4, 0.4, 0.4), xf(cyl(0.035, 0, 0.14, 10), translate(0.3 * math.cos(a), 0, 0.3 * math.sin(a))))
    k.add("metal", (0.4, 0.38, 0.36), bev((0, 0.4, 0.41), (0.34, 0.3, 0.06), 0.015))
    k.add("enamel", (0.5, 0.18, 0.05), bev((0, 0.4, 0.442), (0.16, 0.07, 0.006), 0.002))
    for x in (-0.06, -0.02, 0.02, 0.06):
        k.add("metal", (0.2, 0.2, 0.2), bev((x, 0.4, 0.447), (0.012, 0.08, 0.008), 0.002))
    k.add("chrome", (0.65, 0.4, 0.22), tube([(-0.2, 1.5, 0.15), (-0.2, 2.1, 0.15), (-0.2, 2.2, 0.1), (-0.2, 2.25, -0.4)], 0.022, 10),
          tube([(0.42, 0.3, 0), (0.46, 0.3, 0), (0.46, 2.2, 0), (0.46, 2.25, -0.1), (0.46, 2.25, -0.4)], 0.018, 10),
          tube([(-0.42, 1.2, 0.0), (-0.46, 1.2, 0), (-0.46, 0.1, 0), (-0.46, 0.0, 0)], 0.015, 8))
    turn = rot_x(math.pi / 2)
    k.add("chrome", BRASS, xf(lathe([(0.065, 0), (0.07, 0.02), (0.062, 0.028)], 24), translate(0.0, 1.1, 0.415) @ turn))
    k.add("enamel", (0.95, 0.93, 0.85), xf(cyl(0.062, 0.0, 0.02, 24), translate(0, 1.1, 0.415) @ turn))
    k.add("enamel", (0.7, 0.1, 0.08), xf(bev((0, 0.02, 0), (0.004, 0.05, 0.002), 0.0005), translate(0, 1.1, 0.437) @ rot_z(-0.7)))
    ring_ = tube(arc((0, 0, 0), 0.06, 0, TAU, 20, "xy"), 0.008, 8)
    k.add("enamel", (0.6, 0.1, 0.08), xf(ring_, translate(0.46, 1.3, 0.06)), xf(bev((0, 0, 0), (0.12, 0.012, 0.008), 0.003), translate(0.46, 1.3, 0.06)),
          xf(bev((0, 0, 0), (0.012, 0.12, 0.008), 0.003), translate(0.46, 1.3, 0.06)))
    return k.piece((0.9, 0.9), 2.3)


def workbench(l=1.8):
    k = Kit()
    for i in range(5):
        k.add("wood", (0.95, 0.8 + 0.04 * (i % 2), 0.66), bev((0, 0.92, -0.28 + i * 0.14), (l, 0.06, 0.137), 0.006))
    for i in range(3):
        k.add("wood", (0.75, 0.64, 0.52), bev((0, 0.25, -0.2 + i * 0.2), (l - 0.1, 0.03, 0.19), 0.005))
    for sx in (-1, 1):
        for sz in (-1, 1):
            k.add("wood", (0.75, 0.64, 0.52), bev((sx * (l / 2 - 0.06), 0.445, sz * 0.29), (0.085, 0.89, 0.085), 0.008))
        k.add("wood", (0.75, 0.64, 0.52), bev((sx * (l / 2 - 0.06), 0.82, 0), (0.06, 0.12, 0.56), 0.006))
    k.add("wood", (0.75, 0.64, 0.52), bev((0, 0.82, 0.3), (l - 0.2, 0.12, 0.04), 0.006), bev((0, 0.82, -0.3), (l - 0.2, 0.12, 0.04), 0.006))
    x, z = l / 2 - 0.22, 0.22                                                   # a bench vice
    blue = (0.14, 0.22, 0.36)
    k.add("enamel", blue, xf(cyl(0.07, 0, 0.03, 18), translate(x, 0.95, z)), bev((x, 1.02, z), (0.1, 0.1, 0.13), 0.02),
          bev((x, 1.04, z + 0.14), (0.1, 0.08, 0.05), 0.015))
    k.add("chrome", (0.5, 0.5, 0.5), tube([(x, 1.01, z + 0.02), (x, 1.01, z + 0.26)], 0.016, 10), bev((x, 1.085, z + 0.07), (0.12, 0.03, 0.014), 0.002),
          bev((x, 1.085, z + 0.112), (0.12, 0.03, 0.014), 0.002), tube([(x - 0.09, 1.0, z + 0.25), (x + 0.09, 1.02, z + 0.25)], 0.006, 8))
    return k.piece((l, 0.7), 0.95)


def books(w=1.2, seed=1, h=0.24, d=0.17, full=0.9):
    """A row of books standing on a shelf (spines toward +z), some leaning, some lying in a pile."""
    rng = random.Random(seed)
    k = Kit()
    cols = [(0.45, 0.1, 0.08), (0.1, 0.18, 0.32), (0.12, 0.27, 0.16), (0.55, 0.42, 0.2), (0.25, 0.14, 0.1), (0.5, 0.48, 0.44), (0.3, 0.1, 0.2),
            (0.08, 0.08, 0.1), (0.6, 0.3, 0.1), (0.2, 0.3, 0.35)]
    x = -w / 2
    while x < w / 2 * (2 * full - 1):
        t, hh, dd = rng.uniform(0.018, 0.05), h * rng.uniform(0.72, 1.0), d * rng.uniform(0.75, 1.0)
        if x + t > w / 2:
            break
        c = rng.choice(cols)
        if rng.random() < 0.05 and x + 0.22 < w / 2:
            y = 0.0
            for j in range(rng.randint(2, 4)):
                tt = rng.uniform(0.02, 0.04)
                cc = rng.choice(cols)
                m = translate(x + 0.11, y + tt / 2, 0) @ rot_y(rng.uniform(-0.12, 0.12))
                k.add("hide", cc, xf(bev((0, 0, 0), (0.2, tt, 0.15), 0.003), m))
                k.add("enamel", (0.8, 0.75, 0.62), xf(bev((0, 0, 0.003), (0.196, tt * 0.75, 0.15), 0.001), m))
                y += tt
            x += 0.24
            continue
        a = rng.uniform(0.06, 0.16) if rng.random() < 0.1 else 0.0
        m = translate(x + t / 2 + a * hh / 2, hh / 2, d / 2 - dd / 2) @ rot_z(-a)
        k.add("hide", c, xf(bev((0, 0, 0), (t, hh, dd), 0.003), m))
        k.add("enamel", (0.8, 0.75, 0.62), xf(bev((0, 0.004, -0.004), (t * 0.75, hh, dd * 0.97), 0.001), m))
        if rng.random() < 0.6:
            for yy in (0.28, -0.3):
                k.add("chrome", BRASS, xf(bev((0, hh * yy, dd / 2), (t * 0.9, 0.006, 0.0015), 0.0004), m))
        x += t + a * hh + 0.001
    return k.piece((w, d), h, solid=False)


def picture(w=0.5, h=0.4, n=0, y=1.5):
    """A framed picture on a wall (faces +z): texture "pictures", atlas 3 x 2."""
    k = Kit()
    for s in (-1, 1):
        k.add("darkwood", (0.75, 0.6, 0.45), bev((s * (w / 2 + 0.015), y, 0.014), (0.035, h + 0.06, 0.028), 0.008),
              bev((0, y + s * (h / 2 + 0.015), 0.014), (w + 0.06, 0.035, 0.028), 0.008))
    k.add("enamel", (0.9, 0.88, 0.8), bev((0, y, 0.006), (w, h, 0.01), 0.001))
    iw, ih = w * 0.8, h * 0.8
    q = np.array([(-1, -1, 0, 1), (1, -1, 1, 1), (1, 1, 1, 0), (-1, -1, 0, 1), (1, 1, 1, 0), (-1, 1, 0, 0)], np.float32)
    t = np.zeros((6, 8), np.float32)
    t[:, 0], t[:, 1], t[:, 2], t[:, 5] = q[:, 0] * iw / 2, y + q[:, 1] * ih / 2, 0.0125, 1
    t[:, 6], t[:, 7] = (q[:, 2] + n % 3) / 3, (q[:, 3] + n // 3) / 2
    return Piece([], (w, 0.03), y + h / 2, solid=False, meshes=k.meshes() + [("pictures", (1, 1, 1), t)])


@lru_cache(maxsize=64)
def baluster(h):
    f = h / 0.9
    return lathe([(0.016, 0), (0.016, 0.1 * f), (0.02, 0.13 * f), (0.012, 0.17 * f), (0.019, 0.3 * f), (0.021, 0.4 * f), (0.011, 0.62 * f),
                  (0.018, 0.66 * f), (0.013, 0.7 * f), (0.016, 0.76 * f), (0.016, h)], 8)


def newel(c):
    x, y, z = c
    return np.concatenate([bev((x, y + 0.5, z), (0.1, 1.0, 0.1), 0.012), bev((x, y + 1.01, z), (0.13, 0.03, 0.13), 0.01),
                           bev((x, y + 0.1, z), (0.12, 0.2, 0.12), 0.01),
                           xf(lathe([(0.03, 0), (0.026, 0.02), (0.045, 0.05), (0.047, 0.07), (0.03, 0.1), (0, 0.108)], 14), translate(x, y + 1.02, z))])


# ---------------------------------------------------------------------------- doors
_doors = {}


def _door_kit(style, w, h):
    k = Kit()
    t = 0.045
    if style == "planks":
        n = max(4, int(w / 0.14))
        for i in range(n):
            k.add("doorwood", (1, 1, 1), bev((-w / 2 + (i + 0.5) * w / n, 0, 0), (w / n - 0.004, h, 0.03), 0.004))
        for y in (-h * 0.32, h * 0.32):
            k.add("doorwood", (0.8, 0.8, 0.8), bev((0, y, 0.024), (w - 0.06, 0.13, 0.02), 0.004), bev((0, y, -0.024), (w - 0.06, 0.13, 0.02), 0.004))
        m = rot_z(math.atan2(h * 0.64, w - 0.2))
        for z in (-0.024, 0.024):
            k.add("doorwood", (0.8, 0.8, 0.8), xf(bev((0, 0, 0), (math.hypot(h * 0.55, w - 0.2), 0.12, 0.018), 0.004), translate(0, 0, z) @ m))
    elif style == "boards":
        rng = random.Random(8)
        n = int(h / 0.17)
        for i in range(n):
            c = 0.75 + 0.25 * rng.random()
            k.add("doorwood", (c, c, c), xf(bev((0, 0, 0), (w + 0.04, 0.16, 0.026), 0.004),
                                            translate(0, -h / 2 + (i + 0.5) * h / n, 0.012 * (i % 2)) @ rot_z(rng.uniform(-0.03, 0.03))))
        for a, y in ((0.5, 0.2), (-0.35, -0.45)):
            for z in (-0.03, 0.05):
                k.add("doorwood", (0.65, 0.6, 0.55), xf(bev((0, 0, 0), (w * 1.02, 0.14, 0.022), 0.004), translate(0, y, z) @ rot_z(a)))
                for s in (-1, 1):
                    k.add("chrome", (0.25, 0.2, 0.18), xf(cyl(0.008, 0, 0.004, 8), translate(s * w * 0.4, y + s * w * 0.4 * math.sin(a), z + 0.011) @ rot_x(math.pi / 2)))
        return k
    else:
        st, mid = 0.11, 0.09
        for s in (-1, 1):
            k.add("doorwood", (1, 1, 1), bev((s * (w / 2 - st / 2), 0, 0), (st, h, t), 0.005))
        rows = [(-h / 2, -h / 2 + 0.2), (-h / 2 + 0.84, -h / 2 + 0.98), (h / 2 - 0.52, h / 2 - 0.42), (h / 2 - 0.11, h / 2)]
        for a, b in rows:
            k.add("doorwood", (0.96, 0.96, 0.96), bev((0, (a + b) / 2, 0), (w - 2 * st + 0.004, b - a, t), 0.005))
        k.add("doorwood", (1, 1, 1), bev((0, 0, 0), (mid, h - 0.04, t * 0.98), 0.005))
        pw = (w - 2 * st - mid) / 2
        for (a0, b0), (a1, b1) in zip(rows[:-1], rows[1:]):
            y, ph = (b0 + a1) / 2, a1 - b0
            for s in (-1, 1):
                x = s * (mid / 2 + pw / 2)
                k.add("doorwood", (0.9, 0.9, 0.9), bev((x, y, 0), (pw + 0.01, ph + 0.01, t * 0.35), 0.002))
                if style == "glazed" and a1 > h / 2 - 0.45:
                    continue
                k.add("doorwood", (0.97, 0.97, 0.97), bev((x, y, 0), (pw - 0.05, ph - 0.05, t * 0.75), 0.011))
    ky = -h / 2 + 0.98
    for s in (-1, 1):
        kn = lathe([(0.032, 0), (0.032, 0.004), (0.026, 0.009), (0.012, 0.012), (0.011, 0.034), (0.024, 0.044), (0.03, 0.058), (0.025, 0.072), (0, 0.078)], 18)
        k.add("chrome", BRASS, xf(kn, translate(w / 2 - 0.065, ky, s * t / 2) @ rot_x(s * math.pi / 2)))
        k.add("chrome", BRASS, bev((w / 2 - 0.065, ky - 0.085, s * t / 2), (0.028, 0.06, 0.006), 0.002))
    for y in (-h * 0.36, 0.0, h * 0.36):
        k.add("chrome", (0.4, 0.33, 0.2), xf(cyl(0.008, -0.045, 0.045, 8), translate(-w / 2, y, t / 2)))
    if style == "glazed":                                  # the front door: a kick plate and a letter slot
        k.add("chrome", BRASS, bev((0, -h / 2 + 0.09, t / 2 + 0.001), (w - 0.14, 0.13, 0.004), 0.001), bev((0, -h / 2 + 0.91, t / 2 + 0.004), (0.24, 0.05, 0.01), 0.003))
    return k


def _with_uv(kit):
    """The same kit with wood grain running up the door (texture "doorwood", UV mapped)."""
    for (mat, tint), ts in kit.parts.items():
        if mat == "doorwood":
            kit.parts[(mat, tint)] = [uv(np.concatenate(ts), 0, 1, 0.9, 1.3, 0.31, 0.17)]
    return kit


DOOR_TINT = {"front": (0.16, 0.24, 0.2), "back": (0.2, 0.26, 0.24), "shed_door": (0.5, 0.4, 0.3), "boards": (0.42, 0.34, 0.27),
             "base_utility": (0.45, 0.36, 0.28)}


def door_objects(door):
    """Everything to draw for a door leaf: the panelled leaf with its knob and hinges, or the garage door."""
    w, h = door.width - 0.04, door.height - 0.04
    if door.width > 2.5:
        return _garage_door(door)
    style = {"front": "glazed", "shed_door": "planks", "base_utility": "planks", "boards": "boards"}.get(door.id, "panel")
    key = f"door/{style}/{w:.2f}x{h:.2f}"
    kit = _doors.get(key)
    if kit is None:
        kit = _doors[key] = _with_uv(_door_kit(style, w, h))
    m = door.leaf_object()["model"].copy()
    m[:3, 0] /= w
    m[:3, 1] /= h
    m[:3, 2] /= 0.05
    tint = DOOR_TINT.get(door.id, (0.5, 0.31, 0.19))
    out = kit.objects(key, m)
    for o in out:
        if o["material"] == "doorwood":
            o["tint"] = tuple(a * b for a, b in zip(o["tint"], tint))
    return out


def _garage_door(door):
    """Five hinged sections that run up the tracks and back under the ceiling as the door opens."""
    w, h = door.width - 0.06, door.height - 0.02
    n = 5
    sh = h / n
    kit = _doors.get("garage")
    if kit is None:
        kit = Kit()
        kit.add("paint", (0.72, 0.72, 0.68), bev((0, 0, 0), (w, sh - 0.006, 0.04), 0.008))
        for i in range(4):
            x = -w / 2 + (i + 0.5) * w / 4
            for s in (-1, 1):
                kit.add("paint", (0.78, 0.78, 0.74), bev((x, 0, s * 0.02), (w / 4 - 0.12, sh - 0.14, 0.016), 0.007))
        for x in (-w / 2 + 0.02, 0, w / 2 - 0.02):
            kit.add("chrome", (0.5, 0.5, 0.5), bev((x, sh / 2, -0.024), (0.05, 0.08, 0.008), 0.002))
        _doors["garage"] = kit
        handle = Kit().add("chrome", (0.2, 0.2, 0.2), bar_handle((0, 0, 0.022), 0.16, False, 0.009, 0.04))
        _doors["garage_handle"] = handle
    up = door.angle / (math.pi / 2) * h
    s = door.u1                                            # which way is "inside"
    d = door.hinge_pt[1] + s[1] * 0.0
    out = []
    for i in range(n):
        y = sh * (i + 0.5) + up
        if y <= h - sh * 0.2:
            m = translate(door.x, door.y0 + y, d)
        else:
            m = translate(door.x, door.y0 + h + 0.02, d + s[1] * (y - h + sh * 0.7)) @ rot_x(-s[1] * math.pi / 2)
        out += kit.objects("garage", m)
        if i == 1:
            out += _doors["garage_handle"].objects("garage_handle", m)
    return out


# ---------------------------------------------------------------------------- small things you pick up
def _paper():
    P = np.zeros((9, 9, 3))
    for i in range(9):
        for j in range(9):
            u, v = i / 8 - 0.5, j / 8 - 0.5
            P[i, j] = (u * 0.2, 0.003 + 0.02 * max(0.0, u + v - 0.45) ** 1.3 + 0.0015 * math.sin(u * 7 + v * 5), v * 0.27)
    return uv(both(skin(P, flip=True)), 0, 2, 0.2, 0.27, 0.5, 0.5)


def item_kit(spec):
    """A Kit for a pick-up item, or None (then its boxes are used)."""
    kind, model = spec.get("kind"), spec.get("model")
    k = Kit()
    if kind == "note" and not spec.get("prop"):
        k.add("paper", (1, 1, 1), _paper())
    elif kind == "key":
        t = tuple(min(1.0, c * 0.55) for c in spec.get("tint", (1.4, 1.1, 0.5)))
        s = 1.45 if spec.get("big") else 1.0
        k.add("chrome", t, xf(tube(arc((0, 0, 0), 0.016, 0, TAU, 18, "xz"), 0.0035, 8), np.diag([s, 1, s, 1.0]) @ translate(0, 0.004, 0)),
              bev((0, 0.004, 0.05 * s), (0.007 * s, 0.004, 0.07 * s), 0.001), bev((0.008 * s, 0.004, 0.08 * s), (0.014 * s, 0.003, 0.004), 0.0005),
              bev((0.009 * s, 0.004, 0.072 * s), (0.016 * s, 0.003, 0.004), 0.0005), bev((0.007 * s, 0.004, 0.064 * s), (0.012 * s, 0.003, 0.004), 0.0005),
              tube(arc((-0.022, 0.004, -0.008), 0.022, 0, TAU, 20, "xz"), 0.0016, 6))
        k.add("hide", (0.5, 0.2, 0.12), bev((-0.055, 0.004, -0.03), (0.03, 0.005, 0.05), 0.002))
    elif kind == "part" and model == "carkeys":
        k.add("enamel", BLACK, loft([(0.015, 0.032, 0.0, 3), (0.018, 0.036, 0.004, 3), (0.018, 0.036, 0.011, 3), (0.013, 0.03, 0.016, 3), (0.001, 0.001, 0.0165, 2)]))
        k.add("enamel", (0.6, 0.12, 0.1), xf(cyl(0.005, 0.015, 0.018, 10), translate(0, 0, 0.01)))
        k.add("chrome", CHROME, bev((0, 0.006, 0.065), (0.008, 0.003, 0.065), 0.001), tube(arc((0.0, 0.004, -0.05), 0.018, 0, TAU, 18, "xz"), 0.002, 6))
        k.add("hide", (0.35, 0.2, 0.1), bev((0.03, 0.004, -0.07), (0.03, 0.006, 0.05), 0.003))
    elif model == "fuse":
        lay = translate(0, 0.02, 0) @ rot_x(math.pi / 2)
        k.add("porcelain", (0.9, 0.87, 0.78), xf(cyl(0.017, -0.045, 0.045, 18), lay))
        for s in (-1, 1):
            k.add("chrome", BRASS, xf(cyl(0.019, s * 0.045 - 0.012, s * 0.045 + 0.012, 18), lay), bev((0, 0.02, s * 0.075), (0.012, 0.004, 0.04), 0.001))
    elif model == "padlock":
        k.add("chrome", BRASS, bev((0, 0.042, 0), (0.066, 0.062, 0.028), 0.008))
        k.add("chrome", CHROME, tube([(-0.02, 0.06, 0), (-0.02, 0.09, 0)] + arc((0, 0.09, 0), 0.02, math.pi, 0, 10, "xy") + [(0.02, 0.06, 0)], 0.006, 10))
        k.add("enamel", BLACK, xf(cyl(0.006, 0, 0.003, 10), translate(0, 0.038, 0.013) @ rot_x(math.pi / 2)))
    else:
        return None
    return k


# ---------------------------------------------------------------------------- things the episode draws
_kits = {}


def shutter_objects(sid, c, s):
    """A louvred storm shutter filling the box (centre c, size s)."""
    key = f"shutter/{sid}"
    k = _kits.get(key)
    if k is None:
        k = _kits[key] = Kit()
        flat = s[2] < s[0]                                # thin along z (else along x)
        w, h, t = (s[0] if flat else s[2]), s[1], 0.04
        tint = (0.3, 0.36, 0.33)
        for side in (-1, 1):
            cx = side * w / 4
            for e in (-1, 1):
                k.add("paint", tint, bev((cx + e * (w / 4 - 0.035), 0, 0), (0.06, h, t), 0.005), bev((cx, e * (h / 2 - 0.035), 0), (w / 2 - 0.1, 0.07, t), 0.005))
            n = int(h / 0.06)
            for i in range(n):
                k.add("paint", tint, xf(bev((0, 0, 0), (w / 2 - 0.12, 0.055, 0.008), 0.002), translate(cx, -h / 2 + 0.08 + i * (h - 0.16) / (n - 1), 0) @ rot_x(0.6)))
        k.add("metal", (0.4, 0.4, 0.4), bev((0, 0, 0.03), (0.16, 0.03, 0.012), 0.003))
        k.turn = 0.0 if flat else math.pi / 2
    return k.objects(key, translate(*c) @ rot_y(k.turn))


def prop_objects(asset, x, y, z, scale=1.0, yaw=0.0):
    """A Poly Haven model as a moving object (empty list when its file is missing)."""
    from . import props
    parts = props.load(asset) or []
    m = translate(x, y, z) @ rot_y(yaw) @ np.diag([scale, scale, scale, 1.0])
    out = []
    for i, (mat, col, tris) in enumerate(parts):
        key = f"prop/{asset}/{i}"
        if key not in models.MESHES:
            models.register_mesh(key, tris)
        out.append(models.mesh_object(key, m, mat, tuple(col)))
    return out


def kibble_objects(x, y, z, left=1.0):
    k = _kits.get("kibble")
    if k is None:
        k = _kits["kibble"] = Kit()
        rng = random.Random(2)
        for _ in range(60):
            a, r = rng.uniform(0, TAU), 0.06 * math.sqrt(rng.random())
            k.add("hide", (0.42, 0.25, 0.12), xf(lathe([(0, 0), (0.007, 0.002), (0.007, 0.006), (0, 0.008)], 6),
                                                    translate(r * math.cos(a), 0.02 * (1 - r / 0.06), r * math.sin(a))))
    return k.objects("kibble", translate(x, y, z))


def register(extra):
    extra.update({"cabinets": cabinets, "wall_cabinets": wall_cabinets, "kitchen_sink": kitchen_sink, "fridge_tall": fridge_tall,
                  "table": table, "washing_machine": washer, "bathtub": tub, "toilet": toilet, "sink": sink, "vanity": vanity, "shower": shower,
                  "towel_rail": towel_rail, "radiator": radiator, "curtains": curtains, "rug2": rug, "mattress": mattress,
                  "sleeping_bag": sleeping_bag, "switch": switch, "photos": photos, "candle": candle, "trunk": trunk, "crib": crib,
                  "shoes": shoes, "boiler": boiler, "workbench": workbench, "books": books, "picture": picture})
