"""Software preview renderer (no GPU / OpenGL needed). Flat-shaded, uses each material's
average colour, so it shows GEOMETRY (walls, doors, stairs, furniture), not the real look.

    py tools/preview.py                       # a few demo views into docs/
    py tools/preview.py x y z yaw pitch level out.png
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image  # noqa: E402

from game import config as C, textures  # noqa: E402
from game.mathutil import box_model, look_at, perspective  # noqa: E402
from game.meshing import box_mesh  # noqa: E402
from game.world import World  # noqa: E402

W, H = 800, 450


def _mean_colors():
    out = {}
    for name, cfg in textures.MATERIALS.items():
        img, _ = cfg["maker"](min(cfg["size"], 64), np.random.default_rng(cfg["seed"]))
        out[name] = img[..., :3].reshape(-1, 3).mean(axis=0) / 255.0
    return out


def collect(world, room, eye, t=0.0):
    vis = world.visible_rooms(room)
    tris = []                                     # (verts(3,3), normal, colour)
    colors = _mean_colors()

    def add_mesh(verts, mat):
        c = colors[mat]
        for i in range(0, len(verts), 3):
            v = verts[i:i + 3]
            tris.append((v[:, 0:3], v[0, 3:6], c * v[0, 6:9]))

    for rid in vis:
        for mat, verts in world.meshes.get(rid, {}).items():
            if mat != "sky":
                add_mesh(verts, mat)
        for o in list(world.static_objects.get(rid, ())):
            add_mesh(box_mesh(o["position"], o["scale"], o["tint"]), o["material"])
        for o in world.static_decals.get(rid, ()):
            add_mesh(box_mesh(o["position"], o["scale"], (1.0, 0.02, 0.02)), "wall")
        for g in world.glow.get(rid, ()):
            v = box_mesh(g["pos"], g["size"], np.array(g["tint"]) * 2.5)
            for i in range(0, 36, 3):
                tris.append((v[i:i + 3, 0:3], v[i, 3:6], np.array(g["tint"]) * 2.5 + 0.2))
        for it in world.items:
            if it.room == rid and not it.taken:
                for o in it.objects:
                    add_mesh(box_mesh(o["model"][:3, 3], o["scale"], o["tint"]), "metal")
    for d in world.doors:
        if d.kind == "door" and (d.a in vis or d.b in vis):
            o = d.leaf_object()
            m = o["model"]
            v = box_mesh((0, 0, 0), (1, 1, 1), (1, 1, 1))
            pts = (m @ np.c_[v[:, 0:3], np.ones(36)].T).T[:, :3]
            nrm = (np.linalg.inv(m[:3, :3]).T @ v[:, 3:6].T).T
            for i in range(0, 36, 3):
                tris.append((pts[i:i + 3], nrm[i], colors["door"]))
    return tris


def render(world, pos, yaw, pitch, level, path):
    px, py, pz = pos
    room = world.room_at(px, pz, level)
    eye = np.array([px, py, pz], np.float32)
    yr, pr = math.radians(yaw), math.radians(pitch)
    front = np.array([math.cos(yr) * math.cos(pr), math.sin(pr), math.sin(yr) * math.cos(pr)], np.float32)
    view = look_at(eye, eye + front, np.array([0, 1, 0], np.float32))
    proj = perspective(75, W / H, 0.1, 200)
    mvp = proj @ view
    img = np.zeros((H, W, 3), np.float32)
    img[:] = (0.015, 0.02, 0.035)
    zbuf = np.full((H, W), np.inf, np.float32)
    ys, xs = np.mgrid[0:H, 0:W]
    near = 0.1

    for verts, n, col in collect(world, room, eye):
        v4 = np.c_[verts, np.ones(3)] @ mvp.T
        poly = [v for v in v4]
        clipped = []                              # clip against near plane (w > near)
        for i in range(len(poly)):
            a, b = poly[i], poly[(i + 1) % len(poly)]
            ain, bin_ = a[3] > near, b[3] > near
            if ain:
                clipped.append(a)
            if ain != bin_:
                t = (near - a[3]) / (b[3] - a[3])
                clipped.append(a + (b - a) * t)
        if len(clipped) < 3:
            continue
        c = np.array(clipped)
        sx = (c[:, 0] / c[:, 3] * 0.5 + 0.5) * W
        sy = (1 - (c[:, 1] / c[:, 3] * 0.5 + 0.5)) * H
        sz = c[:, 3]
        centre = verts.mean(axis=0)
        dist = float(np.linalg.norm(centre - eye))
        nn = np.asarray(n, float)
        shade = 0.25 + 0.75 * max(0.0, float(np.dot(nn, -(front))) * 0.5 + 0.5) / 1.0
        light = shade * min(1.0, 2.6 / (1.0 + 0.10 * dist + 0.02 * dist * dist)) * 1.0
        colour = np.clip(np.asarray(col) * 3.2 * light + 0.01, 0, 1)
        for k in range(1, len(c) - 1):            # fan triangulation
            tx = np.array([sx[0], sx[k], sx[k + 1]]); ty = np.array([sy[0], sy[k], sy[k + 1]])
            tz = np.array([sz[0], sz[k], sz[k + 1]])
            x0, x1 = int(max(0, math.floor(tx.min()))), int(min(W - 1, math.ceil(tx.max())))
            y0, y1 = int(max(0, math.floor(ty.min()))), int(min(H - 1, math.ceil(ty.max())))
            if x1 < x0 or y1 < y0:
                continue
            gx, gy = xs[y0:y1 + 1, x0:x1 + 1] + 0.5, ys[y0:y1 + 1, x0:x1 + 1] + 0.5
            den = (ty[1] - ty[2]) * (tx[0] - tx[2]) + (tx[2] - tx[1]) * (ty[0] - ty[2])
            if abs(den) < 1e-9:
                continue
            l1 = ((ty[1] - ty[2]) * (gx - tx[2]) + (tx[2] - tx[1]) * (gy - ty[2])) / den
            l2 = ((ty[2] - ty[0]) * (gx - tx[2]) + (tx[0] - tx[2]) * (gy - ty[2])) / den
            l3 = 1 - l1 - l2
            inside = (l1 >= 0) & (l2 >= 0) & (l3 >= 0)
            if not inside.any():
                continue
            z = l1 * tz[0] + l2 * tz[1] + l3 * tz[2]
            sub = zbuf[y0:y1 + 1, x0:x1 + 1]
            win = inside & (z < sub)
            sub[win] = z[win]
            img[y0:y1 + 1, x0:x1 + 1][win] = colour
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(path)


VIEWS = [
    ("preview_entrance.png", (10.0, 1.65, 14.5), -90, -3, 0),
    ("preview_mainhall_stairs.png", (11.5, 1.65, 9.5), 200, -8, 0),
    ("preview_front_of_house.png", (10.0, 1.7, 26.0), -80, 8, 0),
    ("preview_garage.png", (21.0, 1.65, 10.2), 20, -6, 0),
    ("preview_attic.png", (12.4, 7.65, 13.8), -115, -6, 2),
    ("preview_dining.png", (13.8, 1.65, 14.8), -35, -8, 0),
]

if __name__ == "__main__":
    world = World()
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs")
    if len(sys.argv) == 8:
        x, y, z, yaw, pitch, lvl = (float(a) for a in sys.argv[1:7])
        render(world, (x, y, z), yaw, pitch, int(lvl), sys.argv[7])
    else:
        for name, pos, yaw, pitch, lvl in VIEWS:
            render(world, pos, yaw, pitch, lvl, os.path.join(out, name))
            print("wrote", name)
