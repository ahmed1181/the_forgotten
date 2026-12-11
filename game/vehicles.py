"""Vehicle models: the player's car, the truck on the forest road and an old wreck.

The models come from GGBotNet's "PSX Style Cars" (CC0). Each carries its own painted texture
(material mode 5: the shader reads the model's UV coordinates). Each is turned and stretched to a real size
(the player's car to exactly its collision box), stood on the ground, centred, and turned so its front points to +z - the same frame as
furniture.car_boxes(), so the box car and the model car can stand in for each other.

If a model file is missing (or FORGOTTEN_NO_MODELS=1) every function returns None and the game
draws the old box car instead.
"""
import os

import numpy as np

from . import models

# name -> (file, material, (width, height, length) in metres, turn in degrees about +y that brings the
#          file's front to +z: 0 = already +z, 180 = front is -z, 90 = front is -x)
VEHICLES = {
    "car":   ("car.obj",   "car_paint",   (1.80, 1.44, 4.30), 0),
    "truck": ("truck.obj", "truck_paint", (2.40, 3.05, 6.60), 0),
    "wreck": ("wreck.obj", "wreck_paint", (1.80, 1.30, 4.40), 0),
}
_fit = {}


def fitted(name, directory=None):
    """(N, 8) triangles [pos, normal, uv] in metres, front +z, wheels on y=0 - or None."""
    spec = VEHICLES.get(name)
    if spec is None or os.environ.get("FORGOTTEN_NO_MODELS"):
        return None
    path = os.path.join(directory or models.MODEL_DIR, spec[0])
    if not os.path.exists(path):
        return None
    key = (path, os.path.getmtime(path))
    if key not in _fit:
        try:
            parts = models.load_obj(path, uv=True)
            tris = np.concatenate(list(parts.values())).copy()
        except Exception as exc:                       # broken file: box car instead
            print(f"[vehicles] could not load {spec[0]}: {exc}")
            _fit[key] = None
            return None
        a = np.radians(float(spec[3]))                 # turn first (a rotation keeps the winding) ...
        c, sn = np.float32(np.cos(a)), np.float32(np.sin(a))
        for i in (0, 3):
            x, z = tris[:, i].copy(), tris[:, i + 2].copy()
            tris[:, i], tris[:, i + 2] = c * x + sn * z, -sn * x + c * z
        lo, hi = tris[:, :3].min(0), tris[:, :3].max(0)    # ... then stretch to the exact size
        s = np.asarray(spec[2], np.float32) / np.maximum(hi - lo, 1e-6)
        centre = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2], np.float32)
        tris[:, :3] = (tris[:, :3] - centre) * s
        n = tris[:, 3:6] / s                           # normals: inverse-transpose of the stretch
        tris[:, 3:6] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        _fit[key] = np.ascontiguousarray(tris, np.float32)
    return _fit[key]


def size(name):
    """(width, height, length) of a fitted vehicle, or None."""
    t = fitted(name)
    if t is None:
        return None
    ext = t[:, :3].max(0) - t[:, :3].min(0)
    return float(ext[0]), float(ext[1]), float(ext[2])


def hood_mask(tris):
    """Triangles of the closed bonnet (top of the nose, ahead of the windscreen), to hide when the
    hood is propped open. Centroid test in the fitted frame (front +z)."""
    c = tris[:, :3].reshape(-1, 3, 3).mean(axis=1)
    n = tris[:, 3:6].reshape(-1, 3, 3).mean(axis=1)
    return (c[:, 2] > 0.95) & (c[:, 1] > 0.72) & (np.abs(c[:, 0]) < 0.72) & (n[:, 1] > 0.6)


def mesh_key(name, hood_open=False):
    """Registered mesh key (models.MESHES) for drawing the vehicle as a moving object, or None."""
    tris = fitted(name)
    if tris is None:
        return None
    key = f"vehicle/{name}" + ("/hood_open" if hood_open else "")
    if key not in models.MESHES:
        if hood_open:
            keep = ~hood_mask(tris)
            tris = tris.reshape(-1, 3, 8)[keep].reshape(-1, 8)
        models.register_mesh(key, tris)
    return key


