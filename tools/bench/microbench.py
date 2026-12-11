"""CPU micro-benchmark: what per-frame game work costs in plain Python vs NumPy on this PC.

    py tools/bench/microbench.py

No window, no GPU. Each line: the work, milliseconds per frame, and what share of a 60 FPS frame
(16.7 ms) it would eat.
"""
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench_scene as S  # noqa: E402


def timeit(fn, reps=50):
    fn()
    t = time.perf_counter()
    for _ in range(reps):
        fn()
    return (time.perf_counter() - t) / reps * 1000.0


def main():
    hf = S.Heightfield()
    trees = S.scatter_trees(hf, 2000)
    eye = np.array([-100.0, 16.0, -26.0])
    f = 1.0 / math.tan(math.radians(30))
    proj = np.array([[f / 1.78, 0, 0, 0], [0, f, 0, 0], [0, 0, -1.0001, -0.3], [0, 0, -1, 0]])
    planes = S.frustum_planes(proj @ np.eye(4))
    rows = []

    def py_cull():                                    # the old way: a Python loop over objects
        out = []
        for t in trees:
            cx, cy, cz, r = float(t[0]), float(t[1] + t[3] * 0.5), float(t[2]), float(t[3] * 0.6)
            ok = True
            for a, b, c, d in planes:
                if a * cx + b * cy + c * cz + d < -r:
                    ok = False
                    break
            if ok:
                out.append(t)
        return out
    rows.append(("frustum-cull 2,000 trees, Python loop", timeit(py_cull, 10)))
    rows.append(("frustum-cull 2,000 trees, NumPy", timeit(lambda: S.split_lods(trees, eye, planes, (24, 65), 210))))
    big = S.scatter_trees(hf, 8000, spacing=3.0)
    rows.append(("frustum-cull + LOD split 8,000 trees, NumPy", timeit(lambda: S.split_lods(big, eye, planes, (24, 65), 210))))

    def py_matrices():                                # one 4x4 model matrix per tree in Python
        out = []
        for t in trees[:500]:
            c, s = math.cos(t[4]), math.sin(t[4])
            out.append(np.array([[c * t[3], 0, s * t[3], t[0]], [0, t[3], 0, t[1]], [-s * t[3], 0, c * t[3], t[2]],
                                 [0, 0, 0, 1]], np.float32))
        return out
    rows.append(("500 model matrices built one by one (np.array per object)", timeit(py_matrices, 10)))

    pts = np.random.default_rng(0).uniform(-300, 300, (5000, 2))
    rows.append(("5,000 terrain height lookups, NumPy", timeit(lambda: hf.sample(pts[:, 0], pts[:, 1]))))

    def py_heights():
        return [float(hf.sample(np.array([x]), np.array([z]))[0]) for x, z in pts[:500]]
    rows.append(("500 terrain height lookups, one call each", timeit(py_heights, 10)))

    # perception-style work for the hunter: distances and view-cone tests against 2,000 footprints
    prints = np.random.default_rng(1).uniform(-300, 300, (2000, 3))

    def py_tracks():
        hx, hz, fx, fz = 0.0, 0.0, 1.0, 0.0
        seen = 0
        for x, _, z in prints:
            dx, dz = x - hx, z - hz
            d = math.hypot(dx, dz)
            if d < 25 and (dx * fx + dz * fz) > 0.5 * d:
                seen += 1
        return seen

    def np_tracks():
        d = np.hypot(prints[:, 0], prints[:, 2])
        return int(np.count_nonzero((d < 25) & (prints[:, 0] > 0.5 * d)))
    rows.append(("hunter checks 2,000 footprints, Python loop", timeit(py_tracks, 10)))
    rows.append(("hunter checks 2,000 footprints, NumPy", timeit(np_tracks)))

    print(f"{'work per frame':62s} {'ms':>7s} {'of 16.7 ms':>10s}")
    for name, ms in rows:
        print(f"{name:62s} {ms:7.3f} {ms / 16.7 * 100:9.1f}%")
    return rows


if __name__ == "__main__":
    main()
