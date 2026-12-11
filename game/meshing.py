"""Pure-NumPy mesh helpers: unit cube data and box -> vertex conversion.

Static room geometry is merged into one vertex array per (room, material), so a
whole furnished room costs only a handful of draw calls.
Vertex layout: position(3) normal(3) tint(3) = 9 floats.
"""
import numpy as np

CUBE = np.array([
    -0.5, -0.5, -0.5, 0, 0, -1,   0.5, -0.5, -0.5, 0, 0, -1,   0.5, 0.5, -0.5, 0, 0, -1,
    0.5, 0.5, -0.5, 0, 0, -1,    -0.5, 0.5, -0.5, 0, 0, -1,   -0.5, -0.5, -0.5, 0, 0, -1,
    -0.5, -0.5, 0.5, 0, 0, 1,     0.5, -0.5, 0.5, 0, 0, 1,     0.5, 0.5, 0.5, 0, 0, 1,
    0.5, 0.5, 0.5, 0, 0, 1,      -0.5, 0.5, 0.5, 0, 0, 1,    -0.5, -0.5, 0.5, 0, 0, 1,
    -0.5, 0.5, 0.5, -1, 0, 0,    -0.5, 0.5, -0.5, -1, 0, 0,   -0.5, -0.5, -0.5, -1, 0, 0,
    -0.5, -0.5, -0.5, -1, 0, 0,  -0.5, -0.5, 0.5, -1, 0, 0,   -0.5, 0.5, 0.5, -1, 0, 0,
    0.5, 0.5, 0.5, 1, 0, 0,       0.5, 0.5, -0.5, 1, 0, 0,     0.5, -0.5, -0.5, 1, 0, 0,
    0.5, -0.5, -0.5, 1, 0, 0,     0.5, -0.5, 0.5, 1, 0, 0,     0.5, 0.5, 0.5, 1, 0, 0,
    -0.5, -0.5, -0.5, 0, -1, 0,   0.5, -0.5, -0.5, 0, -1, 0,   0.5, -0.5, 0.5, 0, -1, 0,
    0.5, -0.5, 0.5, 0, -1, 0,    -0.5, -0.5, 0.5, 0, -1, 0,   -0.5, -0.5, -0.5, 0, -1, 0,
    -0.5, 0.5, -0.5, 0, 1, 0,     0.5, 0.5, -0.5, 0, 1, 0,     0.5, 0.5, 0.5, 0, 1, 0,
    0.5, 0.5, 0.5, 0, 1, 0,      -0.5, 0.5, 0.5, 0, 1, 0,    -0.5, 0.5, -0.5, 0, 1, 0,
], dtype=np.float32)


def _fix_winding(cube):
    """Make every triangle counter-clockwise seen from outside (so back faces can be culled)."""
    v = cube.reshape(-1, 6).copy()
    for i in range(0, len(v), 3):
        a, b, c = v[i, :3], v[i + 1, :3], v[i + 2, :3]
        if np.dot(np.cross(b - a, c - a), v[i, 3:]) < 0:
            v[[i + 1, i + 2]] = v[[i + 2, i + 1]]
    return np.ascontiguousarray(v.reshape(-1), dtype=np.float32)


CUBE = _fix_winding(CUBE)
_UNIT = CUBE.reshape(36, 6)


def box_mesh(center, size, tint=(1.0, 1.0, 1.0)):
    """36 world-space vertices for an axis-aligned box."""
    v = np.empty((36, 9), np.float32)
    v[:, 0:3] = _UNIT[:, 0:3] * np.asarray(size, np.float32) + np.asarray(center, np.float32)
    v[:, 3:6] = _UNIT[:, 3:6]
    v[:, 6:9] = tint
    return v


def merge(boxes):
    """boxes: iterable of (center, size, tint) -> one (N, 9) float32 array."""
    parts = [box_mesh(c, s, t) for c, s, t in boxes]
    return np.concatenate(parts) if parts else np.zeros((0, 9), np.float32)
