"""THE LAST CAMPFIRE - hand-built props and readable pictures (NumPy + Pillow, no OpenGL).

`parts(name)` -> [(triangles (N, 8) pos nrm uv, image (h, w, 3) uint8, roughness)] for the asset "kit:<name>";
the renderer's textured-model pass draws them, exactly like a Poly Haven model (front toward +z, metres).
`picture(key)` -> an RGB image: register pages, notes, photographs, signs (used on props and full-screen).

These are the props no approved source had (a canoe, a walkie-talkie, an instant camera, a camp chair...).
Surfaces use the game's own photo textures (assets/textures) tinted, so nothing is a flat colour.
"""
import math
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEX = os.path.join(ROOT, "assets", "textures")

# material -> (texture file or None = fine grain, sRGB tint or colour, roughness, metres per texture repeat)
MATS = {
    "wood": ("planks", (1.0, 0.95, 0.88), 0.8, 0.9), "darkwood": ("wood", (0.6, 0.5, 0.42), 0.7, 0.7),
    "paintwood": ("planks", (0.42, 0.52, 0.44), 0.75, 1.2), "bark": ("pinebark", (1, 1, 1), 0.95, 0.6),
    "cutwood": ("wood", (1.25, 1.1, 0.85), 0.9, 0.4), "metal": ("metal", (0.75, 0.77, 0.8), 0.35, 0.5),
    "blackmetal": ("metal", (0.24, 0.24, 0.26), 0.4, 0.5), "rust": ("corrugated", (0.8, 0.5, 0.35), 0.8, 0.8),
    "brass": ("metal", (1.15, 0.85, 0.4), 0.3, 0.4), "copper": ("metal", (1.0, 0.55, 0.35), 0.35, 0.3),
    "rope": ("burlap", (1.0, 0.9, 0.7), 0.95, 0.12), "burlap": ("burlap", (1, 1, 1), 0.95, 0.4),
    "leather": ("leather", (0.8, 0.6, 0.5), 0.6, 0.4), "blackleather": ("leather", (0.28, 0.26, 0.26), 0.5, 0.4),
    "canvas_blue": ("burlap", (0.3, 0.42, 0.62), 0.9, 0.35), "canvas_red": ("burlap", (0.7, 0.24, 0.2), 0.9, 0.35),
    "canvas_orange": ("burlap", (0.98, 0.45, 0.16), 0.9, 0.35), "canvas_green": ("burlap", (0.34, 0.44, 0.3), 0.9, 0.35),
    "hull_green": ("metal", (0.28, 0.46, 0.34), 0.45, 1.6), "hull_red": ("metal", (0.72, 0.24, 0.2), 0.45, 1.6),
    "hull_in": ("planks", (0.95, 0.8, 0.6), 0.7, 0.5), "black": (None, (34, 34, 37), 0.5, 1), "grey": (None, (112, 114, 118), 0.6, 1),
    "white": (None, (226, 224, 216), 0.6, 1), "cream": (None, (216, 206, 182), 0.6, 1), "red": (None, (168, 42, 34), 0.5, 1),
    "orange": (None, (224, 104, 28), 0.5, 1), "yellow": (None, (222, 180, 50), 0.5, 1), "blue": (None, (52, 84, 132), 0.5, 1),
    "green": (None, (64, 98, 58), 0.7, 1), "lily": (None, (70, 108, 52), 0.5, 1), "paper": (None, (222, 214, 190), 0.95, 1),
    "skin": (None, (206, 158, 130), 0.55, 1), "sleeve": ("burlap", (0.34, 0.38, 0.5), 0.95, 0.2),
    "fish": (None, (118, 132, 128), 0.25, 1), "fishbelly": (None, (206, 204, 184), 0.3, 1), "perch": (None, (124, 128, 62), 0.3, 1),
    "sausage": (None, (84, 38, 24), 0.4, 1), "charcoal": (None, (26, 23, 22), 0.95, 1), "glass": (None, (22, 28, 32), 0.1, 1),
    "wet": (None, (30, 30, 27), 0.16, 1), "oldprint": (None, (58, 48, 38), 0.9, 1), "mudprint": (None, (46, 36, 27), 0.45, 1),
    "flood": (None, (74, 66, 52), 0.12, 1), "guest": (None, (12, 14, 18), 0.6, 1), "eye": (None, (236, 240, 210), 0.2, 1), "plastic": (None, (58, 62, 66), 0.45, 1),
    "book": ("leather", (0.5, 0.22, 0.18), 0.7, 0.4), "string": (None, (170, 20, 22), 0.8, 1), "bandage": ("burlap", (1.5, 1.45, 1.35), 0.95, 0.1),
    "vinyl": ("leather", (0.36, 0.35, 0.36), 0.55, 0.6), "cloth_red": ("burlap", (0.62, 0.2, 0.2), 0.95, 0.15),
}
_img, _pics, _parts = {}, {}, {}


def _noise(shape, seed=3):
    return np.random.default_rng(seed).normal(0.0, 1.0, shape)


def mat_image(mat):
    if mat in _img:
        return _img[mat]
    file, tint, _, _ = MATS[mat]
    path = os.path.join(TEX, f"{file}.jpg") if file else ""
    if file and os.path.exists(path) and os.environ.get("FORGOTTEN_NO_TEXTURES") != "1":
        from PIL import Image
        a = np.asarray(Image.open(path).convert("RGB").resize((256, 256)), np.float32) * np.asarray(tint, np.float32)
    else:
        base = np.asarray(tint, np.float32) if file is None else np.asarray(tint, np.float32) * 110.0
        n = _noise((64, 64), 5)
        n = (n + np.roll(n, 1, 0) + np.roll(n, 1, 1)) / 2.2             # fine grain + a slow blotch
        big = np.kron(_noise((8, 8), 8), np.ones((8, 8)))
        a = base[None, None, :] * (1.0 + 0.05 * n + 0.04 * big)[..., None]
    _img[mat] = np.ascontiguousarray(np.clip(a, 0, 255).astype(np.uint8))
    return _img[mat]


def _rot(yaw=0.0, pitch=0.0, roll=0.0):
    from .level import _rot as r
    return r(yaw, pitch, roll)


class K:
    """Collects one prop's triangles by material."""

    def __init__(self):
        self.out = {}

    def add(self, mat, tris):
        self.out.setdefault(mat, []).append(np.asarray(tris, np.float32))
        return self

    def box(self, c, s, mat, yaw=0.0, pitch=0.0, roll=0.0):
        k = 1.0 / (MATS[mat][3] if mat in MATS else 1.0)
        h = np.asarray(s, float) / 2
        R = _rot(yaw, pitch, roll)
        rows = []
        for ax in range(3):
            u, v = (ax + 1) % 3, (ax + 2) % 3
            for sg in (1.0, -1.0):
                q = []
                for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = np.zeros(3)
                    p[ax], p[u], p[v] = sg * h[ax], a * h[u] * sg, b * h[v]
                    q.append(p)
                n = np.zeros(3)
                n[ax] = sg
                for i in (0, 1, 2, 0, 2, 3):
                    p = q[i]
                    rows.append([*(R @ p + c), *(R @ n), p[u] * k, p[v] * k])
        return self.add(mat, rows)

    def cyl(self, a, b, r0, mat, r1=None, n=10, caps=True):
        a, b = np.asarray(a, float), np.asarray(b, float)
        r1 = r0 if r1 is None else r1
        d = b - a
        ln = max(float(np.linalg.norm(d)), 1e-6)
        d = d / ln
        u = np.cross(d, (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0))
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        k = 1.0 / MATS[mat][3]
        rows = []
        for i in range(n):
            A, B = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            na, nb = u * math.cos(A) + w * math.sin(A), u * math.cos(B) + w * math.sin(B)
            p = [(a + na * r0, na, A, 0), (a + nb * r0, nb, B, 0), (b + nb * r1, nb, B, ln), (b + na * r1, na, A, ln)]
            for j in (0, 2, 1, 0, 3, 2):
                q, nn, ang, l_ = p[j]
                rows.append([*q, *nn, ang * max(r0, r1) * k, l_ * k])
            if caps:
                for cc, rr, sg, order in ((a, r0, -1.0, (0, 1, 2)), (b, r1, 1.0, (0, 2, 1))):
                    if rr > 1e-4:
                        tri = [cc, cc + na * rr, cc + nb * rr]
                        for j in order:
                            q = tri[j]
                            rows.append([*q, *(d * sg), (q - cc) @ u * k, (q - cc) @ w * k])
        return self.add(mat, rows)

    def tube(self, pts, r, mat, n=7):
        for a, b in zip(pts[:-1], pts[1:]):
            self.cyl(a, b, r, mat, n=n)
        return self

    def ball(self, c, r, mat, n=10, m=7):
        r = np.broadcast_to(np.asarray(r, float), 3)
        rows = []

        def pt(i, j):
            th, ph = math.pi * i / m, 2 * math.pi * j / n
            nn = np.array([math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph)])
            nr = nn / r
            return np.asarray(c) + nn * r, nr / np.linalg.norm(nr), j / n, i / m
        for i in range(m):
            for j in range(n):
                q = [pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)]
                for t in (0, 2, 1, 0, 3, 2):
                    p, nn, uu, vv = q[t]
                    rows.append([*p, *nn, uu, vv])
        return self.add(mat, rows)

    def plate(self, c, w, h, pic, yaw=0.0, pitch=0.0, roll=0.0, back=None):
        """A picture (a `picture` key) on a thin card facing +z."""
        R = _rot(yaw, pitch, roll)
        rows = []
        for x, y, u, v in ((-1, 1, 0, 0), (-1, -1, 0, 1), (1, -1, 1, 1), (-1, 1, 0, 0), (1, -1, 1, 1), (1, 1, 1, 0)):
            rows.append([*(R @ np.array([x * w / 2, y * h / 2, 0.0]) + c), *(R @ np.array([0.0, 0.0, 1.0])), u, v])
        self.add("pic:" + pic, rows)
        if back:
            self.box(np.asarray(c) + R @ np.array([0.0, 0.0, -0.012]), (w, h, 0.02), back, yaw, pitch, roll)
        return self

    def sheet(self, G, mat, tw=None):
        """A grid of points (nu, nv, 3) as a smooth two-sided sheet."""
        G = np.asarray(G, float)
        k = 1.0 / MATS[mat][3]
        du = np.gradient(G, axis=0)
        dv = np.gradient(G, axis=1)
        N = np.cross(du, dv)
        N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
        lu = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G[:, 0], axis=0), axis=1))]) * k
        lv = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(G[0], axis=0), axis=1))]) * k
        rows = []
        for i in range(G.shape[0] - 1):
            for j in range(G.shape[1] - 1):
                for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j), (i + 1, j + 1), (i, j + 1)):
                    rows.append([*G[a, b], *N[a, b], lu[a], lv[b]])
        return self.add(mat, rows)

    def finish(self):
        res = []
        for mat, lst in self.out.items():
            tris = np.ascontiguousarray(np.concatenate(lst), np.float32)
            if mat.startswith("pic:"):
                res.append((tris, picture(mat[4:]), 0.85))
            else:
                res.append((tris, mat_image(mat), MATS[mat][2]))
        return res


