"""Small Wavefront .obj loader for props in assets/models/.

Only geometry is read (positions, normals, objects/groups); .mtl files and UVs are ignored because
the game textures everything with its own materials (see shaders: world-projected mapping). Each
object in the file can be given a game material and tint in MODELS below.

A model that is missing or broken simply returns None, and the furniture falls back to its
box-built version - the game never needs these files to run.
"""
import os

import numpy as np

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models")

def _pistol_grip(c):
    """Pistol triangles below the slide and toward the back are the grip (file units)."""
    return (c[:, 1] < 0.028) & (c[:, 2] > 0.035)


# name -> how to fit the file into the game
#   scale: file units -> metres;  offset: added after scaling;  default: (material, tint);
#   parts: {obj object name: (material, tint)};  regions: [(test(centroids) -> bool mask, material, tint)]
MODELS = {
    "lantern": dict(
        file="lantern.obj", scale=0.05,
        default=("metal", (0.42, 0.40, 0.36)),
        parts={"Cylinder_Cylinder.001": ("glow", (1.0, 0.62, 0.26))},     # the glass globe
    ),
    "pistol": dict(                                    # muzzle toward -z, slide on top, already in metres
        file="pistol.obj", scale=0.9, offset=(0.0, -0.05, -0.01),
        default=("metal", (0.16, 0.16, 0.18)),
        regions=[(_pistol_grip, "metal", (0.26, 0.19, 0.13))],
    ),
}

_cache = {}
_mesh_cache = {}
MESHES = {}           # key -> (N, 6) local triangles for moving objects (the renderer uploads them once)
SKINNED = {}          # key -> (N, 17) skinned vertices: pos, normal, tint, 4 joints, 4 weights (characters.py)


def register_mesh(key, tris):
    """Make local-space triangles drawable as a moving object: put {"mesh": key} in the object dict."""
    MESHES[key] = np.ascontiguousarray(tris, np.float32)
    return key


def parse_obj(text, uv=False):
    """Return {part: (N, 6) float32 triangles [x y z nx ny nz]} (faces fan-triangulated), or with
    uv=True (N, 8) [x y z nx ny nz u v] (texture coordinates; 0 where the file has none).
    A part is "object" or, when the file names materials (usemtl), "object|material"."""
    verts, norms, texs = [], [], []
    parts, obj, mtl = {}, "default", None
    cur = obj
    for line in text.splitlines():
        p = line.split()
        if not p or p[0].startswith("#"):
            continue
        tag = p[0]
        if tag == "v":
            verts.append([float(x) for x in p[1:4]])
        elif tag == "vn":
            norms.append([float(x) for x in p[1:4]])
        elif tag == "vt":
            texs.append([float(x) for x in (p[1:3] + ["0"])[:2]])
        elif tag in ("o", "g", "usemtl"):
            if tag == "usemtl":
                mtl = " ".join(p[1:]) or None
            else:
                obj = " ".join(p[1:]) or "default"
            cur = obj if mtl is None else f"{obj}|{mtl}"
        elif tag == "f":
            corners = []
            for c in p[1:]:
                bits = c.split("/")
                vi = int(bits[0])
                vi = vi - 1 if vi > 0 else len(verts) + vi
                ni = ti = None
                if len(bits) >= 3 and bits[2]:
                    ni = int(bits[2])
                    ni = ni - 1 if ni > 0 else len(norms) + ni
                if len(bits) >= 2 and bits[1]:
                    ti = int(bits[1])
                    ti = ti - 1 if ti > 0 else len(texs) + ti
                corners.append((vi, ni, ti))
            for k in range(1, len(corners) - 1):
                parts.setdefault(cur, []).append((corners[0], corners[k], corners[k + 1]))
    V = np.asarray(verts, np.float32).reshape(-1, 3)
    N = np.asarray(norms, np.float32).reshape(-1, 3)
    UV = np.asarray(texs, np.float32).reshape(-1, 2)
    out = {}
    for name, tris in parts.items():
        idx = np.array([[c[0] for c in t] for t in tris], np.int64)            # (T, 3)
        pos = V[idx]                                                            # (T, 3, 3)
        face = np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0])
        face /= np.maximum(np.linalg.norm(face, axis=1, keepdims=True), 1e-9)
        nrm = np.repeat(face[:, None, :], 3, axis=1)
        if len(N):
            nidx = np.array([[(-1 if c[1] is None else c[1]) for c in t] for t in tris], np.int64)
            has = nidx >= 0
            nrm[has] = N[nidx[has]]
        cols = [pos, nrm]
        if uv:
            tc = np.zeros((len(tris), 3, 2), np.float32)
            if len(UV):
                tidx = np.array([[(-1 if c[2] is None else c[2]) for c in t] for t in tris], np.int64)
                has = tidx >= 0
                tc[has] = UV[tidx[has]]
            cols.append(tc)
        arr = np.concatenate(cols, axis=2).reshape(-1, 8 if uv else 6)
        out[name] = np.ascontiguousarray(arr, np.float32)
    return out


def _look(table, part, default):
    """Find a part's (material, tint): by full "object|material" name, then object, then material."""
    obj, _, mtl = part.partition("|")
    for key in (part, obj, mtl):
        if key and key in table:
            return table[key]
    return default


def load_obj(path, uv=False):
    key = (path, os.path.getmtime(path), uv)
    if key not in _cache:
        with open(path, encoding="utf-8", errors="replace") as f:
            _cache[key] = parse_obj(f.read(), uv)
    return _cache[key]


