"""Minimal glTF 2.0 reader (.gltf + .bin, or .glb) for static props and skinned, animated characters.

Static models -> `load_static(path)`: [(texture_path or None, colour factor, (N, 8) triangles
[x y z nx ny nz u v])] with every node transform applied (metres, +y up, front +z).

Skinned characters -> `Skinned(path)`: bind-pose vertices with 4 joints/weights each, the skeleton, and
all animation clips. `pose(clip, t)` returns the joint matrices for the vertex shader.

Only plain data is read (JSON + binary buffers); no code, no extensions. Missing features (sparse
accessors, morph targets, KHR extensions) are simply ignored.
"""
import base64
import json
import os
import struct

import math

import numpy as np

_COMP = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
_NORM = {np.int8: 127.0, np.uint8: 255.0, np.int16: 32767.0, np.uint16: 65535.0}


# ----------------------------------------------------------------------------- reading
class Document:
    def __init__(self, path):
        self.path = path
        self.dir = os.path.dirname(path)
        with open(path, "rb") as f:
            raw = f.read()
        glb_bin = None
        if raw[:4] == b"glTF":
            length = struct.unpack_from("<I", raw, 12)[0]
            self.j = json.loads(raw[20:20 + length].decode("utf-8"))
            off = 20 + length
            if off + 8 <= len(raw):
                blen = struct.unpack_from("<I", raw, off)[0]
                glb_bin = raw[off + 8:off + 8 + blen]
        else:
            self.j = json.loads(raw.decode("utf-8"))
        self.buffers = []
        for b in self.j.get("buffers", []):
            uri = b.get("uri")
            if uri is None:
                self.buffers.append(glb_bin)
            elif uri.startswith("data:"):
                self.buffers.append(base64.b64decode(uri.split(",", 1)[1]))
            else:
                self.buffers.append(self._read_file(uri))

    def _read_file(self, uri):
        rel = uri.replace("%20", " ")
        if rel.startswith(("/", "\\")) or ".." in rel.replace("\\", "/").split("/"):
            raise ValueError(f"unsafe uri {uri}")
        with open(os.path.join(self.dir, rel), "rb") as f:
            return f.read()

    def accessor(self, index):
        a = self.j["accessors"][index]
        dtype = _COMP[a["componentType"]]
        n = _NCOMP[a["type"]]
        count = a["count"]
        if "bufferView" not in a:
            return np.zeros((count, n), np.float32)
        bv = self.j["bufferViews"][a["bufferView"]]
        buf = self.buffers[bv["buffer"]]
        start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        item = np.dtype(dtype).itemsize * n
        stride = bv.get("byteStride", item)
        if stride == item:
            arr = np.frombuffer(buf, dtype, count * n, start).reshape(count, n)
        else:
            rows = np.frombuffer(buf, np.uint8, stride * (count - 1) + item, start)
            arr = np.lib.stride_tricks.as_strided(rows, (count, item), (stride, 1)).copy()
            arr = arr.view(dtype).reshape(count, n)
        if a.get("normalized") and dtype in _NORM:
            return arr.astype(np.float32) / _NORM[dtype]
        return arr

    def image_path(self, material_index):
        """File of a material's base colour texture, or None."""
        if material_index is None:
            return None
        mat = self.j["materials"][material_index]
        tex = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if not tex:
            return None
        src = self.j["textures"][tex["index"]].get("source")
        if src is None:
            return None
        uri = self.j["images"][src].get("uri")
        if not uri or uri.startswith("data:"):
            return None
        return os.path.normpath(os.path.join(self.dir, uri.replace("%20", " ")))

    def colour(self, material_index):
        if material_index is None:
            return (1.0, 1.0, 1.0)
        f = self.j["materials"][material_index].get("pbrMetallicRoughness", {}).get("baseColorFactor", [1, 1, 1, 1])
        return tuple(float(x) for x in f[:3])

    def material_name(self, material_index):
        if material_index is None:
            return "default"
        return self.j["materials"][material_index].get("name", f"mat{material_index}")


# ----------------------------------------------------------------------------- transforms
def quat_matrix(q):
    x, y, z, w = (float(v) for v in q)
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]], np.float32)


def trs_matrix(t, r, s):
    m = np.identity(4, np.float32)
    m[:3, :3] = quat_matrix(r) * np.asarray(s, np.float32)[None, :]
    m[:3, 3] = t
    return m


