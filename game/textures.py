"""Procedural, seamlessly tiling textures generated with NumPy.

No image files are needed: every texture (and its bump/normal map) is
synthesised at start-up from layered value noise. Textures are designed in
(u, v) space where v = 0 is the BOTTOM row, which matches OpenGL's convention.
Image files in assets/textures/ replace generated textures by material name (see below).
"""
import json
import os

import numpy as np


# --------------------------------------------------------------------------
# Noise helpers
# --------------------------------------------------------------------------
def tile_noise(size, cells, rng):
    """Periodic value noise: `cells` x `cells` random lattice, smooth-interpolated."""
    g = rng.random((cells, cells)).astype(np.float32)
    p = np.arange(size, dtype=np.float32) * (cells / size)
    i0 = np.floor(p).astype(np.int32)
    f = p - i0
    f = f * f * (3.0 - 2.0 * f)
    i1 = (i0 + 1) % cells
    i0 = i0 % cells
    gx = g[:, i0] * (1.0 - f) + g[:, i1] * f
    return gx[i0, :] * (1.0 - f)[:, None] + gx[i1, :] * f[:, None]


def fbm(size, rng, octaves=5, base=4, gain=0.5):
    """Fractal Brownian motion built from several tile_noise octaves (0..1)."""
    total = np.zeros((size, size), np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        cells = min(base * (2 ** o), size)
        total += amp * tile_noise(size, cells, rng)
        norm += amp
        amp *= gain
    return total / norm


def smooth1d(rng, size, cells):
    g = rng.random(cells).astype(np.float32)
    p = np.arange(size, dtype=np.float32) * (cells / size)
    i0 = np.floor(p).astype(np.int32)
    f = p - i0
    f = f * f * (3.0 - 2.0 * f)
    return g[i0 % cells] * (1.0 - f) + g[(i0 + 1) % cells] * f


def _grid(size):
    c = (np.arange(size, dtype=np.float32) + 0.5) / size
    u, v = np.meshgrid(c, c)          # u along columns, v along rows
    return u, v


def _smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _smear(a, length, axis):
    acc = np.zeros_like(a)
    for k in range(length):
        acc += np.roll(a, k, axis=axis)
    return acc / length


def _to_u8(a):
    return (np.clip(a, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


def _speckle(col, rng, amount=0.10):
    size = col.shape[0]
    s = 1.0 + (rng.random((size, size)).astype(np.float32) - 0.5) * amount
    return col * s[..., None]


def height_to_normal(h, strength):
    """Tangent-space normal map (uint8 RGB) from a height field, wrap-around safe."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5
    nx, ny = -dx * strength, -dy * strength
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    n = np.stack([nx * inv, ny * inv, nz * inv], axis=-1)
    return _to_u8(n * 0.5 + 0.5)


# --------------------------------------------------------------------------
# Texture makers: each returns (albedo uint8 HxWx3|4, height float HxW | None)
# --------------------------------------------------------------------------
def make_wall(size, rng):
    u, v = _grid(size)
    n1 = fbm(size, rng, 6, 4)
    n2 = fbm(size, rng, 5, 8)
    n3 = fbm(size, rng, 4, 3)
    base = 0.24 + 0.20 * n1
    col = np.stack([base * 0.95, base * 1.02, base * 0.98], axis=-1)

    seam = (np.exp(-(np.minimum(u, 1 - u) / 0.006) ** 2)
            + np.exp(-(np.minimum(v, 1 - v) / 0.006) ** 2)
            + 0.5 * np.exp(-((v - 0.5) / 0.004) ** 2))
    seam = np.clip(seam, 0.0, 1.0)

    streaks = _smear(tile_noise(size, 40, rng), size // 3, 0)
    stain = _smoothstep(0.51, 0.60, streaks) * (0.35 + 0.65 * v)
    grime = (1.0 - v) ** 3 * 0.45 * (0.4 + n2)
    crack = np.exp(-(np.abs(n3 - 0.5) / 0.006) ** 2) * _smoothstep(0.52, 0.62, n2)

    shade = 1.0 - 0.6 * stain - grime - 0.65 * seam - 0.85 * crack
    col = _speckle(col * np.clip(shade, 0.05, 1.2)[..., None], rng)
    height = 0.5 + 0.30 * n2 + 0.25 * n1 - 0.5 * seam - 0.4 * crack
    return _to_u8(col), height


def make_floor(size, rng):
    u, v = _grid(size)
    t = 4
    n1 = fbm(size, rng, 6, 4)
    n2 = fbm(size, rng, 5, 8)
    n3 = fbm(size, rng, 4, 3)
    iu = np.minimum((u * t).astype(np.int32), t - 1)
    iv = np.minimum((v * t).astype(np.int32), t - 1)
    tone = rng.random((t, t)).astype(np.float32)[iv, iu]
    fu, fv = (u * t) % 1.0, (v * t) % 1.0
    edge = np.minimum(np.minimum(fu, 1 - fu), np.minimum(fv, 1 - fv))
    grout = 1.0 / (1.0 + np.exp((edge - 0.035) / 0.007))
    checker = ((iu + iv) % 2).astype(np.float32)

    base = 0.17 + 0.09 * tone + 0.03 * checker + 0.12 * (n1 - 0.5)
    col = np.stack([base * 0.92, base * 0.98, base * 0.95], axis=-1)
    dirt = _smoothstep(0.45, 0.70, n2) * 0.5
    crack = np.exp(-(np.abs(n3 - 0.5) / 0.005) ** 2) * _smoothstep(0.50, 0.60, n1)
    shade = 1.0 - 0.8 * grout - dirt - 0.8 * crack
    col = _speckle(col * np.clip(shade, 0.04, 1.2)[..., None], rng)
    height = 0.6 + 0.1 * tone - 0.6 * grout + 0.2 * (n2 - 0.5) - 0.4 * crack
    return _to_u8(col), height


def make_ceiling(size, rng):
    u, v = _grid(size)
    n1 = fbm(size, rng, 6, 4)
    n2 = fbm(size, rng, 5, 6)
    base = 0.09 + 0.10 * n1
    col = np.stack([base * 0.95, base * 1.0, base * 1.05], axis=-1)
    fu, fv = (u * 2) % 1.0, (v * 2) % 1.0
    edge = np.minimum(np.minimum(fu, 1 - fu), np.minimum(fv, 1 - fv))
    seam = np.exp(-(edge / 0.012) ** 2)
    mold = _smoothstep(0.55, 0.70, n2)
    col = col * (1.0 - 0.7 * seam - 0.4 * mold)[..., None]
    col[..., 1] += 0.02 * mold                       # faint green mould
    height = 0.5 + 0.2 * n1 - 0.5 * seam
    return _to_u8(_speckle(col, rng)), height


def make_wood(size, rng):
    u, v = _grid(size)
    n1 = fbm(size, rng, 5, 4)
    n2 = fbm(size, rng, 4, 16)
    planks = 4
    pid = np.minimum((v * planks).astype(np.int32), planks - 1)
    tone = rng.random(planks).astype(np.float32)[pid]
    fv = (v * planks) % 1.0
    seam = np.exp(-(np.minimum(fv, 1 - fv) / 0.03) ** 2)
    grain = 0.5 + 0.5 * np.sin((v * 48 + 7 * n1 + tone * 20 + 2 * n2) * np.pi)

    base = 0.33 * (0.55 + 0.45 * grain) * (0.75 + 0.5 * tone) * (0.8 + 0.4 * n1)
    col = np.stack([base * 1.0, base * 0.66, base * 0.40], axis=-1)
    height = 0.5 + 0.25 * grain * (1 - seam) - 0.5 * seam
    for k in range(planks):                          # nails near the plank ends
        for u0 in (0.07, 0.93):
            d = np.hypot(u - u0, v - (k + 0.5) / planks)
            nail = np.exp(-(d / 0.012) ** 2)
            col *= (1.0 - 0.6 * nail)[..., None]
            height += 0.3 * nail
    col *= (1.0 - 0.8 * seam)[..., None]
    return _to_u8(_speckle(col, rng, 0.06)), height


def make_metal(size, rng):
    u, v = _grid(size)
    n1 = fbm(size, rng, 6, 4)
    n2 = fbm(size, rng, 5, 6)
    n3 = fbm(size, rng, 5, 3)
    brush = _smear(tile_noise(size, 64, rng), size // 10, 1)
    base = 0.20 + 0.10 * n1 + 0.08 * (brush - 0.5)
    col = np.stack([base * 0.85, base * 0.95, base * 1.10], axis=-1)

    rust = _smoothstep(0.50, 0.66, n2) * _smoothstep(0.35, 0.60, n3)
    rust_col = np.stack([0.42 * np.ones_like(n1), 0.19 * np.ones_like(n1),
                         0.07 * np.ones_like(n1)], axis=-1) * (0.5 + 0.9 * n1)[..., None]
    r = (rust * 0.85)[..., None]
    col = col * (1.0 - r) + rust_col * r

    seam = (np.exp(-(np.minimum(u, 1 - u) / 0.008) ** 2)
            + np.exp(-(np.minimum(v, 1 - v) / 0.008) ** 2)
            + 0.6 * np.exp(-((v - 0.5) / 0.006) ** 2))
    seam = np.clip(seam, 0.0, 1.0)
    bolt = np.zeros_like(n1)
    for cu in (0.07, 0.93):
        for cv in (0.07, 0.93):
            bolt += np.exp(-(np.hypot(u - cu, v - cv) / 0.018) ** 2)
    col = col * (1.0 - 0.6 * seam)[..., None] + 0.10 * bolt[..., None]
    height = 0.55 + 0.1 * brush - 0.5 * seam + 0.3 * bolt + 0.2 * rust * (n1 - 0.5)
    return _to_u8(_speckle(col, rng, 0.06)), height


def make_skin(size, rng):
    n1 = fbm(size, rng, 6, 4)
    n2 = fbm(size, rng, 5, 8)
    n3 = fbm(size, rng, 4, 3)
    base = 0.05 + 0.07 * n1
    col = np.stack([base * 1.1, base * 0.85, base * 0.95], axis=-1)
    vein = np.exp(-(np.abs(n3 - 0.5) / 0.012) ** 2)
    col = col + vein[..., None] * np.array([0.22, 0.02, 0.03], np.float32)
    col = col + 0.05 * _smoothstep(0.55, 0.75, n2)[..., None]
    height = 0.5 + 0.4 * n2 - 0.3 * vein
    return _to_u8(col), height


def make_blood(size, rng):
    u, v = _grid(size)
    n1 = fbm(size, rng, 5, 4)
    n2 = fbm(size, rng, 6, 8)
    r = np.hypot(u - 0.5, v - 0.5)
    blob = (0.50 - r * 1.2) + (n1 - 0.5) * 0.9
    alpha = np.clip(blob * 6.0, 0.0, 1.0)

    cols = smooth1d(rng, size, 48)                   # drips run toward v = 0 (down)
    length = np.clip((cols - 0.68) / 0.32, 0.0, 1.0) * 0.34
    drip = (v < 0.5) & (v > 0.5 - length[None, :]) & (np.abs(u - 0.5) < 0.30)
    alpha = np.maximum(alpha, drip.astype(np.float32) * 0.9)
    drops = _smoothstep(0.66, 0.72, n2) * (r < 0.48)
    alpha = np.maximum(alpha, drops * 0.8) * (r < 0.5)

    shade = 0.55 + 0.9 * n1
    col = np.stack([0.30 * shade, 0.010 * shade, 0.012 * shade], axis=-1)
    rgba = np.dstack([_to_u8(col), _to_u8(alpha)])
    return rgba, None



# --------------------------------------------------------------------------
# House materials (Phase 1)
# --------------------------------------------------------------------------
def make_wallpaper(size, rng, variant=0):
    """Aged wallpaper above a dark wood dado. v=0 is the floor line."""
    u, v = _grid(size)
    n1 = fbm(size, rng, 6, 4)
    n2 = fbm(size, rng, 5, 8)
    if variant == 0:                                   # dusty red damask lattice
        base = np.array([0.30, 0.075, 0.08], np.float32)
        pat = 0.5 + 0.5 * np.sin(u * np.pi * 12) * np.sin(v * np.pi * 12)
    elif variant == 1:                                 # green stripes
        base = np.array([0.12, 0.22, 0.15], np.float32)
        pat = 0.5 + 0.5 * np.tanh(4.0 * np.sin(u * np.pi * 16))
    else:                                              # yellow floral dots
        base = np.array([0.38, 0.33, 0.16], np.float32)
        pat = _smoothstep(0.60, 0.68, fbm(size, rng, 3, 12))
    col = base * (0.78 + 0.40 * pat)[..., None] * (0.75 + 0.5 * n1)[..., None]

    streaks = _smear(tile_noise(size, 36, rng), size // 3, 0)
    stain = _smoothstep(0.51, 0.60, streaks) * (0.3 + 0.7 * v)
    peel = _smoothstep(0.70, 0.76, n2)
    col = col * (1.0 - 0.55 * stain)[..., None]
    col = col * (1.0 - peel[..., None]) + np.array([0.30, 0.29, 0.26], np.float32) * peel[..., None]

    dado_top = 0.42
    panel = (u * 8) % 1.0
    groove = np.exp(-(np.minimum(panel, 1 - panel) / 0.02) ** 2)
    wood = np.array([0.17, 0.105, 0.065], np.float32) * (0.7 + 0.6 * n1)[..., None]
    wood = wood * (1.0 - 0.7 * groove)[..., None]
    rail = np.exp(-(((v - dado_top - 0.02) / 0.022) ** 2))[..., None]
    wood = wood * (1 - rail) + np.array([0.32, 0.21, 0.12], np.float32) * rail
    col = np.where((v < dado_top + 0.04)[..., None], wood, col)
    col = col * (1.0 - 0.8 * (1 - v) ** 4 * (0.4 + n2))[..., None]
    height = 0.5 + 0.08 * pat - 0.3 * groove * (v < dado_top) + 0.2 * rail[..., 0] + 0.1 * n2
    return _to_u8(_speckle(col, rng, 0.08)), height


def make_brick(size, rng):
    u, v = _grid(size)
    n1 = fbm(size, rng, 6, 4)
    n2 = fbm(size, rng, 5, 6)
    rows, per = 8, 4
    row = np.minimum((v * rows).astype(np.int32), rows - 1)
    off = (row % 2) * 0.5
    bu = (u * per + off) % 1.0
    fv = (v * rows) % 1.0
    bi = (np.floor(u * per + off).astype(np.int32)) % per
    rnd = rng.random((rows, per)).astype(np.float32)[row, bi]
    ev = np.minimum(fv, 1 - fv)
    eu = np.minimum(bu, 1 - bu)
    mortar = np.clip(1.0 / (1.0 + np.exp((eu - 0.05) / 0.012)) + 1.0 / (1.0 + np.exp((ev - 0.10) / 0.025)), 0, 1)
    brick = np.stack([0.30 * np.ones_like(n1), 0.12 * np.ones_like(n1), 0.085 * np.ones_like(n1)], -1)
    brick = brick * (0.55 + 0.8 * rnd)[..., None] * (0.7 + 0.5 * n1)[..., None]
    col = brick * (1 - mortar[..., None]) + np.array([0.16, 0.15, 0.14], np.float32) * mortar[..., None]
    grime = _smoothstep(0.5, 0.75, n2) * 0.5 + (1 - v) ** 3 * 0.3
    col = col * (1.0 - grime)[..., None]
    height = 0.7 - 0.6 * mortar + 0.15 * n1
    return _to_u8(_speckle(col, rng, 0.10)), height


def make_tile(size, rng):
    u, v = _grid(size)
    t = 6
    n1 = fbm(size, rng, 6, 4)
    n2 = fbm(size, rng, 5, 8)
    n3 = fbm(size, rng, 4, 3)
    iu = np.minimum((u * t).astype(np.int32), t - 1)
    iv = np.minimum((v * t).astype(np.int32), t - 1)
    tone = rng.random((t, t)).astype(np.float32)[iv, iu]
    fu, fv = (u * t) % 1.0, (v * t) % 1.0
    edge = np.minimum(np.minimum(fu, 1 - fu), np.minimum(fv, 1 - fv))
    grout = 1.0 / (1.0 + np.exp((edge - 0.04) / 0.008))
    base = 0.30 + 0.08 * tone + 0.08 * (n1 - 0.5)
    col = np.stack([base * 0.97, base * 1.0, base * 0.96], -1)
    stain = _smoothstep(0.5, 0.72, n2)
    col = col * (1 - 0.6 * stain)[..., None] + np.array([0.10, 0.06, 0.03], np.float32) * stain[..., None] * 0.6
    crack = np.exp(-(np.abs(n3 - 0.5) / 0.005) ** 2) * _smoothstep(0.5, 0.6, n1)
    col = col * (1 - 0.85 * grout - 0.8 * crack)[..., None].clip(0.05, 1.2)
    height = 0.6 - 0.6 * grout - 0.3 * crack + 0.05 * tone
    return _to_u8(_speckle(col, rng, 0.06)), height


def make_woodfloor(size, rng):
    u, v = _grid(size)
    n1 = fbm(size, rng, 5, 4)
    n2 = fbm(size, rng, 5, 8)
    planks = 8
    pid = np.minimum((v * planks).astype(np.int32), planks - 1)
    off = rng.random(planks).astype(np.float32)[pid]
    tone = rng.random(planks).astype(np.float32)[pid]
    ju = (u * 2 + off) % 1.0
    fv = (v * planks) % 1.0
    gap = np.exp(-(np.minimum(fv, 1 - fv) / 0.03) ** 2)
    joint = np.exp(-(np.minimum(ju, 1 - ju) / 0.01) ** 2)
    grain = 0.5 + 0.5 * np.sin((fv * 10 + 5 * n1 + tone * 20) * np.pi)
    base = np.stack([0.20 * np.ones_like(n1), 0.115 * np.ones_like(n1), 0.065 * np.ones_like(n1)], -1)
    col = base * (0.6 + 0.6 * tone)[..., None] * (0.8 + 0.4 * grain)[..., None] * (0.7 + 0.6 * n2)[..., None]
    col = col * (1 - 0.8 * np.clip(gap + joint, 0, 1))[..., None]
    height = 0.5 + 0.1 * grain - 0.5 * np.clip(gap + joint, 0, 1)
    return _to_u8(_speckle(col, rng, 0.06)), height


def make_carpet(size, rng):
    u, v = _grid(size)
    n1 = fbm(size, rng, 5, 4)
    n2 = fbm(size, rng, 5, 8)
    fibre = rng.random((size, size)).astype(np.float32)
    pat = 0.5 + 0.5 * np.sin(u * 2 * np.pi * 4) * np.sin(v * 2 * np.pi * 4)
    base = np.array([0.20, 0.045, 0.05], np.float32)
    col = base * (0.75 + 0.3 * pat)[..., None] * (0.8 + 0.4 * n1)[..., None] * (0.85 + 0.3 * fibre)[..., None]
    stain = _smoothstep(0.55, 0.72, n2)
    col = col * (1 - 0.6 * stain)[..., None]
    return _to_u8(col), 0.5 + 0.15 * fibre


def make_siding(size, rng):
    u, v = _grid(size)
    n1 = fbm(size, rng, 6, 4)
    n2 = fbm(size, rng, 5, 6)
    boards = 10
    fv = (v * boards) % 1.0
    shade = 0.55 + 0.45 * _smoothstep(0.0, 0.3, fv)
    base = 0.22 + 0.10 * n1
    col = np.stack([base * 0.92, base * 1.0, base * 0.94], -1) * shade[..., None]
    streak = _smear(tile_noise(size, 48, rng), size // 12, 1)
    col = col * (0.8 + 0.4 * streak)[..., None]
    moss = _smoothstep(0.55, 0.72, n2) * (1 - v) * 0.8
    col = col * (1 - moss[..., None]) + np.array([0.05, 0.10, 0.04], np.float32) * moss[..., None]
    seam = np.exp(-(np.minimum(fv, 1 - fv) / 0.02) ** 2)
    height = 0.5 + 0.4 * shade - 0.2 * seam + 0.1 * n1
    return _to_u8(_speckle(col, rng, 0.08)), height


def make_dirt(size, rng):
    n1 = fbm(size, rng, 6, 4)
    n2 = fbm(size, rng, 5, 8)
    n3 = fbm(size, rng, 4, 12)
    base = np.array([0.09, 0.075, 0.055], np.float32)
    col = base * (0.6 + 0.8 * n1)[..., None]
    leaf = _smoothstep(0.58, 0.70, n2)
    col = col * (1 - leaf[..., None]) + np.array([0.07, 0.055, 0.03], np.float32) * leaf[..., None]
    grass = _smoothstep(0.60, 0.72, n3)
    col = col * (1 - grass[..., None]) + np.array([0.04, 0.085, 0.035], np.float32) * grass[..., None]
    pebble = (rng.random((size, size)) > 0.985).astype(np.float32) * 0.12
    return _to_u8(col + pebble[..., None]), 0.5 + 0.3 * n2 + 0.2 * n1


def make_bark(size, rng):
    ridge = _smear(tile_noise(size, 24, rng), size // 2, 0)
    n2 = fbm(size, rng, 5, 8)
    base = np.array([0.11, 0.085, 0.065], np.float32)
    col = base * (0.4 + 1.2 * ridge)[..., None] * (0.7 + 0.5 * n2)[..., None]
    moss = _smoothstep(0.58, 0.72, n2) * 0.7
    col = col * (1 - moss[..., None]) + np.array([0.04, 0.08, 0.035], np.float32) * moss[..., None]
    return _to_u8(col), 0.3 + 0.7 * ridge


def make_shingle(size, rng):
    u, v = _grid(size)
    n1 = fbm(size, rng, 5, 4)
    rows, per = 10, 6
    row = np.minimum((v * rows).astype(np.int32), rows - 1)
    bu = (u * per + (row % 2) * 0.5) % 1.0
    bi = np.floor(u * per + (row % 2) * 0.5).astype(np.int32) % per
    rnd = rng.random((rows, per)).astype(np.float32)[row, bi]
    fv = (v * rows) % 1.0
    gap = np.clip(np.exp(-(np.minimum(bu, 1 - bu) / 0.03) ** 2) + np.exp(-(fv / 0.06) ** 2), 0, 1)
    col = np.array([0.10, 0.10, 0.11], np.float32) * (0.55 + 0.8 * rnd)[..., None] * (0.7 + 0.5 * n1)[..., None]
    col = col * (1 - 0.8 * gap)[..., None]
    return _to_u8(col), 0.5 + 0.3 * fv - 0.4 * gap


def make_door(size, rng):
    """Panelled wooden door. Mapped once across the whole leaf (u=width, v=height)."""
    u, v = _grid(size)
    n1 = fbm(size, rng, 5, 4)
    grain = 0.5 + 0.5 * np.sin((u * 30 + 6 * n1) * np.pi)
    col = np.array([0.27, 0.165, 0.095], np.float32) * (0.65 + 0.5 * grain)[..., None] * (0.8 + 0.4 * n1)[..., None]
    for cu in (0.30, 0.70):                      # two columns x three rows of raised panels
        for (v0, v1) in ((0.06, 0.30), (0.36, 0.64), (0.70, 0.94)):
            inside = (np.abs(u - cu) < 0.16) & (v > v0) & (v < v1)
            edge = np.minimum.reduce([np.abs(u - (cu - 0.16)), np.abs(u - (cu + 0.16)),
                                      np.abs(v - v0), np.abs(v - v1)])
            col = np.where(inside[..., None], col * (0.72 + 2.0 * np.clip(0.03 - edge, 0, 0.03))[..., None], col)
    handle = np.exp(-(np.hypot(u - 0.88, v - 0.48) / 0.022) ** 2)[..., None]
    col = col * (1 - handle) + np.array([0.75, 0.55, 0.18], np.float32) * handle
    return _to_u8(col), None


def make_painting(size, rng, variant=0):
    """Framed oil painting. Variant 0: a pale portrait, variant 1: moonlit forest."""
    u, v = _grid(size)
    n1 = fbm(size, rng, 5, 6)
    border = np.minimum.reduce([u, 1 - u, v, 1 - v])
    frame = border < 0.07
    inner = border < 0.095
    if variant == 0:
        canvas = np.stack([0.05 * np.ones_like(u), 0.04 * np.ones_like(u), 0.035 * np.ones_like(u)], -1)
        canvas = canvas * (0.6 + 0.8 * n1)[..., None]
        face = ((u - 0.5) / 0.17) ** 2 + ((v - 0.56) / 0.23) ** 2
        skin = _smoothstep(1.0, 0.7, face)
        skin_col = np.array([0.46, 0.38, 0.32], np.float32) * (0.7 + 0.5 * n1)[..., None]
        canvas = canvas * (1 - skin[..., None]) + skin_col * skin[..., None]
        for ex in (0.44, 0.56):
            eye = np.exp(-(((u - ex) / 0.025) ** 2 + ((v - 0.62) / 0.018) ** 2))
            canvas = canvas * (1 - eye[..., None])
        mouth = np.exp(-(((u - 0.5) / 0.05) ** 2 + ((v - 0.45) / 0.008) ** 2))
        canvas = canvas * (1 - 0.8 * mouth[..., None])
        shoulders = _smoothstep(0.0, 0.05, 0.28 - np.abs(u - 0.5) * (1.6 - v)) * (v < 0.36)
        canvas = canvas + shoulders[..., None] * 0.04
    else:
        sky = np.stack([0.03 + 0.05 * v, 0.05 + 0.07 * v, 0.09 + 0.10 * v], -1)
        canvas = sky * (0.7 + 0.6 * n1)[..., None]
        moon = _smoothstep(0.075, 0.06, np.hypot(u - 0.7, v - 0.75))
        canvas = canvas * (1 - moon[..., None]) + np.array([0.7, 0.72, 0.6], np.float32) * moon[..., None]
        ridge = tile_noise(size, 12, rng)[0]
        tree = v < (0.22 + 0.18 * ridge[None, :] * (1 + np.sin(u * 60) * 0.3))
        canvas = np.where(tree[..., None], 0.012, canvas)
    crack = np.exp(-(np.abs(fbm(size, rng, 4, 3) - 0.5) / 0.006) ** 2)
    canvas = canvas * (1 - 0.5 * crack[..., None])
    gold = np.array([0.34, 0.24, 0.08], np.float32) * (0.6 + 0.8 * n1)[..., None]
    col = np.where(frame[..., None], gold, canvas)
    col = np.where((inner & ~frame)[..., None], col * 0.3, col)
    return _to_u8(col), None


def make_sky(size, rng):
    return _to_u8(np.ones((size, size, 3), np.float32)), None


# name -> settings. mode: 0 world box-projection (+bump), 1 object-space, 2 decal,
# 3 = unlit without fog (stars and moon), 4 = unlit with fog (lamps, signs, road paint)
MATERIALS = {
    "wall":    dict(maker=make_wall,    size=512, tex_scale=2.0, spec=0.10, shine=12.0, bump=55.0, mode=0, seed=11),
    "floor":   dict(maker=make_floor,   size=512, tex_scale=2.0, spec=0.45, shine=28.0, bump=45.0, mode=0, seed=12),
    "ceiling": dict(maker=make_ceiling, size=256, tex_scale=2.0, spec=0.05, shine=8.0,  bump=30.0, mode=0, seed=13),
    "wood":    dict(maker=make_wood,    size=256, tex_scale=1.2, spec=0.12, shine=14.0, bump=40.0, mode=0, seed=14),
    "metal":   dict(maker=make_metal,   size=256, tex_scale=1.0, spec=0.60, shine=40.0, bump=35.0, mode=0, seed=15),
    "skin":    dict(maker=make_skin,    size=256, tex_scale=0.6, spec=0.25, shine=20.0, bump=0.0,  mode=1, seed=16),
    "flesh":   dict(maker=make_skin,    size=256, tex_scale=0.6, spec=0.25, shine=20.0, bump=0.0,  mode=0, seed=16),
    "blood_a": dict(maker=make_blood,   size=256, tex_scale=1.0, spec=0.55, shine=30.0, bump=0.0,  mode=2, seed=17),
    "blood_b": dict(maker=make_blood,   size=256, tex_scale=1.0, spec=0.55, shine=30.0, bump=0.0,  mode=2, seed=18),
    # --- house materials -------------------------------------------------
    "wallpaper_a": dict(maker=lambda s, r: make_wallpaper(s, r, 0), size=512, tex_scale=2.0, spec=0.06, shine=10.0, bump=35.0, mode=0, seed=21),
    "wallpaper_b": dict(maker=lambda s, r: make_wallpaper(s, r, 1), size=512, tex_scale=2.0, spec=0.06, shine=10.0, bump=35.0, mode=0, seed=22),
    "wallpaper_c": dict(maker=lambda s, r: make_wallpaper(s, r, 2), size=512, tex_scale=2.0, spec=0.06, shine=10.0, bump=35.0, mode=0, seed=23),
    "brick":     dict(maker=make_brick,     size=512, tex_scale=2.0, spec=0.08, shine=10.0, bump=60.0, mode=0, seed=24),
    "tile":      dict(maker=make_tile,      size=256, tex_scale=1.8, spec=0.55, shine=36.0, bump=40.0, mode=0, seed=25),
    "woodfloor": dict(maker=make_woodfloor, size=512, tex_scale=2.0, spec=0.30, shine=22.0, bump=30.0, mode=0, seed=26),
    "carpet":    dict(maker=make_carpet,    size=256, tex_scale=1.5, spec=0.0,  shine=8.0,  bump=25.0, mode=0, seed=27),
    "siding":    dict(maker=make_siding,    size=256, tex_scale=2.0, spec=0.05, shine=10.0, bump=45.0, mode=0, seed=28),
    "dirt":      dict(maker=make_dirt,      size=256, tex_scale=4.0, spec=0.0,  shine=8.0,  bump=30.0, mode=0, seed=29),
    "bark":      dict(maker=make_bark,      size=256, tex_scale=2.0, spec=0.0,  shine=8.0,  bump=50.0, mode=0, seed=30),
    "shingle":   dict(maker=make_shingle,   size=256, tex_scale=2.0, spec=0.05, shine=10.0, bump=40.0, mode=0, seed=31),
    # added with the drivable road, the new gas station and the killer's sack (photo textures on disk)
    "asphalt":   dict(maker=make_floor,     size=256, tex_scale=3.0, spec=0.20, shine=18.0, bump=40.0, mode=0, seed=42),
    "gravel":    dict(maker=make_dirt,      size=256, tex_scale=2.5, spec=0.0,  shine=8.0,  bump=45.0, mode=0, seed=43),
    "concrete":  dict(maker=make_wall,      size=256, tex_scale=2.5, spec=0.08, shine=10.0, bump=35.0, mode=0, seed=44),
    "corrugated": dict(maker=make_metal,    size=256, tex_scale=1.5, spec=0.45, shine=30.0, bump=50.0, mode=0, seed=45),
    "burlap":    dict(maker=make_carpet,    size=256, tex_scale=0.35, spec=0.0, shine=8.0,  bump=0.0,  mode=1, seed=46),
    "leather":   dict(maker=make_carpet,    size=256, tex_scale=0.6, spec=0.30, shine=24.0, bump=0.0,  mode=1, seed=47),
    # mode 5: the model's own painted texture, read with its UV coordinates (cars, the gas station)
    # (a material with smooth=True gets mipmaps + repeat instead of the crisp PSX look)
    "car_paint":     dict(maker=make_metal, size=64, tex_scale=1.0, spec=0.35, shine=30.0, bump=0.0, mode=5, seed=48),
    "station_paint": dict(maker=make_wall,  size=64, tex_scale=1.0, spec=0.10, shine=12.0, bump=0.0, mode=5, seed=49),
    "truck_paint":   dict(maker=make_metal, size=64, tex_scale=1.0, spec=0.35, shine=30.0, bump=0.0, mode=5, seed=50),
    "wreck_paint":   dict(maker=make_metal, size=64, tex_scale=1.0, spec=0.15, shine=14.0, bump=0.0, mode=5, seed=51),
    "sky":       dict(maker=make_sky,       size=4,   tex_scale=1.0, spec=0.0,  shine=8.0,  bump=0.0,  mode=3, seed=40),
    "glow":      dict(maker=make_sky,       size=4,   tex_scale=1.0, spec=0.0,  shine=8.0,  bump=0.0,  mode=4, seed=41),
    "door":      dict(maker=make_door,      size=256, tex_scale=1.0, spec=0.15, shine=14.0, bump=0.0,  mode=2, seed=32),
    "painting_a": dict(maker=lambda s, r: make_painting(s, r, 0), size=256, tex_scale=1.0, spec=0.2, shine=18.0, bump=0.0, mode=2, seed=33),
    "painting_b": dict(maker=lambda s, r: make_painting(s, r, 1), size=256, tex_scale=1.0, spec=0.2, shine=18.0, bump=0.0, mode=2, seed=34),
}


def make_glass(size, rng):
    img = np.full((size, size, 3), 200, np.uint8)
    return img, None


def make_needles(size, rng):
    """Pine branches for the tree cones: dark green needle strokes on transparent (RGBA)."""
    img = np.zeros((size, size, 4), np.float32)
    n = 2600
    xs, ys = rng.integers(0, size, n), rng.integers(0, size, n)
    ang = rng.uniform(-0.9, 0.9, n) - np.pi / 2
    length = rng.integers(size // 22, size // 9, n)
    shade = rng.uniform(0.55, 1.0, n)
    for x, y, a, ln, s in zip(xs, ys, ang, length, shade):
        t = np.arange(ln)
        px = ((x + np.cos(a) * t) % size).astype(int)
        py = ((y + np.sin(a) * t) % size).astype(int)
        img[py, px, 0] = 0.10 * s
        img[py, px, 1] = 0.20 * s
        img[py, px, 2] = 0.10 * s
        img[py, px, 3] = 1.0
        img[(py + 1) % size, px, :3] = img[py, px, :3] * 0.8
        img[(py + 1) % size, px, 3] = 1.0
    return (np.clip(img, 0, 1) * 255).astype(np.uint8), None


def make_cloth(size, rng):
    """Plain woven fabric (characters' clothes): grey, so the outfit colours come from the tint."""
    g = _grid(size)
    weave = 0.85 + 0.08 * np.sin(g[0] * 2 * np.pi * 64) * np.sin(g[1] * 2 * np.pi * 64)
    n = fbm(size, rng, octaves=4, base=8) * 0.15
    v = np.clip(weave + n - 0.07, 0, 1)
    return _to_u8(np.stack([v, v, v], axis=-1) * 0.8), None


MATERIALS.update({
    # added for Episode 1 (photo textures in assets/textures override these generated ones)
    "plaster":     dict(maker=make_wall,      size=256, tex_scale=2.0, spec=0.06, shine=10.0, bump=25.0, mode=0, seed=60),
    "plaster_b":   dict(maker=make_wall,      size=256, tex_scale=2.0, spec=0.06, shine=10.0, bump=30.0, mode=0, seed=61),
    "oakfloor":    dict(maker=make_woodfloor, size=256, tex_scale=2.0, spec=0.35, shine=24.0, bump=30.0, mode=0, seed=62),
    "laminate":    dict(maker=make_woodfloor, size=256, tex_scale=2.0, spec=0.40, shine=30.0, bump=20.0, mode=0, seed=63),
    "bathtile":    dict(maker=make_tile,      size=256, tex_scale=1.2, spec=0.55, shine=36.0, bump=40.0, mode=0, seed=64),
    "garagefloor": dict(maker=make_floor,     size=256, tex_scale=3.0, spec=0.30, shine=20.0, bump=30.0, mode=0, seed=65),
    "forest":      dict(maker=make_dirt,      size=256, tex_scale=3.0, spec=0.0,  shine=8.0,  bump=40.0, mode=0, seed=66),
    "pinebark":    dict(maker=make_bark,      size=256, tex_scale=1.5, spec=0.0,  shine=8.0,  bump=50.0, mode=0, seed=67),
    "planks":      dict(maker=make_wood,      size=256, tex_scale=2.0, spec=0.05, shine=10.0, bump=40.0, mode=0, seed=68),
    "clapboard":   dict(maker=make_siding,    size=256, tex_scale=2.5, spec=0.05, shine=10.0, bump=45.0, mode=0, seed=69),
    "basement":    dict(maker=make_floor,     size=256, tex_scale=2.5, spec=0.20, shine=16.0, bump=35.0, mode=0, seed=70),
    "cinder":      dict(maker=make_brick,     size=256, tex_scale=2.0, spec=0.05, shine=10.0, bump=50.0, mode=0, seed=71),
    "counter":     dict(maker=make_wood,      size=256, tex_scale=1.5, spec=0.25, shine=20.0, bump=20.0, mode=0, seed=72),
    "darkwood":    dict(maker=make_wood,      size=256, tex_scale=1.5, spec=0.20, shine=18.0, bump=25.0, mode=0, seed=73),
    "fabric":      dict(maker=make_carpet,    size=256, tex_scale=1.0, spec=0.0,  shine=8.0,  bump=20.0, mode=0, seed=74),
    "cloth":       dict(maker=make_cloth,     size=128, tex_scale=0.25, spec=0.04, shine=8.0, bump=0.0,  mode=1, seed=75),
    "glass":       dict(maker=make_glass,     size=4,   tex_scale=1.0, spec=0.9,  shine=60.0, bump=0.0,  mode=6, seed=76),
    "needles":     dict(maker=make_needles,   size=256, tex_scale=1.6, spec=0.0,  shine=8.0,  bump=0.0,  mode=7, seed=77),
    # Episode 2 - THE LAST WARD (the hospital; photo textures in assets/textures override these)
    "peeling":     dict(maker=make_wall,      size=256, tex_scale=2.0, spec=0.05, shine=10.0, bump=40.0, mode=0, seed=80),
    "linoleum":    dict(maker=make_floor,     size=256, tex_scale=2.0, spec=0.40, shine=26.0, bump=20.0, mode=0, seed=81),
    "dirtytile":   dict(maker=make_tile,      size=256, tex_scale=1.5, spec=0.45, shine=30.0, bump=40.0, mode=0, seed=82),
    "whitetile":   dict(maker=make_tile,      size=256, tex_scale=1.5, spec=0.55, shine=36.0, bump=35.0, mode=0, seed=83),
    "cracked":     dict(maker=make_wall,      size=256, tex_scale=2.0, spec=0.05, shine=10.0, bump=45.0, mode=0, seed=84),
    "terrazzo":    dict(maker=make_floor,     size=256, tex_scale=2.0, spec=0.45, shine=30.0, bump=15.0, mode=0, seed=85),
    "wetconcrete": dict(maker=make_floor,     size=256, tex_scale=2.5, spec=0.50, shine=30.0, bump=35.0, mode=0, seed=86),
    "oldbrick":    dict(maker=make_brick,     size=256, tex_scale=2.0, spec=0.06, shine=10.0, bump=55.0, mode=0, seed=87),
    "hospbrick":   dict(maker=make_brick,     size=256, tex_scale=2.0, spec=0.06, shine=10.0, bump=55.0, mode=0, seed=88),
    "grass":       dict(maker=make_dirt,      size=256, tex_scale=3.0, spec=0.0,  shine=8.0,  bump=35.0, mode=0, seed=89),
    "mud":         dict(maker=make_dirt,      size=256, tex_scale=3.0, spec=0.35, shine=20.0, bump=40.0, mode=0, seed=90),
    "padded":      dict(maker=make_carpet,    size=256, tex_scale=0.8, spec=0.10, shine=12.0, bump=50.0, mode=0, seed=91),
    "paleplaster": dict(maker=make_wall,      size=256, tex_scale=2.0, spec=0.05, shine=10.0, bump=35.0, mode=0, seed=92),
    "decrepit":    dict(maker=lambda s, r: make_wallpaper(s, r, 2), size=256, tex_scale=2.0, spec=0.05, shine=10.0, bump=35.0, mode=0, seed=93),
    "wardfloor":   dict(maker=make_tile,      size=256, tex_scale=1.8, spec=0.40, shine=26.0, bump=35.0, mode=0, seed=94),
    # soft see-through effects (drawn blended, unlit; shaders.WORLD_FRAG modes 9-12)
    "shaft":       dict(maker=make_sky,       size=4,   tex_scale=1.0, spec=0.0,  shine=8.0,  bump=0.0,  mode=9, seed=95),
    "blob":        dict(maker=make_sky,       size=4,   tex_scale=1.0, spec=0.0,  shine=8.0,  bump=0.0,  mode=10, seed=96),
    "rainfx":      dict(maker=make_sky,       size=4,   tex_scale=1.0, spec=0.0,  shine=8.0,  bump=0.0,  mode=11, seed=97),
    "mist":        dict(maker=make_sky,       size=4,   tex_scale=1.0, spec=0.0,  shine=8.0,  bump=0.0,  mode=12, seed=98),
})

# LAST ROUND, the arcade shooting gallery: target faces (mode 8 = cut-out, the box's own 0..1 UVs)
from .minigame.art import MATERIALS as _GALLERY_MATERIALS  # noqa: E402
MATERIALS.update(_GALLERY_MATERIALS)


# --------------------------------------------------------------------------
# Photo-textured model materials (Poly Haven props): "model:<asset>/<material>" -> texture file.
# Registered by the prop loader; the renderer uploads each one the first time it is drawn.
# --------------------------------------------------------------------------
MODEL_MATERIALS = {}
_model_tex_cache = {}


def register_model_material(name, path, spec=0.12, shine=16.0):
    MODEL_MATERIALS[name] = {"path": path, "spec": spec, "shine": shine, "mode": 5}
    return name


def model_material(name):
    return MODEL_MATERIALS.get(name)


def load_model_texture(path):
    """RGB uint8 (flipped: glTF uv v=0 is the TOP of the image, and GL's row 0 is v=0 -> no flip)."""
    if path in _model_tex_cache:
        return _model_tex_cache[path]
    img = None
    try:
        from PIL import Image
        img = np.ascontiguousarray(np.asarray(Image.open(path).convert("RGB"), np.uint8))
    except Exception as exc:
        print(f"[textures] could not load model texture {os.path.basename(path)}: {exc}")
    _model_tex_cache[path] = img
    return img


def flat_normal():
    img = np.zeros((4, 4, 3), np.uint8)
    img[...] = (128, 128, 255)
    return img


# --------------------------------------------------------------------------
# Texture files: assets/textures/<material>.jpg|png (+ <material>_normal.*) replace the generated
# texture of that material. assets/textures/textures.json may set {"<material>": {"tex_scale": m}}.
# Normal maps use the OpenGL convention (green = up). Needs Pillow; without it, or with the env
# variable FORGOTTEN_NO_TEXTURES=1, the generated textures are used.
# --------------------------------------------------------------------------
TEXTURE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "textures")
IMAGE_EXTS = (".png", ".jpg", ".jpeg")
_file_cache = {}


def _find(base):
    for ext in IMAGE_EXTS:
        if os.path.exists(base + ext):
            return base + ext
    return None


def _load_image(path):
    """RGB uint8 array, flipped so row 0 is the bottom of the picture (texture v = 0)."""
    key = (path, os.path.getmtime(path))
    if key not in _file_cache:
        from PIL import Image
        img = np.asarray(Image.open(path).convert("RGB"), np.uint8)
        _file_cache[key] = np.ascontiguousarray(img[::-1])
    return _file_cache[key]


def texture_files(directory=None):
    """{material: (albedo path, normal path or None, settings overrides)} for files on disk."""
    directory = directory or TEXTURE_DIR
    if os.environ.get("FORGOTTEN_NO_TEXTURES") or not os.path.isdir(directory):
        return {}
    try:
        import PIL  # noqa: F401
    except ImportError:
        print("[textures] Pillow not installed - using generated textures (py -m pip install Pillow)")
        return {}
    extra = {}
    meta = os.path.join(directory, "textures.json")
    if os.path.exists(meta):
        try:
            with open(meta, encoding="utf-8") as f:
                extra = json.load(f)
        except (OSError, ValueError) as exc:
            print(f"[textures] could not read textures.json: {exc}")
    out = {}
    for name in MATERIALS:
        albedo = _find(os.path.join(directory, name))
        if albedo:
            settings = {k: v for k, v in extra.get(name, {}).items() if k in ("tex_scale", "spec", "shine")}
            out[name] = (albedo, _find(os.path.join(directory, name + "_normal")), settings)
    return out


def build_material_images(directory=None):
    """Return {name: (albedo, normal, settings)} - all NumPy uint8 arrays."""
    files = texture_files(directory)
    out = {}
    for name, cfg in MATERIALS.items():
        if name in files:
            apath, npath, settings = files[name]
            try:
                albedo = _load_image(apath)
                normal = _load_image(npath) if npath else flat_normal()
                out[name] = (albedo, normal, dict(cfg, **settings, file=os.path.basename(apath)))
                continue
            except Exception as exc:                       # broken file: fall back, keep running
                print(f"[textures] could not load {os.path.basename(apath)}: {exc}")
        rng = np.random.default_rng(cfg["seed"])
        albedo, height = cfg["maker"](cfg["size"], rng)
        if height is None or cfg["bump"] <= 0.0:
            normal = flat_normal()
        else:
            normal = height_to_normal(height, cfg["bump"])
        out[name] = (np.ascontiguousarray(albedo), np.ascontiguousarray(normal), cfg)
    return out


# ------------------------------------------------------------------ Episode 1 asset pass (game/homekit.py)
def make_plain(size, rng):
    """Smooth white enamel / china / paint: the tint colours it, a little wear keeps it from looking flat."""
    v = 0.88 + 0.08 * fbm(size, rng, 4, 4) - 0.05 * _smoothstep(0.62, 0.8, fbm(size, rng, 5, 8))
    return _to_u8(np.stack([v, v, v * 0.985], axis=-1)), None


def make_paintwood(size, rng):
    """Painted wood: faint brush strokes along the grain."""
    n = _smear(tile_noise(size, 64, rng), size // 6, 0)
    v = 0.86 + 0.10 * (n - 0.5) + 0.06 * fbm(size, rng, 4, 4)
    return _to_u8(np.stack([v] * 3, axis=-1)), np.clip(v, 0, 1)


def make_doorwood(size, rng):
    """Vertical wood grain in grey (tinted per door)."""
    u, v = _grid(size)
    warp = fbm(size, rng, 4, 3)
    lines = 0.5 + 0.5 * np.sin((u * 26 + warp * 5) * 2 * np.pi)
    fine = _smear(tile_noise(size, 128, rng), size // 4, 0)
    g = 0.72 + 0.16 * lines * (0.4 + 0.6 * fine) + 0.22 * (fine - 0.5) - 0.12 * _smoothstep(0.6, 0.8, warp)
    return _to_u8(np.stack([g] * 3, axis=-1)), None


def make_beadboard(size, rng):
    """Painted vertical panelling: 8 boards with a rounded bead between them."""
    u, v = _grid(size)
    f = (u * 8) % 1.0
    d = np.minimum(f, 1 - f)
    groove = np.exp(-(d / 0.035) ** 2) + 0.6 * np.exp(-((d - 0.11) / 0.02) ** 2)
    g = 0.88 - 0.42 * groove + 0.06 * (fbm(size, rng, 4, 4) - 0.5)
    return _to_u8(np.stack([g, g, g * 0.98], axis=-1)), np.clip(0.8 - 0.7 * groove, 0, 1)


def make_rug(size, rng, cool=False):
    """A woven rug: plain border, a chain border and a lozenge medallion field (warm reds and navy)."""
    u, v = _grid(size)
    n = 96                                                  # the knots: everything is drawn on a 96 x 96 grid
    ku, kv = (np.floor(u * n) + 0.5) / n, (np.floor(v * n) + 0.5) / n
    e = np.minimum(np.minimum(ku, 1 - ku), np.minimum(kv, 1 - kv))
    red, navy, cream, gold = (np.array(c) for c in ((0.46, 0.12, 0.10), (0.10, 0.13, 0.24), (0.72, 0.64, 0.48), (0.60, 0.42, 0.17)))
    if cool:                                                # the blue and sage one
        red, navy, cream, gold = (np.array(c) for c in ((0.16, 0.24, 0.34), (0.30, 0.33, 0.27), (0.70, 0.67, 0.58), (0.50, 0.30, 0.22)))
    x, y = np.abs(ku - 0.5), np.abs(kv - 0.5)
    loz = x * 1.25 + y
    col = np.empty(u.shape + (3,), np.float64)
    col[...] = red
    tile = (np.abs(((ku * 8) % 1) - 0.5) + np.abs(((kv * 8) % 1) - 0.5))
    col[tile < 0.22] = navy
    col[tile < 0.1] = cream
    col[loz < 0.36] = navy
    col[(loz < 0.33)] = red
    m = (np.sin(ku * 50) * np.sin(kv * 50) > 0.55) & (loz < 0.3)
    col[m] = gold
    col[loz < 0.17] = cream
    col[loz < 0.145] = navy
    col[(loz < 0.11) & (tile < 0.4)] = gold
    band = (e > 0.04) & (e < 0.125)
    col[band] = navy
    along = np.where(np.minimum(ku, 1 - ku) < np.minimum(kv, 1 - kv), kv, ku)
    chain = np.abs(((along * 16) % 1) - 0.5) + np.abs((e - 0.0825) / 0.0425) * 0.5
    col[band & (chain < 0.5)] = gold
    col[band & (chain < 0.3)] = red
    for a, b in ((0.03, 0.04), (0.125, 0.14)):
        col[(e >= a) & (e < b)] = cream
    col[e < 0.03] = red * 0.7
    weave = 0.82 + 0.18 * np.sin(v * n * 2 * np.pi * 2) * 0.5 + 0.12 * (fbm(size, rng, 5, 12) - 0.5)
    worn = 0.75 + 0.5 * fbm(size, rng, 3, 2)
    return _to_u8(np.clip(col * (weave * worn)[..., None] * 1.25, 0, 1)), None


def make_paper(size, rng):
    """A handwritten page: yellowed paper, faint rules, loops of ink."""
    u, v = _grid(size)
    c = np.stack([0.9 - 0.06 * fbm(size, rng, 4, 3)] * 3, axis=-1) * np.array([1.0, 0.96, 0.86])
    e = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
    c *= (0.86 + 0.14 * _smoothstep(0.0, 0.08, e))[..., None]
    rows = 17
    for r in range(2, rows):
        y0 = int((r + 0.2) * size / (rows + 1))
        c[y0:y0 + 1] *= np.array([0.86, 0.9, 1.0])
        x, end = size * 0.1, size * (0.9 if rng.random() < 0.75 else rng.uniform(0.3, 0.7))
        while x < end:
            wl = rng.uniform(0.04, 0.12) * size
            t = np.linspace(0, 1, int(wl * 3))
            px = x + t * wl + np.sin(t * wl * 0.8) * 1.4
            py = y0 - 3 + np.sin(t * wl * 0.9 + rng.random() * 6) * rng.uniform(2, 4) - (rng.random(len(t)) < 0.02) * 4
            ix, iy = np.clip(px.astype(int), 0, size - 1), np.clip(py.astype(int), 0, size - 1)
            for oy in (0, 1):
                c[np.clip(iy + oy, 0, size - 1), ix] = (0.1, 0.1, 0.22)
            x += wl + size * 0.02
    return _to_u8(np.clip(c, 0, 1)), None


def make_pictures(size, rng):
    """Six small paintings (3 x 2): hills, a lake at dusk, birches, a ship, flowers, a house in snow."""
    s = size
    out = np.zeros((s, s, 3))
    for n in range(6):
        W, H = s // 3, s // 2
        x, y = np.meshgrid(np.linspace(0, 1, W), np.linspace(0, 1, H))
        nz = fbm(s, rng, 5, 4)[:H, :W]
        sky = [((0.75, 0.6, 0.4), (0.35, 0.45, 0.55)), ((0.8, 0.4, 0.25), (0.2, 0.2, 0.4)), ((0.75, 0.75, 0.65), (0.5, 0.6, 0.62)),
               ((0.65, 0.7, 0.72), (0.35, 0.45, 0.55)), ((0.22, 0.18, 0.14), (0.12, 0.1, 0.08)), ((0.6, 0.62, 0.7), (0.25, 0.28, 0.4))][n]
        t = (1 - y * 1.4).clip(0, 1)[..., None]
        p = np.array(sky[0]) * (1 - t) + np.array(sky[1]) * t + 0.1 * (nz[..., None] - 0.5)

        def lay(mask, c):
            p[mask] = np.array(c) * (0.75 + 0.5 * nz[mask])[:, None]
        if n == 0:
            for k, c in enumerate(((0.35, 0.42, 0.45), (0.3, 0.38, 0.25), (0.22, 0.28, 0.13), (0.45, 0.38, 0.16))):
                lay(y > 0.4 + k * 0.13 + 0.06 * np.sin(x * (4 + k * 2) + k * 2), c)
        elif n == 1:
            lay(y > 0.45 + 0.08 * np.abs(np.sin(x * 5)), (0.12, 0.14, 0.2))
            lay(y > 0.55, (0.4, 0.25, 0.24))
            lay((y > 0.55) & (np.sin(y * 120 + nz * 8) > 0.5), (0.75, 0.42, 0.22))
            lay((x - 0.65) ** 2 + ((y - 0.42) * 1.5) ** 2 < 0.004, (1.0, 0.8, 0.4))
        elif n == 2:
            lay(y > 0.7, (0.42, 0.36, 0.18))
            for k in range(9):
                cx = 0.06 + k * 0.11 + 0.02 * np.sin(k * 5)
                lay(np.abs(x - cx - 0.01 * np.sin(y * 9 + k)) < 0.014, (0.82, 0.8, 0.74))
            lay((y < 0.45) & (nz > 0.5), (0.6, 0.42, 0.12))
        elif n == 3:
            lay(y > 0.6 + 0.02 * np.sin(x * 30), (0.16, 0.28, 0.32))
            lay((np.abs(x - 0.5) < 0.22 - (y - 0.55) * 0.8) & (y > 0.55) & (y < 0.66), (0.2, 0.1, 0.06))
            lay((np.abs(x - 0.45) < (y - 0.12) * 0.35) & (y > 0.12) & (y < 0.52), (0.85, 0.8, 0.68))
            lay((np.abs(x - 0.62) < (y - 0.2) * 0.28) & (y > 0.2) & (y < 0.52), (0.8, 0.74, 0.6))
        elif n == 4:
            lay((np.abs(x - 0.5) < 0.12 + 0.05 * np.sin(y * 9)) & (y > 0.62) & (y < 0.92), (0.3, 0.38, 0.45))
            for k in range(26):
                a, r = k * 2.4, 0.05 * np.sqrt(k)
                cx, cy = 0.5 + r * np.cos(a) * 1.2, 0.38 + r * np.sin(a)
                lay((x - cx) ** 2 + ((y - cy) * 1.4) ** 2 < 0.0032, ((0.75, 0.3, 0.3), (0.85, 0.7, 0.35), (0.8, 0.75, 0.7), (0.25, 0.35, 0.15))[k % 4])
        else:
            lay(y > 0.6 + 0.05 * np.sin(x * 6), (0.75, 0.78, 0.85))
            lay((np.abs(x - 0.5) < 0.17) & (y > 0.45) & (y < 0.68), (0.28, 0.16, 0.12))
            lay((np.abs(x - 0.5) < 0.22 - (0.46 - y) * 1.1) & (y > 0.28) & (y < 0.46), (0.75, 0.77, 0.84))
            lay((np.abs(x - 0.44) < 0.03) & (np.abs(y - 0.55) < 0.04), (1.0, 0.8, 0.35))
        p *= (0.92 + 0.16 * (rng.random((H, W)) - 0.5))[..., None]
        out[(n // 3) * H:(n // 3) * H + H, (n % 3) * W:(n % 3) * W + W] = p
    return _to_u8(np.clip(out, 0, 1)), None


def make_polaroids(size, rng):
    v = 0.12 + 0.2 * fbm(size, rng, 5, 6)
    return _to_u8(np.stack([v * 1.1, v, v * 0.8], axis=-1)), None


MATERIALS.update({
    "enamel":    dict(maker=make_plain,     size=256, tex_scale=1.0, spec=0.40, shine=36.0, bump=0.0,  mode=0, seed=120),
    "porcelain": dict(maker=make_plain,     size=256, tex_scale=1.4, spec=0.75, shine=70.0, bump=0.0,  mode=0, seed=121),
    "chrome":    dict(maker=make_plain,     size=128, tex_scale=0.8, spec=1.10, shine=80.0, bump=0.0,  mode=0, seed=122),
    "mirror":    dict(maker=lambda s, r: (make_plain(s, r)[0] // 4, None), size=64, tex_scale=1.0, spec=1.2, shine=90.0, bump=0.0, mode=0, seed=123),
    "paint":     dict(maker=make_paintwood, size=256, tex_scale=1.0, spec=0.22, shine=24.0, bump=12.0, mode=0, seed=124),
    "beadboard": dict(maker=make_beadboard, size=256, tex_scale=0.8, spec=0.18, shine=22.0, bump=20.0, mode=0, seed=125),
    "doorwood":  dict(maker=make_doorwood,  size=256, tex_scale=1.0, spec=0.22, shine=24.0, bump=0.0,  mode=5, seed=126, smooth=True),
    "rug":       dict(maker=make_rug,       size=512, tex_scale=1.0, spec=0.0,  shine=8.0,  bump=0.0,  mode=5, seed=127, smooth=True),
    "rug_b":     dict(maker=lambda s, r: make_rug(s, r, True), size=512, tex_scale=1.0, spec=0.0, shine=8.0, bump=0.0, mode=5, seed=139, smooth=True),
    "paper":     dict(maker=make_paper,     size=256, tex_scale=1.0, spec=0.02, shine=8.0,  bump=0.0,  mode=5, seed=128, smooth=True),
    "pictures":  dict(maker=make_pictures,  size=384, tex_scale=1.0, spec=0.15, shine=20.0, bump=0.0,  mode=5, seed=129, smooth=True),
    "polaroids": dict(maker=make_polaroids, size=256, tex_scale=1.0, spec=0.30, shine=30.0, bump=0.0,  mode=5, seed=130, smooth=True),
    "hide":      dict(maker=make_carpet, size=256, tex_scale=0.6, spec=0.3, shine=24.0, bump=0.0, mode=0, seed=47),   # leather for batched meshes
    "quilt":     dict(maker=make_cloth, size=128, tex_scale=0.5, spec=0.0,  shine=8.0, bump=0.0, mode=0, seed=131),
    "towel":     dict(maker=make_cloth, size=128, tex_scale=0.4, spec=0.0,  shine=8.0, bump=0.0, mode=0, seed=132),
    "linen":     dict(maker=make_cloth, size=128, tex_scale=0.5, spec=0.02, shine=8.0, bump=0.0, mode=0, seed=133),
    "drape":     dict(maker=make_cloth, size=128, tex_scale=0.6, spec=0.06, shine=12.0, bump=0.0, mode=0, seed=134),
    "velvet":    dict(maker=make_cloth, size=128, tex_scale=0.5, spec=0.06, shine=10.0, bump=0.0, mode=0, seed=135),
    "marble":    dict(maker=make_plain, size=256, tex_scale=1.2, spec=0.6, shine=50.0, bump=0.0, mode=0, seed=136),
    "splash":    dict(maker=make_tile,  size=256, tex_scale=0.8, spec=0.6, shine=40.0, bump=25.0, mode=0, seed=137),
    "wallflower": dict(maker=lambda s, r: make_wallpaper(s, r, 0), size=256, tex_scale=1.0, spec=0.05, shine=10.0, bump=20.0, mode=0, seed=138),
})
