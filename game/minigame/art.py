"""The target silhouette, used by both the textures (what you see) and the hit test (what counts).

A target face is a box of width W and height H = ASPECT * W. In face coordinates u, v (0..1, v up)
the shape is measured in units of W:  X = u - 0.5,  Y = v * ASPECT.
"""
import numpy as np

ASPECT = 1.6
RING_CENTRE = 0.62                      # Y of the rings' centre (the chest)
RINGS = (0.075, 0.16, 0.27)             # bullseye, inner, outer radius (units of W)
# zone codes
MISS, EDGE, OUTER, INNER, BULL = 0, 1, 2, 3, 4
ZONE_NAMES = {MISS: "miss", EDGE: "edge", OUTER: "outer", INNER: "inner", BULL: "bull"}


def inside(X, Y):
    """True where (X, Y) is on the silhouette (works on scalars and arrays)."""
    X, Y = np.abs(np.asarray(X, np.float64)), np.asarray(Y, np.float64)
    body = (X <= 0.40) & (Y >= 0.0) & (Y <= 0.98)
    corner = (X > 0.2) & (Y > 0.78)
    body &= ~corner | (np.hypot(X - 0.2, Y - 0.78) <= 0.2)
    neck = (X <= 0.09) & (Y >= 0.9) & (Y <= 1.12)
    head = np.hypot(X, Y - 1.27) <= 0.2
    return body | neck | head


def zone(u, v):
    """Zone code at face coordinates (u, v)."""
    X, Y = np.asarray(u, np.float64) - 0.5, np.asarray(v, np.float64) * ASPECT
    r = np.hypot(X, Y - RING_CENTRE)
    z = np.where(inside(X, Y), EDGE, MISS)
    z = np.where((z > 0) & (r <= RINGS[2]), OUTER, z)
    z = np.where((z > 0) & (r <= RINGS[1]), INNER, z)
    z = np.where((z > 0) & (r <= RINGS[0]), BULL, z)
    return int(z) if np.ndim(z) == 0 else z


def star_inside(u, v):
    """The bonus target: a five-pointed star in a square face."""
    X, Y = np.asarray(u, np.float64) - 0.5, np.asarray(v, np.float64) - 0.5
    r = np.hypot(X, Y)
    sector = 2 * np.pi / 5
    a = (np.arctan2(Y, X) - np.pi / 2) % sector          # 0 at a point of the star
    t = np.abs(a - sector / 2) / (sector / 2)              # 1 at a point, 0 between two points
    return r <= 0.2 + 0.28 * t ** 1.6


# ------------------------------------------------------------------------------------- textures
W_PX, H_PX = 160, 256


def _face_grid(w=W_PX, h=H_PX):
    u = (np.arange(w) + 0.5) / w
    v = (np.arange(h) + 0.5) / h                     # row 0 = the bottom (texture v = 0)
    return np.meshgrid(u, v)


def _grain(shape, seed, amount):
    rng = np.random.default_rng(seed)
    n = rng.standard_normal(shape) * amount
    n += np.repeat(rng.standard_normal((shape[0], 1)) * amount * 0.6, shape[1], axis=1)   # corrugation
    return n


def _rgba(rgb, alpha):
    out = np.zeros(rgb.shape[:2] + (4,), np.uint8)
    out[..., :3] = np.clip(rgb * 255.0, 0, 255).astype(np.uint8)
    out[..., 3] = np.where(alpha, 255, 0).astype(np.uint8)
    return out


def make_target(size, rng):
    u, v = _face_grid()
    X, Y = u - 0.5, v * ASPECT
    on = inside(X, Y)
    base = 0.07 + _grain(u.shape, 3, 0.012)
    rgb = np.stack([base, base, base * 1.05], -1)
    r = np.hypot(X, Y - RING_CENTRE)
    line = np.zeros_like(r, bool)
    for rad in RINGS[1:]:
        line |= np.abs(r - rad) < 0.011
    line |= r <= RINGS[0]
    # a thin white outline round the silhouette (painted edge)
    edge = on & ~inside(X * 1.06, (Y - 0.62) * 1.04 + 0.62)
    paint = line | edge
    rgb[paint] = (0.92, 0.9, 0.85)
    # the "X" in the middle of the bullseye
    rgb[(r <= RINGS[0]) & ((np.abs(X - (Y - RING_CENTRE)) < 0.008) | (np.abs(X + (Y - RING_CENTRE)) < 0.008))] = 0.08
    return _rgba(rgb, on), None


def make_decoy(size, rng):
    """'Do not shoot': a white silhouette with a red cross."""
    u, v = _face_grid()
    X, Y = u - 0.5, v * ASPECT
    on = inside(X, Y)
    base = 0.86 + _grain(u.shape, 4, 0.015)
    rgb = np.stack([base, base, base * 0.97], -1)
    d = Y - RING_CENTRE
    cross = ((np.abs(X - d) < 0.05) | (np.abs(X + d) < 0.05)) & (np.abs(X) < 0.3) & (np.abs(d) < 0.3)
    rgb[cross] = (0.8, 0.06, 0.05)
    return _rgba(rgb, on), None


def make_back(size, rng):
    """The back of a target: plain cardboard."""
    u, v = _face_grid()
    on = inside(u - 0.5, v * ASPECT)
    base = 0.5 + _grain(u.shape, 5, 0.03)
    rgb = np.stack([base * 0.78, base * 0.6, base * 0.42], -1)
    return _rgba(rgb, on), None


def make_bonus(size, rng):
    u, v = _face_grid(128, 128)
    on = star_inside(u, v)
    r = np.hypot(u - 0.5, v - 0.5)
    rgb = np.stack([np.full_like(r, 1.0), 0.85 - r * 0.6, 0.15 + 0.0 * r], -1)
    return _rgba(rgb, on), None


MATERIALS = {
    "gal_target": dict(maker=make_target, size=W_PX, tex_scale=1.0, spec=0.08, shine=10.0, bump=0.0, mode=8, seed=301),
    "gal_decoy":  dict(maker=make_decoy,  size=W_PX, tex_scale=1.0, spec=0.08, shine=10.0, bump=0.0, mode=8, seed=302),
    "gal_back":   dict(maker=make_back,   size=W_PX, tex_scale=1.0, spec=0.02, shine=8.0,  bump=0.0, mode=8, seed=303),
    "gal_bonus":  dict(maker=make_bonus,  size=128,  tex_scale=1.0, spec=0.30, shine=20.0, bump=0.0, mode=8, seed=304),
}