def node_local(node):
    if "matrix" in node:
        return np.asarray(node["matrix"], np.float32).reshape(4, 4).T     # column-major in the file
    return trs_matrix(node.get("translation", (0, 0, 0)), node.get("rotation", (0, 0, 0, 1)),
                      node.get("scale", (1, 1, 1)))


def _world_matrices(j):
    nodes = j.get("nodes", [])
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get("children", []):
            parent[c] = i
    out = {}

    def world(i):
        if i not in out:
            local = node_local(nodes[i])
            out[i] = world(parent[i]) @ local if i in parent else local
        return out[i]

    for i in range(len(nodes)):
        world(i)
    return out


def _triangles(doc, prim):
    """(T*3,) vertex indices of a triangle-list primitive."""
    attrs = prim["attributes"]
    count = doc.j["accessors"][attrs["POSITION"]]["count"]
    if "indices" in prim:
        idx = doc.accessor(prim["indices"]).reshape(-1).astype(np.int64)
    else:
        idx = np.arange(count, dtype=np.int64)
    mode = prim.get("mode", 4)
    if mode == 5:                                           # triangle strip -> list
        tris = [(idx[i], idx[i + 1], idx[i + 2]) if i % 2 == 0 else (idx[i + 1], idx[i], idx[i + 2])
                for i in range(len(idx) - 2)]
        idx = np.asarray(tris, np.int64).reshape(-1)
    elif mode != 4:
        return None
    return idx


# ----------------------------------------------------------------------------- static props
def _wanted(name, only):
    if not only:
        return True
    for pat in only:
        if pat.endswith("*") and name.startswith(pat[:-1]):
            return True
        if name == pat:
            return True
    return False


def load_static(path, only=None):
    """[(texture_path, colour, material name, (N, 8) float32)] grouped by material, in metres.
    only: node names to keep (a trailing * matches a prefix) - for files that hold a set of objects."""
    doc = Document(path)
    worlds = _world_matrices(doc.j)
    groups = {}
    for ni, node in enumerate(doc.j.get("nodes", [])):
        if "mesh" not in node or "skin" in node or not _wanted(node.get("name", ""), only):
            continue
        m = worlds[ni]
        nm = np.linalg.inv(m[:3, :3]).T
        for prim in doc.j["meshes"][node["mesh"]]["primitives"]:
            idx = _triangles(doc, prim)
            if idx is None or len(idx) == 0:
                continue
            a = prim["attributes"]
            pos = doc.accessor(a["POSITION"]).astype(np.float32)
            pos = pos @ m[:3, :3].T + m[:3, 3]
            if "NORMAL" in a:
                nrm = doc.accessor(a["NORMAL"]).astype(np.float32) @ nm.T
            else:
                nrm = np.zeros_like(pos)
            uv = doc.accessor(a["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in a else np.zeros((len(pos), 2), np.float32)
            v = np.concatenate([pos, nrm, uv], axis=1)[idx]
            if "NORMAL" not in a:                           # flat normals
                t3 = v.reshape(-1, 3, 8)
                fn = np.cross(t3[:, 1, :3] - t3[:, 0, :3], t3[:, 2, :3] - t3[:, 0, :3])
                t3[:, :, 3:6] = fn[:, None, :]
                v = t3.reshape(-1, 8)
            n = v[:, 3:6]
            v[:, 3:6] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            if np.linalg.det(m[:3, :3]) < 0:                # mirrored node: keep the winding counter-clockwise
                v = v.reshape(-1, 3, 8)[:, ::-1].reshape(-1, 8)
            mi = prim.get("material")
            key = (doc.image_path(mi), doc.colour(mi), doc.material_name(mi))
            groups.setdefault(key, []).append(v)
    return [(tex, col, name, np.ascontiguousarray(np.concatenate(arrs), np.float32))
            for (tex, col, name), arrs in groups.items()]


# ----------------------------------------------------------------------------- skinned characters
class Clip:
    def __init__(self, name, channels, duration):
        self.name = name
        self.channels = channels          # [(node, path, times, values, interpolation)]
        self.duration = duration


class Pose:
    """One local pose: arrays t (N, 3), r (N, 4 quaternions), s (N, 3); pose[i] = (t, r, s) of one node."""
    __slots__ = ("t", "r", "s")

    def __init__(self, t, r, s):
        self.t, self.r, self.s = t, r, s

    def __len__(self):
        return len(self.t)

    def __getitem__(self, i):
        return self.t[i], self.r[i], self.s[i]


def _unit(q):
    return q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), np.float32(1e-9))