# ------------------------------------------------------------------------------------ the props
def _canoe(hull):
    k = K()
    L_, n, m = 4.6, 25, 9
    for inner in (0, 1):
        G = np.zeros((n, m, 3))
        for i in range(n):
            u = -1 + 2 * i / (n - 1)
            w = 0.45 * max(0.0, 1 - abs(u) ** 2.3) + 0.012 - inner * 0.015
            rise = 0.20 * abs(u) ** 3
            for j in range(m):
                a = -1 + 2 * j / (m - 1)
                x = w * math.sin(a * math.pi / 2)
                y = 0.36 * abs(a) ** 2.4 + (0.02 if inner else 0.0)
                G[i, j] = (x, y + rise * (0.35 + 0.65 * abs(a)) - 0.08, u * L_ / 2)
        k.sheet(G, "hull_in" if inner else hull)
        if inner:
            for j in (0, m - 1):                                # gunwales
                k.tube([G[i, j] + [0, 0.02, 0] for i in range(0, n, 2)], 0.018, "darkwood", 6)
    for z, w in ((1.15, 0.62), (-1.15, 0.62)):                   # caned seats
        k.box((0, 0.2, z), (w, 0.03, 0.24), "cutwood")
        k.box((0, 0.2, z + 0.11), (w + 0.08, 0.045, 0.03), "darkwood").box((0, 0.2, z - 0.11), (w + 0.08, 0.045, 0.03), "darkwood")
    k.box((0, 0.27, 0.0), (0.86, 0.03, 0.06), "darkwood")        # the yoke
    for i in range(9):
        z = -1.6 + i * 0.4
        k.box((0, -0.045, z), (0.45 * (1 - abs(z / 2.3) ** 2.3), 0.015, 0.04), "darkwood")  # ribs
    return k


def _paddle():
    k = K().cyl((0, -0.55, 0), (0, 0.75, 0), 0.016, "cutwood")
    k.box((0, 0.78, 0), (0.12, 0.035, 0.035), "darkwood")
    G = np.zeros((7, 5, 3))
    for i in range(7):
        t = i / 6
        w = 0.085 * math.sin(math.pi * (0.16 + 0.78 * t)) ** 0.6
        for j in range(5):
            a = -1 + j / 2
            G[i, j] = (a * w, -0.55 - 0.48 * t, 0.012 * (1 - a * a))
    k.sheet(G, "cutwood").sheet(G * [1, 1, -1], "cutwood")
    return k


def _chair(col):
    k = K()
    for sx in (-1, 1):                                          # crossed aluminium legs
        for (z0, z1) in ((-0.24, 0.24), (0.24, -0.24)):
            k.cyl((sx * 0.26, 0.0, z0), (sx * 0.26, 0.42, z1), 0.012, "metal", n=6)
        k.cyl((sx * 0.26, 0.4, -0.22), (sx * 0.29, 0.92, -0.34), 0.012, "metal", n=6)
        k.cyl((sx * 0.29, 0.6, -0.26), (sx * 0.29, 0.6, 0.24), 0.014, "metal", n=6)
        k.box((sx * 0.29, 0.62, 0.0), (0.06, 0.025, 0.42), "blackmetal")
        k.cyl((sx * 0.29, 0.4, 0.22), (sx * 0.29, 0.6, 0.23), 0.011, "metal", n=6)
    s = np.zeros((7, 6, 3))
    for i in range(7):
        for j in range(6):
            x, t = -0.27 + 0.54 * i / 6, j / 5
            s[i, j] = (x, 0.43 - 0.05 * math.sin(math.pi * i / 6) - 0.02 * math.sin(math.pi * t), -0.23 + 0.47 * t)
    k.sheet(s, col)
    b = np.zeros((7, 6, 3))
    for i in range(7):
        for j in range(6):
            x, t = -0.28 + 0.56 * i / 6, j / 5
            b[i, j] = (x, 0.44 + 0.48 * t, -0.23 - 0.11 * t - 0.05 * math.sin(math.pi * i / 6))
    return k.sheet(b, col)


def _post_sign(key, w, h, top=1.5):
    k = K().box((0, top / 2, -0.045), (0.1, top, 0.07), "darkwood")
    k.plate((0, top - h / 2 - 0.02, 0.02), w, h, key, back="wood")
    for y in (top - 0.1, top - h + 0.06):
        k.cyl((0, y, 0.0), (0, y, 0.028), 0.012, "blackmetal", n=6)
    return k


def _book(open_=True):
    k = K().box((0, 0.012, 0), (0.50, 0.018, 0.36), "book")
    for s in (-1, 1):
        G = np.zeros((6, 2, 3))
        for i in range(6):
            t = i / 5
            for j in range(2):
                G[i, j] = (s * 0.24 * t, 0.028 + 0.02 * math.sin(math.pi * (0.1 + 0.85 * (1 - t)) ** 1.0), 0.165 - 0.33 * j)
        k.sheet(G, "paper")
        k.box((s * 0.12, 0.024, 0), (0.235, 0.02, 0.33), "paper")
    k.plate((-0.118, 0.052, 0), 0.22, 0.31, "page_register", pitch=-math.pi / 2)
    k.plate((0.118, 0.052, 0), 0.22, 0.31, "page_register", pitch=-math.pi / 2)
    k.cyl((0.16, 0.062, 0.1), (0.24, 0.064, -0.04), 0.004, "yellow", n=6)
    return k


def _cooler(open_):
    k = K().box((0, 0.17, 0), (0.62, 0.34, 0.38), "blue").box((0, 0.02, 0), (0.6, 0.04, 0.36), "white")
    if open_:
        k.box((0, 0.48, -0.26), (0.64, 0.4, 0.06), "white", pitch=-0.25)
        k.box((0, 0.335, 0), (0.54, 0.02, 0.3), "glass")
    else:
        k.box((0, 0.375, 0), (0.64, 0.075, 0.4), "white").box((0, 0.42, 0), (0.24, 0.02, 0.04), "grey")
    for s in (-1, 1):
        k.box((s * 0.33, 0.26, 0), (0.03, 0.05, 0.16), "white")
    return k


def _fish(body):
    k = K()
    G = np.zeros((11, 9, 3))
    for i in range(11):
        t = i / 10
        hh = 0.052 * math.sin(math.pi * min(1.0, t * 1.02 + 0.04)) ** 0.75 + 0.004
        for j in range(9):
            a = 2 * math.pi * j / 8
            G[i, j] = (0.45 * hh * math.cos(a), hh * math.sin(a), 0.17 - 0.3 * t)
    k.sheet(G, body)
    k.sheet(G[:, 5:8] * [1.01, 1.02, 1], "fishbelly")
    for s in (-1, 1):
        k.ball((s * 0.011, 0.012, 0.14), 0.007, "eye", 6, 4).ball((s * 0.014, 0.012, 0.142), 0.004, "black", 6, 4)
    for dy in (-0.05, 0.05):
        k.sheet([[[0, 0, -0.12], [0, 0, -0.14]], [[0, dy, -0.2], [0, dy * 0.4, -0.18]]], body)
    k.sheet([[[0, 0.045, 0.05], [0, 0.04, -0.06]], [[0, 0.085, 0.02], [0, 0.06, -0.07]]], body)
    return k


