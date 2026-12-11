"""Plates, bowls, mugs and what is on them: small turned (lathed) models for Episode 1's meals."""
import math

import numpy as np

from . import models, textures
from .mathutil import rot_y, scale_matrix, translate

GLAZE = "glaze"                        # plain white glossy; the object's tint colours it


def lathe(profile, n=28):
    """(N, 8) triangles [pos normal uv] of a profile [(radius, y), ...] turned about +y. Give the profile
    from the bottom outside up and over the rim to the inside, so the normals point out."""
    prof = np.array(profile, float)
    out = []
    ang = [2 * math.pi * k / n for k in range(n + 1)]
    for (r0, y0), (r1, y1) in zip(prof[:-1], prof[1:]):
        dr, dy = r1 - r0, y1 - y0
        ln = math.hypot(dr, dy) or 1.0
        nr, ny = dy / ln, -dr / ln
        for k in range(n):
            a, b = ang[k], ang[k + 1]

            def v(r, y, t):
                return (r * math.cos(t), y, r * math.sin(t), nr * math.cos(t), ny, nr * math.sin(t),
                        t / (2 * math.pi), y)
            p00, p01, p10, p11 = v(r0, y0, a), v(r0, y0, b), v(r1, y1, a), v(r1, y1, b)
            out += [p00, p10, p11, p00, p11, p01]
    return np.array(out, np.float32)


PLATE = [(0.0, 0.0), (0.075, 0.0), (0.085, 0.006), (0.13, 0.022), (0.134, 0.025), (0.13, 0.027),
         (0.09, 0.013), (0.0, 0.011)]
BOWL = [(0.0, 0.0), (0.045, 0.0), (0.045, 0.008), (0.065, 0.02), (0.082, 0.045), (0.086, 0.068), (0.083, 0.07),
        (0.077, 0.045), (0.06, 0.022), (0.0, 0.012)]
SOUP = [(0.074, 0.0), (0.0, 0.001)]
HEAP = [(0.05, 0.0), (0.047, 0.01), (0.036, 0.021), (0.02, 0.028), (0.0, 0.03)]
PEA = [(0.0, 0.0), (0.005, 0.001), (0.0075, 0.005), (0.005, 0.009), (0.0, 0.01)]
_ready = False


def _setup():
    global _ready
    if _ready:
        return
    _ready = True
    textures.register_model_material(GLAZE, None, spec=0.45, shine=48.0)
    for name, prof, n in (("plate", PLATE, 36), ("bowl", BOWL, 36), ("soup", SOUP, 28), ("heap", HEAP, 14),
                          ("pea", PEA, 8)):
        models.register_mesh("ware/" + name, lathe(prof, n))


def _obj(m, mesh, tint):
    return models.mesh_object("ware/" + mesh, m, GLAZE, tint)


def _fork(m):
    steel = (0.62, 0.63, 0.66)
    out = []
    for c, s in [((0, 0.004, 0.03), (0.007, 0.003, 0.12)), ((0, 0.004, -0.045), (0.022, 0.003, 0.03))] + \
                [((x, 0.005, -0.08), (0.003, 0.002, 0.045)) for x in (-0.009, -0.003, 0.003, 0.009)]:
        out.append({"model": (m @ translate(*c) @ scale_matrix(*s)).astype(np.float32), "scale": tuple(s),
                    "material": "metal", "tint": steel, "emissive": False, "dynamic": True})
    return out


def meal(kind, x, y, z, yaw=0.0, left=1.0):
    """Objects of a meal on a table at (x, y, z): kind "dinner" (plate) or "soup" (bowl). left: 1 = full,
    0 = eaten up."""
    _setup()
    base = translate(x, y, z) @ rot_y(yaw)
    out = _fork(base @ translate(0.17, 0.0, 0.0))
    if kind == "soup":
        out.append(_obj(base, "bowl", (0.8, 0.86, 0.92)))
        if left > 0.05:
            out.append(_obj(base @ translate(0, 0.018 + 0.036 * left, 0) @ scale_matrix(0.75 + 0.25 * left, 1, 0.75 + 0.25 * left),
                            "soup", (0.75, 0.2, 0.06)))
        return out
    out.append(_obj(base, "plate", (0.92, 0.91, 0.88)))
    if left > 0.05:
        k = 0.45 + 0.55 * left
        out.append(_obj(base @ translate(-0.035, 0.012, 0.02) @ scale_matrix(k, k, k), "heap", (0.85, 0.62, 0.2)))
        out.append(_obj(base @ translate(0.045, 0.012, 0.03) @ scale_matrix(0.75 * k, 0.8 * k, 0.75 * k), "heap",
                        (0.82, 0.76, 0.6)))
        if left > 0.35:                                        # a slab of meat loaf
            out.append(_obj(base @ translate(0.02, 0.012, -0.045) @ scale_matrix(1.0, 0.75, 0.62), "heap",
                            (0.3, 0.14, 0.08)))
        for i in range(int(16 * left)):
            a = i * 2.4
            r = 0.006 * math.sqrt(i) * 1.5
            out.append(_obj(base @ translate(-0.05 + r * math.cos(a), 0.012 + 0.006 * (i % 3 == 0), -0.04 + r * math.sin(a)),
                            "pea", (0.25, 0.5, 0.13)))
    return out
