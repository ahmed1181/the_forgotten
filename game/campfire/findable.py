"""Is every interactable and objective item findable? (interaction highlight pass)

For each one: not inside geometry (no collider overlaps the item), not under the ground, and there is a
spot you can walk to from the start (a flood fill over free ground, using the player's own collision)
from which it is within reach of your eyes. Used by tests/test_highlight.py and `py tools/findable.py`.
"""
import math

import numpy as np

from . import layout as L
from .player import EYE, RADIUS

STEP = 0.5                           # flood-fill cell (m)


def items(world):
    """[(id, (x, y, z), reach, objective?)] for every interactable the story ever offers."""
    lv = world.level
    out = []
    for i, (sx, sz) in enumerate(L.STICKS):
        out.append((f"stick{i}", (sx, world.ground_y(sx, sz) + 0.05, sz), 2.4, True))
    for key, spot, reach in (("register", "register", 2.6), ("sign", "sign", 3.5), ("fire", "fire", 2.8),
                             ("woodpile", "woodpile", 2.8), ("door", "cabin_door", 2.6), ("tent", "tent", 2.8)):
        x, y, z = lv.spots[spot]
        if key == "door":
            y += 0.3
        out.append((key, (x, y, z), reach, False))
    x, y, z = lv.spots["tent"]
    out.append(("pitch", (x, y - 0.3, z - 1.0), 3.2, False))
    x, z, _ = L.SEAT_N
    out.append(("seat", (x, world.ground_y(x, z) + 0.35, z), 2.6, False))
    return out


def walkable(world, around, margin=6.0):
    """Cells you can walk to from START: {(i, j)} on a STEP grid covering `around` (points) + margin."""
    pts = np.array([(p[0], p[-1]) for p in around], float)
    x0, z0 = pts.min(0) - margin
    x1, z1 = pts.max(0) + margin
    nx, nz = int((x1 - x0) / STEP) + 1, int((z1 - z0) / STEP) + 1
    free = np.zeros((nx, nz), bool)
    for i in range(nx):
        for j in range(nz):
            x, z = x0 + i * STEP, z0 + j * STEP
            _, _, hit = world.collide(x, z, RADIUS)
            free[i, j] = not hit
    sx, sz, _ = L.START
    si, sj = int(round((sx - x0) / STEP)), int(round((sz - z0) / STEP))
    seen = np.zeros_like(free)
    stack = [(si, sj)] if free[si, sj] else []
    while stack:
        i, j = stack.pop()
        if seen[i, j]:
            continue
        seen[i, j] = True
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = i + di, j + dj
            if 0 <= a < nx and 0 <= b < nz and free[a, b] and not seen[a, b]:
                stack.append((a, b))
    return seen, (x0, z0)


def audit(world):
    """[(id, problem or None, best eye distance)] for every item."""
    its = items(world)
    seen, (x0, z0) = walkable(world, [(p[0], p[2]) for _, p, _, _ in its] + [L.START[:2]])
    ii, jj = np.nonzero(seen)
    cx, cz = x0 + ii * STEP, z0 + jj * STEP
    report = []
    for key, (x, y, z), reach, objective in its:
        problem = None
        g = world.ground_y(x, z)
        if y < g - 0.02:
            problem = f"under the ground ({y:.2f} < {g:.2f})"
        if objective:
            _, _, hit = world.collide(x, z, 0.05)
            if hit:
                problem = "inside geometry (a collider covers it)"
        near = np.hypot(cx - x, cz - z) < reach + 0.5
        best = math.inf
        for px, pz in zip(cx[near], cz[near]):
            ey = world.ground_y(px, pz) + EYE
            best = min(best, math.sqrt((px - x) ** 2 + (pz - z) ** 2 + (ey - y) ** 2))
        if best > reach:
            problem = problem or f"out of reach (closest eye {best:.2f} m > {reach} m)"
        report.append((key, problem, best))
    return report
