"""THE LAST CAMPFIRE - Phase 0 technology benchmark (real GPU, OpenGL 3.3 core).

    py tools/bench/bench.py --tier medium                     one run, prints a summary + JSON line
    py tools/bench/bench.py --tier high --res 1920x1080       another window size
    py tools/bench/bench.py --tier medium --naive             one draw call per tree (the old engine's way)
    py tools/bench/bench.py --tier medium --shots DIR         also save screenshots along the flythrough
    py tools/bench/bench.py --tier high --look retro ...      the retro low-res art direction
    py tools/bench/bench.py --tier high --portrait DIR        the art-direction character shots only

The scene: a 600 x 600 m heightfield (+ a far ring of hills to 1.6 km), a lake, 2,000 instanced pines
with three LODs (mesh, low mesh, baked impostor), far impostor trees, ferns and reeds, rocks and logs,
a campsite with a fire, a skinned character, a moon with a shadow map, height fog, a water shader,
GPU particles (flames, embers, smoke, mist, rain) and a post stack (SSAO, bloom, god rays, ACES,
grading, FXAA). Each quality tier switches parts on or off. GPU time per pass comes from
GL_TIME_ELAPSED queries; CPU time is measured around the Python code.
"""
import argparse
import ctypes
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import OpenGL  # noqa: E402
OpenGL.ERROR_CHECKING = os.environ.get("BENCH_GL_DEBUG") == "1"      # before OpenGL.GL (2x CPU cost otherwise)
import glfw  # noqa: E402
import numpy as np  # noqa: E402
from OpenGL import GL as gl  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

import bench_glsl as G  # noqa: E402
import bench_scene as S  # noqa: E402

# ------------------------------------------------------------------------------------ quality tiers
TIERS = {
    "low": dict(scale=0.6, shadow=0, shadow_range=0, taps=1, lod=(14.0, 40.0), far=150.0, far_trees=0,
                ferns=3500, fern_dist=28.0, reeds=True, ssao=0, bloom=False, rays=False, refl=0.0,
                fxaa=False, particles=0.4, soft=False, vol=0, detail=0, fog=0.02),
    "medium": dict(scale=0.75, shadow=1024, shadow_range=38.0, taps=4, lod=(24.0, 65.0), far=210.0,
                   far_trees=1500, ferns=7000, fern_dist=40.0, reeds=True, ssao=6, bloom=True, rays=True,
                   refl=0.0, fxaa=True, particles=0.7, soft=True, vol=4, detail=1, fog=0.02),
    "high": dict(scale=1.0, shadow=2048, shadow_range=55.0, taps=9, lod=(38.0, 100.0), far=290.0,
                 far_trees=3000, ferns=11000, fern_dist=55.0, reeds=True, ssao=8, bloom=True, rays=True,
                 refl=0.5, fxaa=True, particles=1.0, soft=True, vol=6, detail=1, fog=0.02),
    "ultra": dict(scale=1.0, shadow=4096, shadow_range=75.0, taps=9, lod=(60.0, 150.0), far=380.0,
                  far_trees=5000, ferns=16000, fern_dist=75.0, reeds=True, ssao=12, bloom=True, rays=True,
                  refl=0.75, fxaa=True, particles=1.0, soft=True, vol=8, detail=1, fog=0.02),
}

FOV = 60.0
NEAR, FAR = 0.15, 2600.0
MOON_DIR = np.array([0.72, 0.40, 0.56]) / np.linalg.norm([0.72, 0.40, 0.56])
MOON_COL = np.array([0.10, 0.13, 0.20])
FIRE_COL = np.array([3.2, 1.35, 0.42])
PORTRAIT_OUTFIT = "orderly"           # cap, plain work clothes: the closest existing outfit to Mr. Pryce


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
        vbo, ebo = gl.glGenBuffers(2)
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


class GpuTimer:
    """GL_TIME_ELAPSED queries per named pass, read a few frames later so the CPU never waits."""
    DEPTH = 4

    def __init__(self, enabled=True):
        self.enabled = enabled
        self.frames = [[] for _ in range(self.DEPTH)]
        self.pool = []
        self.cur = 0
        self.results = {}
        self.samples = 0
        self.open = None

    def begin_frame(self):
        if not self.enabled:
            return
        self.cur = (self.cur + 1) % self.DEPTH
        old = self.frames[self.cur]
        if old:
            ready = all(gl.glGetQueryObjectiv(q, gl.GL_QUERY_RESULT_AVAILABLE) for _, q in old)
            if ready:
                frame = {}
                res = ctypes.c_uint64(0)
                for name, q in old:
                    gl.glGetQueryObjectui64v(q, gl.GL_QUERY_RESULT, ctypes.byref(res))
                    frame[name] = frame.get(name, 0.0) + res.value / 1e6
                for k, v in frame.items():
                    self.results.setdefault(k, []).append(v)
                self.samples += 1
            self.pool += [q for _, q in old]
        self.frames[self.cur] = []

    def reset(self):
        self.results = {}
        self.samples = 0

    def section(self, name):
        if not self.enabled:
            return
        self.end()
        q = self.pool.pop() if self.pool else gl.glGenQueries(1)
        if hasattr(q, "__len__"):
            q = int(q[0])
        gl.glBeginQuery(gl.GL_TIME_ELAPSED, q)
        self.frames[self.cur].append((name, q))
        self.open = q

    def end(self):
        if self.enabled and self.open is not None:
            gl.glEndQuery(gl.GL_TIME_ELAPSED)
            self.open = None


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
    """Ground cards: 0 fern, 1 fern (darker, bigger), 2 bush, 3 dead bracken, 4 reeds."""
    out = []
    rng = np.random.default_rng(7)
    big = size * 2
    for kind in range(5):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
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
        im = im.filter(ImageFilter.GaussianBlur(0.6)).resize((size, size), Image.LANCZOS)
        a = np.array(im)
        a[..., 3] = np.where(a[..., 3] > 90, 255, 0)
        out.append(a)
    return out


def load_tex(name, fallback=(80, 80, 80)):
    p = os.path.join(ROOT, "assets", "textures", name + ".jpg")
    try:
        return np.array(Image.open(p).convert("RGB").resize((512, 512)))
    except Exception:
        img = np.empty((512, 512, 3), np.uint8)
        img[:] = fallback
        img = (img * (0.75 + 0.5 * tile_noise(512, seed=hash(name) % 1000)[..., None])).clip(0, 255).astype(np.uint8)
        return img


def load_normal(name):
    p = os.path.join(ROOT, "assets", "textures", name + "_normal.jpg")
    try:
        return np.array(Image.open(p).convert("RGB").resize((512, 512)))
    except Exception:
        img = np.zeros((512, 512, 3), np.uint8)
        img[:] = (128, 128, 255)
        return img


