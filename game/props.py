"""Real furniture and props: Poly Haven glTF models (CC0) in assets/models/props/<asset>/<asset>.gltf.

`prop(asset, ...)` returns a furniture Piece whose meshes are the model's triangles with texture
coordinates, each textured by the model's own photo texture (material "model:<asset>/<n>").
The collision footprint is the model's bounding box. Without the file the piece falls back to a
plain box of a sensible size, so the game always runs.
"""
import math
import os

import numpy as np

from . import gltf, textures
from .furniture import Piece, _b

PROP_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models", "props")
_cache = {}

# fallback box sizes (w, h, d) when a model file is missing
FALLBACK = {"default": (0.5, 0.5, 0.5)}


MAX_TRIS = 6000                      # heavier models are simplified to about this many triangles


def simplify(tris, target):
    """Vertex-clustering simplification of (N, 8) triangle corners [pos normal uv] to about `target`
    triangles. Corners are snapped to a grid (position + texture coordinate, so texture seams stay
    apart); triangles that collapse are dropped. Coarse, but invisible at the game's pixel size."""
    n_tris = len(tris) // 3
    if n_tris <= target:
        return tris
    pos, uv = tris[:, :3].astype(np.float64), tris[:, 6:8].astype(np.float64)
    ext = max(float(np.max(pos.max(0) - pos.min(0))), 1e-6)
    pos = pos - pos.min(0)
    uv = uv - uv.min(0)

    def cluster(cell):
        q = np.floor(pos / cell).astype(np.int64) & 0x3FF               # 10 bits per axis
        quv = np.floor(uv / (cell / ext * 4.0)).astype(np.int64) & 0x3FFF   # 14 bits per uv axis
        key = (q[:, 0] << 50) | (q[:, 1] << 40) | (q[:, 2] << 30) | (quv[:, 0] << 14) | quv[:, 1]
        _, inv = np.unique(key, return_inverse=True)
        cid = inv.reshape(-1, 3)
        keep = (cid[:, 0] != cid[:, 1]) & (cid[:, 1] != cid[:, 2]) & (cid[:, 0] != cid[:, 2])
        return inv, cid, keep

    lo, hi = ext / 1000.0, ext / 4.0                  # binary search on the grid size
    found = None
    for _ in range(9):
        mid = (lo * hi) ** 0.5
        inv, cid, keep = cluster(mid)
        if keep.sum() <= target:
            found, hi = (inv, cid, keep), mid
        else:
            lo = mid
    if found is None:
        found = cluster(hi)
    inv, cid, keep = found
    n = int(inv.max()) + 1
    cnt = np.bincount(inv, minlength=n)[:, None]
    rep = np.zeros((n, 8), np.float64)
    for c in range(8):
        rep[:, c] = np.bincount(inv, weights=tris[:, c], minlength=n)
    rep /= np.maximum(cnt, 1)
    nrm = rep[:, 3:6]
    rep[:, 3:6] = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    return rep[cid[keep].reshape(-1)].astype(np.float32)


def path_of(asset):
    """Poly Haven: props/<asset>/<asset>.gltf. Kenney Food Kit ("kenney:<name>"): props/kenney_food/<name>.glb
    (the models share one colour atlas, kenney_food/Textures/colormap.png)."""
    if asset.startswith("kenney:"):
        return os.path.join(PROP_DIR, "kenney_food", asset[7:] + ".glb")
    return os.path.join(PROP_DIR, asset, asset + ".gltf")


def available(asset):
    return not os.environ.get("FORGOTTEN_NO_MODELS") and os.path.exists(path_of(asset))


def _cache_file(asset, only):
    """Where the ready-made (simplified, centred) triangles of a heavy model are kept; a new model file = a new name."""
    import hashlib
    base = path_of(asset)
    stamp = [asset, str(only), str(MAX_TRIS)]
    for f in (base, base[:-5] + ".bin"):
        if os.path.exists(f):
            st = os.stat(f)
            stamp.append(f"{st.st_size} {st.st_mtime_ns}")
    name = hashlib.md5("|".join(stamp).encode()).hexdigest()
    return os.path.join(os.path.dirname(os.path.dirname(PROP_DIR)), "_cache", "props", name + ".npz")


def _saved(asset, only):
    if not available(asset):
        return None
    try:
        f = _cache_file(asset, only)
        if not os.path.exists(f):
            return None
        out = []
        with np.load(f, allow_pickle=False) as d:
            for i, tex in enumerate(d["tex"]):
                mat = f"model:{asset.replace(':', '_')}/{i}"
                textures.register_model_material(mat, os.path.join(PROP_DIR, str(tex)) if str(tex) else None)
                out.append((mat, tuple(float(c) for c in d[f"c{i}"]), d[f"t{i}"]))
        return out
    except Exception:                                     # a damaged file: build it again
        return None


