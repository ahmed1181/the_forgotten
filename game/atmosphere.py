"""Cheap atmosphere for Episode 1 (each part can be switched off by the graphics quality setting):

    rain        thin streaks falling around you outside (one mesh, two draw calls)
    dust        motes drifting in the air in front of you, seen in lamplight or your phone light
    shafts      soft beams of moonlight (or lamplight) falling in through windows
    mist        low ground mist in the clearing and the woods
    blob        a soft round shadow under people and the cat (grounds them)

Everything is a blended, unlit object (shader modes 9-12), added to a room draw's `decals`.
"""
import math
import random

import numpy as np

from . import config as C
from . import models
from .mathutil import scale_matrix, translate

RAIN_BOX = (26.0, 14.0, 26.0)


def _obj(model, scale, material, tint):
    return {"model": np.asarray(model, np.float32), "scale": tuple(scale), "material": material,
            "tint": tint, "emissive": False, "dynamic": True}


def _rain_mesh():
    key = "fx/rain"
    if key not in models.MESHES:
        rng = random.Random(4)
        w, h, d = RAIN_BOX
        tris = []
        for _ in range(520):
            x, y, z = rng.uniform(-w / 2, w / 2), rng.uniform(0.0, h), rng.uniform(-d / 2, d / 2)
            ln = rng.uniform(0.35, 0.7)
            a, b = rng.uniform(0, math.pi), 0.006
            ox, oz = math.cos(a) * b, math.sin(a) * b
            p = [(x - ox, y, z - oz), (x + ox, y, z + oz), (x + ox + 0.04, y + ln, z + oz),
                 (x - ox + 0.04, y + ln, z - oz)]
            for i in (0, 1, 2, 0, 2, 3):
                tris.append((*p[i], 0.0, 1.0, 0.0))
        models.register_mesh(key, np.array(tris, np.float32))
    return key


def _dust_mesh():
    key = "fx/dust"
    if key not in models.MESHES:
        rng = random.Random(8)
        tris = []
        for _ in range(90):
            x, y, z = rng.uniform(-2.2, 2.2), rng.uniform(-1.2, 1.2), rng.uniform(-2.2, 2.2)
            s = rng.uniform(0.004, 0.009)
            p = [(x - s, y - s, z), (x + s, y - s, z), (x + s, y + s, z), (x - s, y + s, z),
                 (x, y - s, z - s), (x, y - s, z + s), (x, y + s, z + s), (x, y + s, z - s)]
            for q in (0, 4):
                for i in (0, 1, 2, 0, 2, 3):
                    tris.append((*p[q + i], 0.0, 1.0, 0.0))
        models.register_mesh(key, np.array(tris, np.float32))
    return key


def rain(eye, t, strength=1.0):
    """Two stacked copies of the streak box around the eye, scrolling down (endless rain)."""
    key = _rain_mesh()
    h = RAIN_BOX[1]
    fall = (t * 9.0) % h
    out = []
    base_y = eye[1] - 4.0
    for k in (0, 1):
        m = translate(float(eye[0]), base_y - fall + k * h, float(eye[2]))
        tint = (0.42 * strength, 0.46 * strength, 0.52 * strength)
        out.append(models.mesh_object(key, m, "rainfx", tint))
    return out


DUST_CELL = 4.4                                    # the dust mesh is a 4.4 x 2.4 x 4.4 m block


