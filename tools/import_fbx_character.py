"""Convert a rigged FBX character + its FBX animation clips into one .glb the game loads.

    py -I tools/import_fbx_character.py omar

The character table below says where the source files are (assets/_incoming/characters/<name>/), which
file holds the skinned mesh, which clip file maps to which game clip name, and the texture. Output:

    assets/models/characters/<name>/<name>.glb      mesh (pos, normal, uv, 4 joints/weights), skeleton,
                                                    every clip as a glTF animation (30 fps, in place)
    assets/models/characters/<name>/<name>.jpg      diffuse texture (max 2048 px, re-encoded)
    assets/models/characters/<name>/<name>.json     clip speeds (m/s covered by walk/run), bone roles

FBX is read by tools/fbx.py (plain data, nothing is executed). Units: FBX centimetres -> metres. Y up,
the character faces +Z (Mixamo / Renderpeople convention = the game's).
Root motion: the hips' forward travel is removed from looping clips (the game moves the body itself);
the speed it covered is saved so the walk cycle's feet match the ground speed.
"""
import json
import math
import os
import struct
import sys
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from fbx import FbxDoc  # noqa: E402

KTIME = 46186158000.0                     # FBX time units per second
FPS = 30.0

_GENERIC = {"walk": ("Walking.fbx", True, "rp"), "run": ("Running.fbx", True, "rp"),
            "crouch": ("Crouched Walking.fbx", True, "rp"), "crouch_idle": ("Crouch Idle.fbx", True, "rp"),
            "sit": ("Sitting Idle.fbx", True, "rp"), "look": ("Looking Around.fbx", True, "rp"),
            "terrified": ("Terrified.fbx", True, "rp"), "hit": ("Hit Reaction.fbx", False, "rp"),
            "death": ("Standing React Death Backward.fbx", False, "rp"), "point": ("Pointing.fbx", False, "rp"),
            "lift": ("Lifting.fbx", False, "rp")}

CHARACTERS = {
    # Tessa = Renderpeople rp_sophia (her own idle); the other clips are the same Mixamo files as Omar's
    # (made for Omar's skeleton), so they are RETARGETED onto hers (clip tuple's 3rd value: "rp" = a
    # Renderpeople skeleton with the same bone names, "mixamo" = Mixamo's own skeleton)
    "tessa": dict(
        src="assets/_incoming/characters/tessa",
        mesh="rp_sophia_animated_003_idling.fbx",
        mesh_zip="35-rp_sophia_animated_003_idling_fbx (1).zip",
        texture_zip="35-rp_sophia_animated_003_idling_fbx (1).zip",
        texture="tex/rp_sophia_animated_003_dif.jpg",
        tex_size=2048,
        clips=dict({"idle": ("Standing W_Briefcase Idle.fbx", True, "rp"),
                    "cry": ("Crying.fbx", True, "mixamo")}, **_GENERIC),
    ),
    # Pryce = Renderpeople rp_eric; three clips were made for his own skeleton on Mixamo
    "pryce": dict(
        src="assets/_incoming/characters/pryce",
        mesh="rp_eric_rigged_001_yup_t.fbx",
        mesh_zip="37-rp_eric_rigged_001_fbx.zip",
        texture_zip="37-rp_eric_rigged_001_fbx.zip",
        texture="tex/rp_eric_rigged_001_dif.jpg",
        tex_size=2048,
        clips=dict({"idle": ("Standing W_Briefcase Idle.fbx", True), "aim": ("Rifle Aiming Idle.fbx", True),
                    "walk_rifle": ("Walk With Rifle.fbx", True),
                    "attack": ("Standing Melee Attack Downward.fbx", False)}, **_GENERIC),
    ),
    "omar": dict(
        src="assets/_incoming/characters/omar",
        mesh="Idle.fbx",
        texture_zip="55-rp_nathan_animated_003_walking_fbx.zip",
        texture="tex/rp_nathan_animated_003_dif.jpg",
        tex_size=2048,
        # game clip name -> (file, loop)
        clips={"idle": ("Idle.fbx", True), "walk": ("Walking.fbx", True), "run": ("Running.fbx", True),
               "crouch": ("Crouched Walking.fbx", True), "crouch_idle": ("Crouch Idle.fbx", True),
               "sit": ("Sitting Idle.fbx", True), "look": ("Looking Around.fbx", True),
               "terrified": ("Terrified.fbx", True), "hit": ("Hit Reaction.fbx", False),
               "death": ("Standing React Death Backward.fbx", False), "point": ("Pointing.fbx", False),
               "lift": ("Lifting.fbx", False)},
    ),
}


# ------------------------------------------------------------------------------------- maths
def euler_matrix(deg, order=0):
    """FBX Euler (degrees) -> 3x3. order 0 = XYZ (x applied first): R = Rz Ry Rx."""
    x, y, z = (math.radians(float(a)) for a in deg)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    seq = {0: (rx, ry, rz), 1: (rx, rz, ry), 2: (ry, rz, rx), 3: (ry, rx, rz), 4: (rz, rx, ry), 5: (rz, ry, rx)}[order]
    a, b, c = seq                         # applied a, then b, then c
    return c @ b @ a


