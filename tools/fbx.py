"""Reader for binary FBX files (Kaydara FBX Binary 7.x) - plain data only, no code is run.

Used by tools/import_fbx_character.py to convert Mixamo / Renderpeople characters and their animation
clips into one .glb the game can load (the game itself never reads FBX).

    doc = FbxDoc("Idle.fbx")
    doc.objects            {id: Node}  (Geometry, Model, Deformer, AnimationCurve, ...)
    doc.children(id)       [(child id, property name or None)]
    doc.parents(id)        [(parent id, property name or None)]

A Node has .name, .props (list of values), .kids (list of Node), .find(name), .find_all(name).
"""
import struct
import zlib

import numpy as np

_ARRAY = {b"f": np.float32, b"d": np.float64, b"l": np.int64, b"i": np.int32, b"b": np.uint8}
MAGIC = b"Kaydara FBX Binary  \x00"


class Node:
    __slots__ = ("name", "props", "kids")

    def __init__(self, name, props, kids):
        self.name, self.props, self.kids = name, props, kids

    def find(self, name):
        for k in self.kids:
            if k.name == name:
                return k
        return None

    def find_all(self, name):
        return [k for k in self.kids if k.name == name]

    def value(self, name, default=None):
        k = self.find(name)
        return k.props[0] if k is not None and k.props else default

    def properties70(self):
        """{name: values} from a Properties70 block (P records: name, type, label, flags, values...)."""
        out = {}
        p70 = self.find("Properties70")
        if p70 is not None:
            for p in p70.find_all("P"):
                out[p.props[0]] = p.props[4:]
        return out

    def __repr__(self):
        return f"Node({self.name}, {len(self.props)} props, {len(self.kids)} kids)"


class FbxDoc:
    def __init__(self, path):
        with open(path, "rb") as f:
            data = f.read()
        if not data.startswith(MAGIC):
            raise ValueError(f"{path}: not a binary FBX file (ASCII FBX is not supported)")
        self.version = struct.unpack_from("<I", data, 23)[0]
        self._wide = self.version >= 7500
        self._data = data
        pos = 27
        self.top = []
        while True:
            node, pos = self._node(pos)
            if node is None:
                break
            self.top.append(node)
        del self._data
        self.objects = {}
        objs = self.section("Objects")
        for o in (objs.kids if objs is not None else []):
            if o.props:
                self.objects[o.props[0]] = o
        self._kids, self._parents = {}, {}
        con = self.section("Connections")
        for c in (con.kids if con is not None else []):
            kind, child, parent = c.props[0], c.props[1], c.props[2]
            prop = c.props[3] if kind == "OP" and len(c.props) > 3 else None
            self._kids.setdefault(parent, []).append((child, prop))
            self._parents.setdefault(child, []).append((parent, prop))

    # ---------------------------------------------------------------- parsing
    def _node(self, pos):
        d = self._data
        if self._wide:
            end, nprops, plen = struct.unpack_from("<QQQ", d, pos)
            pos += 24
        else:
            end, nprops, plen = struct.unpack_from("<III", d, pos)
            pos += 12
        nlen = d[pos]
        pos += 1
        if end == 0:
            return None, pos + nlen
        name = d[pos:pos + nlen].decode("ascii", "replace")
        pos += nlen
        props = []
        for _ in range(nprops):
            v, pos = self._prop(pos)
            props.append(v)
        kids = []
        null = 25 if self._wide else 13
        while pos < end - (null if end - pos >= null else 0):
            k, npos = self._node(pos)
            if k is None:
                pos = npos
                break
            kids.append(k)
            pos = npos
        return Node(name, props, kids), end

    def _prop(self, pos):
        d = self._data
        t = d[pos:pos + 1]
        pos += 1
        if t == b"Y":
            return struct.unpack_from("<h", d, pos)[0], pos + 2
        if t == b"C":
            return bool(d[pos]), pos + 1
        if t == b"I":
            return struct.unpack_from("<i", d, pos)[0], pos + 4
        if t == b"F":
            return struct.unpack_from("<f", d, pos)[0], pos + 4
        if t == b"D":
            return struct.unpack_from("<d", d, pos)[0], pos + 8
        if t == b"L":
            return struct.unpack_from("<q", d, pos)[0], pos + 8
        if t in (b"S", b"R"):
            n = struct.unpack_from("<I", d, pos)[0]
            raw = d[pos + 4:pos + 4 + n]
            if t == b"S":
                # "Name\x00\x01Class" -> "Name"
                s = raw.split(b"\x00\x01")[0].decode("utf-8", "replace")
                return s, pos + 4 + n
            return bytes(raw), pos + 4 + n
        if t in _ARRAY:
            count, enc, clen = struct.unpack_from("<III", d, pos)
            pos += 12
            raw = d[pos:pos + clen]
            if enc == 1:
                raw = zlib.decompress(raw)
            arr = np.frombuffer(raw, _ARRAY[t], count).copy()
            return arr, pos + clen
        raise ValueError(f"unknown FBX property type {t!r} at {pos - 1}")

    # ---------------------------------------------------------------- queries
    def section(self, name):
        for n in self.top:
            if n.name == name:
                return n
        return None

    def children(self, oid):
        return self._kids.get(oid, [])

    def parents(self, oid):
        return self._parents.get(oid, [])

    def of_type(self, node_name, subclass=None):
        """Objects with this record name (and the last props entry == subclass, if given)."""
        out = []
        for oid, o in self.objects.items():
            if o.name == node_name and (subclass is None or (o.props and o.props[-1] == subclass)):
                out.append((oid, o))
        return out

    def global_settings(self):
        gs = self.section("GlobalSettings")
        return gs.properties70() if gs is not None else {}