def _walkie():
    k = K().box((0, 0, 0), (0.06, 0.13, 0.034), "yellow").box((0, 0.0, 0.0), (0.064, 0.06, 0.036), "black")
    k.cyl((0.02, 0.065, 0), (0.02, 0.2, 0), 0.006, "black", 0.004).cyl((-0.016, 0.065, 0), (-0.016, 0.085, 0), 0.008, "black")
    for i in range(5):
        k.box((0, 0.045 - i * 0.008, 0.0185), (0.036, 0.003, 0.002), "black")
    k.box((-0.033, 0.0, 0), (0.006, 0.04, 0.02), "grey").ball((-0.018, 0.058, 0.017), 0.004, "red", 6, 4)
    return k


def _camera():
    k = K().box((0, 0, 0), (0.15, 0.09, 0.07), "cream").box((0, 0.055, -0.01), (0.15, 0.03, 0.06), "black")
    k.cyl((0, -0.005, 0.035), (0, -0.005, 0.06), 0.034, "black", n=14).cyl((0, -0.005, 0.06), (0, -0.005, 0.064), 0.026, "glass", n=14)
    k.box((0.05, 0.06, 0.02), (0.04, 0.022, 0.012), "white").box((-0.045, 0.058, 0.02), (0.02, 0.016, 0.01), "glass")
    for i, c in enumerate(("red", "orange", "yellow", "green", "blue")):
        k.box((-0.02 + i * 0.01, -0.035, 0.0355), (0.009, 0.02, 0.001), c)
    k.box((0, -0.04, 0.04), (0.11, 0.004, 0.02), "black").box((-0.065, 0.035, 0.037), (0.014, 0.014, 0.008), "red")
    return k


def _rifle():
    k = K().cyl((0, 0.02, 0.1), (0, 0.02, 0.72), 0.011, "blackmetal", n=8).cyl((0, -0.006, 0.1), (0, -0.006, 0.55), 0.009, "blackmetal", n=8)
    k.box((0, 0.0, 0.0), (0.035, 0.06, 0.24), "blackmetal").box((0, -0.01, 0.28), (0.04, 0.045, 0.3), "darkwood")
    k.box((0, -0.045, -0.24), (0.035, 0.085, 0.3), "darkwood", pitch=0.18).box((0, -0.05, -0.03), (0.008, 0.012, 0.11), "brass")
    k.box((0, 0.045, 0.7), (0.004, 0.02, 0.012), "blackmetal").box((0, 0.04, 0.12), (0.016, 0.012, 0.01), "blackmetal")
    return k


def _flaregun(loaded=True):
    k = K().cyl((0, 0, -0.02), (0, 0, 0.14), 0.02, "orange", n=12).cyl((0, 0, 0.14), (0, 0, 0.143), 0.015, "black", n=12)
    k.box((0, -0.012, -0.03), (0.034, 0.045, 0.06), "orange").box((0, -0.075, -0.05), (0.03, 0.1, 0.042), "orange", pitch=0.3)
    return k.box((0, -0.04, 0.0), (0.006, 0.02, 0.012), "black").box((0, 0.018, -0.055), (0.012, 0.024, 0.012), "black")


def _hand():
    """Leah's right hand closed round something, forearm running back along -z."""
    k = K().cyl((0.03, -0.05, -0.34), (0.0, -0.01, -0.07), 0.05, "sleeve", 0.038, 12)
    k.cyl((0.0, -0.01, -0.075), (0.0, -0.01, -0.045), 0.04, "sleeve", 0.04, 12)
    k.ball((0.0, -0.005, -0.005), (0.032, 0.042, 0.05), "skin", 12, 8)
    for i in range(4):
        y = 0.026 - i * 0.019
        k.cyl((0.026, y, 0.02), (0.006, y - 0.002, 0.05), 0.0105, "skin", n=8).cyl((0.006, y - 0.002, 0.05), (-0.024, y - 0.003, 0.034), 0.01, "skin", n=8)
        k.ball((0.026, y, 0.02), 0.0108, "skin", 8, 5).ball((0.006, y - 0.002, 0.05), 0.0105, "skin", 8, 5).ball((-0.024, y - 0.003, 0.034), 0.0098, "skin", 8, 5)
    k.cyl((-0.02, 0.03, 0.0), (-0.026, 0.042, 0.04), 0.0125, "skin", 0.0105, 8).ball((-0.026, 0.042, 0.042), 0.0106, "skin", 8, 5)
    return k


def _print(shape, mat):
    """A footprint lying flat (toe toward +z): outline polygons a hair above the ground."""
    k = K()

    def blob(cx, cz, rx, rz, n=14):
        rows = []
        for i in range(n):
            a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            for x, z in ((cx, cz), (cx + rx * math.sin(a), cz + rz * math.cos(a)), (cx + rx * math.sin(b), cz + rz * math.cos(b))):
                rows.append([x, 0.0, z, 0, 1, 0, x * 3, z * 3])
        k.add(mat, rows)
    if shape == "bare":
        blob(0, -0.075, 0.032, 0.042)
        blob(0.012, -0.01, 0.022, 0.07)
        blob(0, 0.06, 0.042, 0.038)
        for i in range(5):
            blob(-0.033 + i * 0.0175, 0.112 - abs(i - 0.6) * 0.008, 0.011 - i * 0.0012, 0.014 - i * 0.0012, 9)
    elif shape in ("boot", "shoe"):
        w = 0.052 if shape == "boot" else 0.044
        for z in np.linspace(-0.02, 0.135, 6):
            blob(0, z, w * math.sin(math.pi * (0.28 + (z + 0.02) * 3.4)) + 0.004, 0.011)
        for z in np.linspace(-0.13, -0.065, 3):
            blob(0, z, w * 0.75, 0.012)
    else:                                                        # deer: two slim halves
        for s in (-1, 1):
            blob(s * 0.016, 0.0, 0.013, 0.036)
    return k


def _guest():
    """A standing figure, all shadow: only ever seen far off, in fog."""
    k = K()
    prof = [(0.0, 0.13), (0.05, 0.1), (0.45, 0.105), (0.85, 0.15), (1.0, 0.17), (1.15, 0.15), (1.38, 0.2), (1.46, 0.13), (1.52, 0.055)]
    for (y0, r0), (y1, r1) in zip(prof[:-1], prof[1:]):
        k.cyl((0, y0, 0), (0, y1, 0), r0, "guest", r1, 10, False)
    k.ball((0, 1.63, 0.01), (0.085, 0.115, 0.1), "guest", 10, 7)
    for s in (-1, 1):
        k.cyl((s * 0.2, 1.4, 0), (s * 0.25, 1.1, 0.0), 0.045, "guest", 0.04, 7).cyl((s * 0.25, 1.1, 0.0), (s * 0.22, 0.72, 0.03), 0.04, "guest", 0.03, 7)
    return k


def _dash():
    """The car's cabin from the driver's seat: local frame = the car (front +z, driver on its left = +x)."""
    k = K().box((0, 0.80, 0.86), (1.5, 0.22, 0.34), "vinyl").box((0, 0.92, 0.95), (1.52, 0.05, 0.4), "vinyl", pitch=0.06)
    k.box((0.36, 0.93, 0.76), (0.42, 0.12, 0.1), "vinyl").plate((0.36, 0.935, 0.705), 0.36, 0.09, "gauges", yaw=math.pi)
    k.box((-0.08, 0.8, 0.685), (0.2, 0.06, 0.02), "black").box((-0.08, 0.72, 0.685), (0.24, 0.05, 0.02), "grey")
    k.box((-0.45, 0.76, 0.69), (0.4, 0.12, 0.02), "vinyl")
    pts = [(0.36 + 0.175 * math.cos(a), 0.83 + 0.175 * math.sin(a) * 0.94, 0.60 - 0.06 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)]
    k.tube(pts, 0.014, "blackleather", 7)                         # the wheel
    k.box((0.36, 0.83, 0.61), (0.09, 0.07, 0.04), "black")
    for a in (0.1, math.pi - 0.1, -math.pi / 2):
        k.cyl((0.36, 0.83, 0.61), (0.36 + 0.17 * math.cos(a), 0.83 + 0.16 * math.sin(a), 0.6 - 0.05 * math.sin(a)), 0.012, "black", n=6)
    k.box((0.0, 1.27, 0.42), (0.24, 0.065, 0.03), "black").plate((0.0, 1.27, 0.402), 0.22, 0.05, "mirror", yaw=math.pi)
    for s in (-1, 1):                                             # A pillars, door tops
        k.cyl((s * 0.73, 0.9, 0.92), (s * 0.56, 1.37, 0.28), 0.035, "vinyl", n=8)
        k.box((s * 0.78, 0.78, 0.0), (0.07, 0.3, 1.4), "vinyl")
    k.box((0, 1.385, -0.1), (1.16, 0.03, 0.8), "cream")
    k.box((0, 0.845, 1.5), (1.5, 0.05, 1.15), "hull_red", pitch=0.05)
    k.box((-0.38, 0.5, -0.22), (0.5, 0.14, 0.5), "vinyl").box((-0.38, 0.82, -0.46), (0.48, 0.6, 0.14), "vinyl", pitch=-0.15)
    return k