def euler_matrices(deg, order=0):
    """Vectorised euler_matrix: deg (N, 3) -> (N, 3, 3)."""
    r = np.radians(np.asarray(deg, np.float64))
    cx, sx = np.cos(r[:, 0]), np.sin(r[:, 0])
    cy, sy = np.cos(r[:, 1]), np.sin(r[:, 1])
    cz, sz = np.cos(r[:, 2]), np.sin(r[:, 2])
    n = len(r)
    one, zero = np.ones(n), np.zeros(n)
    rx = np.stack([np.stack([one, zero, zero], -1), np.stack([zero, cx, -sx], -1), np.stack([zero, sx, cx], -1)], 1)
    ry = np.stack([np.stack([cy, zero, sy], -1), np.stack([zero, one, zero], -1), np.stack([-sy, zero, cy], -1)], 1)
    rz = np.stack([np.stack([cz, -sz, zero], -1), np.stack([sz, cz, zero], -1), np.stack([zero, zero, one], -1)], 1)
    a, b, c = {0: (rx, ry, rz), 1: (rx, rz, ry), 2: (ry, rz, rx), 3: (ry, rx, rz), 4: (rz, rx, ry), 5: (rz, ry, rx)}[order]
    return c @ b @ a


def mat4(r=None, t=None, s=None):
    m = np.identity(4)
    if r is not None:
        m[:3, :3] = r
    if s is not None:
        m[:3, :3] = m[:3, :3] * np.asarray(s, np.float64)[None, :]
    if t is not None:
        m[:3, 3] = t
    return m


