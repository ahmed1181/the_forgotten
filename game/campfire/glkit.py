"""THE LAST CAMPFIRE - small OpenGL helpers for the outdoor renderer (forked from tools/bench/bench.py).

Matrix maths, shader programs (with the BUG-001 vertex-uniform workaround: vertex shaders get the
frame values as plain uniforms, see glsl.VS_HEADER), textures, off-screen targets, instanced meshes
and the procedural fallback textures (noise, water normals, ground-card plants).
"""
import ctypes
import math
import os

import numpy as np
from OpenGL import GL as gl

from . import glsl as G

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ------------------------------------------------------------------------------------- matrix maths
def perspective(fovy, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fovy) / 2)
    return np.array([[f / aspect, 0, 0, 0], [0, f, 0, 0],
                     [0, 0, (far + near) / (near - far), 2 * far * near / (near - far)], [0, 0, -1, 0]])


def ortho(l, r, b, t, n, f):
    return np.array([[2 / (r - l), 0, 0, -(r + l) / (r - l)], [0, 2 / (t - b), 0, -(t + b) / (t - b)],
                     [0, 0, -2 / (f - n), -(f + n) / (f - n)], [0, 0, 0, 1]])


def look_at(eye, target, up=(0.0, 1.0, 0.0)):
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    f = target - eye
    f /= np.linalg.norm(f)
    s = np.cross(f, up)
    s /= np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def translate(x, y, z):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]])


def catmull(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)


# ------------------------------------------------------------------------------------------ GL kit
class Stats:
    def __init__(self):
        self.draws = 0
        self.tris = 0


STATS = Stats()


def compile_program(vs, fs, samplers=None):
    def comp(src, kind):
        sh = gl.glCreateShader(kind)
        gl.glShaderSource(sh, src)
        gl.glCompileShader(sh)
        if not gl.glGetShaderiv(sh, gl.GL_COMPILE_STATUS):
            log = gl.glGetShaderInfoLog(sh).decode(errors="replace")
            lines = src.split("\n")
            raise RuntimeError(f"shader compile error:\n{log}\n" + "\n".join(
                f"{i + 1:4d} {l}" for i, l in enumerate(lines)))
        return sh
    p = gl.glCreateProgram()
    a, b = comp(vs, gl.GL_VERTEX_SHADER), comp(fs, gl.GL_FRAGMENT_SHADER)
    gl.glAttachShader(p, a)
    gl.glAttachShader(p, b)
    gl.glLinkProgram(p)
    if not gl.glGetProgramiv(p, gl.GL_LINK_STATUS):
        raise RuntimeError("link error: " + gl.glGetProgramInfoLog(p).decode(errors="replace"))
    idx = gl.glGetUniformBlockIndex(p, "Frame")
    if idx != 0xFFFFFFFF:
        gl.glUniformBlockBinding(p, idx, 0)
    gl.glUseProgram(p)
    for name, unit in (samplers or {}).items():
        loc = gl.glGetUniformLocation(p, name)
        if loc >= 0:
            gl.glUniform1i(loc, unit)
    return Program(p)


SAMPLERS = {"uLayers": 0, "uBark": 0, "uCards": 0, "uWaterN": 0, "uSrc": 0, "uScene": 0,
            "uLayerN": 1, "uRock": 1, "uHeight": 1, "uBloom1": 1,
            "uPlanks": 2, "uRefl": 2, "uBloom2": 2, "uRays": 3, "uAO": 4, "uJointTex": 4, "uDepth": 5, "uNoise": 6, "uShadow": 7}


class FrameData:
    """The current pass's frame values for vertex shaders (see bench_glsl.VS_HEADER)."""
    version = 0
    mats = None          # 5 row-major 4x4 float32 matrices, bench_glsl.FRAME_MATS order
    vecs = None          # (16, 4) float32, bench_glsl.FRAME_VECS order


FRAME = FrameData()