# ------------------------------------------------------------------------------------------- world
class World:
    """Everything the benchmark draws, uploaded once."""

    def __init__(self, tier, n_trees, flythrough):
        t0 = time.perf_counter()
        self.hf = S.Heightfield()
        (iv, ii), (ov, oi) = S.terrain_meshes(self.hf)
        self.terrain = Indexed(iv, ii)
        self.horizon = Indexed(ov, oi)
        trees = S.scatter_trees(self.hf, n_trees)
        # keep the camera path clear of trunks (a real level would be designed around its paths)
        path = flythrough.samples(400)
        d = np.min(np.hypot(trees[:, 0:1] - path[None, :, 0], trees[:, 2:3] - path[None, :, 2]), axis=1)
        trees = trees[d > 0.3 * trees[:, 3] * trees[:, 5] + 1.2]
        self.pines = trees[trees[:, 7] < 0.5].copy()
        self.dead = trees[trees[:, 7] >= 0.5].copy()
        self.trees_all = trees
        far = S.scatter_far_trees(tier["far_trees"]) if tier["far_trees"] else np.zeros((0, 8), np.float32)
        self.far = far
        self.pine0 = Mesh(S.pine_mesh(layers=9, segs=22, trunk_segs=8, mid=True))
        self.pine1 = Mesh(S.pine_mesh(layers=5, segs=10, trunk_segs=6, mid=False))
        self.deadm = Mesh(S.dead_tree_mesh())
        self.imp = Mesh(S.impostor_quads())
        self.card = Mesh(S.card_mesh(3))
        self.rock = Mesh(S.rock_mesh(1))
        self.log = Mesh(S.log_mesh(10))
        self.camp = Mesh(S.campsite_mesh(self.hf))
        self.camp.set_instances(np.array([[0, 0, 0, 1, 0, 1, 0, 0]], np.float32))
        ferns = S.scatter_ground(self.hf, trees, tier["ferns"])
        reeds = S.scatter_reeds(self.hf, 900) if tier["reeds"] else np.zeros((0, 8), np.float32)
        self.ground = np.concatenate([ferns, reeds]) if len(reeds) else ferns
        rng = np.random.default_rng(31)
        rocks = S.scatter_ground(self.hf, trees, 420, seed=32, size=(0.4, 2.2), near_trees=False)
        rocks[:, 5] = 1.0
        rocks[:, 1] -= rocks[:, 3] * 0.12
        self.rocks = rocks
        logs = S.scatter_ground(self.hf, trees, 160, seed=33, size=(0.35, 0.6))
        logs[:, 5] = rng.uniform(5, 11, len(logs)) / logs[:, 3]        # length / radius stretch
        self.logs = logs
        self.rock.set_instances(rocks)
        self.log.set_instances(logs)
        lx0, lx1 = S.LAKE_C[0] - S.LAKE_R[0] * 1.3, S.LAKE_C[0] + S.LAKE_R[0] * 1.3
        lz0, lz1 = S.LAKE_C[1] - S.LAKE_R[1] * 1.3, S.LAKE_C[1] + S.LAKE_R[1] * 1.3
        q = np.array([[lx0, 0, lz0], [lx0, 0, lz1], [lx1, 0, lz0], [lx1, 0, lz0], [lx0, 0, lz1], [lx1, 0, lz1]], np.float32)
        q = np.concatenate([q, np.tile([0, 1, 0, 0, 0], (6, 1))], 1).astype(np.float32)
        self.water = Mesh(q, instanced=False)
        cx, cz = S.CAMP
        cy = float(self.hf.sample(np.array([cx]), np.array([cz]))[0])
        self.fire = np.array([cx, cy + 0.25, cz])
        self.build_seconds = time.perf_counter() - t0


class Flythrough:
    """A fixed camera path (Catmull-Rom through waypoints, each with its own look-at point)."""
    WAYPOINTS = [   # (x, z, look x, look z, look y offset / absolute 'lake')
        (-100.0, -26.0, -95.0, -20.0, 0.6),          # at the fire
        (-91.0, -13.0, -101.0, 6.0, 1.2),
        (-106.0, 12.0, -122.0, 34.0, 1.6),           # into the woods
        (-118.0, 36.0, -96.0, 52.0, 1.4),            # deep forest
        (-86.0, 54.0, -62.0, 58.0, 1.0),
        (-60.0, 52.0, 70.0, 120.0, "lake"),          # down at the shore: the lake, the moon
        (-28.0, 36.0, 90.0, 110.0, "lake"),
        (-4.0, 26.0, 120.0, 90.0, "lake"),
        (-30.0, -4.0, -60.0, -30.0, 1.4),            # back up through the trees
        (-70.0, -40.0, -100.0, -40.0, 1.0),
        (-112.0, -46.0, -95.0, -20.0, 0.6),          # the fire seen through the trees
        (-101.0, -28.0, -95.0, -20.0, 0.6),
    ]

    def __init__(self, hf=None):
        self.hf = hf or S.Heightfield()
        w = self.WAYPOINTS
        self.pos = np.array([[x, 0, z] for x, z, *_ in w], float)
        self.pos[:, 1] = self.hf.sample(self.pos[:, 0], self.pos[:, 2]) + 1.65
        look = []
        for x, z, lx, lz, ly in w:
            if ly == "lake":
                look.append([lx, 2.5, lz])
            else:
                look.append([lx, float(self.hf.sample(np.array([lx]), np.array([lz]))[0]) + ly, lz])
        self.look = np.array(look, float)

    def at(self, u):
        n = len(self.pos) - 1
        f = min(max(u, 0.0), 0.99999) * n
        i = int(f)
        t = f - i
        idx = [max(0, i - 1), i, min(n, i + 1), min(n, i + 2)]
        p = catmull(*(self.pos[k] for k in idx), t)
        l = catmull(*(self.look[k] for k in idx), t)
        p[1] = float(self.hf.sample(np.array([p[0]]), np.array([p[2]]))[0]) + 1.65
        return p, l

    def samples(self, n):
        return np.array([self.at(i / (n - 1))[0] for i in range(n)])