def _engine(cable):
    k = K().box((0, 0.02, 0), (1.15, 0.04, 0.7), "blackmetal").box((0, 0.14, -0.05), (0.5, 0.22, 0.36), "metal")
    k.box((0, 0.27, -0.05), (0.42, 0.05, 0.26), "red").box((-0.05, 0.2, 0.28), (0.8, 0.28, 0.06), "blackmetal")
    k.cyl((0.18, 0.28, 0.05), (0.18, 0.33, 0.05), 0.04, "black")
    k.box((0.42, 0.13, 0.05), (0.2, 0.2, 0.28), "black").box((0.42, 0.235, 0.05), (0.19, 0.015, 0.27), "grey")
    for z, c in ((-0.04, "red"), (0.14, "grey")):
        k.cyl((0.42, 0.24, z), (0.42, 0.27, z), 0.013, "metal")
    k.tube([(0.42, 0.27, -0.04), (0.34, 0.31, -0.08), (0.2, 0.28, -0.15)], 0.011, "red")
    k.tube([(-0.3, 0.24, 0.1), (-0.35, 0.3, 0.2), (-0.25, 0.32, 0.26)], 0.025, "black")
    if cable:
        k.tube([(0.42, 0.27, 0.14), (0.35, 0.33, 0.2), (0.22, 0.3, 0.12), (0.18, 0.25, 0.0)], 0.011, "black")
    else:
        k.box((0.42, 0.275, 0.14), (0.03, 0.012, 0.03), "copper")
    return k


def _cable():
    k = K().tube([(-0.24, 0.02, 0), (-0.12, 0.05, 0.08), (0.02, 0.025, 0.0), (0.12, 0.05, -0.07), (0.24, 0.02, 0.02)], 0.011, "black")
    k.box((-0.27, 0.02, 0), (0.06, 0.022, 0.045), "copper")
    return k.box((0.27, 0.02, 0.02), (0.06, 0.022, 0.045), "copper")


def _wall():
    """Pryce's wall: photographs and register pages, red string between the pins."""
    k = K().box((0, 0, 0.0), (2.0, 1.15, 0.02), "burlap")
    for x in (-1.0, 1.0):
        k.box((x, 0, 0.01), (0.05, 1.2, 0.04), "darkwood")
    for y in (-0.6, 0.6):
        k.box((0, y, 0.01), (2.05, 0.05, 0.04), "darkwood")
    cards = [(0.0, 0.05, 0.30, 0.24, "photo_2012", 0.02), (-0.62, 0.32, 0.17, 0.22, "page_1891", -0.06), (-0.75, -0.02, 0.17, 0.22, "page_1923", 0.05),
             (-0.46, -0.28, 0.17, 0.22, "page_1958", -0.03), (0.6, 0.34, 0.17, 0.22, "page_1986", 0.04), (0.74, 0.0, 0.17, 0.22, "page_2012", -0.05),
             (0.45, -0.3, 0.24, 0.2, "lake_map", 0.03), (-0.12, 0.4, 0.2, 0.15, "photo_wedding", -0.04), (0.02, -0.34, 0.2, 0.2, "note_rules", 0.02),
             (0.02, -0.13, 0.26, 0.07, "note_one", -0.02)]
    for x, y, w, h, key, r in cards:
        k.plate((x, y, 0.018 + abs(r) * 0.05), w, h, key, roll=r)
        k.ball((x, y + h / 2 - 0.012, 0.03), 0.008, "red", 6, 4)
    c = (0.0, 0.16, 0.032)
    for x, y, w, h, key, r in cards[1:8]:
        k.cyl(c, (x, y + h / 2 - 0.012, 0.032), 0.0022, "string", n=4, caps=False)
    return k


def _jackets():
    k = K()
    for i, c in enumerate(("canvas_orange", "canvas_orange", "canvas_red")):
        z = 0.0
        x = (i - 1) * 0.42
        for s in (-1, 1):
            k.ball((x + s * 0.09, -0.02, 0.07), (0.085, 0.25, 0.06), c, 10, 8)
        k.ball((x, 0.2, 0.06), (0.14, 0.09, 0.055), c, 10, 6).box((x, -0.06, 0.125), (0.3, 0.03, 0.01), "black")
        k.cyl((x, 0.32, 0.0), (x, 0.32, 0.07), 0.01, "blackmetal", n=6)
    return k


def _lantern_locker():
    k = K().box((0, 0.4, 0), (1.1, 0.7, 0.6), "hull_green")
    for x in (-0.45, 0.45):
        k.box((x, 0.03, 0), (0.08, 0.1, 0.56), "blackmetal")
    k.box((0, 0.4, 0.305), (0.02, 0.66, 0.01), "black")
    for s in (-1, 1):
        k.box((s * 0.1, 0.45, 0.315), (0.04, 0.12, 0.02), "metal")
    return k.plate((0.28, 0.5, 0.306), 0.3, 0.2, "sign_bear")


def _towels():
    k = K()
    for z, w, d, mat in ((-1.3, 0.55, 0.8, "canvas_blue"), (-0.4, 0.5, 0.7, "canvas_orange"), (0.9, 0.6, 0.62, "cloth_red")):
        for s in (-1, 1):
            G = np.zeros((7, 6, 3))
            for i in range(7):
                for j in range(6):
                    t = j / 5
                    G[i, j] = (s * (0.012 + 0.03 * t) + 0.018 * math.sin(i * 1.7 + t * 3), -d * t * (1.0 if s > 0 else 0.7), z - w / 2 + w * i / 6)
            k.sheet(G, mat)
        if mat == "cloth_red":                                   # Omar's hoodie: two sleeves and a hood
            for s in (-1, 1):
                k.cyl((0.0, -0.08, z + s * 0.28), (0.02, -0.55, z + s * 0.42), 0.075, mat, 0.055, 8)
            k.ball((0.0, -0.02, z), (0.07, 0.12, 0.15), mat, 8, 6)
        for q in (-0.2, 0.2):
            k.box((0, 0.015, z + q), (0.02, 0.07, 0.012), "cutwood")
    return k


def _hoodie():
    return K().ball((0, 0, 0), (0.22, 0.3, 0.15), "cloth_red", 12, 8)


def _door():
    """The cabin door (hinge at x = 0, opens toward +x; 0.96 x 2.03 m)."""
    k = K()
    for i in range(4):
        k.box((0.12 + 0.24 * i, 1.015, 0), (0.235, 2.03, 0.05), "darkwood")
    for y in (0.3, 1.75):
        k.box((0.48, y, 0.04), (0.86, 0.14, 0.03), "darkwood").box((0.48, y, -0.04), (0.86, 0.14, 0.03), "darkwood")
        k.box((0.14, y, 0.06), (0.26, 0.04, 0.008), "blackmetal")
    for z in (0.06, -0.06):
        k.ball((0.87, 1.0, z), 0.032, "brass", 10, 7)
    return k.box((0.87, 1.0, 0), (0.05, 0.13, 0.065), "brass")


def _net():
    k = K()
    for i in range(12):
        x = -0.8 + 1.6 * i / 11
        k.tube([(x, 0.8, 0.02), (x * 0.9 + 0.05 * math.sin(i * 2), 0.0, 0.07), (x * 0.95, -0.7 + 0.1 * math.sin(i), 0.04)], 0.005, "rope", 4)
    for j in range(9):
        y = 0.75 - 0.17 * j
        k.tube([(-0.78 + 1.56 * t, y - 0.1 * math.sin(math.pi * t), 0.04 + 0.03 * math.sin(t * 5 + j)) for t in np.linspace(0, 1, 7)], 0.005, "rope", 4)
    for i in range(5):
        k.ball((-0.7 + 0.35 * i, -0.72, 0.06), (0.05, 0.035, 0.035), "orange", 8, 5)
    return k