def model_meshes(name, directory=None):
    """[(material, tint, (N, 6) local-space triangles in metres)] for a model, or None if unavailable."""
    spec = MODELS.get(name)
    if spec is None or os.environ.get("FORGOTTEN_NO_MODELS"):
        return None
    path = os.path.join(directory or MODEL_DIR, spec["file"])
    if not os.path.exists(path):
        return None
    ckey = (name, path, os.path.getmtime(path))
    if ckey in _mesh_cache:
        return _mesh_cache[ckey]
    try:
        parts = load_obj(path)
    except Exception as exc:                       # broken file: use the box version instead
        print(f"[models] could not load {spec['file']}: {exc}")
        _mesh_cache[ckey] = None
        return None
    groups = {}
    for obj, tris in parts.items():
        mat, tint = _look(spec.get("parts", {}), obj, spec["default"])
        left = np.ones(len(tris) // 3, bool)
        cent = tris[:, :3].reshape(-1, 3, 3).mean(axis=1)
        for test, rmat, rtint in spec.get("regions", ()):
            hit = left & test(cent)
            if hit.any():
                groups.setdefault((rmat, tuple(rtint)), []).append(tris.reshape(-1, 3, 6)[hit].reshape(-1, 6))
                left &= ~hit
        if left.any():
            groups.setdefault((mat, tuple(tint)), []).append(tris.reshape(-1, 3, 6)[left].reshape(-1, 6))
    out = []
    for (mat, tint), arrs in groups.items():
        a = np.concatenate(arrs).copy()
        a[:, :3] = a[:, :3] * spec["scale"] + np.asarray(spec.get("offset", (0, 0, 0)), np.float32)
        out.append((mat, tint, a))
    _mesh_cache[ckey] = out
    return out


FURNITURE_DIR = os.path.join(MODEL_DIR, "furniture")
_fit_cache = {}


def furniture_model(name, size, looks, turn=True, directory=None):
    """A furniture model stretched to exactly fill a box of `size` (width x, height y, depth z) that
    stands on the floor centred on the origin - the same box the game's collision uses.
    looks: {obj material name: (game material, tint)} ('*' = anything else). turn: spin it 180 degrees
    (Kenney models face -z; the game's furniture faces +z). Returns [(material, tint, (N, 6))] or None."""
    if os.environ.get("FORGOTTEN_NO_MODELS"):
        return None
    path = os.path.join(directory or FURNITURE_DIR, name + ".obj")
    if not os.path.exists(path):
        return None
    key = (path, os.path.getmtime(path), tuple(size), tuple(sorted(looks.items())), turn)
    if key in _fit_cache:
        return _fit_cache[key]
    try:
        parts = load_obj(path)
    except Exception as exc:
        print(f"[models] could not load {name}.obj: {exc}")
        _fit_cache[key] = None
        return None
    allv = np.concatenate([t[:, :3] for t in parts.values()])
    lo, hi = allv.min(0), allv.max(0)
    s = np.asarray(size, np.float32) / np.maximum(hi - lo, 1e-6)
    centre = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2], np.float32)
    flip = np.array([-1.0, 1.0, -1.0], np.float32) if turn else np.ones(3, np.float32)
    groups = {}
    for part, tris in parts.items():
        mat, tint = _look(looks, part, looks.get("*", ("wood", (1.0, 1.0, 1.0))))
        a = tris.copy()
        a[:, :3] = (a[:, :3] - centre) * s * flip
        n = a[:, 3:] / s * flip                              # normals: inverse-transpose of the stretch
        a[:, 3:] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        groups.setdefault((mat, tuple(tint)), []).append(a)
    out = [(m, t, np.concatenate(v)) for (m, t), v in groups.items()]
    _fit_cache[key] = out
    return out


def mesh_pieces(name):
    """[(mesh key, material, tint)] for drawing a model as moving objects, or None if unavailable."""
    meshes = model_meshes(name)
    if not meshes:
        return None
    return [(register_mesh(f"{name}/{i}", tris) if f"{name}/{i}" not in MESHES else f"{name}/{i}", mat, tint)
            for i, (mat, tint, tris) in enumerate(meshes)]


def mesh_object(key, model, material, tint, emissive=False, **extra):
    """A moving-object dict (like a box object) that draws registered mesh `key` with matrix `model`."""
    obj = {"mesh": key, "model": np.asarray(model, np.float32), "scale": np.ones(3, np.float32),
           "material": material, "tint": tint, "emissive": emissive, "dynamic": True}
    obj.update(extra)
    return obj


def place(tris, rot, offset, tint):
    """Local (N, 6) triangles -> world (N, 9) vertices: turn by rot*90 degrees about Y (same rule
    as furniture boxes), move by `offset`, add the tint columns. (N, 8) triangles with texture
    coordinates give (N, 11) vertices [pos normal tint u v]."""
    x, z = tris[:, 0], tris[:, 2]
    nx, nz = tris[:, 3], tris[:, 5]
    r = rot % 4
    if r == 0:
        rx, rz, rnx, rnz = x, z, nx, nz
    elif r == 1:
        rx, rz, rnx, rnz = -z, x, -nz, nx
    elif r == 2:
        rx, rz, rnx, rnz = -x, -z, -nx, -nz
    else:
        rx, rz, rnx, rnz = z, -x, nz, -nx
    out = np.empty((len(tris), 11 if tris.shape[1] >= 8 else 9), np.float32)
    out[:, 0] = rx + offset[0]
    out[:, 1] = tris[:, 1] + offset[1]
    out[:, 2] = rz + offset[2]
    out[:, 3], out[:, 4], out[:, 5] = rnx, tris[:, 4], rnz
    out[:, 6:9] = tint
    if tris.shape[1] >= 8:
        out[:, 9:11] = tris[:, 6:8]
    return out