# ------------------------------------------------------------------------------------------ renderer
class Bench:
    def __init__(self, tier_name, width, height, n_trees=2000, naive=False, look="real", visible=True,
                 overrides=None):
        self.tier_name = tier_name
        self.tier = dict(TIERS[tier_name])
        self.tier.update(overrides or {})
        self.look = look
        self.naive = naive
        if look == "retro":
            self.tier.update(dict(ssao=0, bloom=False, rays=False, fxaa=False, refl=0.0, vol=0))
        if not glfw.init():
            raise RuntimeError("glfw init failed")
        glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
        glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
        glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
        glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, glfw.TRUE)
        glfw.window_hint(glfw.SAMPLES, 0)
        glfw.window_hint(glfw.VISIBLE, glfw.TRUE if visible else glfw.FALSE)
        glfw.window_hint(glfw.RESIZABLE, glfw.FALSE)
        self.window = glfw.create_window(width, height, "THE LAST CAMPFIRE - Phase 0 benchmark", None, None)
        if not self.window:
            raise RuntimeError("could not open an OpenGL 3.3 window")
        glfw.make_context_current(self.window)
        glfw.swap_interval(0)
        self.win_w, self.win_h = glfw.get_framebuffer_size(self.window)
        self.gpu_name = gl.glGetString(gl.GL_RENDERER).decode(errors="replace")
        self.gl_version = gl.glGetString(gl.GL_VERSION).decode(errors="replace")
        self.fly = Flythrough()
        self._programs()
        self._textures()
        self.world = World(self.tier, n_trees, self.fly)
        self.fly.hf = self.world.hf
        self._bake_impostors()
        self._targets()
        self._particles()
        self._character()
        # One uniform buffer per pass in a small ring (fragment shaders read these; vertex shaders get
        # plain uniforms - see _reflection_pass). A buffer is never rewritten while in use.
        self.ubos = [int(u) for u in gl.glGenBuffers(6)]
        for u in self.ubos:
            gl.glBindBuffer(gl.GL_UNIFORM_BUFFER, u)
            gl.glBufferData(gl.GL_UNIFORM_BUFFER, 144 * 4, None, gl.GL_DYNAMIC_DRAW)
        self.ubo_i = 0
        self.timer = GpuTimer()
        self._refl_ready = False
        gl.glDepthFunc(gl.GL_LEQUAL)
        self.flash_on = True
        self.rain = False
        self.dawn = 0.0
        self.frost = 0.2
        self.wet = 0.0
        self.time = 0.0

    # ------------------------------------------------------------------ setup
    def _programs(self):
        P = compile_program
        sm = SAMPLERS
        self.p_terrain = P(G.TERRAIN_VERT, G.TERRAIN_FRAG, sm)
        self.p_tree = P(G.TREE_VERT, G.TREE_FRAG, sm)
        self.p_card = P(G.CARD_VERT, G.CARD_FRAG, sm)
        self.p_prop = P(G.PROP_VERT, G.PROP_FRAG, sm)
        self.p_skin = P(G.SKIN_VERT, G.SKIN_FRAG, sm)
        self.p_shadow = P(G.SHADOW_VERT, G.SHADOW_FRAG, sm)
        self.p_shadow_skin = P(G.SHADOW_SKIN_VERT, G.SHADOW_FRAG, sm)
        self.p_sky = P(G.SKY_VERT, G.SKY_FRAG, sm)
        self.p_water = P(G.WATER_VERT, G.WATER_FRAG, sm)
        self.p_part = P(G.PARTICLE_VERT, G.PARTICLE_FRAG, sm)
        fs = G.FULLSCREEN_VERT
        self.p_ssao = P(fs, G.SSAO_FRAG, sm)
        self.p_aoblur = P(fs, G.BLUR_AO_FRAG, sm)
        self.p_bright = P(fs, G.BRIGHT_FRAG, sm)
        self.p_blur = P(fs, G.BLUR_FRAG, sm)
        self.p_raysrc = P(fs, G.RAYSRC_FRAG, sm)
        self.p_rays = P(fs, G.GODRAY_FRAG, sm)
        self.p_comp = P(fs, G.COMPOSITE_FRAG, sm)
        self.p_fxaa = P(fs, G.FXAA_FRAG, sm)
        self.p_bake = P(G.BAKE_VERT, G.BAKE_FRAG, sm)
        self.p_canary = P(G.CANARY_VERT, G.CANARY_FRAG, sm)
        self.empty_vao = gl.glGenVertexArrays(1)

    def _textures(self):
        layers = ["grass", "forest", "mud", "cracked", "gravel"]
        alb = [load_tex(n) for n in layers]
        # the colour-matched house textures are dark; lift the outdoor ones to a believable albedo
        gain = {"grass": 1.25, "forest": 0.9, "mud": 0.75, "cracked": 0.6, "gravel": 0.9}
        alb = [np.clip(a.astype(np.float32) * gain[n], 0, 255).astype(np.uint8) for a, n in zip(alb, layers)]
        self.t_layers = texture_array(alb)
        self.t_layer_n = texture_array([load_normal(n) for n in layers])
        self.t_bark = texture_2d(load_tex("pinebark"))
        self.t_rock = texture_2d(load_tex("cracked"))
        self.t_planks = texture_2d(load_tex("planks"))
        self.t_noise = texture_2d((tile_noise(256) * 255).astype(np.uint8))
        self.t_waterN = texture_2d(water_normals())

    def _bake_impostors(self):
        """Render the pine and the dead tree from the side into textures: the far LOD."""
        size = 256
        tgt = Target(size, size, color=gl.GL_RGBA8, depth="buffer")
        imgs = []
        for mesh in (self.world.pine0, self.world.deadm):
            tgt.bind()
            gl.glClearColor(0, 0, 0, 0)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
            gl.glEnable(gl.GL_DEPTH_TEST)
            gl.glDisable(gl.GL_CULL_FACE)
            self.p_bake.use()
            # unit tree, width 0.56 across the card; look from +z
            vp = ortho(-0.28, 0.28, 0.0, 1.0, -2, 2) @ look_at((0, 0, 1), (0, 0, 0))
            self.p_bake.m4("uVP", vp)
            gl.glActiveTexture(gl.GL_TEXTURE6)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self.t_noise)
            gl.glBindVertexArray(mesh.vao)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, mesh.count)
            data = gl.glReadPixels(0, 0, size, size, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)
            imgs.append(np.frombuffer(data, np.uint8).reshape(size, size, 4).copy())
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        cards = card_images(size)
        # cards are drawn top-down in PIL (row 0 = top); GL rows start at the bottom
        cards = [c[::-1].copy() for c in cards]
        self.t_cards = texture_array(cards + imgs)
        self.impostor_images = imgs

    def _targets(self):
        t = self.tier
        self.retro = self.look == "retro"
        if self.retro:
            sh = 240
            sw = int(round(self.win_w * sh / self.win_h))
        else:
            sw, sh = max(1, int(self.win_w * t["scale"])), max(1, int(self.win_h * t["scale"]))
        self.sw, self.sh = sw, sh
        self.scene = Target(sw, sh, gl.GL_RGBA16F, depth="texture")
        self.depth_copy = Target(sw, sh, None, depth="texture") if t["soft"] else None
        self.ldr = Target(sw, sh, gl.GL_RGBA8, linear=not self.retro)
        hw, hh = max(1, sw // 2), max(1, sh // 2)
        self.ao_a = Target(hw, hh, gl.GL_R8) if t["ssao"] else None
        self.ao_b = Target(hw, hh, gl.GL_R8) if t["ssao"] else None
        self.bright = Target(hw, hh, gl.GL_RGBA16F) if t["bloom"] else None
        qw, qh = max(1, sw // 4), max(1, sh // 4)
        ew, eh = max(1, sw // 8), max(1, sh // 8)
        self.bq = [Target(qw, qh, gl.GL_RGBA16F), Target(qw, qh, gl.GL_RGBA16F)] if t["bloom"] else None
        self.be = [Target(ew, eh, gl.GL_RGBA16F), Target(ew, eh, gl.GL_RGBA16F)] if t["bloom"] else None
        self.rays_src = Target(qw, qh, gl.GL_RGBA16F) if t["rays"] else None
        self.rays = Target(qw, qh, gl.GL_RGBA16F) if t["rays"] else None
        if t["shadow"]:
            self.shadow = Target(t["shadow"], t["shadow"], None, depth="texture", compare=True)
        else:
            self.shadow = None
        if t["refl"] > 0:
            rw, rh = max(1, int(sw * t["refl"])), max(1, int(sh * t["refl"]))
            self.refl = Target(rw, rh, gl.GL_RGBA16F, depth="buffer")
        else:
            self.refl = None
        hf = self.world.hf
        self.t_height = texture_2d(hf.h.astype(np.float32), mip=False, wrap=False, internal=gl.GL_R32F,
                                   fmt=gl.GL_RED, dtype=gl.GL_FLOAT)
        self.t_black = texture_2d(np.zeros((4, 4, 3), np.uint8), mip=False)
        self.t_white = texture_2d(np.full((4, 4), 255, np.uint8), mip=False)

    def _particles(self):
        p = self.tier["particles"]
        self.part_counts = {0: 16, 1: int(220 * p), 2: int(48 * p) + 6, 3: int(4000 * p), 4: int(44 * p) + 6}
        n = max(self.part_counts.values())
        seeds = np.arange(n, dtype=np.float32) * 1.618 + 0.5
        self.part_vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.part_vao)
        vbo = gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, seeds.nbytes, seeds, gl.GL_STATIC_DRAW)
        gl.glVertexAttribPointer(1, 1, gl.GL_FLOAT, gl.GL_FALSE, 4, ctypes.c_void_p(0))
        gl.glEnableVertexAttribArray(1)
        gl.glVertexAttribDivisor(1, 1)
        # A real per-vertex attribute (the quad corners). Found on the UHD 630 driver 27.20.100.8729:
        # a draw whose only vertex input is per-instance renders NOTHING (no GL error). Keep one
        # per-vertex array in every instanced VAO.
        corners = np.array([-1, -1, 1, -1, 1, 1, -1, -1, 1, 1, -1, 1], np.float32)
        cbo = gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, cbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, corners.nbytes, corners, gl.GL_STATIC_DRAW)
        gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 8, ctypes.c_void_p(0))
        gl.glEnableVertexAttribArray(0)
        gl.glBindVertexArray(0)

    def _character(self):
        """The existing UAL mannequin with the Episode 2 'orderly' outfit (cap, work clothes), animated."""
        self.char = None
        try:
            sys.path.insert(0, ROOT)
            from game import characters, models
            if not characters.available():
                return
            c = characters.Character(PORTRAIT_OUTFIT, height=1.86)
            c.play("torch")
            self.char = c
            self.char_vaos = []
            for key, skin in ((c.keys[0], 0.0), (c.keys[1], 1.0)):
                data = np.ascontiguousarray(models.SKINNED[key], np.float32)
                vao = gl.glGenVertexArrays(1)
                gl.glBindVertexArray(vao)
                vbo = gl.glGenBuffers(1)
                gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
                gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_STATIC_DRAW)
                for loc, size, off in ((0, 3, 0), (1, 3, 12), (2, 3, 24), (4, 4, 36), (5, 4, 52)):
                    gl.glVertexAttribPointer(loc, size, gl.GL_FLOAT, gl.GL_FALSE, 68, ctypes.c_void_p(off))
                    gl.glEnableVertexAttribArray(loc)
                self.char_vaos.append((vao, len(data), skin))
            gl.glBindVertexArray(0)
            fx, fy, fz = self.world.fire
            self.char_pos = (fx + 0.7, fy - 0.25, fz - 2.1)              # clear of logs and tents
            self.char_yaw = math.atan2(fx - self.char_pos[0], fz - self.char_pos[2])
            self.t_joints = gl.glGenTextures(1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self.t_joints)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA32F, 4, 64, 0, gl.GL_RGBA, gl.GL_FLOAT, None)
            for p in (gl.GL_TEXTURE_MIN_FILTER, gl.GL_TEXTURE_MAG_FILTER):
                gl.glTexParameteri(gl.GL_TEXTURE_2D, p, gl.GL_NEAREST)
            self._joint_frame = None
        except Exception as exc:                                      # no character: the bench still runs
            print("[bench] character unavailable:", exc)
            self.char = None

    # ------------------------------------------------------------------ per frame
    def _ubo(self, view, proj, eye, shadow_mat, clip=(0.0, 0.0, 0.0, 1.0), target=(1, 1)):
        t = self.tier
        vp = proj @ view
        f = []
        for m in (view, proj, vp, shadow_mat, np.linalg.inv(vp)):
            f += list(np.asarray(m, np.float64).T.ravel())
        flick = 0.82 + 0.1 * math.sin(self.time * 7.3) + 0.08 * math.sin(self.time * 17.9 + 1.3)
        fire = FIRE_COL * flick
        fw = self.flash_world
        vecs = [
            (*eye, self.time),
            (*MOON_DIR, 1.0 if self.shadow is not None else 0.0),
            (*MOON_COL * (1.0 + self.dawn), 1.0 / t["shadow"] if t["shadow"] else 0.0),
            (0.010 + 0.05 * self.dawn, 0.014 + 0.06 * self.dawn, 0.026 + 0.08 * self.dawn, self.frost),
            (0.006, 0.006, 0.006, self.wet),
            (0.006 + 0.08 * self.dawn, 0.008 + 0.07 * self.dawn, 0.013 + 0.07 * self.dawn, t["fog"]),
            (0.035, 0.0, 0.10, 0.010),
            (*self.world.fire, 16.0),
            (*fire, flick),
            (*fw[0], 1.5 if self.flash_on else 0.0),
            (*fw[1], math.cos(math.radians(21.0))),
            (1.0, 0.93, 0.8, math.cos(math.radians(7.0))),
            (0.8, 0.6, 0.5, 0.8),
            (float(t["taps"]), 1.0 if self.retro else 0.0, self.dawn, float(t["vol"])),
            clip,
            (target[0], target[1], 1.0 / target[0], 1.0 / target[1]),
        ]
        for v in vecs:
            f += list(v)
        data = np.array(f, np.float32)
        FRAME.mats = [np.ascontiguousarray(np.asarray(m, np.float32)) for m in (view, proj, vp, shadow_mat, np.linalg.inv(vp))]
        FRAME.vecs = np.ascontiguousarray(data[80:].reshape(16, 4))
        FRAME.version += 1
        ubo = self.ubos[self.ubo_i % len(self.ubos)]
        self.ubo_i += 1
        gl.glBindBuffer(gl.GL_UNIFORM_BUFFER, ubo)
        gl.glBufferSubData(gl.GL_UNIFORM_BUFFER, 0, data.nbytes, data)
        gl.glBindBufferBase(gl.GL_UNIFORM_BUFFER, 0, ubo)

    def _shadow_matrix(self, eye, fwd):
        t = self.tier
        R = t["shadow_range"]
        center = eye + fwd * R * 0.55
        light_view = look_at(center + MOON_DIR * 250.0, center, (0.0, 1.0, 0.0))
        texel = 2 * R / t["shadow"]
        c = light_view @ np.append(center, 1.0)
        snap = np.array([math.floor(c[0] / texel) * texel - c[0], math.floor(c[1] / texel) * texel - c[1], 0, 0])
        proj = ortho(-R, R, -R, R, 1.0, 520.0)
        m = translate(*snap[:3]) @ light_view
        return proj @ m, center

    def _bind_common(self):
        gl.glActiveTexture(gl.GL_TEXTURE6)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.t_noise)
        gl.glActiveTexture(gl.GL_TEXTURE7)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.shadow.depth if self.shadow else 0)

    def _split(self, eye, vp, far_scale=1.0, reflection=False):
        t = self.tier
        planes = S.frustum_planes(vp)
        lod0, lod1, imp = S.split_lods(self.world.pines, eye, planes, t["lod"], t["far"] * far_scale)
        if reflection:                                 # every reflected pine is an impostor
            imp = np.concatenate([lod0, lod1, imp])
            lod0, lod1 = lod0[:0], lod1[:0]
        d0, d1, dimp = S.split_lods(self.world.dead, eye, planes, t["lod"], t["far"] * far_scale)
        dead = np.concatenate([d0, d1])
        imp = np.concatenate([imp, dimp]).copy()
        imp[:, 7] = 5.0 + imp[:, 7]                    # card array layer: 5 pine, 6 dead
        if len(self.world.far):
            fi = S.split_lods(self.world.far, eye, planes, (0, 0), 1e9)[2].copy()
            fi[:, 7] = 5.0
            imp = np.concatenate([imp, fi])
        g = self.world.ground
        c = g[:, 0:3].astype(np.float64)
        r = g[:, 3].astype(np.float64)
        dist = np.hypot(c[:, 0] - eye[0], c[:, 2] - eye[2])
        vis = (dist < t["fern_dist"]) & S.sphere_visible(planes, c, r)
        return lod0, lod1, dead, imp, g[vis]

    def _draw_world(self, splits, reflection=False):
        """Opaque scene with the current UBO. In the reflection pass: cheaper meshes."""
        lod0, lod1, dead, imp, ground = splits
        W = self.world
        gl.glEnable(gl.GL_CULL_FACE)
        gl.glFrontFace(gl.GL_CW if reflection else gl.GL_CCW)
        self.p_terrain.use()
        self.p_terrain.f("uDetail", 0.0 if reflection else float(self.tier["detail"]))
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, self.t_layers)
        gl.glActiveTexture(gl.GL_TEXTURE1)
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, self.t_layer_n)
        W.terrain.draw()
        W.horizon.draw()
        gl.glDisable(gl.GL_CULL_FACE)
        self.p_tree.use()
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.t_bark)
        if self.naive and not reflection:
            self._draw_naive(lod0, W.pine0)
            self._draw_naive(lod1, W.pine1)
            self._draw_naive(dead, W.deadm)
        else:
            if reflection:
                # reflected pines are impostors (moved into `imp` by _split(reflection=True));
                # only the few bare dead trees stay meshes
                pass
            else:
                W.pine0.set_instances(lod0)
                W.pine0.draw()
                W.pine1.set_instances(lod1)
                W.pine1.draw()
            W.deadm.set_instances(dead)
            W.deadm.draw()
        self.p_prop.use()
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.t_bark)
        gl.glActiveTexture(gl.GL_TEXTURE1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.t_rock)
        gl.glActiveTexture(gl.GL_TEXTURE2)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.t_planks)
        W.rock.draw()
        W.log.draw()
        W.camp.draw()
        self.p_card.use()
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D_ARRAY, self.t_cards)
        self.p_card.i("uImpostor", 1)
        if self.naive and not reflection:
            self._draw_naive(imp, W.imp)                # the old way: every far tree its own draw call
        else:
            W.imp.set_instances(imp)
            W.imp.draw()
        if not reflection:
            self.p_card.i("uImpostor", 0)
            W.card.set_instances(ground)
            W.card.draw()
        self._draw_character(self.p_skin)

    def _draw_naive(self, inst, mesh):
        """The old engine's approach: one glDraw call (and per-object attributes) per tree."""
        gl.glBindVertexArray(mesh.vao)
        gl.glDisableVertexAttribArray(3)
        gl.glDisableVertexAttribArray(4)
        for row in inst:
            gl.glVertexAttrib4f(3, float(row[0]), float(row[1]), float(row[2]), float(row[3]))
            gl.glVertexAttrib4f(4, float(row[4]), float(row[5]), float(row[6]), float(row[7]))
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, mesh.count)
            STATS.draws += 1
            STATS.tris += mesh.count // 3
        gl.glEnableVertexAttribArray(3)
        gl.glEnableVertexAttribArray(4)

    def _char_model(self):
        x, y, z = self.char_pos
        s = self.char.scale
        return translate(x, y, z) @ rot_y(self.char_yaw) @ np.diag([s, s, s, 1.0])

    def _upload_joints(self, J):
        """Skinning matrices as a 4 x 64 RGBA32F texture (one upload per frame, shared by every pass,
        and it scales to several characters without hitting uniform limits)."""
        J = np.asarray(J[:64], np.float32)
        cols = np.ascontiguousarray(J.transpose(0, 2, 1).reshape(len(J), 16))     # columns, joint per row
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.t_joints)
        gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, 4, len(J), gl.GL_RGBA, gl.GL_FLOAT, cols)
        self._joint_frame = self.time

    def _draw_character(self, prog, shadow=False):
        if self.char is None:
            return
        prog.use()
        _, J = self.char.joints()
        prog.m4("uModel", self._char_model())
        # bone matrices live in a small float texture (see _upload_joints)
        if self._joint_frame != self.time:
            self._upload_joints(J)
        gl.glActiveTexture(gl.GL_TEXTURE4)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.t_joints)
        for vao, count, skin in self.char_vaos:
            if not shadow:
                prog.f("uSkin", skin)
            gl.glBindVertexArray(vao)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, count)
            STATS.draws += 1
            STATS.tris += count // 3

    def _shadow_pass(self, light_vp, center):
        t = self.tier
        W = self.world
        self.shadow.bind()
        gl.glClear(gl.GL_DEPTH_BUFFER_BIT)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_CULL_FACE)
        gl.glEnable(gl.GL_POLYGON_OFFSET_FILL)
        gl.glPolygonOffset(1.5, 2.0)
        p = self.p_shadow.use()
        p.m4("uLightVP", light_vp)
        # the terrain only receives moon shadows (hills shadowing hills is not worth 180k triangles)
        p.i("uMode", 1)
        R = t["shadow_range"] * 1.45
        for inst, mesh in ((W.pines, W.pine1), (W.dead, W.deadm)):
            d = np.hypot(inst[:, 0] - center[0], inst[:, 2] - center[2])
            mesh.set_instances(inst[d < R])
            mesh.draw()
        p.i("uMode", 2)
        W.rock.draw()
        W.log.draw()
        W.camp.draw()
        if self.char is not None:
            ps = self.p_shadow_skin.use()
            ps.m4("uLightVP", light_vp)
            self._draw_character(ps, shadow=True)
        gl.glDisable(gl.GL_POLYGON_OFFSET_FILL)

    def _particles_pass(self, proj):
        t = self.tier
        gl.glEnable(gl.GL_BLEND)
        gl.glDepthMask(gl.GL_FALSE)
        p = self.p_part.use()
        p.f("uNearFar", NEAR, FAR)
        p.i("uSoftOn", 1 if self.depth_copy is not None else 0)
        gl.glActiveTexture(gl.GL_TEXTURE5)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.depth_copy.depth if self.depth_copy else 0)
        p.f("uArea", S.LAKE_C[0], S.LAKE_C[1], S.LAKE_R[0] * 0.85, S.LAKE_R[1] * 0.85)
        gl.glBindVertexArray(self.part_vao)
        kinds = [4, 2, 0, 1] + ([3] if self.rain else [])
        for k in kinds:
            if k in (0, 1):
                gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE)
            else:
                gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
            p.i("uKind", k)
            n = self.part_counts[k]
            gl.glDrawArraysInstanced(gl.GL_TRIANGLES, 0, 6, n)
            STATS.draws += 1
            STATS.tris += 2 * n
        gl.glDepthMask(gl.GL_TRUE)
        gl.glDisable(gl.GL_BLEND)

    def _fullscreen(self):
        gl.glBindVertexArray(self.empty_vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        STATS.draws += 1

    def _bind(self, unit, tex):
        gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
        gl.glBindTexture(gl.GL_TEXTURE_2D, tex)

    def frame(self, eye, target, dt=1 / 60):
        """Render one frame (does not swap). Returns the CPU seconds spent per section."""
        t = self.tier
        timer = self.timer
        STATS.draws = STATS.tris = 0
        c0 = time.perf_counter()
        timer.begin_frame()
        self.time += dt
        if self.char is not None:
            self.char.update(dt, 0.0, clip="torch")
        aspect = self.sw / self.sh
        proj = perspective(FOV, aspect, NEAR, FAR)
        view = look_at(eye, target)
        vp = proj @ view
        fwd = np.asarray(target, float) - eye
        fwd /= np.linalg.norm(fwd)
        right = np.cross(fwd, [0, 1, 0])
        right /= np.linalg.norm(right)
        flash_pos = eye + right * 0.22 - np.array([0, 0.28, 0]) + fwd * 0.3
        flash_dir = fwd + np.array([0, -0.06, 0])
        self.flash_world = (flash_pos, flash_dir / np.linalg.norm(flash_dir))
        c1 = time.perf_counter()
        splits = self._split(eye, vp)
        c2 = time.perf_counter()
        # 1. moon shadow map
        if self.shadow is not None:
            timer.section("shadow")
            light_vp, center = self._shadow_matrix(eye, fwd)
            self._shadow_pass(light_vp, center)
        else:
            light_vp = np.eye(4)
        self._bind_common()
        # 2. (the lake reflection is drawn at the END of the frame and used one frame later:
        #    see _reflection_pass for the Intel driver bug this avoids)
        self.refl_valid = self.refl is not None and self._refl_ready
        # 3. the main HDR scene
        timer.section("opaque")
        self._ubo(view, proj, eye, light_vp, target=(self.sw, self.sh))
        self.scene.bind()
        gl.glClearColor(0, 0, 0, 1)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glDepthFunc(gl.GL_LEQUAL)
        self._draw_world(splits)
        timer.section("sky")
        self._sky()
        if self.depth_copy is not None:
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, self.scene.fbo)
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, self.depth_copy.fbo)
            gl.glBlitFramebuffer(0, 0, self.sw, self.sh, 0, 0, self.sw, self.sh, gl.GL_DEPTH_BUFFER_BIT, gl.GL_NEAREST)
            self.scene.bind()
        timer.section("water")
        self._water()
        timer.section("particles")
        self._particles_pass(proj)
        c3 = time.perf_counter()
        # 4. post
        gl.glDisable(gl.GL_DEPTH_TEST)
        if self.ao_a is not None:
            timer.section("ssao")
            self.ao_a.bind()
            p = self.p_ssao.use()
            self._bind(5, self.scene.depth)
            p.m4("uInvProj", np.linalg.inv(proj))
            p.m4("uProjM", proj)
            p.i("uSamples", t["ssao"])
            p.f("uRadius", 0.9)
            self._fullscreen()
            self.ao_b.bind()
            p = self.p_aoblur.use()
            self._bind(0, self.ao_a.color)
            p.f("uTexel", 1.0 / self.ao_a.w, 1.0 / self.ao_a.h)
            self._fullscreen()
        if self.bright is not None:
            timer.section("bloom")
            self.bright.bind()
            p = self.p_bright.use()
            self._bind(0, self.scene.color)
            p.f("uTexel", 1.0 / self.sw, 1.0 / self.sh)
            p.f("uThreshold", 0.9)
            self._fullscreen()
            src = self.bright
            for pair in (self.bq, self.be):
                a, b = pair
                p = self.p_blur.use()
                a.bind()
                self._bind(0, src.color)
                p.f("uDir", 1.0 / a.w, 0.0)
                self._fullscreen()
                b.bind()
                self._bind(0, a.color)
                p.f("uDir", 0.0, 1.0 / a.h)
                self._fullscreen()
                src = b
        rays_on = False
        if self.rays is not None:
            sp = vp @ np.append(eye + MOON_DIR * 1000.0, 1.0)
            if sp[3] > 0:
                luv = (sp[:2] / sp[3]) * 0.5 + 0.5
                facing = float(np.dot(fwd, MOON_DIR))
                strength = max(0.0, min(1.0, (facing - 0.25) / 0.5))
                if strength > 0.0 and -0.5 < luv[0] < 1.5 and -0.5 < luv[1] < 1.5:
                    timer.section("godrays")
                    rays_on = True
                    self.rays_src.bind()
                    p = self.p_raysrc.use()
                    self._bind(0, self.scene.color)
                    self._bind(5, self.scene.depth)
                    p.f("uTexel", 1.0 / self.sw, 1.0 / self.sh)
                    self._fullscreen()
                    self.rays.bind()
                    p = self.p_rays.use()
                    self._bind(0, self.rays_src.color)
                    p.f("uLightUV", float(luv[0]), float(luv[1]))
                    p.i("uSamples", 32)
                    p.f("uStrength", 0.55 * strength)
                    self._fullscreen()
        timer.section("composite")
        self.ldr.bind()
        p = self.p_comp.use()
        self._bind(0, self.scene.color)
        self._bind(1, self.bq[1].color if self.bq else self.t_black)
        self._bind(2, self.be[1].color if self.be else self.t_black)
        self._bind(3, self.rays.color if rays_on else self.t_black)
        self._bind(4, self.ao_b.color if self.ao_b else self.t_white)
        p.f("uBloomOn", 1.0 if self.bq else 0.0)
        p.f("uRaysOn", 1.0 if rays_on else 0.0)
        p.f("uAOOn", 1.0 if self.ao_b else 0.0)
        p.f("uExposure", 1.55)
        p.f("uTime", self.time)
        p.f("uGrain", 0.035 if not self.retro else 0.02)
        p.f("uVignette", 0.55)
        p.f("uAberration", 0.0)
        p.f("uRetro", 1.0 if self.retro else 0.0)
        p.f("uLetterbox", 0.0)
        p.f("uSize", float(self.sw), float(self.sh))
        self._fullscreen()
        timer.section("fxaa+upscale")
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glViewport(0, 0, self.win_w, self.win_h)
        p = self.p_fxaa.use()
        self._bind(0, self.ldr.color)
        p.f("uTexel", 1.0 / self.sw, 1.0 / self.sh)
        p.i("uOn", 1 if t["fxaa"] else 0)
        self._fullscreen()
        # 5. the lake reflection for the NEXT frame
        if self.refl is not None:
            self._refl_ready = False
            if self._lake_visible(eye, vp):
                timer.section("reflection")
                self._reflection_pass(view, eye, aspect, light_vp)
                self._refl_ready = True
        timer.end()
        c4 = time.perf_counter()
        return {"setup": c1 - c0, "cull": c2 - c1, "scene_submit": c3 - c2, "post_submit": c4 - c3}

    def _reflection_pass(self, view, eye, aspect, light_vp):
        """Mirror the camera in the water plane and draw a cheap version of the world.

        Drawn at the end of the frame and used by the water one frame later (invisible in rippled
        water). Reflected pines are impostors: a fifth of the cost and indistinguishable here.

        Driver note (UHD 630, 27.20.100.8729): drawing heavy geometry and then the skinned character
        into this target made vertex stages of OTHER programs read zeros from the shared uniform
        block - no GL error, the water and the fire just vanished. Twelve hypotheses were tested
        (blit, clip plane, buffer reuse, attribute layout, timer queries, program order...). The fix
        that removes the whole class: vertex shaders never read uniform blocks (bench_glsl.VS_HEADER,
        Program.use). Bench.canary() checks it at 24 points after every benchmark run."""
        M = np.diag([1.0, -1.0, 1.0, 1.0])
        rview = view @ M
        reye = eye * np.array([1, -1, 1])
        rproj = perspective(FOV, aspect, NEAR, FAR)
        self._ubo(rview, rproj, reye, light_vp, clip=(0.0, 1.0, 0.0, 0.02), target=(self.refl.w, self.refl.h))
        self.refl.bind()
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_CLIP_DISTANCE0)
        rs = self._split(reye, rproj @ rview, far_scale=0.7, reflection=True)
        self._draw_world(rs, reflection=True)
        gl.glDisable(gl.GL_CLIP_DISTANCE0)
        gl.glFrontFace(gl.GL_CCW)
        self._sky()
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glViewport(0, 0, self.win_w, self.win_h)

    def _lake_visible(self, eye, vp):
        planes = S.frustum_planes(vp)
        c = np.array([[S.LAKE_C[0], 0.0, S.LAKE_C[1]]])
        return bool(S.sphere_visible(planes, c, np.array([max(S.LAKE_R) * 1.2]))[0])

    def _sky(self):
        gl.glDepthMask(gl.GL_FALSE)
        p = self.p_sky.use()
        self._fullscreen()
        gl.glDepthMask(gl.GL_TRUE)

    def _water(self):
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        gl.glDepthMask(gl.GL_FALSE)
        p = self.p_water.use()
        self._bind(0, self.t_waterN)
        self._bind(1, self.t_height)
        self._bind(2, self.refl.color if (self.refl is not None and self.refl_valid) else self.t_black)
        p.i("uReflOn", 1 if (self.refl is not None and self.refl_valid) else 0)
        p.f("uTerrain", S.HALF, 1.0 / (2 * S.HALF), 0.0, 0.0)
        self._draw_plain(self.world.water)
        gl.glDepthMask(gl.GL_TRUE)
        gl.glDisable(gl.GL_BLEND)

    def _draw_plain(self, mesh):
        gl.glBindVertexArray(mesh.vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, mesh.count)
        STATS.draws += 1
        STATS.tris += mesh.count // 3

    def canary(self):
        """True if a vertex stage can read the Frame block right now (1 pixel, read back: stalls)."""
        if not hasattr(self, "_canary_t"):
            self._canary_t = Target(1, 1, gl.GL_RGBA8)
        self._canary_t.bind()
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_BLEND)
        self.p_canary.use()
        gl.glBindVertexArray(self.part_vao)            # has the per-vertex quad corners
        gl.glDrawArraysInstanced(gl.GL_TRIANGLES, 0, 6, 1)
        px = np.frombuffer(gl.glReadPixels(0, 0, 1, 1, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE), np.uint8)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        return bool(px[0] > 200 and px[1] > 200 and px[2] > 200)

    def grab(self, path):
        gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, 0)
        gl.glReadBuffer(gl.GL_BACK)
        data = gl.glReadPixels(0, 0, self.win_w, self.win_h, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
        img = np.frombuffer(data, np.uint8).reshape(self.win_h, self.win_w, 3)[::-1]
        Image.fromarray(img).save(path)

    def close(self):
        glfw.destroy_window(self.window)
        glfw.terminate()


# ---------------------------------------------------------------------------------------- driver
SHOT_POINTS = {"camp_fire": 0.01, "forest_dense": 0.21, "lake_moon": 0.52, "shore_east": 0.62,
               "camp_from_woods": 0.9}


def run(args):
    w, h = (int(v) for v in args.res.lower().split("x"))
    overrides = json.loads(args.override) if args.override else None
    b = Bench(args.tier, w, h, n_trees=args.trees, naive=args.naive, look=args.look, overrides=overrides)
    b.rain = args.rain
    b.flash_on = not args.no_flash
    if args.portrait:
        portraits(b, args.portrait)
        b.close()
        return None
    frames, warm = args.frames, 60
    shots = {}
    if args.shots:
        os.makedirs(args.shots, exist_ok=True)
        shots = {int(u * frames): name for name, u in SHOT_POINTS.items()}
    times, cpu_frame, swaps = [], [], []
    sections = {}
    draws, tris = [], []
    for i in range(-warm, frames):
        u = max(0, i) / frames
        eye, target = b.fly.at(u)
        t0 = time.perf_counter()
        sec = b.frame(eye, target)
        t1 = time.perf_counter()
        if i in shots:
            b.grab(os.path.join(args.shots, f"{shots[i]}_{args.tier}{'_' + args.look if args.look != 'real' else ''}.png"))
        glfw.swap_buffers(b.window)
        glfw.poll_events()
        t2 = time.perf_counter()
        if i >= 0:
            if i in shots:                       # the read-back stalls: do not count this frame
                continue
            times.append(t2 - t0)
            cpu_frame.append(t1 - t0)
            swaps.append(t2 - t1)
            for k, v in sec.items():
                sections.setdefault(k, []).append(v)
            draws.append(STATS.draws)
            tris.append(STATS.tris)
        if glfw.window_should_close(b.window):
            break
    gl.glFinish()
    # replay the path at 24 points with the vertex-stage self-test (untimed)
    canary_ok = 0
    for k in range(24):
        eye, target = b.fly.at(k / 23)
        b.frame(eye, target)
        canary_ok += b.canary()
        glfw.swap_buffers(b.window)
    ft = np.array(times) * 1000
    res = {
        "tier": args.tier, "res": f"{b.win_w}x{b.win_h}", "scene_res": f"{b.sw}x{b.sh}", "look": args.look,
        "trees": int(len(b.world.trees_all)), "naive": args.naive, "rain": args.rain,
        "gpu": b.gpu_name, "gl": b.gl_version,
        "fps_avg": round(1000.0 / ft.mean(), 1), "fps_1pct_low": round(1000.0 / np.percentile(ft, 99), 1),
        "frame_ms_avg": round(float(ft.mean()), 2), "frame_ms_worst": round(float(ft.max()), 2),
        "cpu_ms_avg": round(float(np.mean(cpu_frame) * 1000), 2),
        "cpu_sections_ms": {k: round(float(np.mean(v) * 1000), 3) for k, v in sections.items()},
        "swap_ms_avg": round(float(np.mean(swaps) * 1000), 2),
        "gpu_ms": {k: round(float(np.mean(v)), 3) for k, v in b.timer.results.items()},
        "draw_calls_avg": round(float(np.mean(draws)), 1), "tris_avg": int(np.mean(tris)),
        "build_s": round(b.world.build_seconds, 2),
        "vs_selftest": f"{canary_ok}/24", "valid": canary_ok == 24,
    }
    res["gpu_ms_total"] = round(sum(res["gpu_ms"].values()), 2)
    b.close()
    return res


def portraits(b, out):
    """Art-direction test: the same character, same campfire scene, close / mid / far, and lit by
    the flashlight. Saved as <shot>_<look>.png."""
    os.makedirs(out, exist_ok=True)
    if b.char is None:
        print("no character model available")
        return
    cx, cy, cz = b.char_pos
    head = np.array([cx, cy + 1.72, cz])

    def around(deg, dist, dy=0.0):                 # a point on a circle round his head, 0 deg = in front
        a = b.char_yaw + math.radians(deg)
        return head + np.array([math.sin(a) * dist, dy, math.cos(a) * dist])

    # he faces the fire, so the fire is the key light and stays just out of frame
    shots = {
        "close_fire": (around(38, 1.3, -0.08), head - [0, 0.1, 0], False),
        "mid_fire": (around(75, 3.6, -0.25), head - [0, 0.75, 0], False),
        "far_fire": (around(100, 11.0, 0.3), head - [0, 0.9, 0], False),
        "flashlight": (around(160, 4.2, -0.2), head - [0, 0.35, 0], True),   # from the dark, fire behind him
    }
    for name, (eye, target, flash) in shots.items():
        eye = np.asarray(eye, float)
        ground = float(b.world.hf.sample(np.array([eye[0]]), np.array([eye[2]]))[0])
        eye[1] = max(eye[1], ground + 0.5)
        b.flash_on = flash
        for i in range(8):
            b.frame(eye, np.asarray(target, float))
            glfw.swap_buffers(b.window)
            glfw.poll_events()
        b.frame(eye, np.asarray(target, float))
        b.grab(os.path.join(out, f"{name}_{b.look}.png"))
        print("saved", name, b.look)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tier", default="medium", choices=list(TIERS))
    ap.add_argument("--res", default="1280x720")
    ap.add_argument("--frames", type=int, default=900)
    ap.add_argument("--trees", type=int, default=2000)
    ap.add_argument("--naive", action="store_true")
    ap.add_argument("--rain", action="store_true")
    ap.add_argument("--no-flash", action="store_true")
    ap.add_argument("--look", default="real", choices=("real", "retro"))
    ap.add_argument("--shots", default=None)
    ap.add_argument("--portrait", default=None)
    ap.add_argument("--override", default=None, help='JSON dict of tier settings to change, e.g. {"ssao":0}')
    ap.add_argument("--json", default=None, help="append the result as one JSON line to this file")
    args = ap.parse_args(argv)
    res = run(args)
    if res is None:
        return
    print(json.dumps(res, indent=1))
    if args.json:
        with open(args.json, "a", encoding="utf-8") as f:
            f.write(json.dumps(res) + "\n")


if __name__ == "__main__":
    main()