class Program:
    def __init__(self, pid):
        self.id = pid
        self._loc = {}
        self.version = -1
        self.vs_mats = [(i, gl.glGetUniformLocation(pid, "vs_" + n)) for i, n in enumerate(G.FRAME_MATS)]
        self.vs_mats = [(i, l) for i, l in self.vs_mats if l >= 0]
        self.vs_vecs = [(i, gl.glGetUniformLocation(pid, "vs_" + n)) for i, n in enumerate(G.FRAME_VECS)]
        self.vs_vecs = [(i, l) for i, l in self.vs_vecs if l >= 0]

    def loc(self, name):
        v = self._loc.get(name)
        if v is None:
            v = self._loc[name] = gl.glGetUniformLocation(self.id, name)
        return v

    def use(self):
        gl.glUseProgram(self.id)
        if self.version != FRAME.version and FRAME.mats is not None:
            for i, l in self.vs_mats:
                gl.glUniformMatrix4fv(l, 1, gl.GL_TRUE, FRAME.mats[i])
            for i, l in self.vs_vecs:
                gl.glUniform4fv(l, 1, FRAME.vecs[i])
            self.version = FRAME.version
        return self

    def i(self, name, v):
        gl.glUniform1i(self.loc(name), int(v))

    def f(self, name, *v):
        (gl.glUniform1f, gl.glUniform2f, gl.glUniform3f, gl.glUniform4f)[len(v) - 1](self.loc(name), *v)

    def m4(self, name, m, count=1):
        gl.glUniformMatrix4fv(self.loc(name), count, gl.GL_TRUE, np.ascontiguousarray(m, np.float32))


def texture_2d(img, mip=True, nearest=False, wrap=True, internal=None, fmt=None, dtype=gl.GL_UNSIGNED_BYTE):
    img = np.ascontiguousarray(img)
    h, w = img.shape[:2]
    ch = 1 if img.ndim == 2 else img.shape[2]
    if internal is None:
        internal, fmt = {1: (gl.GL_R8, gl.GL_RED), 3: (gl.GL_RGB8, gl.GL_RGB), 4: (gl.GL_RGBA8, gl.GL_RGBA)}[ch]
    t = gl.glGenTextures(1)
    gl.glBindTexture(gl.GL_TEXTURE_2D, t)
    gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
    gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, internal, w, h, 0, fmt, dtype, img)
    mode = gl.GL_REPEAT if wrap else gl.GL_CLAMP_TO_EDGE
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, mode)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, mode)
    if mip:
        gl.glGenerateMipmap(gl.GL_TEXTURE_2D)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR_MIPMAP_LINEAR)
        _aniso(gl.GL_TEXTURE_2D)
    else:
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST if nearest else gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST if nearest else gl.GL_LINEAR)
    return t


def _aniso(target, amount=4.0):
    try:
        top = gl.glGetFloatv(0x84FF)
        gl.glTexParameterf(target, 0x84FE, min(amount, float(top)))
    except Exception:
        pass


def texture_array(imgs):
    imgs = [np.ascontiguousarray(i) for i in imgs]
    h, w = imgs[0].shape[:2]
    ch = imgs[0].shape[2]
    internal, fmt = {3: (gl.GL_RGB8, gl.GL_RGB), 4: (gl.GL_RGBA8, gl.GL_RGBA)}[ch]
    data = np.ascontiguousarray(np.stack(imgs))
    t = gl.glGenTextures(1)
    gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, t)
    gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
    gl.glTexImage3D(gl.GL_TEXTURE_2D_ARRAY, 0, internal, w, h, len(imgs), 0, fmt, gl.GL_UNSIGNED_BYTE, data)
    gl.glGenerateMipmap(gl.GL_TEXTURE_2D_ARRAY)
    gl.glTexParameteri(gl.GL_TEXTURE_2D_ARRAY, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR_MIPMAP_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D_ARRAY, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D_ARRAY, gl.GL_TEXTURE_WRAP_S, gl.GL_REPEAT)
    gl.glTexParameteri(gl.GL_TEXTURE_2D_ARRAY, gl.GL_TEXTURE_WRAP_T, gl.GL_REPEAT)
    _aniso(gl.GL_TEXTURE_2D_ARRAY)
    return t