def quat_from_matrix(m):
    """3x3 rotation -> quaternion (x, y, z, w)."""
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        s = math.sqrt(t + 1.0) * 2
        q = ((m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s)
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        q = (0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s)
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        q = ((m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s)
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        q = ((m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s)
    q = np.array(q)
    return q / np.linalg.norm(q)


def decompose(m):
    t = m[:3, 3].copy()
    s = np.linalg.norm(m[:3, :3], axis=0)
    r = m[:3, :3] / np.where(s > 1e-12, s, 1.0)[None, :]
    if np.linalg.det(r) < 0:
        s[0], r[:, 0] = -s[0], -r[:, 0]
    return t, quat_from_matrix(r), s


def to_metres(m):
    """Conjugate a 4x4 by the cm -> m scale (rotations kept, translations / 100)."""
    out = m.copy()
    out[:3, 3] = out[:3, 3] * 0.01
    return out


# ------------------------------------------------------------------------------------- skeleton
class Bone:
    def __init__(self, oid, node):
        self.id, self.name = oid, node.props[1]
        p = node.properties70()

        def v3(key, default):
            return np.array(p[key][:3], np.float64) if key in p else np.array(default, np.float64)
        self.t = v3("Lcl Translation", (0, 0, 0))
        self.r = v3("Lcl Rotation", (0, 0, 0))
        self.s = v3("Lcl Scaling", (1, 1, 1))
        self.pre = v3("PreRotation", (0, 0, 0))
        self.post = v3("PostRotation", (0, 0, 0))
        self.order = int(p["RotationOrder"][0]) if "RotationOrder" in p else 0
        self.roff = v3("RotationOffset", (0, 0, 0))
        self.rpiv = v3("RotationPivot", (0, 0, 0))
        self.soff = v3("ScalingOffset", (0, 0, 0))
        self.spiv = v3("ScalingPivot", (0, 0, 0))
        self.parent = None

    def local(self, t=None, r=None, s=None):
        """FBX local transform: T Roff Rp Rpre R Rpost^-1 Rp^-1 Soff Sp S Sp^-1 (4x4, cm)."""
        t = self.t if t is None else t
        r = self.r if r is None else r
        s = self.s if s is None else s
        R = euler_matrix(r, self.order)
        pre = euler_matrix(self.pre, 0)
        post = euler_matrix(self.post, 0)
        m = mat4(t=t) @ mat4(t=self.roff) @ mat4(t=self.rpiv) @ mat4(r=pre @ R @ post.T) @ mat4(t=-self.rpiv)
        m = m @ mat4(t=self.soff) @ mat4(t=self.spiv) @ mat4(s=s) @ mat4(t=-self.spiv)
        return m

    def locals(self, t, r, s):
        """Vectorised local(): t, r, s (N, 3) -> (N, 4, 4). Assumes no pivots/offsets (checked)."""
        n = len(t)
        R = euler_matrices(r, self.order)
        pre = euler_matrix(self.pre, 0)
        post = euler_matrix(self.post, 0)
        m = np.zeros((n, 4, 4))
        m[:, :3, :3] = (pre[None] @ R @ post.T[None]) * s[:, None, :]
        m[:, :3, 3] = t
        m[:, 3, 3] = 1.0
        return m

    def plain(self):
        return not (self.roff.any() or self.rpiv.any() or self.soff.any() or self.spiv.any())


def skeleton(doc):
    """{name: Bone} for every LimbNode / Null model, with parents linked by name."""
    bones = {}
    by_id = {}
    for oid, node in doc.objects.items():
        if node.name == "Model" and node.props[-1] in ("LimbNode", "Null", "Root"):
            b = Bone(oid, node)
            by_id[oid] = b
    for oid, b in by_id.items():
        for pid, _ in doc.parents(oid):
            if pid in by_id:
                b.parent = by_id[pid].name
        bones[b.name] = b
    return bones


def order_bones(bones):
    out, seen = [], set()

    def visit(n):
        if n in seen:
            return
        p = bones[n].parent
        if p is not None and p in bones:
            visit(p)
        seen.add(n)
        out.append(n)
    for n in bones:
        visit(n)
    return out


# ------------------------------------------------------------------------------------- mesh + skin
def _layer(geom, name, data_key, index_key):
    el = geom.find(name)
    if el is None:
        return None, None, None
    mapping = el.value("MappingInformationType")
    ref = el.value("ReferenceInformationType")
    data = el.find(data_key).props[0]
    idx = el.find(index_key).props[0] if ref == "IndexToDirect" and el.find(index_key) is not None else None
    return mapping, data, idx


def read_mesh(doc):
    geoms = doc.of_type("Geometry", "Mesh")
    if len(geoms) != 1:
        raise SystemExit(f"expected one mesh, found {len(geoms)}")
    gid, g = geoms[0]
    cp = g.find("Vertices").props[0].reshape(-1, 3).astype(np.float64)
    pvi = g.find("PolygonVertexIndex").props[0].astype(np.int64)
    ends = pvi < 0
    vidx = np.where(ends, ~pvi, pvi)
    # polygon starts
    poly_end = np.nonzero(ends)[0]
    poly_start = np.concatenate([[0], poly_end[:-1] + 1])
    # normals / uvs per polygon-vertex
    nm, ndata, nidx = _layer(g, "LayerElementNormal", "Normals", "NormalsIndex")
    nrm_all = ndata.reshape(-1, 3)
    if nm == "ByPolygonVertex":
        pv_n = nrm_all[nidx] if nidx is not None else nrm_all
    else:                                                     # ByVertice / ByControlPoint
        pv_n = (nrm_all[nidx] if nidx is not None else nrm_all)[vidx]
    um, udata, uidx = _layer(g, "LayerElementUV", "UV", "UVIndex")
    uv_all = udata.reshape(-1, 2)
    if um == "ByPolygonVertex":
        pv_uv = uv_all[uidx] if uidx is not None else uv_all
    else:
        pv_uv = (uv_all[uidx] if uidx is not None else uv_all)[vidx]
    # fan triangulation
    tris = []
    for s, e in zip(poly_start, poly_end):
        for k in range(s + 1, e):
            tris.append((s, k, k + 1))
    tris = np.asarray(tris, np.int64)                      # polygon-vertex indices
    # the mesh model's geometric transform (rare; Mixamo exports none)
    return gid, cp, vidx, pv_n, pv_uv, tris


def read_skin(doc, gid, n_cp, bone_names):
    """Per control point: top-4 (joint index, weight), and the clusters' bind matrices."""
    lists = [[] for _ in range(n_cp)]
    bind_link, bind_mesh = {}, {}
    skins = [cid for cid, _ in doc.children(gid) if doc.objects.get(cid) is not None
             and doc.objects[cid].name == "Deformer" and doc.objects[cid].props[-1] == "Skin"]
    for sid in skins:
        for cid, _ in doc.children(sid):
            c = doc.objects.get(cid)
            if c is None or c.props[-1] != "Cluster":
                continue
            bone = None
            for bid, _ in doc.children(cid):
                o = doc.objects.get(bid)
                if o is not None and o.name == "Model":
                    bone = o.props[1]
            if bone is None or bone not in bone_names:
                continue
            j = bone_names.index(bone)
            bind_link[bone] = c.find("TransformLink").props[0].reshape(4, 4).T.astype(np.float64)
            bind_mesh[bone] = c.find("Transform").props[0].reshape(4, 4).T.astype(np.float64)
            idx = c.find("Indexes")
            wts = c.find("Weights")
            if idx is None or wts is None:
                continue
            for vi, w in zip(idx.props[0], wts.props[0]):
                if w > 0.0:
                    lists[int(vi)].append((float(w), j))
    joints = np.zeros((n_cp, 4), np.float32)
    weights = np.zeros((n_cp, 4), np.float32)
    for i, lst in enumerate(lists):
        lst.sort(reverse=True)
        lst = lst[:4]
        tot = sum(w for w, _ in lst) or 1.0
        for k, (w, j) in enumerate(lst):
            joints[i, k] = j
            weights[i, k] = w / tot
    unweighted = int(sum(1 for l in lists if not l))
    return joints, weights, bind_link, bind_mesh, unweighted


# ------------------------------------------------------------------------------------- animation
def read_clip(doc, bones_order, loop):
    """{bone: (T (F,3) cm, R (F,3) deg, S (F,3))} sampled at FPS over the take, using this file's own
    rest values for anything without a curve. Returns (frames, tracks)."""
    bones = skeleton(doc)
    curves = {}                     # (bone, "T"/"R"/"S") -> {axis: (times s, values)}
    t_max = 0.0
    # a file can hold several takes (the Renderpeople file keeps its own "Take 001" next to Mixamo's):
    # use the curve nodes of one stack only - "mixamo.com" if there is one, else the first
    stacks = doc.of_type("AnimationStack")
    stack = next((s for s in stacks if s[1].props[1] == "mixamo.com"), stacks[0] if stacks else None)
    wanted = set()
    if stack is not None:
        for lid, _ in doc.children(stack[0]):
            for cnid, _ in doc.children(lid):
                wanted.add(cnid)
    for oid, cn in doc.of_type("AnimationCurveNode"):
        if wanted and oid not in wanted:
            continue
        target = None
        for pid, prop in doc.parents(oid):
            o = doc.objects.get(pid)
            if o is not None and o.name == "Model" and prop:
                target = (o.props[1], {"Lcl Translation": "T", "Lcl Rotation": "R", "Lcl Scaling": "S"}.get(prop))
        if target is None or target[1] is None:
            continue
        axes = {}
        for cid, prop in doc.children(oid):
            c = doc.objects.get(cid)
            if c is None or c.name != "AnimationCurve" or not prop:
                continue
            times = c.find("KeyTime").props[0].astype(np.float64) / KTIME
            vals = c.find("KeyValueFloat").props[0].astype(np.float64)
            axes["XYZ".index(prop[-1])] = (times, vals)
            if len(times):
                t_max = max(t_max, float(times[-1]))
        curves[target] = axes
    n = max(2, int(round(t_max * FPS)) + 1)
    ts = np.arange(n) / FPS
    tracks = {}
    for name in bones_order:
        b = bones.get(name)
        if b is None:
            continue
        out = []
        for key, rest in (("T", b.t), ("R", b.r), ("S", b.s)):
            arr = np.tile(rest, (n, 1))
            for ax, (times, vals) in curves.get((name, key), {}).items():
                if len(times) == 1:
                    arr[:, ax] = vals[0]
                elif len(times):
                    v = vals.copy()
                    if key == "R":                   # unwrap so interpolation never spins the long way
                        v = np.degrees(np.unwrap(np.radians(v)))
                    arr[:, ax] = np.interp(ts, times - times[0], v)
            out.append(arr)
        tracks[name] = (b, out)
    return n, tracks


def foot_speed(order, tracks, n):
    """Ground speed (m/s) of an in-place cycle: the planted foot slides backwards at the speed the body
    should move. Median horizontal speed of whichever foot is lowest, over the frames it is planted."""
    glob = {}
    for nme in order:
        if nme not in tracks:
            continue
        b, (T, R, S) = tracks[nme]
        loc = b.locals(T, R, S)
        glob[nme] = glob[b.parent] @ loc if b.parent in glob else loc
    feet = [n_ for n_ in order if n_.lower().endswith(("foot_l", "foot_r", "leftfoot", "rightfoot"))]
    if len(feet) != 2:
        return None
    p = np.stack([glob[f][:, :3, 3] * 0.01 for f in feet])        # (2, n, 3) metres
    low = np.argmin(p[:, :, 1], axis=0)                            # which foot is planted per frame
    pos = p[low, np.arange(n)]
    v = np.hypot(*(np.diff(pos[:, [0, 2]], axis=0) * FPS).T)
    same = low[1:] == low[:-1]                                     # skip the frames where the feet swap
    floor = p[:, :, 1].min()
    planted = same & (pos[1:, 1] < floor + 0.04)
    return float(np.median(v[planted])) if planted.any() else None


# ------------------------------------------------------------------------------------- retargeting
_MIXAMO = {"Hips": "hip", "Spine": "spine_01", "Spine1": "spine_02", "Spine2": "spine_03", "Neck": "neck",
           "Head": "head", "HeadTop_End": "head_end"}
for _s, _side in (("Left", "l"), ("Right", "r")):
    _MIXAMO.update({f"{_s}Shoulder": f"shoulder_{_side}", f"{_s}Arm": f"upperarm_{_side}",
                    f"{_s}ForeArm": f"lowerarm_{_side}", f"{_s}Hand": f"hand_{_side}",
                    f"{_s}UpLeg": f"upperleg_{_side}", f"{_s}Leg": f"lowerleg_{_side}",
                    f"{_s}Foot": f"foot_{_side}", f"{_s}ToeBase": f"ball_{_side}", f"{_s}Toe_End": f"foot_end_{_side}"})
    for _f, _rp in (("Thumb", "thumb"), ("Index", "index"), ("Middle", "middle"), ("Ring", "ring"), ("Pinky", "pinky")):
        for _k in range(1, 4):
            _MIXAMO[f"{_s}Hand{_f}{_k}"] = f"{_rp}_0{_k}_{_side}"
        _MIXAMO[f"{_s}Hand{_f}4"] = f"{_rp}_end_{_side}"

# the bone each bone points at (canonical names), used to line the two rest poses up
_CHAIN = {"hip": "spine_01", "spine_01": "spine_02", "spine_02": "spine_03", "spine_03": "neck", "neck": "head",
          "head": "head_end"}
for _side in "lr":
    _CHAIN.update({f"shoulder_{_side}": f"upperarm_{_side}", f"upperarm_{_side}": f"lowerarm_{_side}",
                   f"lowerarm_{_side}": f"hand_{_side}", f"hand_{_side}": f"middle_01_{_side}",
                   f"upperleg_{_side}": f"lowerleg_{_side}", f"lowerleg_{_side}": f"foot_{_side}",
                   f"foot_{_side}": f"ball_{_side}", f"ball_{_side}": f"foot_end_{_side}"})
    for _f in ("thumb", "index", "middle", "ring", "pinky"):
        _CHAIN.update({f"{_f}_01_{_side}": f"{_f}_02_{_side}", f"{_f}_02_{_side}": f"{_f}_03_{_side}",
                       f"{_f}_03_{_side}": f"{_f}_end_{_side}"})
_SKIP = ("CTRL", "geoGRP")


def canonical(order, kind):
    """{bone name: canonical name} for a Renderpeople ("rp": the model's prefix stripped) or Mixamo skeleton."""
    out = {}
    if kind == "mixamo":
        for n in order:
            short = n.split(":")[-1]
            if short in _MIXAMO:
                out[n] = _MIXAMO[short]
        return out
    hip = next(n for n in order if n == "hip" or n.endswith("_hip"))
    prefix = hip[:-3]                               # "rp_<model>_" (or "" when the bones are bare)
    for n in order:
        if not n.startswith(prefix) or n == prefix[:-1]:
            continue
        short = n[len(prefix):]
        if short and short not in _SKIP:
            out[n] = short
    return out


def _rot(m):
    r = m[:3, :3]
    return r / np.linalg.norm(r, axis=0)[None, :]


def _between(a, b):
    """The smallest rotation (3x3) turning direction a onto direction b."""
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if c < -0.9999:                                   # opposite: turn half way round any perpendicular axis
        p = np.cross(a, [1.0, 0.0, 0.0])
        if np.linalg.norm(p) < 1e-6:
            p = np.cross(a, [0.0, 1.0, 0.0])
        p /= np.linalg.norm(p)
        return 2.0 * np.outer(p, p) - np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1.0 + c)


def _rest_globals(bones, order):
    G = {}
    for n in order:
        b = bones[n]
        loc = b.local()
        G[n] = G[b.parent] @ loc if b.parent in G else loc
    return G


def retarget(cdoc, kind, t_bones, t_order, loop):
    """A clip made for another skeleton -> per target bone local matrices (n, 4, 4) in cm.

    1. Both skeletons' rest poses are lined up: each target bone is swung so it points the same way as the
       source bone (T-pose vs A-pose vs idle pose no longer matters).
    2. Each mapped bone takes the source bone's world rotation times that fixed rest offset; unmapped bones
       (twists the source lacks, face bones) keep their rest pose relative to their parent.
    3. Bone lengths stay the target's; the hip's motion is scaled by the ratio of the hip heights.
    Returns (frames, {target bone: mats}, hip travel speed m/s or None, source foot speed m/s or None)."""
    s_bones = skeleton(cdoc)
    s_order = order_bones(s_bones)
    n, tracks = read_clip(cdoc, s_order, loop)
    s_can = canonical(s_order, kind)
    t_can = canonical(t_order, "rp")
    by_can = {c: s for s, c in s_can.items()}
    tmap = {t: by_can[c] for t, c in t_can.items() if c in by_can}
    child_t = {}
    for t, c in t_can.items():
        want = _CHAIN.get(c)
        hit = [k for k, v in t_can.items() if v == want]
        if want and hit:
            child_t[t] = hit[0]
    # source globals: rest and animated
    Gs0 = _rest_globals(s_bones, s_order)
    Gs = {}
    for nme in s_order:
        if nme not in tracks:
            continue
        b, (T, R, S) = tracks[nme]
        loc = b.locals(T, R, S)
        Gs[nme] = Gs[b.parent] @ loc if b.parent in Gs else loc
    # target rest, then lined up with the source's rest pose
    Gt0 = _rest_globals(t_bones, t_order)
    rest_loc = {nme: t_bones[nme].local() for nme in t_order}
    Lr = {nme: _rot(rest_loc[nme]) for nme in t_order}
    Lt = {nme: rest_loc[nme][:3, 3].copy() for nme in t_order}
    Ga = {}
    for nme in t_order:
        par = t_bones[nme].parent
        P = Ga[par] if par in Ga else np.eye(4)
        g = P @ mat4(r=Lr[nme], t=Lt[nme])
        c = child_t.get(nme)
        if nme in tmap and c in tmap:
            dt = (g @ np.append(Lt[c], 1.0))[:3] - g[:3, 3]
            ds = Gs0[tmap[c]][:3, 3] - Gs0[tmap[nme]][:3, 3]
            if np.linalg.norm(dt) > 1e-6 and np.linalg.norm(ds) > 1e-6:
                new = _between(dt, ds) @ _rot(g)
                Lr[nme] = _rot(P).T @ new
                g = P @ mat4(r=Lr[nme], t=Lt[nme])
        Ga[nme] = g
    C = {t: _rot(Gs0[s]).T @ _rot(Ga[t]) for t, s in tmap.items() if s in Gs}
    # hips
    s_hip = next(s for s, c in s_can.items() if c == "hip")
    t_hip = next(t for t, c in t_can.items() if c == "hip")
    k = Gt0[t_hip][1, 3] / max(Gs0[s_hip][1, 3], 1e-6)
    hip_pos = Gt0[t_hip][:3, 3][None, :] + (Gs[s_hip][:, :3, 3] - Gs0[s_hip][:3, 3][None, :]) * k
    speed = None
    if loop:
        travel = hip_pos[-1] - hip_pos[0]
        lin = np.outer(np.arange(n) / max(n - 1, 1), travel)
        lin[:, 1] = 0.0
        hip_pos = hip_pos - lin
        moved = float(np.hypot(travel[0], travel[2]) * 0.01 / max((n - 1) / FPS, 1e-6))
        speed = moved if moved > 0.1 else None
    # target globals per frame, then locals
    G, out = {}, {}
    for nme in t_order:
        par = t_bones[nme].parent
        P = G[par] if par in G else np.tile(np.eye(4), (n, 1, 1))
        g = np.zeros((n, 4, 4))
        g[:, 3, 3] = 1.0
        if nme in C:
            g[:, :3, :3] = np.einsum("nij,jk->nik", Gs[tmap[nme]][:, :3, :3] /
                                     np.linalg.norm(Gs[tmap[nme]][:, :3, :3], axis=1)[:, None, :], C[nme])
        else:
            g[:, :3, :3] = P[:, :3, :3] @ Lr[nme]
        if nme == t_hip:
            g[:, :3, 3] = hip_pos
        else:
            g[:, :3, 3] = (P @ np.append(Lt[nme], 1.0))[:, :3]
        G[nme] = g
        out[nme] = np.linalg.inv(P) @ g
    # walking speed from the source's planted foot, scaled like the hips
    fs = foot_speed(s_order, tracks, n)
    return n, out, speed, (fs * k if fs else None)


# ------------------------------------------------------------------------------------- glb writer
class Glb:
    def __init__(self):
        self.j = {"asset": {"version": "2.0", "generator": "the_forgotten import_fbx_character"},
                  "buffers": [{"byteLength": 0}], "bufferViews": [], "accessors": [], "nodes": [],
                  "meshes": [], "skins": [], "animations": [], "scenes": [{"nodes": []}], "scene": 0,
                  "materials": [], "images": [], "textures": [], "samplers": []}
        self.bin = bytearray()

    def accessor(self, arr, gltype, comp=5126, target=None, minmax=False):
        arr = np.ascontiguousarray(arr)
        while len(self.bin) % 4:
            self.bin.append(0)
        off = len(self.bin)
        self.bin += arr.tobytes()
        bv = {"buffer": 0, "byteOffset": off, "byteLength": arr.nbytes}
        if target:
            bv["target"] = target
        self.j["bufferViews"].append(bv)
        acc = {"bufferView": len(self.j["bufferViews"]) - 1, "componentType": comp,
               "count": int(arr.shape[0]), "type": gltype}
        if minmax:
            acc["min"] = [float(x) for x in arr.min(0)]
            acc["max"] = [float(x) for x in arr.max(0)]
        self.j["accessors"].append(acc)
        return len(self.j["accessors"]) - 1

    def write(self, path):
        while len(self.bin) % 4:
            self.bin.append(0)
        self.j["buffers"][0]["byteLength"] = len(self.bin)
        for k in ("images", "textures", "samplers", "materials", "animations"):
            if not self.j[k]:
                del self.j[k]
        js = json.dumps(self.j, separators=(",", ":")).encode("utf-8")
        while len(js) % 4:
            js += b" "
        total = 12 + 8 + len(js) + 8 + len(self.bin)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, total))
            f.write(struct.pack("<II", len(js), 0x4E4F534A))
            f.write(js)
            f.write(struct.pack("<II", len(self.bin), 0x004E4942))
            f.write(self.bin)


