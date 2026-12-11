"""People built from one human model (assets/models/person.obj, "Low Poly Dude", CC0).

The model is cut into rigid limbs (head, torso, upper/lower legs, arms) by where each triangle
sits, and every limb turns about a joint (hip, knee, shoulder, neck, waist). That is enough to
animate the killer (walk, attack, kneel) and to pose the dead (slumped sitting), with no skeleton.

Each person gets an OUTFIT: a material + tint for each clothing role of the model
(hat, shirt, pants, boots, and the skin split into face, neck, forearm and hand).
Without the file, `available()` is False and callers keep their box-built people.
"""
import math
import os

import numpy as np

from . import models
from .mathutil import rot_x, rot_z, scale_matrix, translate

PERSON_FILE = "person.obj"
OBJECT_ROLES = (("hat", "hat"), ("boots", "boots"), ("shirt", "shirt"), ("pants", "pants"), ("body", "skin"))

# joints in model space (metres, feet at y = 0, facing +z, the model's left side at -x)
PIVOTS = {
    "waist": (0.0, 0.95, 0.0), "neck": (0.0, 1.53, 0.0),
    "hip_l": (-0.11, 0.93, 0.0), "hip_r": (0.11, 0.93, 0.0),
    "knee_l": (-0.11, 0.50, 0.0), "knee_r": (0.11, 0.50, 0.0),
    "sh_l": (-0.19, 1.43, 0.0), "sh_r": (0.19, 1.43, 0.0),
}
SEGMENTS = ("torso", "head", "thigh_l", "thigh_r", "shin_l", "shin_r", "arm_l", "arm_r")

# ---------------------------------------------------------------------------- outfits
SKIN = ("flesh", (1.55, 1.2, 1.0))
PALE = ("flesh", (1.35, 1.3, 1.25))
OUTFITS = {
    # the killer: long black coat (sleeves too), dark trousers, grey dead-looking bare hands,
    # a burlap sack over his head (game/killer.py adds the sack, apron, hooks and cleaver)
    "killer": dict(hat=None, shirt=("carpet", (0.17, 0.15, 0.15)), pants=("carpet", (0.13, 0.13, 0.15)),
                   boots=("wall", (0.07, 0.065, 0.06)), face=("burlap", (0.78, 0.62, 0.46)),
                   neck=("burlap", (0.78, 0.62, 0.46)), forearm=("carpet", (0.17, 0.15, 0.15)),
                   hand=("flesh", (0.95, 0.85, 0.82))),
    # the night clerk at the gas station: red shirt, jeans, blue cap
    "clerk": dict(hat=("carpet", (0.3, 0.45, 1.2)), shirt=("carpet", (1.3, 0.35, 0.3)),
                  pants=("carpet", (0.35, 0.4, 0.7)), boots=("wall", (0.3, 0.25, 0.2)),
                  face=SKIN, neck=SKIN, forearm=SKIN, hand=SKIN),
    # shop-window dummies: bare, pale, no hair or clothes
    "mannequin": dict(hat=None, shirt=None, pants=None, boots=PALE, face=PALE, neck=PALE, forearm=PALE,
                      hand=PALE, body_under_clothes=PALE),
}


def victim_outfit(cloth, pants):
    """A dead victim: grey, bloodless skin and the clothes colours from the layout."""
    dead = ("flesh", (1.05, 1.0, 0.95))
    return dict(hat=None, shirt=("carpet", tuple(cloth)), pants=("carpet", tuple(pants)),
                boots=("wall", (0.15, 0.12, 0.10)), face=dead, neck=dead, forearm=dead, hand=dead)


# ---------------------------------------------------------------------------- the cut model
_split_cache = {}
_dressed_cache = {}


def _path():
    return os.path.join(models.MODEL_DIR, PERSON_FILE)


def available():
    return not os.environ.get("FORGOTTEN_NO_MODELS") and os.path.exists(_path())


def _segment_of(c):
    """Which limb each triangle centroid (T, 3) belongs to -> array of segment names."""
    x, y = c[:, 0], c[:, 1]
    seg = np.full(len(c), "torso", dtype=object)
    seg[y > 1.53] = "head"
    xb = np.where(y < 1.25, 0.22, 0.22 - (y - 1.25) * 0.3)          # torso edge; arms are outside it
    arm = (y > 0.6) & (y < 1.48) & (np.abs(x) > xb)
    legs = (y < 0.95) & ~arm
    side = np.where(x < 0, "l", "r")
    seg[legs & (y >= 0.5)] = np.char.add("thigh_", side[legs & (y >= 0.5)].astype(str))
    seg[legs & (y < 0.5)] = np.char.add("shin_", side[legs & (y < 0.5)].astype(str))
    seg[arm] = np.char.add("arm_", side[arm].astype(str))
    return seg