class Target:
    """An off-screen framebuffer: optional colour texture(s) and a depth texture or renderbuffer."""

    def __init__(self, w, h, color=gl.GL_RGBA16F, depth=None, compare=False, linear=True):
        self.w, self.h = w, h
        self.fbo = gl.glGenFramebuffers(1)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
        self.color = self.depth = None
        if color is not None:
            self.color = gl.glGenTextures(1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self.color)
            fmt, typ = (gl.GL_RED, gl.GL_UNSIGNED_BYTE) if color == gl.GL_R8 else (gl.GL_RGBA, gl.GL_FLOAT)
            if color == gl.GL_RGBA8:
                typ = gl.GL_UNSIGNED_BYTE
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, color, w, h, 0, fmt, typ, None)
            filt = gl.GL_LINEAR if linear else gl.GL_NEAREST
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, filt)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, filt)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
            gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self.color, 0)
        else:
            gl.glDrawBuffer(gl.GL_NONE)
            gl.glReadBuffer(gl.GL_NONE)
        if depth == "texture":
            self.depth = gl.glGenTextures(1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self.depth)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_DEPTH_COMPONENT24, w, h, 0, gl.GL_DEPTH_COMPONENT,
                            gl.GL_UNSIGNED_INT, None)
            filt = gl.GL_LINEAR if compare else gl.GL_NEAREST
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, filt)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, filt)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
            if compare:
                gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_COMPARE_MODE, gl.GL_COMPARE_REF_TO_TEXTURE)
                gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_COMPARE_FUNC, gl.GL_LEQUAL)
            gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_TEXTURE_2D, self.depth, 0)
        elif depth == "buffer":
            rb = gl.glGenRenderbuffers(1)
            gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, rb)
            gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_DEPTH_COMPONENT24, w, h)
            gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER, rb)
        status = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
        if status != gl.GL_FRAMEBUFFER_COMPLETE:
            raise RuntimeError(f"framebuffer incomplete: {status:#x}")
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    def bind(self):
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
        gl.glViewport(0, 0, self.w, self.h)


class Mesh:
    """Rows of 8 floats (pos3, nrm3, two extra) with an optional per-instance buffer (8 floats)."""

    def __init__(self, rows, instanced=True):
        rows = np.ascontiguousarray(rows, np.float32)
        self.count = len(rows)
        self.vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.vao)
        self.vbo = gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, rows.nbytes, rows, gl.GL_STATIC_DRAW)
        for loc, size, off in ((0, 3, 0), (1, 3, 12), (2, 2, 24)):
            gl.glVertexAttribPointer(loc, size, gl.GL_FLOAT, gl.GL_FALSE, 32, ctypes.c_void_p(off))
            gl.glEnableVertexAttribArray(loc)
        self.ibo = None
        self.n = 0
        if instanced:
            self.ibo = gl.glGenBuffers(1)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.ibo)
            gl.glBufferData(gl.GL_ARRAY_BUFFER, 32, None, gl.GL_STREAM_DRAW)
            self.cap = 1
            for loc, off in ((3, 0), (4, 16)):
                gl.glVertexAttribPointer(loc, 4, gl.GL_FLOAT, gl.GL_FALSE, 32, ctypes.c_void_p(off))
                gl.glEnableVertexAttribArray(loc)
                gl.glVertexAttribDivisor(loc, 1)
        gl.glBindVertexArray(0)

    def set_instances(self, inst):
        self.n = len(inst)
        if self.n == 0:
            return
        data = np.ascontiguousarray(inst, np.float32)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.ibo)
        if self.n > self.cap:
            self.cap = max(self.n, self.cap * 2)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, self.cap * 32, None, gl.GL_STREAM_DRAW)    # orphan
        gl.glBufferSubData(gl.GL_ARRAY_BUFFER, 0, data.nbytes, data)

    def draw(self, n=None):
        n = self.n if n is None else n
        if n <= 0:
            return
        gl.glBindVertexArray(self.vao)
        gl.glDrawArraysInstanced(gl.GL_TRIANGLES, 0, self.count, n)
        STATS.draws += 1
        STATS.tris += self.count // 3 * n