class Skinned:
    """A skinned mesh with its skeleton and animation clips (first skin in the file)."""

    def __init__(self, path):
        doc = Document(path)
        j = doc.j
        self.nodes = j["nodes"]
        self.parent = {}
        for i, n in enumerate(self.nodes):
            for c in n.get("children", []):
                self.parent[c] = i
        self.order = self._topological()
        skin = j["skins"][0]
        self.joints = list(skin["joints"])
        self.joint_names = [self.nodes[i].get("name", str(i)) for i in self.joints]
        if "inverseBindMatrices" in skin:
            ibm = doc.accessor(skin["inverseBindMatrices"]).reshape(-1, 4, 4)
            self.inv_bind = np.ascontiguousarray(np.transpose(ibm, (0, 2, 1)), np.float32)
        else:
            self.inv_bind = np.tile(np.identity(4, np.float32), (len(self.joints), 1, 1))
        self.rest = [(np.asarray(n.get("translation", (0, 0, 0)), np.float32),
                      np.asarray(n.get("rotation", (0, 0, 0, 1)), np.float32),
                      np.asarray(n.get("scale", (1, 1, 1)), np.float32)) for n in self.nodes]
        # the mesh: every primitive of the skinned node(s), as one vertex list
        parts = []
        self.has_uv = False
        self.textures = []                # base colour image per part (or None)
        for ni, node in enumerate(self.nodes):
            if "mesh" not in node or "skin" not in node:
                continue
            for prim in j["meshes"][node["mesh"]]["primitives"]:
                idx = _triangles(doc, prim)
                a = prim["attributes"]
                if idx is None or "JOINTS_0" not in a:
                    continue
                pos = doc.accessor(a["POSITION"]).astype(np.float32)
                nrm = doc.accessor(a["NORMAL"]).astype(np.float32) if "NORMAL" in a else np.zeros_like(pos)
                jts = doc.accessor(a["JOINTS_0"]).astype(np.float32)
                wts = doc.accessor(a["WEIGHTS_0"]).astype(np.float32)
                wts /= np.maximum(wts.sum(axis=1, keepdims=True), 1e-6)
                cols = [pos, nrm, jts, wts]
                if "TEXCOORD_0" in a:                       # columns 14:16 (callers that need 0:14 slice)
                    cols.append(doc.accessor(a["TEXCOORD_0"]).astype(np.float32))
                    self.has_uv = True
                parts.append((doc.material_name(prim.get("material")), np.concatenate(cols, axis=1)[idx]))
                self.textures.append(doc.image_path(prim.get("material")))
        self.parts = parts                # [(material name, (N, 14 or 16) [pos nrm joints weights (uv)])]
        self.clips = {}
        for a in j.get("animations", []):
            chans, dur = [], 0.0
            for ch in a["channels"]:
                tgt = ch["target"]
                if "node" not in tgt or tgt["path"] not in ("translation", "rotation", "scale"):
                    continue
                s = a["samplers"][ch["sampler"]]
                times = doc.accessor(s["input"]).reshape(-1).astype(np.float32)
                vals = doc.accessor(s["output"]).astype(np.float32)
                interp = s.get("interpolation", "LINEAR")
                if interp == "CUBICSPLINE":                 # keep the value, drop the tangents
                    vals = vals.reshape(len(times), 3, -1)[:, 1]
                chans.append((tgt["node"], tgt["path"], times, vals, interp))
                dur = max(dur, float(times[-1]) if len(times) else 0.0)
            self.clips[a.get("name", f"clip{len(self.clips)}")] = Clip(a.get("name", ""), chans, dur)

    def _topological(self):
        order, seen = [], set()

        def visit(i):
            if i in seen:
                return
            if i in self.parent:
                visit(self.parent[i])
            seen.add(i)
            order.append(i)

        for i in range(len(self.nodes)):
            visit(i)
        return order

    BAKE_FPS = 30.0

    def _baked(self, clip_name):
        """The clip resampled at 30 frames a second: arrays (frames, nodes, 3 / 4 / 3). Built once per clip;
        posing is then two array look-ups instead of one Python call per bone (6 ms -> 0.5 ms a person)."""
        cache = self.__dict__.setdefault("_bake", {})
        out = cache.get(clip_name)
        if out is not None:
            return out
        clip = self.clips[clip_name]
        n = max(2, int(math.ceil(clip.duration * self.BAKE_FPS)) + 1)
        grid = np.linspace(0.0, clip.duration, n)
        arrs = [np.repeat(np.stack([r[k] for r in self.rest])[None], n, axis=0).astype(np.float32) for k in range(3)]
        slot = {"translation": 0, "rotation": 1, "scale": 2}
        for node, path, times, vals, interp in clip.channels:
            if len(times) == 1:
                arrs[slot[path]][:, node] = vals[0]
                continue
            v = np.array(vals, np.float32)
            if path == "rotation":                           # neighbouring keys on the same side, so they blend the short way
                flips = np.where(np.sum(v[1:] * v[:-1], axis=1) < 0.0, -1.0, 1.0)
                v[1:] *= np.cumprod(flips)[:, None].astype(np.float32)
            k = np.clip(np.searchsorted(times, grid, side="right") - 1, 0, len(times) - 2)
            a = np.clip((grid - times[k]) / np.maximum(times[k + 1] - times[k], 1e-6), 0.0, 1.0)
            if interp == "STEP":
                a = np.where(a >= 1.0, 1.0, 0.0)
            a = a[:, None].astype(np.float32)
            q = v[k] * (1 - a) + v[k + 1] * a
            if path == "rotation":
                q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)
            arrs[slot[path]][:, node] = q
        out = cache[clip_name] = tuple(arrs)
        return out

    def local_pose(self, clip_name, t, loop=True):
        """Pose (one t, r, s row per node) for a clip at time t (seconds)."""
        clip = self.clips.get(clip_name)
        if clip is None:
            return Pose(*(np.stack([r[k] for r in self.rest]) for k in range(3)))
        T, R, S = self._baked(clip_name)
        if clip.duration > 0:
            t = t % clip.duration if loop else max(0.0, min(t, clip.duration))
            f = t / clip.duration * (len(T) - 1)
        else:
            f = 0.0
        k = min(int(f), len(T) - 2)
        a = np.float32(f - k)
        r0, r1 = R[k], R[k + 1]
        sign = np.where(np.sum(r0 * r1, axis=1, keepdims=True) < 0.0, np.float32(-1.0), np.float32(1.0))
        return Pose(T[k] * (1 - a) + T[k + 1] * a, _unit(r0 * (1 - a) + r1 * sign * a), S[k] * (1 - a) + S[k + 1] * a)

    @staticmethod
    def blend(a, b, w):
        """Mix two local poses (w = weight of b)."""
        if w <= 0.0:
            return a
        if w >= 1.0:
            return b
        w = np.float32(w)
        sign = np.where(np.sum(a.r * b.r, axis=1, keepdims=True) < 0.0, np.float32(-1.0), np.float32(1.0))
        return Pose(a.t * (1 - w) + b.t * w, _unit(a.r * (1 - w) + b.r * sign * w), a.s * (1 - w) + b.s * w)

    def globals(self, pose, overrides=None):
        """World matrix of every node (model space). overrides: {node index: extra local rotation 3x3}."""
        x, y, z, w = pose.r.T
        m = np.zeros((len(pose.t), 4, 4), np.float32)
        m[:, 0, 0], m[:, 0, 1], m[:, 0, 2] = 1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)
        m[:, 1, 0], m[:, 1, 1], m[:, 1, 2] = 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)
        m[:, 2, 0], m[:, 2, 1], m[:, 2, 2] = 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)
        m[:, :3, :3] *= pose.s[:, None, :]
        m[:, :3, 3] = pose.t
        m[:, 3, 3] = 1.0
        if overrides:
            for i, extra in overrides.items():
                m[i, :3, :3] = m[i, :3, :3] @ extra
        for kids, parents in self._levels():                 # one batch of matrix products per generation
            m[kids] = m[parents] @ m[kids]
        return m

    def _levels(self):
        out = self.__dict__.get("_level_list")
        if out is None:
            depth = {}
            for i in self.order:
                depth[i] = depth[self.parent[i]] + 1 if i in self.parent else 0
            out = []
            for d in range(1, max(depth.values(), default=0) + 1):
                kids = [i for i in self.order if depth[i] == d]
                out.append((np.array(kids), np.array([self.parent[i] for i in kids])))
            self._level_list = out
        return out

    def joint_matrices(self, glob):
        return np.ascontiguousarray(np.asarray(glob)[self.joints] @ self.inv_bind, np.float32)

    def node_index(self, name):
        for i, n in enumerate(self.nodes):
            if n.get("name") == name:
                return i
        return None
