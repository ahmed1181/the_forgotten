"""Asset-pass views (docs/asset_pass/): every new asset in the real game lighting.

    py tools/asset_shot.py docs/asset_pass/after [only,names]
"""
import math
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("FORGOTTEN_NO_DRIVE", "1")
os.environ.setdefault("FORGOTTEN_SAVE_DIR", tempfile.mkdtemp(prefix="forgotten_assetshot_"))
import OpenGL  # noqa: E402
OpenGL.ERROR_CHECKING = False
import campfire_shot as CS  # noqa: E402
from tent_shot import _fresh  # noqa: E402


def views():
    from game.campfire import layout as L
    fx, fz = L.FIRE
    tx, tz = L.TABLE
    ts = L.TENT_TESSA
    return {
        # name: (dusk, fire, flash, eye x, z, look x, z, look height above ground)
        "a1_fire_ash_bucket": (0.35, 1.0, False, fx - 2.2, fz - 3.6, fx - 0.4, fz - 0.8, -0.2),
        "a2_table_kit":       (0.55, 1.0, False, tx + 0.4, tz - 1.6, tx, tz, 0.55),
        "a3_stool_hatchet":   (0.55, 1.0, False, fx + 1.0, fz - 0.6, ts[0] - 1.0, ts[1] + 1.5, 0.1),
        "a4_camp_edge":       (0.6, 1.0, False, fx + 2.0, fz + 3.5, -106.0, -19.0, 0.3),
        "a5_rocks_flash":     (0.0, 0.6, True, -80.0, -2.5, -82.0, 4.5, 0.4),
        "a6_fallen_log":      (0.6, 1.0, False, -98.0, -34.5, -101.5, -31.0, 0.0),
        "a7_night_sky":       (0.0, 0.5, False, fx + 2.0, fz + 2.0, fx + 8.0, fz + 30.0, 22.0),
        "a8_cabin":           (0.55, 0.0, False, L.CABIN[0] + 4.0, L.CABIN[1] + 9.0, L.CABIN[0], L.CABIN[1], 1.2),
        "a9_torch_in_hand":   (0.0, 0.7, True, fx + 6.0, fz - 2.0, fx + 9.0, fz - 9.0, 0.0),
        "a10_stump_site3":    (0.6, 0.0, False, L.SITE3[0] + 7.0, L.SITE3[1] - 6.0, L.SITE3[0] + 4.5, L.SITE3[1] - 2.5, 0.2),
    }


def shore_view(world):
    """The sandy shore nearest the camp: a sand decal vertex (prop kind 28) well inside its mask."""
    import numpy as np
    from game.campfire import layout as L
    kit = world.level.kit
    k = np.floor(kit[:, 6] + 0.5)
    sand = kit[(k == 28) & (kit[:, 7] > 0.9) & (kit[:, 1] > 0.05)]
    if not len(sand):
        return None
    fx, fz = L.FIRE
    i = int(np.argmin(np.hypot(sand[:, 0] - fx, sand[:, 2] - fz)))
    x, z = float(sand[i, 0]), float(sand[i, 2])
    lx, lz = L.LAKE_C
    d = np.array([lx - x, lz - z]); d /= np.linalg.norm(d)
    return x - d[0] * 4.0, z - d[1] * 4.0, x + d[0] * 3.0, z + d[1] * 3.0


def main(out, only=None):
    os.makedirs(out, exist_ok=True)
    g = CS.make_game((1280, 720))
    g.settings["quality"] = "high"
    g.start_campfire(1)
    items = list(views().items())
    sv = shore_view(g.campfire.world)
    if sv:
        ex, ez, lx, lz = sv
        items.append(("a11_lake_shore", (0.6, 0.0, False, ex, ez, lx, lz, -1.0)))
    for name, (dusk, fire, flash, x, z, lx, lz, ly) in items:
        if only and name not in only:
            continue
        ep = _fresh(g, "talk", dusk)
        ep.fire_size = ep.fire_target = fire
        ep.light = "flash" if flash else "off"
        p = ep.player
        for _ in range(40):
            p.place(x, z)
            p.face(lx, lz, ep.world.ground_y(lx, lz) + ly)
            ep.dusk = dusk
            CS.frame(g, 1)
        path = os.path.join(out, f"{name}.png")
        CS.grab(g, path)
        print("saved", path, flush=True)
    g.shutdown()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "docs/asset_pass/after",
         set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None)