def _simple(name):
    k = K()
    if name == "rope_coil":
        for j in range(5):
            r = 0.19 - 0.012 * j
            k.tube([(r * math.cos(a), 0.02 + 0.024 * j, r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 17)], 0.016, "rope", 6)
    elif name == "paddles_wall":
        for s in (-0.18, 0.18):
            p = _paddle()
            for m, l_ in p.out.items():
                for t in l_:
                    t = t.copy()
                    t[:, 0] += s
                    t[:, 2] += 0.05
                    k.add(m, t)
    elif name == "tackle_box":
        k.box((0, 0.1, 0), (0.4, 0.2, 0.2), "green").box((0, 0.215, 0), (0.41, 0.03, 0.21), "grey").box((0, 0.26, 0), (0.16, 0.02, 0.02), "black")
        for s in (-1, 1):
            k.box((s * 0.12, 0.19, 0.105), (0.03, 0.04, 0.01), "metal")
    elif name == "rod":
        k.cyl((0, 0, 0), (0, 0.35, 0.04), 0.014, "leather", 0.012).cyl((0, 0.35, 0.04), (0, 1.9, 0.3), 0.007, "blackmetal", 0.0025, 7)
        k.cyl((-0.03, 0.32, 0.075), (0.03, 0.32, 0.075), 0.032, "metal", n=12).box((0.05, 0.32, 0.075), (0.05, 0.008, 0.008), "black")
        for t in (0.3, 0.6, 0.9):
            k.cyl((0, 0.35 + 1.55 * t, 0.052 + 0.26 * t), (0, 0.35 + 1.55 * t, 0.075 + 0.26 * t), 0.004, "metal", n=5)
    elif name == "float":
        k.ball((0, 0.02, 0), (0.028, 0.032, 0.028), "red", 10, 6).ball((0, -0.005, 0), (0.0285, 0.025, 0.0285), "white", 10, 6).cyl((0, 0.04, 0), (0, 0.09, 0), 0.004, "black")
    elif name == "desk":                                      # the host's desk: planks, two drawers a side
        for i in range(4):
            k.box((-0.24 + 0.16 * i, 0.775, 0), (0.155, 0.035, 1.5), "darkwood")
        for z in (-0.52, 0.52):
            k.box((0.04, 0.39, z), (0.52, 0.74, 0.4), "darkwood")
            for y in (0.2, 0.43, 0.64):
                k.box((-0.23, y, z), (0.03, 0.19, 0.35), "wood").ball((-0.262, y, z), 0.016, "brass", 8, 6)
        k.box((0.28, 0.5, 0), (0.02, 0.45, 0.7), "darkwood")
    elif name == "carving":
        k.plate((0, 0, 0.0), 0.34, 0.5, "carving")
    elif name == "lake_map":
        k.plate((0, 0, 0), 0.9, 0.68, "lake_map", pitch=-math.pi / 2)
    elif name == "padlock":
        k.box((0, 0, 0), (0.06, 0.055, 0.025), "brass").tube([(-0.02, 0.025, 0), (-0.02, 0.06, 0), (0.02, 0.06, 0), (0.02, 0.025, 0)], 0.007, "metal")
    elif name == "wire_cut":
        k.box((0, 0, 0.03), (0.14, 0.2, 0.06), "grey").box((0, 0.0, 0.062), (0.12, 0.18, 0.004), "plastic")
        k.tube([(0, 0.1, 0.03), (0.0, 0.22, 0.05), (0.03, 0.3, 0.09)], 0.012, "black")
        for dx, c in ((0.02, "red"), (0.035, "copper"), (0.05, "green")):
            k.cyl((0.03, 0.3, 0.09), (dx, 0.335, 0.1), 0.003, c, n=5)
    elif name == "calendar":
        k.plate((0, 0, 0.006), 0.34, 0.46, "calendar")
    elif name == "photo_corner":
        k.plate((0, 0, 0.002), 0.22, 0.17, "photo_2012", roll=0.1)
    elif name == "tapes":
        for i, r in enumerate((0.1, -0.15, 0.3)):
            k.box((0, 0.008 + 0.016 * i, 0), (0.1, 0.014, 0.064), "plastic", yaw=r)
            k.plate((0, 0.0165 + 0.016 * i, 0), 0.09, 0.03, f"tape{i + 1}", yaw=r, pitch=-math.pi / 2)
    elif name == "wedding":
        k.box((0, 0, 0.01), (0.34, 0.28, 0.025), "darkwood").plate((0, 0, 0.025), 0.28, 0.22, "photo_wedding")
    elif name == "phone":
        k.box((0, 0, 0.04), (0.19, 0.24, 0.07), "black").cyl((0, -0.02, 0.075), (0, -0.02, 0.085), 0.06, "white", n=16).cyl((0, -0.02, 0.085), (0, -0.02, 0.09), 0.03, "black", n=12)
        k.box((0, 0.12, 0.09), (0.22, 0.04, 0.045), "black")
        for s in (-1, 1):
            k.ball((s * 0.1, 0.1, 0.1), (0.035, 0.035, 0.03), "black", 10, 6)
        k.tube([(-0.09, -0.1, 0.05), (-0.11, -0.25, 0.06), (-0.05, -0.4, 0.06), (0.02, -0.3, 0.07)], 0.007, "black")
    elif name == "gun_rack":
        k.box((0, 0, 0.02), (1.0, 0.4, 0.03), "darkwood")
        for s in (-0.35, 0.35):
            for y in (-0.1, 0.1):
                k.box((s, y - 0.03, 0.07), (0.04, 0.03, 0.1), "darkwood").box((s, y, 0.115), (0.04, 0.07, 0.02), "darkwood")
    elif name == "keys":
        k.box((0, 0.03, 0.01), (0.3, 0.08, 0.02), "darkwood")
        for s in (-0.1, 0.0, 0.1):
            k.cyl((s, 0.02, 0.02), (s, 0.015, 0.05), 0.005, "brass", n=6)
        k.tube([(0.0 + 0.022 * math.cos(a), -0.015 + 0.022 * math.sin(a), 0.045) for a in np.linspace(0, 6.283, 11)], 0.003, "metal", 5)
        for a in (-0.3, 0.1, 0.4):
            k.box((0.03 * a, -0.07, 0.045), (0.012, 0.06, 0.004), "brass", roll=a)
    elif name == "mugs":
        for x, z, c in ((0, 0, "red"), (0.16, 0.08, "blue"), (0.05, 0.22, "white")):
            k.cyl((x, 0, z), (x, 0.09, z), 0.04, c, n=14, caps=False).cyl((x, 0.005, z), (x, 0.01, z), 0.039, c, n=14).cyl((x, 0.07, z), (x, 0.072, z), 0.037, "charcoal", n=14)
            k.tube([(x + 0.04, 0.07, z), (x + 0.065, 0.06, z), (x + 0.065, 0.03, z), (x + 0.04, 0.02, z)], 0.005, c, 5)
        for i in range(3):
            k.cyl((-0.4, 0.004 + 0.012 * i, 0.1), (-0.4, 0.012 + 0.012 * i, 0.1), 0.12, "white", 0.125, 18)
    elif name == "grill_pan":
        k.cyl((0, 0.02, 0), (0, 0.05, 0), 0.13, "blackmetal", 0.15, 18, True).box((0, 0.045, 0.26), (0.03, 0.018, 0.24), "darkwood")
        for i, (x, z) in enumerate(((-0.05, 0.02), (0.0, -0.04), (0.05, 0.03))):
            k.cyl((x - 0.045, 0.068, z), (x + 0.045, 0.068, z + 0.02), 0.016, "sausage" if i else "charcoal", n=8).ball((x - 0.045, 0.068, z), 0.016, "charcoal", 8, 5).ball((x + 0.045, 0.068, z + 0.02), 0.016, "charcoal", 8, 5)
    elif name == "lilypads":
        rng = np.random.default_rng(2)
        for _ in range(26):
            x, z, r, a0 = rng.uniform(-2.2, 2.2), rng.uniform(-2.2, 2.2), rng.uniform(0.1, 0.2), rng.uniform(0, 6)
            rows = []
            for i in range(13):
                a, b = a0 + 5.7 * i / 13, a0 + 5.7 * (i + 1) / 13
                for px, pz in ((x, z), (x + r * math.sin(a), z + r * math.cos(a)), (x + r * math.sin(b), z + r * math.cos(b))):
                    rows.append([px, 0.0, pz, 0, 1, 0, px * 2, pz * 2])
            k.add("lily", rows)
    elif name == "mailbox":
        k.box((0, 0.5, 0), (0.1, 1.0, 0.1), "darkwood").box((0, 1.1, 0), (0.18, 0.14, 0.46), "rust").cyl((0, 1.17, -0.23), (0, 1.17, 0.23), 0.09, "rust", n=14)
        k.box((0.1, 1.22, 0.1), (0.01, 0.12, 0.05), "red")
    elif name == "sausage":
        k.cyl((0, 0, -0.5), (0, 0, 0.1), 0.006, "bark", n=6).cyl((0, 0, 0.06), (0, 0, 0.2), 0.018, "charcoal", n=9).ball((0, 0, 0.2), 0.018, "sausage", 9, 5)
    elif name == "marshmallow":
        k.cyl((0, 0, -0.5), (0, 0, 0.16), 0.005, "bark", n=6).cyl((0, 0, 0.14), (0, 0, 0.19), 0.02, "white", n=10)
    elif name == "torchstick":
        k.cyl((0, 0, -0.35), (0, 0, 0.25), 0.014, "bark", 0.012, 7).ball((0, 0, 0.27), (0.02, 0.02, 0.05), "charcoal", 8, 5)
    elif name == "whistle":
        k.cyl((-0.011, 0, 0), (0.011, 0, 0), 0.016, "brass", n=14).box((0, 0.009, 0.028), (0.02, 0.014, 0.04), "brass")
        k.tube([(0, 0.01, -0.016), (0.02, 0.06, -0.05), (0.05, 0.16, -0.08)], 0.0035, "red", 5)
    elif name == "flare":
        k.ball((0, 0, 0), 0.25, "eye", 8, 6)
    elif name == "eyes":
        for s in (-1, 1):
            k.ball((s * 0.033, 0, 0), (0.011, 0.009, 0.006), "eye", 8, 5)
    elif name == "hanging_rope":
        k.cyl((0, 0, 0), (0, 3.0, 0), 0.014, "rope", n=7)
    elif name == "radio_smashed":
        k.box((0, 0.14, 0), (0.46, 0.26, 0.3), "hull_green").box((0, 0.14, 0.152), (0.4, 0.2, 0.01), "black")
        rng = np.random.default_rng(6)
        for i in range(9):
            x = -0.18 + 0.045 * i
            k.tube([(x, 0.2, 0.15), (x + rng.uniform(-.06, .06), 0.1, 0.24), (x + rng.uniform(-.1, .1), rng.uniform(-0.12, 0.02), 0.22)], 0.004, ("red", "yellow", "copper", "black")[i % 4], 5)
        k.box((0.12, 0.015, 0.3), (0.16, 0.02, 0.1), "plastic", yaw=0.6).box((-0.2, 0.0, 0.32), (0.06, 0.015, 0.09), "green", yaw=0.2)
    elif name == "radio_ok":
        k.box((0, 0.14, 0), (0.46, 0.26, 0.3), "hull_green").box((0, 0.14, 0.152), (0.42, 0.22, 0.01), "black").box((-0.08, 0.17, 0.16), (0.2, 0.08, 0.01), "yellow")
        for x in (0.07, 0.14):
            k.cyl((x, 0.1, 0.15), (x, 0.1, 0.18), 0.022, "grey", n=12)
        k.tube([(0.2, 0.08, 0.14), (0.3, -0.05, 0.2), (0.26, 0.0, 0.26)], 0.006, "black").box((0.26, 0.04, 0.27), (0.06, 0.09, 0.04), "black")
    elif name == "log_chunk":
        k.cyl((0, 0, -0.22), (0, 0, 0.22), 0.1, "bark", n=10, caps=False)
        for s in (-1, 1):
            k.cyl((0, 0, s * 0.22), (0, 0, s * 0.221), 0.1, "cutwood", n=10)
    elif name == "bandage":
        k.cyl((0, -0.06, 0), (0, 0.06, 0), 0.062, "bandage", 0.066, 12, False)
    elif name == "photo_blank":
        k.plate((0, 0, 0), 0.088, 0.107, "photo_frame", back="white")
    elif name == "hand_wet":
        h = _hand()
        for m, l_ in h.out.items():
            for t in l_:
                k.add("fishbelly" if m == "skin" else "wet", t)
    elif name == "dadface":
        k.plate((0, 0, 0), 0.42, 0.5, "dadface", pitch=-math.pi / 2)
    elif name == "sign_entrance":
        k.plate((0, 0, 0), 2.56, 0.78, "sign_entrance")
    elif name == "flood":
        rows = []
        for i in range(10):
            for j in range(20):
                q = [(-9 + 1.8 * (i + a), 0.03 * math.sin((i + a) * 2.1 + (j + b) * 1.3), -32 + 3.2 * (j + b)) for a, b in ((0, 0), (0, 1), (1, 1), (1, 0))]
                for t in (0, 1, 2, 0, 2, 3):
                    x, y, z = q[t]
                    n = np.array([0.06 * math.cos(x * 2.0 + z), 1.0, 0.05 * math.sin(z * 1.7)])
                    n /= np.linalg.norm(n)
                    rows.append([x, y, z, *n, x * 0.3, z * 0.3])
        k.add("flood", rows)
    elif name == "wet_patch":
        rows = []
        for i in range(16):
            a, b = 2 * math.pi * i / 16, 2 * math.pi * (i + 1) / 16
            f = lambda q: 0.5 + 0.1 * math.sin(q * 3) + 0.06 * math.sin(q * 5 + 1)
            for x, z in ((0, 0), (f(a) * math.sin(a), f(a) * math.cos(a)), (f(b) * math.sin(b), f(b) * math.cos(b))):
                rows.append([x, 0.0, z, 0, 1, 0, x, z])
        k.add("wet", rows)
    else:
        return None
    return k