class Indexed:
    def __init__(self, verts, idx):
        self.count = len(idx)
        self.vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.vao)
        vbo, ebo = gl.glGenBuffers(1), gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, verts.nbytes, np.ascontiguousarray(verts), gl.GL_STATIC_DRAW)
        gl.glVertexAttribPointer(0, 3, gl.GL_FLOAT, gl.GL_FALSE, 24, ctypes.c_void_p(0))
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(1, 3, gl.GL_FLOAT, gl.GL_FALSE, 24, ctypes.c_void_p(12))
        gl.glEnableVertexAttribArray(1)
        gl.glBindBuffer(gl.GL_ELEMENT_ARRAY_BUFFER, ebo)
        gl.glBufferData(gl.GL_ELEMENT_ARRAY_BUFFER, idx.nbytes, np.ascontiguousarray(idx), gl.GL_STATIC_DRAW)
        gl.glBindVertexArray(0)

    def draw(self):
        gl.glBindVertexArray(self.vao)
        gl.glDrawElements(gl.GL_TRIANGLES, self.count, gl.GL_UNSIGNED_INT, None)
        STATS.draws += 1
        STATS.tris += self.count // 3


# ------------------------------------------------------------------------------ procedural textures
def tile_noise(n=256, beta=2.2, seed=1):
    rng = np.random.default_rng(seed)
    w = rng.standard_normal((n, n))
    fx = np.fft.fftfreq(n)[None, :]
    fy = np.fft.fftfreq(n)[:, None]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    out = np.real(np.fft.ifft2(np.fft.fft2(w) / f ** (beta / 2)))
    out -= out.min()
    return out / out.max()


def water_normals(n=256):
    h = tile_noise(n, beta=3.0, seed=4) * 0.6 + tile_noise(n, beta=1.6, seed=5) * 0.4
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 6.0
    dz = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 6.0
    v = np.stack([-dx, -dz, np.ones_like(h)], -1)
    v /= np.linalg.norm(v, axis=-1, keepdims=True)
    return ((v * 0.5 + 0.5) * 255).astype(np.uint8)