def split():
    """{segment: {role: (N, 6) triangles}} for the person model (cached), or None."""
    if not available():
        return None
    path = _path()
    key = (path, os.path.getmtime(path))
    if key in _split_cache:
        return _split_cache[key]
    try:
        parts = models.load_obj(path)
    except Exception as exc:
        print(f"[people] could not load {PERSON_FILE}: {exc}")
        _split_cache[key] = None
        return None
    out = {s: {} for s in SEGMENTS}
    for obj, tris in parts.items():
        name = obj.partition("|")[0].lower()                      # object name, not its material
        role = next((r for prefix, r in OBJECT_ROLES if prefix in name), "skin")
        t3 = tris.reshape(-1, 3, 6)
        cent = t3[:, :, :3].mean(axis=1)
        seg = _segment_of(cent)
        for s in SEGMENTS:
            mask = seg == s
            if not mask.any():
                continue
            if role == "skin":                                   # name the bare skin by where it is
                y = cent[mask][:, 1]
                if s == "head":
                    r = "face"
                else:
                    if s.startswith("arm"):
                        split_by = (("hand", y < 0.92), ("forearm", y >= 0.92))
                    elif s == "torso":
                        split_by = (("neck", y > 1.42), ("body_under_clothes", y <= 1.42))
                    else:
                        split_by = (("body_under_clothes", y > -1.0),)
                    for r, m in split_by:
                        if m.any():
                            out[s].setdefault(r, []).append(t3[mask][m].reshape(-1, 6))
                    continue
            else:
                r = role
            out[s].setdefault(r, []).append(t3[mask].reshape(-1, 6))
    out = {s: {r: np.concatenate(a) for r, a in roles.items()} for s, roles in out.items()}
    _split_cache[key] = out
    return out


def dressed(outfit_name, outfit=None):
    """{segment: [(material, tint, (N, 6))]} - the model's pieces painted for one outfit."""
    parts = split()
    if parts is None:
        return None
    ckey = (id(parts), outfit_name) if outfit is None else None
    if ckey in _dressed_cache:
        return _dressed_cache[ckey]
    outfit = outfit or OUTFITS[outfit_name]
    out = {}
    for s, roles in parts.items():
        groups = {}
        for role, tris in roles.items():
            look = outfit.get(role, None if role in ("hat", "body_under_clothes") else SKIN)
            if look is None:
                continue
            groups.setdefault((look[0], tuple(look[1])), []).append(tris)
        out[s] = [(m, t, np.concatenate(a)) for (m, t), a in groups.items()]
    if ckey is not None:
        _dressed_cache[ckey] = out
    return out


# ---------------------------------------------------------------------------- posing
def _about(base, pivot, rot):
    return base @ translate(*pivot) @ rot @ translate(-pivot[0], -pivot[1], -pivot[2])


def transforms(root, pose):
    """Matrix of every limb. pose: lean, head, hip_l/r, knee_l/r (forward bends are negative for
    hips, positive for knees), arm_l/r (negative = raised forward), out_l/r (sideways, + = away),
    tilt (head rolled sideways), arm_len (1 = normal; longer arms hang lower)."""
    g = pose.get
    body = _about(root, PIVOTS["waist"], rot_x(g("lean", 0.0)))
    m = {"torso": body, "head": _about(body, PIVOTS["neck"], rot_x(g("head", 0.0)) @ rot_z(g("tilt", 0.0)))}
    stretch = scale_matrix(1.0, g("arm_len", 1.0), 1.0)
    for s, sign in (("l", 1.0), ("r", -1.0)):
        thigh = _about(root, PIVOTS["hip_" + s], rot_x(g("hip_" + s, 0.0)))
        m["thigh_" + s] = thigh
        m["shin_" + s] = _about(thigh, PIVOTS["knee_" + s], rot_x(g("knee_" + s, 0.0)))
        m["arm_" + s] = _about(body, PIVOTS["sh_" + s],
                               rot_x(g("arm_" + s, 0.0)) @ rot_z(-sign * g("out_" + s, 0.0)) @ stretch)
    return m


def dynamic_parts(outfit_name, root, pose, **extra):
    """Moving-object dicts for a posed person (drawn like the killer's old boxes)."""
    look = dressed(outfit_name)
    if look is None:
        return None
    mats = transforms(root, pose)
    out = []
    for s, pieces in look.items():
        for i, (mat, tint, tris) in enumerate(pieces):
            key = f"person/{outfit_name}/{s}/{i}"
            if key not in models.MESHES:
                models.register_mesh(key, tris)
            out.append(models.mesh_object(key, mats[s], mat, tint, **extra))
    return out


def static_meshes(outfit, pose, scale=1.0, offset=(0.0, 0.0, 0.0)):
    """[(material, tint, (N, 6))] of a posed person baked into local furniture space (for Piece.meshes)."""
    look = dressed(None, outfit)
    if look is None:
        return None
    root = translate(*offset) @ scale_matrix(scale, scale, scale)
    mats = transforms(root, pose)
    groups = {}
    for s, pieces in look.items():
        m = mats[s]
        n = m[:3, :3]
        for mat, tint, tris in pieces:
            p = tris[:, :3] @ m[:3, :3].T + m[:3, 3]
            nn = tris[:, 3:] @ n.T
            nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
            groups.setdefault((mat, tint), []).append(np.concatenate([p, nn], axis=1).astype(np.float32))
    return [(m, t, np.concatenate(a)) for (m, t), a in groups.items()]


# ---------------------------------------------------------------------------- ready-made poses
def walk_pose(phase, amount, lean=0.0):
    """Legs and arms swinging. amount 0 = standing still."""
    sw = math.sin(phase) * amount
    return dict(lean=lean, hip_l=sw, hip_r=-sw, knee_l=max(0.0, sw) * 0.9, knee_r=max(0.0, -sw) * 0.9,
                arm_l=-sw * 0.6, arm_r=sw * 0.6, out_l=0.05, out_r=0.05)


SITTING = dict(lean=0.35, head=0.55, hip_l=-1.45, hip_r=-1.35, knee_l=1.35, knee_r=1.2,
               arm_l=-0.15, arm_r=-0.05, out_l=-0.1, out_r=-0.05)