def inner_mesh_key(name="car"):
    """The body seen from INSIDE: the painted panels (not the windows) turned inside out, a little
    smaller, so the driver's seat shows doors, pillars and roof around real window openings. The model
    alone is invisible from inside (back faces are culled). Windows are told apart by the texture
    colour under each triangle: body paint is clearly red. None without the model or its texture."""
    tris = fitted(name)
    key = f"vehicle/{name}/inner"
    if tris is None:
        return None
    if key in models.MESHES:
        return key
    try:
        from PIL import Image
        from .textures import TEXTURE_DIR
        img = np.asarray(Image.open(os.path.join(TEXTURE_DIR, VEHICLES[name][1] + ".png")).convert("RGB"),
                         np.float32) / 255.0
    except Exception:
        return None
    t = tris.reshape(-1, 3, 8)
    h, w, _ = img.shape
    uv = t[:, :, 6:8].mean(axis=1) % 1.0
    px = img[((1.0 - uv[:, 1]) * (h - 1)).astype(int), (uv[:, 0] * (w - 1)).astype(int)]
    paint = (px[:, 0] > px[:, 1] * 1.35) & (px[:, 0] > 0.15)
    inner = t[paint][:, ::-1].copy()                    # reversed winding: faces point inwards
    inner[:, :, 3:6] *= -1.0
    inner[:, :, 0] *= 0.985
    inner[:, :, 1] *= 0.992
    inner[:, :, 2] *= 0.992
    models.register_mesh(key, np.ascontiguousarray(inner.reshape(-1, 8)))
    return key


def box_objects(base, boxes, **extra):
    """furniture-style boxes (dicts with c, s, m, t, glow) -> moving-object dicts under matrix `base`."""
    from .mathutil import scale_matrix, translate
    out = []
    for b in boxes:
        m = base @ translate(*b["c"]) @ scale_matrix(*b["s"])
        obj = {"model": m.astype(np.float32), "scale": np.array(b["s"], np.float32), "material": b["m"],
               "tint": b["t"], "emissive": b.get("glow", False), "dynamic": True}
        obj.update(extra)
        out.append(obj)
    return out


def car_objects(base, hood_open=False, lights=False, battery=True):
    """The player's car under 4x4 matrix `base`: the painted model for the outside, plus boxes for
    what the model does not have - seats, dashboard, steering wheel, pillars and roof lining seen
    from the driver's seat, the propped-up hood, the engine bay, glowing headlights. Without the
    model file it is the old all-box car."""
    from .furniture import car_boxes
    key = mesh_key("car", hood_open)
    out = box_objects(base, car_boxes(hood_open, lights, battery, shell=key is None))
    if key is not None:
        out.append(models.mesh_object(key, base, "car_paint", (1.0, 1.0, 1.0)))
        inner = inner_mesh_key("car")
        if inner is not None:
            out.append(models.mesh_object(inner, base, "car_paint", (0.30, 0.26, 0.26)))
    return out


def objects(name, base, tint=(1.0, 1.0, 1.0), hood_open=False, **extra):
    """Moving-object dicts that draw the vehicle with 4x4 matrix `base` (its ground centre), or None."""
    key = mesh_key(name, hood_open)
    if key is None:
        return None
    return [models.mesh_object(key, base, VEHICLES[name][1], tint, **extra)]


def static_tris(name, rot_y, offset, tint=(1.0, 1.0, 1.0)):
    """The vehicle as world-space triangles (N, 8) for a scene that never moves it, or None."""
    tris = fitted(name)
    if tris is None:
        return None
    c, s = np.cos(rot_y), np.sin(rot_y)
    out = tris.copy()
    x, z = tris[:, 0], tris[:, 2]
    out[:, 0], out[:, 2] = c * x + s * z + offset[0], -s * x + c * z + offset[2]
    out[:, 1] = tris[:, 1] + offset[1]
    nx, nz = tris[:, 3], tris[:, 5]
    out[:, 3], out[:, 5] = c * nx + s * nz, -s * nx + c * nz
    return out