def _save(asset, only, texs, out):
    try:
        f = _cache_file(asset, only)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        rel = [os.path.relpath(t, PROP_DIR) if t else "" for t in texs]
        data = {"tex": np.array(rel)}
        for i, (_, colour, tris) in enumerate(out):
            data[f"c{i}"], data[f"t{i}"] = np.array(colour), tris
        tmp = f + f".{os.getpid()}.tmp.npz"
        np.savez(tmp, **data)
        os.replace(tmp, f)
    except Exception:                                     # a read-only folder: no cache, still works
        pass


def load(asset, only=None):
    """[(material, colour, (N, 8) triangles)] in metres, origin at the bottom centre of the bounding
    box. only: node names to keep from a file that holds a set (see gltf.load_static)."""
    if isinstance(only, str):
        only = (only,)
    key = (asset, tuple(only) if only else None)
    if key in _cache:
        return _cache[key]
    out = None
    saved = _saved(asset, only)
    if saved is not None:
        _cache[key] = saved
        return saved
    if available(asset):
        try:
            groups = gltf.load_static(path_of(asset), only)
            total = sum(len(g[3]) // 3 for g in groups)
            allv = np.concatenate([g[3][:, :3] for g in groups])
            size = float(np.max(allv.max(0) - allv.min(0)))
            budget = int(min(MAX_TRIS, max(500, size * 4500)))          # small things need fewer
            if total > budget:                            # share the budget between the materials
                groups = [(tx, c, nm, simplify(t, max(120, int(budget * (len(t) // 3) / total))))
                          for tx, c, nm, t in groups]
            allv = np.concatenate([g[3][:, :3] for g in groups])
            lo, hi = allv.min(0), allv.max(0)
            centre = np.array([(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2], np.float32)
            out = []
            for i, (tex, colour, name, tris) in enumerate(groups):
                mat = f"model:{asset.replace(':', '_')}/{i}"
                textures.register_model_material(mat, tex)
                t = tris.copy()
                t[:, :3] -= centre
                if tex is None:                           # untextured part: plain colour via the tint
                    t[:, 6:8] = 0.5
                out.append((mat, tuple(float(c) for c in colour), t))
            _save(asset, only, [g[0] for g in groups], out)
        except Exception as exc:                          # broken file: box fallback
            print(f"[props] could not load {asset}: {exc}")
            out = None
    _cache[key] = out
    return out


def size_of(asset, scale=1.0, only=None):
    parts = load(asset, only)
    if not parts:
        return None
    allv = np.concatenate([t[:, :3] for _, _, t in parts]) * scale
    return allv.max(0) - allv.min(0)


def _turn(tris, yaw):
    """Rotate (N, 8) triangles about +y by yaw radians, the same way as the layout's quarter turns
    (90 degrees = one turn: +z becomes -x)."""
    if not yaw:
        return tris
    c, s = math.cos(yaw), math.sin(yaw)
    out = tris.copy()
    for a in (0, 3):
        x, z = tris[:, a].copy(), tris[:, a + 2].copy()
        out[:, a] = c * x - s * z
        out[:, a + 2] = s * x + c * z
    return out


def prop(asset, scale=1.0, yaw=0.0, solid=True, tint=(1.0, 1.0, 1.0), height=None, hide=None, lights=None,
         glow=None, foot=None, fallback=None, pad=0.0, only=None):
    """A Piece built from a Poly Haven model.
    scale: uniform size factor (height= overrides it: scale so the model is that tall).
    yaw: extra turn in degrees (on top of the layout's quarter turns). foot: override the collision
    footprint (w, d). hide/lights/glow: as for any furniture Piece. only: pick objects from a set."""
    parts = load(asset, only)
    lights = list(lights or [])
    glow = list(glow or [])
    if not parts:
        w, h, d = fallback or FALLBACK["default"]
        return Piece([_b((0, h / 2, 0), (w, h, d), "wood", (0.6, 0.5, 0.45))], (w, d), h, solid=solid,
                     hide=hide, lights=lights, glow=glow)
    if height is not None:
        sz = size_of(asset, only=only)
        scale = height / max(float(sz[1]), 1e-6)
    meshes = []
    yr = math.radians(yaw)
    for mat, colour, tris in parts:
        t = tris.copy()
        t[:, :3] *= scale
        t = _turn(t, yr)
        col = tuple(c * k for c, k in zip(colour, tint))
        meshes.append((mat, col, t))
    allv = np.concatenate([m[2][:, :3] for m in meshes])
    lo, hi = allv.min(0), allv.max(0)
    w, d = (foot if foot else (hi[0] - lo[0] + pad, hi[2] - lo[2] + pad))
    # keep the footprint centred on the origin (models can be off-centre after a turn)
    cx, cz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
    for _, _, t in meshes:
        t[:, 0] -= cx
        t[:, 2] -= cz
    return Piece([], (float(w), float(d)), float(hi[1] - lo[1]), solid=solid, meshes=meshes, hide=hide,
                 lights=lights, glow=glow)