def card_images(size=256):
    """Ground cards: 0 fern, 1 fern (darker, bigger), 2 bush, 3 dead bracken, 4 reeds, 5 grass tuft,
    6 dry grass tuft, 7 debris seen from above (terrain.FERN ... terrain.DEBRIS).
    Without Pillow: soft blobs in the same colours (the game still runs)."""
    try:
        from PIL import Image, ImageDraw, ImageFilter
    except ImportError:
        yy, xx = np.mgrid[0:size, 0:size] / size
        blob = ((xx - 0.5) ** 2 + (yy - 0.4) ** 2 < 0.12).astype(np.uint8) * 255
        out = []
        for col in ((38, 62, 26), (28, 50, 22), (30, 48, 24), (88, 60, 30), (70, 68, 38), (54, 76, 34),
                    (118, 100, 58), (90, 64, 40)):
            a = np.zeros((size, size, 4), np.uint8)
            a[..., :3] = col
            a[..., 3] = blob
            out.append(a)
        return out
    out = []
    rng = np.random.default_rng(7)
    big, ks = 512, size / 256                   # logical 512 canvas, drawn at 2x the output size
    for kind in range(5):
        im = Image.new("RGBA", (round(big * ks), round(big * ks)), (0, 0, 0, 0))
        d = _Scaled(ImageDraw.Draw(im), ks)
        cx = big // 2
        if kind in (0, 1, 3):
            col = {0: (38, 62, 26), 1: (28, 50, 22), 3: (88, 60, 30)}[kind]
            fronds = 9 if kind != 3 else 7
            for f in range(fronds):
                a = math.radians(-70 + 140 * f / (fronds - 1) + rng.uniform(-8, 8))
                L = big * rng.uniform(0.62, 0.9)
                droop = rng.uniform(0.25, 0.55)
                pts = []
                for i in range(24):
                    t = i / 23
                    x = cx + math.sin(a) * L * t
                    y = big - 4 - math.cos(a) * L * t * (1 - droop * t * t)
                    pts.append((x, y))
                d.line(pts, fill=col + (255,), width=5)
                for i in range(2, 23):
                    t = i / 23
                    (x0, y0), (x1, y1) = pts[i - 1], pts[i]
                    nx, ny = -(y1 - y0), (x1 - x0)
                    ln = math.hypot(nx, ny) or 1
                    ll = big * 0.075 * (1 - t) ** 0.7 + 4
                    for s in (1, -1):
                        c2 = tuple(min(255, int(c * rng.uniform(0.85, 1.2))) for c in col)
                        d.line([(x1, y1), (x1 + s * nx / ln * ll + (x1 - x0) * 0.6, y1 + s * ny / ln * ll + (y1 - y0) * 0.6)],
                               fill=c2 + (255,), width=4)
        elif kind == 2:
            for i in range(260):
                r = big * 0.42 * math.sqrt(rng.uniform(0, 1))
                a = rng.uniform(0, 2 * math.pi)
                x = cx + math.cos(a) * r
                y = big * 0.55 + math.sin(a) * r * 0.9
                s = rng.uniform(8, 18)
                g = rng.uniform(0.7, 1.15)
                d.ellipse([x - s, y - s * 0.6, x + s, y + s * 0.6], fill=(int(30 * g), int(48 * g), int(24 * g), 255))
            d.line([(cx, big), (cx, big * 0.6)], fill=(40, 30, 20, 255), width=6)
        else:
            for i in range(26):
                x = cx + rng.uniform(-big * 0.35, big * 0.35)
                top = big * rng.uniform(0.0, 0.35)
                bend = rng.uniform(-30, 30)
                g = rng.uniform(0.75, 1.2)
                d.line([(x, big), (x + bend * 0.4, big * 0.5), (x + bend, top)],
                       fill=(int(70 * g), int(68 * g), int(38 * g), 255), width=5)
                if rng.uniform() < 0.3:
                    d.ellipse([x + bend - 5, top, x + bend + 5, top + 34], fill=(50, 34, 20, 255))
        im = im.filter(ImageFilter.GaussianBlur(0.6 * ks)).resize((size, size), Image.LANCZOS)
        a = np.array(im)
        a[..., 3] = np.where(a[..., 3] > 90, 255, 0)
        out.append(bleed(a))
    out.append(_tuft_image(size, rng, dry=False))
    out.append(_tuft_image(size, rng, dry=True))
    out.append(_debris_image(size, rng))
    return out


class _Scaled:
    """ImageDraw with every coordinate and width multiplied by k: the generators draw in a fixed 512-unit
    canvas and the result comes out at any texture size with the same look."""

    def __init__(self, d, k):
        self.d, self.k = d, k

    def _p(self, pts):
        return [(x * self.k, y * self.k) for x, y in pts]

    def _w(self, width):
        return max(1, int(round(width * self.k)))

    def line(self, pts, fill=None, width=1):
        self.d.line(self._p(pts), fill=fill, width=self._w(width))

    def polygon(self, pts, fill=None):
        self.d.polygon(self._p(pts), fill=fill)

    def ellipse(self, box, fill=None):
        self.d.ellipse([v * self.k for v in box], fill=fill)

    def arc(self, box, start, end, fill=None, width=1):
        self.d.arc([v * self.k for v in box], start, end, fill=fill, width=self._w(width))