# ------------------------------------------------------------------------------------- main
def convert(name):
    spec = CHARACTERS[name]
    src = os.path.join(ROOT, spec["src"])
    out_dir = os.path.join(ROOT, "assets", "models", "characters", name)
    os.makedirs(out_dir, exist_ok=True)
    if spec.get("mesh_zip") and not os.path.exists(os.path.join(src, spec["mesh"])):
        _extract_fbx(os.path.join(src, spec["mesh_zip"]), spec["mesh"], src)
    doc = FbxDoc(os.path.join(src, spec["mesh"]))
    unit = float(doc.global_settings().get("UnitScaleFactor", [1.0])[0])
    if abs(unit - 1.0) > 1e-6:
        raise SystemExit(f"unexpected UnitScaleFactor {unit} (expected centimetres)")
    bones = skeleton(doc)
    order = order_bones(bones)
    for b in bones.values():
        if not b.plain():
            raise SystemExit(f"bone {b.name} uses pivots/offsets (not supported)")
    gid, cp, vidx, pv_n, pv_uv, tris = read_mesh(doc)
    joints_cp, weights_cp, bind_link, bind_mesh, unweighted = read_skin(doc, gid, len(cp), order)
    if not bind_link:
        raise SystemExit("no skin clusters found")
    # a Z-up file (Renderpeople "sophia") keeps its bind matrices in Z-up space while the bone hierarchy
    # turns itself Y-up with a 90-degree pre-rotation on the top node: move the binds into the hierarchy's
    # space (the hip's rest and bind then agree up to a whole-axis turn, which is what is removed)
    rg0 = {}
    for nme in order:
        bb = bones[nme]
        loc = bb.local()
        rg0[nme] = rg0[bb.parent] @ loc if bb.parent in rg0 else loc
    hip0 = next((n for n in order if n.lower().endswith(("_hip", "hips"))), None)
    if hip0 in bind_link:
        q = rg0[hip0][:3, :3] @ np.linalg.inv(bind_link[hip0][:3, :3])
        axis = np.round(q)
        if (np.abs(q - axis).max() < 0.05 and abs(np.linalg.det(axis) - 1.0) < 1e-6
                and np.abs(axis - np.eye(3)).max() > 0.5):
            fix = mat4(r=axis)
            bind_link = {k: fix @ v for k, v in bind_link.items()}
            print(f"  bind matrices turned into the skeleton's space (axis turn {axis.astype(int).tolist()})")
    # bake the mesh's bind transform into the vertices (all clusters share it)
    mesh_bind = next(iter(bind_mesh.values()))
    pos = cp @ mesh_bind[:3, :3].T + mesh_bind[:3, 3]
    nrm = pv_n @ np.linalg.inv(mesh_bind[:3, :3]).T
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    # per polygon-vertex rows, de-duplicated
    rows = np.concatenate([pos[vidx] * 0.01, nrm, pv_uv, joints_cp[vidx], weights_cp[vidx]], 1).astype(np.float32)
    uniq, inverse = np.unique(np.round(rows, 6), axis=0, return_inverse=True)
    inverse = inverse.reshape(-1)
    index = inverse[tris.reshape(-1)].astype(np.uint32)
    print(f"{name}: {len(cp)} control points, {len(tris)} triangles, {len(uniq)} vertices, "
          f"{len(order)} bones, {len(bind_link)} skinned, {unweighted} unweighted points")
    # joints of the skin = every bone (indices match `order`); bones without a cluster get their rest
    # global as bind (they move nothing)
    rest_global = {}
    for nme in order:
        b = bones[nme]
        loc = b.local()
        rest_global[nme] = rest_global[b.parent] @ loc if b.parent in rest_global else loc
    ibm = np.stack([np.linalg.inv(to_metres(bind_link.get(n, rest_global[n]))) for n in order])

    g = Glb()
    nodes = g.j["nodes"]
    for nme in order:
        t, q, s = decompose(to_metres(bones[nme].local()))
        nd = {"name": nme, "translation": [float(x) for x in t], "rotation": [float(x) for x in q]}
        if np.abs(s - 1.0).max() > 1e-5:
            nd["scale"] = [float(x) for x in s]
        nodes.append(nd)
    for i, nme in enumerate(order):
        kids = [k for k, m in enumerate(order) if bones[m].parent == nme]
        if kids:
            nodes[i]["children"] = kids
    roots = [i for i, nme in enumerate(order) if bones[nme].parent not in bones]
    # texture
    mat = {"name": f"{name}_body", "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1],
                                                              "metallicFactor": 0.0, "roughnessFactor": 0.8}}
    tex_name = None
    if spec.get("texture_zip"):
        tex_name = f"{name}.jpg"
        _texture(os.path.join(src, spec["texture_zip"]), spec["texture"], os.path.join(out_dir, tex_name),
                 spec.get("tex_size", 2048))
        g.j["images"].append({"uri": tex_name})
        g.j["samplers"].append({"magFilter": 9729, "minFilter": 9987})
        g.j["textures"].append({"source": 0, "sampler": 0})
        mat["pbrMetallicRoughness"]["baseColorTexture"] = {"index": 0}
    g.j["materials"].append(mat)
    a_pos = g.accessor(uniq[:, 0:3], "VEC3", target=34962, minmax=True)
    a_nrm = g.accessor(uniq[:, 3:6], "VEC3", target=34962)
    uv = uniq[:, 6:8].copy()
    uv[:, 1] = 1.0 - uv[:, 1]                                # FBX v=0 bottom -> glTF v=0 top
    a_uv = g.accessor(uv, "VEC2", target=34962)
    a_j = g.accessor(uniq[:, 8:12].astype(np.uint16), "VEC4", comp=5123, target=34962)
    a_w = g.accessor(uniq[:, 12:16], "VEC4", target=34962)
    a_i = g.accessor(index, "SCALAR", comp=5125, target=34963)
    g.j["meshes"].append({"name": name, "primitives": [{"attributes": {
        "POSITION": a_pos, "NORMAL": a_nrm, "TEXCOORD_0": a_uv, "JOINTS_0": a_j, "WEIGHTS_0": a_w},
        "indices": a_i, "material": 0}]})
    a_ibm = g.accessor(np.ascontiguousarray(np.transpose(ibm, (0, 2, 1)), np.float32).reshape(-1, 16), "MAT4")
    g.j["skins"].append({"joints": list(range(len(order))), "inverseBindMatrices": a_ibm,
                         "skeleton": roots[0]})
    nodes.append({"name": f"{name}_mesh", "mesh": 0, "skin": 0})
    g.j["scenes"][0]["nodes"] = roots + [len(nodes) - 1]
    # clips
    hip = next((n for n in order if n.lower().endswith(("_hip", "hips", ":hips"))), None)
    speeds = {}
    for clip, entry in spec["clips"].items():
        fname, loop = entry[0], entry[1]
        kind = entry[2] if len(entry) > 2 else None
        path = os.path.join(src, fname)
        if not os.path.exists(path):
            print(f"  (missing clip file {fname})")
            continue
        cdoc = doc if fname == spec["mesh"] else FbxDoc(path)
        all_mats = {}
        if kind:                                             # made for another skeleton: retarget
            n, all_mats, moved, fs = retarget(cdoc, kind, bones, order, loop)
            if loop and clip in ("walk", "run", "crouch", "walk_rifle"):
                if moved:
                    speeds[clip] = moved
                elif fs:
                    speeds[clip] = fs
        else:
            n, tracks = read_clip(cdoc, order, loop)
            if loop and clip in ("walk", "run", "crouch", "walk_rifle"):
                fs = foot_speed(order, tracks, n)
                if fs:
                    speeds[clip] = fs
            for nme in order:
                if nme not in tracks:
                    continue
                b, (T, R, S) = tracks[nme]
                if nme == hip and loop:
                    # remove the forward travel (keep sway): subtract the straight line from first to last frame
                    travel = T[-1] - T[0]
                    lin = np.outer(np.arange(n) / max(n - 1, 1), travel)
                    lin[:, 1] = 0.0                              # keep the bob
                    T = T - lin
                    moved = float(np.hypot(travel[0], travel[2]) * 0.01 / max((n - 1) / FPS, 1e-6))
                    if moved > 0.1:                               # a clip with root motion: that is its speed
                        speeds[clip] = moved
                all_mats[nme] = b.locals(T, R, S)
        times = (np.arange(n) / FPS).astype(np.float32)
        a_t = g.accessor(times.reshape(-1, 1), "SCALAR", minmax=True)
        samplers, channels = [], []
        for bi, nme in enumerate(order):
            if nme not in all_mats:
                continue
            mats = all_mats[nme]
            tr = mats[:, :3, 3] * 0.01
            qs = np.stack([quat_from_matrix(m[:3, :3] / np.linalg.norm(m[:3, :3], axis=0)[None, :]) for m in mats])
            for k in range(1, len(qs)):                     # keep neighbouring quaternions on one side
                if np.dot(qs[k - 1], qs[k]) < 0:
                    qs[k] = -qs[k]
            for path_name, vals, typ in (("translation", tr, "VEC3"), ("rotation", qs, "VEC4")):
                a_v = g.accessor(vals.astype(np.float32), typ)
                samplers.append({"input": a_t, "output": a_v, "interpolation": "LINEAR"})
                channels.append({"sampler": len(samplers) - 1, "target": {"node": bi, "path": path_name}})
        g.j["animations"].append({"name": clip, "samplers": samplers, "channels": channels})
        print(f"  clip {clip:12s} {fname:36s} {n:4d} frames {n / FPS:5.2f} s"
              + (f"  speed {speeds[clip]:.2f} m/s" if clip in speeds else ""))
    out = os.path.join(out_dir, f"{name}.glb")
    g.write(out)
    height = float(uniq[:, 1].max() - uniq[:, 1].min())
    meta = {"height": round(height, 3), "speeds": speeds, "hip": hip,
            "head": next((n for n in order if n.lower().endswith("_head")), None),
            "hand_r": next((n for n in order if n.lower().endswith(("hand_r", "righthand"))), None),
            "bones": order, "source": spec["src"]}
    with open(os.path.join(out_dir, f"{name}.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    print(f"  -> {out} ({os.path.getsize(out) / 1e6:.1f} MB), height {height:.2f} m")


def _extract_fbx(zip_path, member, out_dir):
    """Take one .fbx out of a (checked) character zip - nothing else, no paths from the archive."""
    if not member.lower().endswith(".fbx") or "/" in member or "\\" in member or ".." in member:
        raise SystemExit(f"refusing {member}")
    with zipfile.ZipFile(zip_path) as z:
        data = z.read(member)
    with open(os.path.join(out_dir, member), "wb") as f:
        f.write(data)
    print(f"  extracted {member} from {os.path.basename(zip_path)}")


def _texture(zip_path, member, out_path, size):
    from PIL import Image
    with zipfile.ZipFile(zip_path) as z:
        info = z.getinfo(member)
        if not member.lower().endswith((".jpg", ".png")) or ".." in member or member.startswith("/"):
            raise SystemExit(f"refusing {member}")
        with z.open(info) as f:
            im = Image.open(f)
            im.load()
    im = im.convert("RGB")
    if max(im.size) > size:
        im = im.resize((size, size * im.size[1] // im.size[0]), Image.LANCZOS)
    im.save(out_path, quality=90)


if __name__ == "__main__":
    for n in (sys.argv[1:] or list(CHARACTERS)):
        convert(n)