def build(name):
    table = {
        "canoe": lambda: _canoe("hull_green"), "canoe_red": lambda: _canoe("hull_red"), "paddle": _paddle,
        "camp_chair_blue": lambda: _chair("canvas_blue"), "camp_chair_red": lambda: _chair("canvas_red"),
        "register": _book, "cooler": lambda: _cooler(False), "cooler_open": lambda: _cooler(True),
        "fish_a": lambda: _fish("fish"), "fish_b": lambda: _fish("perch"), "walkie": _walkie, "camera": _camera,
        "rifle": _rifle, "flaregun": _flaregun, "hand": _hand, "guest": _guest, "dash": _dash,
        "engine": lambda: _engine(False), "engine_fixed": lambda: _engine(True), "cable": _cable,
        "photo_wall": _wall, "life_jackets": _jackets, "food_locker": _lantern_locker, "towels": _towels,
        "cabin_door": _door, "net": _net, "hoodie": _hoodie,
        "sign_tower": lambda: _post_sign("sign_tower", 1.0, 0.3), "sign_sites": lambda: _post_sign("sign_sites", 0.9, 0.42),
        "sign_loop": lambda: _post_sign("sign_loop", 0.9, 0.3, 1.3), "sign_nine": lambda: _post_sign("sign_nine", 0.32, 0.32, 1.2),
        "sign_ten": lambda: _post_sign("sign_ten", 0.5, 0.6, 1.9),
    }
    for shape in ("bare", "boot", "shoe", "deer"):
        table[f"print_{shape}"] = lambda s=shape: _print(s, "wet" if s == "bare" else "mudprint")
        table[f"print_{shape}_old"] = lambda s=shape: _print(s, "oldprint")
    return table[name]() if name in table else _simple(name)


def _page_card(key):
    """A picture on a sheet of paper, 30 cm tall, for holding up to the eye."""
    img = picture(key)
    h, w = img.shape[:2]
    H = 0.30 if h >= w else 0.40 * h / w
    k = K().plate((0, 0, 0), H * w / h, H, key)
    return k.finish()


def parts(name):
    if name.startswith("page:"):
        if name not in _parts:
            _parts[name] = _page_card(name[5:])
        return _parts[name]
    if name not in _parts:
        k = build(name)
        if k is None:
            raise KeyError(f"no kit part '{name}'")
        _parts[name] = k.finish()
    return _parts[name]


# ------------------------------------------------------------------------------------ pictures
_FONTS = {                       # hand -> Windows fonts to try (read from the player's own system, not shipped)
    "leah": ("segoepr.ttf", "comic.ttf"), "pryce": ("Inkfree.ttf", "segoepr.ttf"), "tessa": ("segoesc.ttf", "segoepr.ttf"),
    "old": ("Gabriola.ttf", "georgiai.ttf"), "camper": ("comic.ttf", "segoepr.ttf"), "omar": ("comicz.ttf", "comic.ttf"),
    "print": ("georgiab.ttf", "timesbd.ttf"), "sans": ("arialbd.ttf",),
}