CACHE_DIR = os.path.join(ROOT, "assets", "_cache")


def cached_images(name, make, size):
    """Generated texture layers, kept in assets/_cache/ between runs (drawing them takes seconds). The
    key includes a hash of this module's source, so any change to a generator rebuilds the cache."""
    import hashlib
    import inspect
    import sys
    src = inspect.getsource(sys.modules[__name__])
    key = hashlib.md5(f"{name}|{size}|{src}".encode()).hexdigest()[:12]
    path = os.path.join(CACHE_DIR, f"{name}_{size}_{key}.npz")
    try:
        with np.load(path) as f:
            return [f[k] for k in sorted(f.files, key=lambda s: int(s[1:]))]
    except Exception:
        pass
    imgs = make(size)
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        for old in os.listdir(CACHE_DIR):                 # drop stale versions of this set
            if old.startswith(f"{name}_{size}_"):
                os.remove(os.path.join(CACHE_DIR, old))
        np.savez_compressed(path, **{f"i{i}": a for i, a in enumerate(imgs)})
    except OSError:
        pass                                              # read-only install: just regenerate next time
    return imgs


def bleed(a):
    """Give fully transparent texels the mean colour of the opaque ones, so mip levels and filtering do not
    pull a dark fringe round alpha-tested shapes."""
    a = a.copy()
    solid = a[..., 3] > 127
    if solid.any():
        a[~solid, :3] = a[solid, :3].mean(0).astype(np.uint8)
    return a


def _finish(im, size, cut=110):
    from PIL import Image
    a = np.array(im.resize((size, size), Image.LANCZOS))
    a[..., 3] = np.where(a[..., 3] > cut, 255, 0)
    return bleed(a)


def _tuft_image(size, rng, dry):
    """A clump of grass blades fanning from the bottom centre (green with dry tips, or straw)."""
    from PIL import Image, ImageDraw
    big, ks = 512, size / 256              # logical 512 canvas, drawn at 2x the output size
    im = Image.new("RGBA", (round(big * ks), round(big * ks)), (0, 0, 0, 0))
    d = _Scaled(ImageDraw.Draw(im), ks)
    for _ in range(70):
        x0 = big / 2 + rng.normal(0, big * 0.07)
        lean = rng.normal(0, 0.45)
        L = big * rng.uniform(0.45, 0.97)
        w = rng.uniform(5, 10)
        bend = rng.uniform(0.1, 0.5) * np.sign(lean or 1.0)
        pts_l, pts_r = [], []
        for i in range(9):
            t = i / 8
            x = x0 + (lean * t + bend * t * t) * L * 0.55
            y = big - 2 - L * t * (1 - 0.12 * t)
            hw = w * (1 - t) ** 0.8 + 0.6
            pts_l.append((x - hw, y))
            pts_r.append((x + hw, y))
        g = rng.uniform(0.75, 1.15)
        if dry:
            base = (118, 100, 58) if rng.uniform() < 0.75 else (78, 84, 44)
        else:
            base = (54, 76, 34) if rng.uniform() < 0.7 else (104, 96, 54)
        col = tuple(int(min(255, c * g)) for c in base) + (255,)
        d.polygon(pts_l + pts_r[::-1], fill=col)
    return _finish(im, size)