def dust(eye, front, t, warm=True, floor_y=None):
    """Motes hanging in the room. The block is tiled on a fixed world grid around you, so the dust stays
    where it is when you move or turn your head (it only drifts very slowly). HIGH quality only."""
    key = _dust_mesh()
    ex, ez = float(eye[0]), float(eye[2])
    y = (float(eye[1]) - 1.65 if floor_y is None else float(floor_y)) + 1.3
    y += 0.06 * math.sin(t * 0.07)
    bx, bz = math.floor(ex / DUST_CELL), math.floor(ez / DUST_CELL)
    drift_x, drift_z = 0.08 * math.sin(t * 0.05), 0.08 * math.cos(t * 0.04)
    tint = (0.5, 0.45, 0.35) if warm else (0.38, 0.42, 0.5)          # light motes, never dark specks
    out = []
    for i in (-1, 0, 1):
        for k in (-1, 0, 1):
            cx, cz = (bx + i + 0.5) * DUST_CELL, (bz + k + 0.5) * DUST_CELL
            out.append(models.mesh_object(key, translate(cx + drift_x, y, cz + drift_z), "rainfx", tint))
    return out


def shaft(window_centre, inward, width, colour, length=3.2, drop=0.75):
    """A beam falling in through a window: a box whose local +y end sits at the window."""
    n = np.asarray(inward, np.float32)
    d = n + np.array([0.0, -drop, 0.0], np.float32)
    d /= np.linalg.norm(d)
    side = np.cross(np.array([0.0, 1.0, 0.0], np.float32), n)
    side /= max(1e-6, np.linalg.norm(side))
    thick = np.cross(side, d)
    c = np.asarray(window_centre, np.float32) + d * (length / 2)
    m = np.identity(4, np.float32)
    m[:3, 0] = side * width
    m[:3, 1] = -d * length                       # local +y = back toward the window
    m[:3, 2] = thick * 0.9
    m[:3, 3] = c
    return _obj(m, (width, length, 0.9), "shaft", colour)


def window_shafts(world, room_ids, colour=(0.36, 0.42, 0.6)):
    """{room: [shaft objects]} for the windows of the given rooms (built once, they never move)."""
    out = {}
    for win in world.windows:
        if win.room not in room_ids or win.room not in world.rooms:
            continue
        r = world.rooms[win.room]
        x0, z0, x1, z1 = r.rect
        y = r.y0 + (win.sill + win.top) / 2
        pos, inward = {"N": ((win.at, y, z0), (0, 0, 1)), "S": ((win.at, y, z1), (0, 0, -1)),
                       "W": ((x0, y, win.at), (1, 0, 0)), "E": ((x1, y, win.at), (-1, 0, 0))}[win.side]
        drop = 0.9 if r.level >= 0 else 0.6
        out.setdefault(win.room, []).append(shaft(pos, inward, win.width * 0.9, colour,
                                                  length=min(3.4, (win.sill + win.top) / 2 / 0.55), drop=drop))
    return out


def mist_patches(seed=12, rect=(-14.0, -14.0, 36.0, 44.0), n=26):
    rng = random.Random(seed)
    out = []
    x0, z0, x1, z1 = rect
    for _ in range(n):
        x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
        if 0.0 < x < 28.0 and 0.0 < z < 16.5:               # not inside the house
            continue
        w = rng.uniform(5.0, 10.0)
        out.append((x, z, w, rng.uniform(0.0, math.tau)))
    return out


def mist(patches, eye, t, colour=(0.5, 0.55, 0.62)):
    out = []
    ex, ez = float(eye[0]), float(eye[2])
    for x, z, w, ph in patches:
        dx = x + 0.6 * math.sin(t * 0.05 + ph) - ex
        dz = z + 0.6 * math.cos(t * 0.04 + ph) - ez
        if dx * dx + dz * dz > 40.0 * 40.0:
            continue
        m = translate(ex + dx, 0.35, ez + dz) @ scale_matrix(w, 0.7, w)
        out.append(_obj(m, (w, 0.7, w), "mist", colour))
    return out


def blob(x, y, z, size=0.7, strength=0.8):
    m = translate(x, y + 0.015, z) @ scale_matrix(size, 0.01, size)
    return _obj(m, (size, 0.01, size), "blob", (strength, strength, strength))


def quality(settings):
    return C.QUALITY.get(settings.get("quality", "medium"), C.QUALITY["medium"])