def _font(hand, size):
    from PIL import ImageFont
    base = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    for f in _FONTS.get(hand, ()):
        try:
            return ImageFont.truetype(os.path.join(base, f), size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


def _paper(w, h, tone=(224, 214, 188), seed=1, lined=False):
    n = _noise((h, w), seed) * 3.0
    blot = np.kron(_noise((h // 64 + 1, w // 64 + 1), seed + 1), np.ones((64, 64)))[:h, :w] * 3.0
    yy, xx = np.mgrid[0:h, 0:w]
    edge = np.minimum(np.minimum(xx, w - xx) / (w * 0.12), np.minimum(yy, h - yy) / (h * 0.12))
    age = (1.0 - np.clip(edge, 0, 1)) * 26.0
    from PIL import Image, ImageFilter
    im = Image.fromarray(np.clip(np.asarray(tone, float)[None, None] + (n + blot - age)[..., None], 0, 255).astype(np.uint8))
    im = im.filter(ImageFilter.GaussianBlur(0.8))
    if lined:
        from PIL import ImageDraw
        d = ImageDraw.Draw(im)
        for y in range(int(h * 0.16), h - 20, int(h * 0.062)):
            d.line([(w * 0.06, y), (w * 0.94, y)], fill=(176, 172, 168), width=1)
    return im


def _write(im, lines, x, y, hand, size, ink=(30, 34, 70), gap=1.35, centre=False, jitter=0.0):
    from PIL import ImageDraw
    d = ImageDraw.Draw(im)
    f = _font(hand, size)
    rng = np.random.default_rng(len(lines) + size)
    for s in lines:
        tx = x
        if centre:
            tx = x - d.textlength(s, font=f) / 2
        d.text((tx + rng.uniform(-jitter, jitter), y + rng.uniform(-jitter, jitter)), s, font=f, fill=ink)
        y += size * gap
    return y


def _wrap(s, n):
    out, line = [], ""
    for w in s.split():
        if len(line) + len(w) + 1 > n:
            out.append(line)
            line = w
        else:
            line = (line + " " + w).strip()
    return out + [line]


def _grade(im, sepia=0.6, grain=9.0, seed=1, blur=0.8):
    from PIL import Image, ImageFilter
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(blur)), np.float32)
    g = a.mean(-1, keepdims=True) * np.array([1.08, 0.95, 0.74])
    a = a * (1 - sepia) + g * sepia
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    v = 1.0 - 0.45 * (((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2) * 2.0)
    a = a * v[..., None] + _noise((h, w, 1), seed) * grain
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _lake_backdrop(w, h, sky=(188, 196, 200), seed=3):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), sky)
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    hz = int(h * 0.46)
    for x in range(-10, w, 5):                                    # the far shore's trees
        t = rng.uniform(0.05, 0.16) * h
        d.polygon([(x - 7, hz), (x, hz - t), (x + 7, hz)], fill=(62, 78, 66))
    d.rectangle([0, hz, w, h], fill=(120, 136, 140))
    for _ in range(160):
        x, y = rng.uniform(0, w), rng.uniform(hz + 3, h)
        d.line([(x, y), (x + rng.uniform(8, 34), y)], fill=(146, 160, 162))
    return im


def _person(d, x, foot, hgt, top, legs, hair, skin=(206, 168, 140), arms=None, dress=None):
    """A small painted figure for the old photographs."""
    u = hgt / 8.0
    hy = foot - hgt + u * 0.6
    if dress:
        d.polygon([(x - u * 0.8, foot - hgt + u * 1.5), (x + u * 0.8, foot - hgt + u * 1.5), (x + u * 1.9, foot), (x - u * 1.9, foot)], fill=dress)
    else:
        for s in (-1, 1):
            d.rounded_rectangle([x + s * u * 0.55 - u * 0.42, foot - hgt * 0.5, x + s * u * 0.55 + u * 0.42, foot], u * 0.2, fill=legs)
        d.rounded_rectangle([x - u * 1.05, foot - hgt + u * 1.45, x + u * 1.05, foot - hgt * 0.47], u * 0.5, fill=top)
    for s in (-1, 1):
        d.line([(x + s * u * 1.05, foot - hgt + u * 1.8), (x + s * u * 1.5, foot - hgt * 0.5)], fill=top if not dress else dress, width=max(2, int(u * 0.5)))
        d.ellipse([x + s * u * 1.5 - u * 0.25, foot - hgt * 0.5 - u * 0.2, x + s * u * 1.5 + u * 0.25, foot - hgt * 0.5 + u * 0.35], fill=skin)
    d.rectangle([x - u * 0.25, foot - hgt + u * 1.05, x + u * 0.25, foot - hgt + u * 1.6], fill=skin)
    d.ellipse([x - u * 0.6, hy - u * 0.65, x + u * 0.6, hy + u * 0.75], fill=hair)
    d.ellipse([x - u * 0.48, hy - u * 0.35, x + u * 0.48, hy + u * 0.7], fill=skin)
    for s in (-1, 1):
        d.ellipse([x + s * u * 0.2 - 1, hy + u * 0.05, x + s * u * 0.2 + 1, hy + u * 0.05 + 2], fill=(50, 40, 36))
    d.arc([x - u * 0.2, hy + u * 0.1, x + u * 0.2, hy + u * 0.45], 20, 160, fill=(120, 60, 50))


def picture(key):
    if key not in _pics:
        try:
            im = _picture(key)
        except ImportError:                                       # no Pillow: a blank card, the game still runs
            im = None
        _pics[key] = np.ascontiguousarray(np.asarray(im.convert("RGB"), np.uint8)) if im is not None \
            else np.full((64, 64, 3), 190, np.uint8)
    return _pics[key]


def set_picture(key, arr):
    """Replace a picture (the photograph the player takes)."""
    _pics[key] = np.ascontiguousarray(np.asarray(arr, np.uint8))


def _board(w, h, lines, paint=(74, 46, 28), ink=(228, 214, 176), sizes=None, hand="print"):
    from PIL import Image, ImageDraw
    img = mat_image("wood")
    a = np.asarray(Image.fromarray(img).resize((w // 2, w // 2)), np.float32)
    a = np.tile(a, (h // (w // 2) + 1, 3, 1))[:h, :w]
    a = a / 160.0 * np.asarray(paint, np.float32)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.rectangle([6, 6, w - 7, h - 7], outline=ink, width=max(2, h // 70))
    sizes = sizes or [h // (len(lines) + 1)] * len(lines)
    y = (h - sum(sizes) * 1.2) / 2
    for s, sz in zip(lines, sizes):
        f = _font(hand, int(sz))
        while d.textlength(s, font=f) > w * 0.92 and sz > 8:
            sz -= 2
            f = _font(hand, int(sz))
        d.text(((w - d.textlength(s, font=f)) / 2, y), s, font=f, fill=ink)
        y += sz * 1.22
    a = np.asarray(im, np.float32)                               # chipped paint
    n = np.kron(_noise((h // 4 + 1, w // 4 + 1), 9), np.ones((4, 4)))[:h, :w]
    a = np.where((n > 1.9)[..., None], a * 0.55 + 40, a)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def _lake_map(w=900, h=680):
    from PIL import ImageDraw
    im = _paper(w, h, (214, 204, 170), 7)
    d = ImageDraw.Draw(im)

    def P(x, z):                                                 # world -> map
        return (w * (x + 240) / 480, h * (z + 130) / 340)
    blue, ink = (150, 176, 186), (70, 54, 40)
    pts = []
    for a in np.linspace(0, 2 * math.pi, 80):
        r = 1.0 + 0.04 * math.sin(a * 5) + 0.03 * math.sin(a * 9 + 1)
        pts.append(P(70 + 145 * r * math.cos(a), 90 + 92 * r * math.sin(a)))
    d.polygon(pts, fill=blue, outline=ink)
    for k in (0.75, 0.5, 0.28):
        d.polygon([P(70 + (x_ - 70) * 1.0, 90 + (z_ - 90) * 1.0) for x_, z_ in
                   ((70 + 145 * k * math.cos(a), 90 + 92 * k * math.sin(a)) for a in np.linspace(0, 6.283, 50))], outline=(120, 146, 160))
    d.ellipse([*P(4, 83), *P(32, 110)], fill=(206, 200, 160), outline=ink)
    from . import layout as L
    d.line([P(x, float(L.road_z(float(x)))) for x in range(-240, 180, 6)], fill=ink, width=4)
    d.line([P(*p) for p in L.TRAIL], fill=ink, width=2)
    d.line([P(*p) for p in L.TOWER_TRAIL], fill=ink, width=2)
    for name, x, z in (("HOST CABIN", L.CABIN[0], L.CABIN[1]), ("SITE 9", L.CAMP[0] - 22, L.CAMP[1]), ("FIRE TOWER", L.TOWER[0] - 20, L.TOWER[1]),
                       ("WREN ISLAND", -2, 116), ("BRIDGE", L.BRIDGE_X - 10, -20), ("BOATHOUSE", -112, 116)):
        px, py = P(x, z)
        d.rectangle([px - 4, py - 4, px + 4, py + 4], fill=(150, 40, 30))
        _write(im, [name], px + 8, py - 8, "print", 17, ink)
    _write(im, ["LAKE WREN"], *P(64, 46), "print", 34, (60, 90, 110))
    return im


def _page(title, entries, seed=1):
    """A register page: entries = [(text, hand, ink)]."""
    im = _paper(660, 860, seed=seed, lined=True)
    _write(im, [title], 330, 44, "print", 26, (110, 50, 40), centre=True)
    y = 136
    inks = {"pryce": (24, 24, 30), "old": (74, 52, 36), "leah": (36, 50, 120), "tessa": (90, 92, 98), "camper": (60, 40, 90)}
    for text, hand in entries:
        sz = 36 if hand != "old" else 42
        y = _write(im, _wrap(text, 32 if hand != "old" else 36), 56, y, hand, sz, inks.get(hand, (30, 34, 70)), 1.32, jitter=1.5) + 18
    return im


def _picture(key):
    from PIL import Image, ImageDraw, ImageFilter
    if key == "sign_entrance":
        return _board(1024, 312, ["LAKE WREN CAMPGROUND", "FINAL SEASON", "THANK YOU FOR 100 YEARS"], sizes=[96, 62, 50])
    if key == "sign_tower":
        return _board(512, 154, ["FIRE TOWER  2 km"], sizes=[58])
    if key == "sign_sites":
        return _board(512, 240, ["SITES 1 - 12", "LAKE AND BOATHOUSE"], sizes=[70, 40])
    if key == "sign_loop":
        return _board(512, 170, ["LAKE LOOP", "NO SWIMMING AFTER DARK"], sizes=[56, 34])
    if key == "sign_nine":
        return _board(256, 256, ["9"], sizes=[190])
    if key == "sign_ten":
        return _board(256, 300, ["SPEED", "10"], paint=(150, 148, 140), ink=(24, 24, 24), sizes=[52, 150], hand="sans")
    if key == "sign_bear":
        return _board(256, 170, ["BEAR COUNTRY", "LOCK YOUR FOOD"], paint=(120, 90, 20), ink=(20, 16, 10), sizes=[34, 30], hand="sans")
    if key == "lake_map":
        return _lake_map()
    if key in ("tape1", "tape2", "tape3"):
        im = _paper(256, 84, (226, 220, 200), 4)
        _write(im, [{"tape1": "Aug 15 - Ruthie", "tape2": "Aug 18 - the pen", "tape3": "Aug 20 - God forgive me"}[key]], 128, 22, "pryce", 26, (30, 30, 40), centre=True)
        return im
    if key == "gauges":
        im = Image.new("RGB", (360, 90), (12, 12, 13))
        d = ImageDraw.Draw(im)
        for cx in (90, 270):
            d.ellipse([cx - 42, 4, cx + 42, 88], outline=(170, 160, 140), width=2)
            for a in np.linspace(math.pi * 0.8, math.pi * 2.2, 9):
                d.line([(cx + 34 * math.cos(a), 46 + 34 * math.sin(a)), (cx + 40 * math.cos(a), 46 + 40 * math.sin(a))], fill=(220, 210, 190), width=2)
            d.line([(cx, 46), (cx - 22, 66)], fill=(220, 70, 40), width=3)
        return im
    if key == "mirror":
        im = Image.new("RGB", (220, 50), (60, 70, 80))
        d = ImageDraw.Draw(im)
        for x in range(0, 220, 9):
            d.polygon([(x - 8, 50), (x, 12 + (x * 7) % 17), (x + 8, 50)], fill=(26, 34, 30))
        return im.filter(ImageFilter.GaussianBlur(1.2))
    if key == "calendar":
        im = _paper(340, 460, (232, 228, 214), 6)
        d = ImageDraw.Draw(im)
        lake = _grade(_lake_backdrop(300, 170), 0.2, 4)
        im.paste(lake, (20, 20))
        _write(im, ["SEPTEMBER"], 170, 204, "print", 30, (120, 40, 30), centre=True)
        for r in range(5):
            for c in range(7):
                n = r * 7 + c + 1
                if n <= 30:
                    _write(im, [str(n)], 26 + c * 43, 250 + r * 40, "print", 18, (50, 46, 42))
                    if n < 26:
                        d.line([(24 + c * 43, 270 + r * 40), (48 + c * 43, 250 + r * 40)], fill=(160, 40, 36), width=2)
        return im
    if key == "carving":
        a = np.asarray(Image.fromarray(mat_image("bark")).resize((340, 500)), np.float32)
        im = Image.fromarray(np.clip(a * 1.05, 0, 255).astype(np.uint8))
        for s, x, y, sz in (("J+K", 30, 30, 44), ("RON 74", 180, 60, 34), ("T.O.", 60, 110, 30), ("A + M", 190, 150, 36), ("'88", 40, 190, 30),
                            ("W + R", 170, 225, 40), ("D.M. + L.M.", 44, 320, 46), ("2012", 110, 384, 46), ("SAM", 230, 450, 26)):
            hot = y in (320, 384)
            _write(im, [s], x + 2, y + 3, "print", sz, (26, 18, 12))
            _write(im, [s], x, y, "print", sz, (226, 188, 130) if hot else (150, 122, 92))
        return im
    if key == "photo_2012":
        im = _lake_backdrop(720, 560)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 380, 720, 560], fill=(128, 118, 92))
        d.rounded_rectangle([40, 300, 400, 420], 30, fill=(60, 84, 124))            # the car
        d.polygon([(110, 304), (160, 236), (320, 236), (372, 304)], fill=(72, 98, 138))
        d.polygon([(128, 300), (168, 248), (236, 248), (236, 300)], fill=(170, 186, 190))
        d.polygon([(248, 300), (248, 248), (312, 248), (350, 300)], fill=(170, 186, 190))
        for x in (120, 330):
            d.ellipse([x - 38, 384, x + 38, 460], fill=(30, 30, 30))
            d.ellipse([x - 18, 404, x + 18, 440], fill=(140, 140, 140))
        d.rectangle([344, 372, 400, 392], fill=(220, 220, 214))
        _write(im, ["OHIO"], 352, 372, "sans", 16, (30, 50, 110))
        _person(d, 470, 520, 270, (96, 106, 92), (60, 58, 66), (34, 24, 20))          # Daniel: dark wet hair
        for dx in (-14, -4, 8):
            d.line([(470 + dx, 262), (468 + dx, 296)], fill=(30, 22, 18), width=4)
        _person(d, 560, 520, 245, (176, 96, 88), (70, 80, 110), (120, 78, 44))
        _person(d, 515, 530, 165, (222, 190, 80), (96, 120, 160), (110, 70, 40))     # Leah, 9
        d.ellipse([510, 470, 522, 482], fill=(220, 180, 70))
        return _grade(im, 0.35, 8, 2, 1.1)
    if key == "photo_wedding":
        im = _lake_backdrop(560, 440, (206, 204, 192))
        d = ImageDraw.Draw(im)
        for i in range(12):
            d.rectangle([60, 330 + i * 10, 500, 338 + i * 10], fill=(130 - i * 3, 116 - i * 3, 96 - i * 3))
        _person(d, 240, 400, 240, (52, 52, 58), (46, 46, 52), (50, 40, 32))
        _person(d, 320, 402, 220, (236, 232, 222), (236, 232, 222), (120, 84, 50), dress=(236, 232, 222))
        return _grade(im, 0.9, 9, 5, 1.2)
    if key == "photo_frame":
        im = Image.new("RGB", (352, 428), (236, 234, 226))
        ImageDraw.Draw(im).rectangle([24, 24, 328, 330], fill=(52, 58, 56))
        return im
    if key == "photo_omar":
        im = Image.new("RGB", (352, 428), (236, 234, 226))
        s = Image.new("RGB", (304, 306), (16, 16, 22))
        d = ImageDraw.Draw(s)
        d.ellipse([-40, 210, 344, 420], fill=(50, 30, 20))
        for i in range(10):
            d.ellipse([20 + i * 3, 220 + i * 2, 110 - i * 4, 300 - i * 2], fill=(220, 120 + i * 8, 40))
        _person(d, 180, 330, 300, (150, 60, 52), (60, 60, 70), (26, 20, 18), (196, 146, 112))
        d.line([(120, 190), (70, 150)], fill=(120, 90, 60), width=5)
        d.ellipse([52, 138, 88, 156], fill=(40, 22, 16))
        im.paste(_grade(s, 0.15, 6, 4, 1.0), (24, 24))
        return im
    if key == "dadface":
        # a man's face under dark water: pale, blurred, rippled - on screen for one frame
        w, h = 420, 500
        yy, xx = np.mgrid[0:h, 0:w].astype(float)
        X = (xx - w / 2 + 10 * np.sin(yy / 23.0)) / (w * 0.27)
        Y = (yy - h / 2 + 8 * np.sin(xx / 31.0)) / (h * 0.36)
        a = np.zeros((h, w, 3)) + [10, 17, 20]
        face = np.clip(1.15 - np.sqrt(X * X + Y * Y), 0, 1) ** 0.6
        a += face[..., None] * [96, 112, 104]
        for sx in (-0.4, 0.4):
            e = np.exp(-(((X - sx) / 0.2) ** 2 + ((Y + 0.2) / 0.1) ** 2))
            a -= e[..., None] * 90
            w_ = np.exp(-(((X - sx) / 0.11) ** 2 + ((Y + 0.2) / 0.055) ** 2))
            a += w_[..., None] * 120
            p = np.exp(-(((X - sx) / 0.045) ** 2 + ((Y + 0.2) / 0.05) ** 2))
            a -= p[..., None] * 130
        a -= (np.exp(-((X / 0.1) ** 2 + ((Y - 0.12) / 0.1) ** 2)) * 26)[..., None]
        a -= (np.exp(-((X / 0.26) ** 2 + ((Y - 0.42) / 0.035) ** 2)) * 60)[..., None]
        hair = np.clip((-Y - 0.5 + 0.12 * np.sin(X * 9)) * 2.5, 0, 1) * np.clip(1.3 - np.sqrt(X * X + Y * Y), 0, 1)
        a *= (1 - 0.8 * hair)[..., None]
        return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
    if key.startswith("page_") or key.startswith("note_"):
        from ..episodes import campfire_dialogue as S
        spec = S.PAGES.get(key)
        if spec is None:
            return _page("TRAIL REGISTER", [("Moss - Site 9 - 3", "leah")])
        if spec.get("kind") == "note":
            w, h = spec.get("size", (640, 480))
            im = _paper(w, h, spec.get("tone", (230, 222, 196)), len(key), lined=spec.get("lined", False))
            y = 40
            for text, hand, size in spec["lines"]:
                y = _write(im, _wrap(text, int(w * 1.75 / size)), 40, y, hand, size, (26, 26, 34), 1.3, jitter=1.0) + size * 0.4
            return im
        return _page(spec.get("title", "LAKE WREN - TRAIL REGISTER"), spec["lines"], len(key))
    return None