def _debris_image(size, rng):
    """Seen from above: fallen twigs, a few cones and clumps of brown needles (lies flat on the ground)."""
    from PIL import Image, ImageDraw
    big, ks = 512, size / 256              # logical 512 canvas, drawn at 2x the output size
    im = Image.new("RGBA", (round(big * ks), round(big * ks)), (0, 0, 0, 0))
    d = _Scaled(ImageDraw.Draw(im), ks)
    c = big / 2

    def inside(x, y, m=0.44):
        return (x - c) ** 2 + (y - c) ** 2 < (big * m) ** 2
    for _ in range(900):                                   # loose needles
        x, y = rng.uniform(0, big, 2)
        if not inside(x, y, 0.46):
            continue
        a = rng.uniform(0, 2 * math.pi)
        L = rng.uniform(10, 20)
        g = rng.uniform(0.7, 1.2)
        d.line([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)],
               fill=(int(112 * g), int(74 * g), int(40 * g), 255), width=2)
    for _ in range(7):                                     # twigs with side shoots
        x, y = rng.uniform(big * 0.2, big * 0.8, 2)
        a = rng.uniform(0, 2 * math.pi)
        L = rng.uniform(big * 0.2, big * 0.42)
        x1, y1 = x + math.cos(a) * L, y + math.sin(a) * L
        g = rng.uniform(0.7, 1.1)
        col = (int(74 * g), int(56 * g), int(38 * g), 255)
        d.line([(x, y), (x1, y1)], fill=col, width=int(rng.uniform(5, 9)))
        for k in range(3):
            t = rng.uniform(0.2, 0.9)
            sx, sy = x + (x1 - x) * t, y + (y1 - y) * t
            b = a + rng.choice([-1, 1]) * rng.uniform(0.4, 0.9)
            sl = L * rng.uniform(0.15, 0.3)
            d.line([(sx, sy), (sx + math.cos(b) * sl, sy + math.sin(b) * sl)], fill=col, width=4)
    for _ in range(5):                                     # spruce cones
        x, y = rng.uniform(big * 0.25, big * 0.75, 2)
        a = rng.uniform(0, 180)
        cone = Image.new("RGBA", (round(70 * ks), round(30 * ks)), (0, 0, 0, 0))
        cd = _Scaled(ImageDraw.Draw(cone), ks)
        cd.ellipse([0, 2, 69, 27], fill=(86, 56, 32, 255))
        for k in range(6):
            cd.arc([k * 10, 4, k * 10 + 18, 25], 60, 300, fill=(54, 34, 20, 255), width=2)
        cone = cone.rotate(a, expand=True)
        im.alpha_composite(cone, (int(x * ks), int(y * ks)))
    return _finish(im, size)


def spray_images(size=256):
    """Needle sprays for the conifer branch cards: 0 spruce (bottle brush), 1 fir (flat comb), 2 pine
    (long-needle tufts). The stem runs along u (0 = at the trunk, 1 = the tip), v = across."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        out = []
        yy, xx = np.mgrid[0:size, 0:size] / size
        env = 0.46 * np.sin(np.pi * (0.08 + 0.92 * xx)) ** 0.8 * (1 - 0.3 * xx)
        blob = (np.abs(yy - 0.5) < env).astype(np.uint8) * 255
        for col in ((44, 68, 44), (50, 74, 46), (66, 80, 40)):
            a = np.zeros((size, size, 4), np.uint8)
            a[..., :3] = col
            a[..., 3] = blob
            out.append(a)
        return out
    out = []
    for kind in range(3):
        rng = np.random.default_rng(40 + kind)
        big, ks = 512, size / 256              # logical 512 canvas, drawn at 2x the output size
        im = Image.new("RGBA", (round(big * ks), round(big * ks)), (0, 0, 0, 0))
        d = _Scaled(ImageDraw.Draw(im), ks)
        mid = big / 2

        def env(u):
            # leaf-shaped, with a margin: the card's straight edges must never show
            return big * 0.4 * max(0.0, math.sin(math.pi * (0.06 + 0.9 * u))) ** 1.1 * (1 - 0.3 * u)

        def needles_along(p0, p1, n, length, spread, cols, width, comb=False):
            for i in range(n):
                t = rng.uniform(0, 1)
                x, y = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
                ax = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
                if comb:
                    a = ax + rng.choice([-1, 1]) * (math.pi / 2 - rng.uniform(0.2, 0.6))
                else:
                    a = ax + rng.uniform(-spread, spread) + rng.choice([0, math.pi]) * (rng.uniform() < 0.25)
                L = length * rng.uniform(0.7, 1.15)
                col = cols[int(rng.integers(0, len(cols)))]
                d.line([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)], fill=col + (255,), width=width)

        stem = [(big * 0.01, mid), (big * 0.99, mid)]
        if kind == 0:
            cols = [(38, 60, 40), (30, 50, 34), (46, 70, 46), (34, 56, 44)]
        elif kind == 1:
            cols = [(44, 70, 42), (52, 80, 48), (40, 64, 40), (80, 98, 86)]
        else:
            cols = [(64, 82, 40), (56, 74, 36), (74, 88, 46)]
        d.line(stem, fill=(70, 52, 36, 255), width=6)
        side = 1
        u = 0.05
        while u < 0.93:
            x0 = big * u
            reach = env(u) * rng.uniform(0.75, 0.98)
            ang = math.radians(rng.uniform(38, 55))
            x1 = x0 + math.cos(ang) * reach / math.sin(ang) * 0.55
            y1 = mid + side * reach
            if kind == 2:                                # pine: short twigs, big tufts
                x1, y1 = x0 + (x1 - x0) * 0.6, mid + side * reach * 0.6
            twig = [(x0, mid), (min(big - 2, x1), y1)]
            d.line(twig, fill=(76, 58, 38, 255), width=3)
            if kind == 0:
                needles_along(*twig, 260, 26, 1.3, cols, 4)
            elif kind == 1:
                needles_along(*twig, 200, 28, 0.0, cols, 5, comb=True)
            else:
                needles_along(*twig, 40, 30, 0.9, cols, 3)
                tip = twig[1]
                for k in range(60):                      # a tuft of long needles at the twig end
                    a = math.atan2(tip[1] - mid, tip[0] - x0) + rng.uniform(-1.0, 1.0)
                    L = rng.uniform(45, 95)
                    col = cols[int(rng.integers(0, len(cols)))]
                    d.line([tip, (tip[0] + math.cos(a) * L, tip[1] + math.sin(a) * L)], fill=col + (255,), width=4)
            side = -side
            u += rng.uniform(0.022, 0.04) if kind < 2 else rng.uniform(0.04, 0.065)
        if kind == 0:
            needles_along(*stem, 900, 28, 1.4, cols, 4)
        elif kind == 1:
            needles_along(*stem, 600, 30, 0.0, cols, 5, comb=True)
        else:
            needles_along(stem[0], (big * 0.75, mid), 160, 34, 1.0, cols, 3)
            tip = (big * 0.97, mid)
            for k in range(40):
                a = rng.uniform(-0.8, 0.8)
                L = rng.uniform(40, 80)
                d.line([tip, (tip[0] - 10 + math.cos(a) * L * 0.3, tip[1] + math.sin(a) * L)],
                       fill=cols[k % 3] + (255,), width=3)
        out.append(_finish(im, size))
    return out


def _open(path, size):
    if os.environ.get("FORGOTTEN_NO_TEXTURES") == "1":
        raise FileNotFoundError(path)
    from PIL import Image
    return np.array(Image.open(path).convert("RGB").resize((size, size)))


def load_tex(name, fallback=(80, 80, 80), size=512):
    """A photo texture from assets/textures (512 px), or a noisy flat colour if it is missing."""
    p = os.path.join(ROOT, "assets", "textures", name + ".jpg")
    try:
        return _open(p, size)
    except Exception:
        img = np.empty((size, size, 3), np.uint8)
        img[:] = fallback
        seed = sum(map(ord, name)) % 1000
        img = (img * (0.75 + 0.5 * tile_noise(size, seed=seed)[..., None])).clip(0, 255).astype(np.uint8)
        return img


def load_normal(name, size=512):
    p = os.path.join(ROOT, "assets", "textures", name + "_normal.jpg")
    try:
        return _open(p, size)
    except Exception:
        img = np.zeros((size, size, 3), np.uint8)
        img[:] = (128, 128, 255)
        return img

