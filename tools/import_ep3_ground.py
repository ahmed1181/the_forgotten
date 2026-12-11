"""Episode 3 ground layers: Poly Haven downloads (assets/_incoming/polyhaven/textures/<id>/) ->
assets/textures/ep3_<layer>.jpg + ep3_<layer>_normal.jpg (1024 px, re-encoded, no metadata).

    py tools/fetch_polyhaven.py forest_leaves_04 mud_forest mossy_rock rocky_trail forest_ground_04 forrest_ground_01
    py tools/import_ep3_ground.py

The game runs without these files (glkit.load_tex falls back to a noisy flat colour).
"""
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "_incoming", "polyhaven", "textures")
DST = os.path.join(ROOT, "assets", "textures")

# game layer -> Poly Haven id (order = the terrain shader's layer order, see campfire/terrain.GROUND)
LAYERS = {
    "grass": "forrest_ground_01",      # meadow: short grass, twigs
    "needles": "forest_leaves_04",     # spruce forest floor: needles and litter (pine_forest collection)
    "mud": "mud_forest",               # wet shore, ruts
    "rock": "mossy_rock",              # steep ground, outcrops
    "gravel": "rocky_trail",           # the road and the parking lot (pine_forest collection)
    "dirt": "forest_ground_04",        # worn paths, trampled campsites
}
SIZE = 1024
# asset pass (docs/ASSET_PLAN.md): decals and the cabin. Greyed a little toward the episode's cold palette.
EXTRA = {
    "ash": "burned_ground_01",         # the ash ring round the fire pit (a ground decal)
    "sand": "damp_beach_sand",         # the lake shore strip (a ground decal)
    "logwall": "wood_trunk_wall",      # the host cabin's log walls
}
DESATURATE = 0.2
# the night sky: Poly Haven's tonemapped JPG of an HDRI, only its upper half (the sky), 2048 x 1024
SKY = ("rogland_clear_night", "ep3_stars.jpg", (2048, 1024))


def _grey(im, k):
    from PIL import ImageEnhance
    return ImageEnhance.Color(im).enhance(1.0 - k)


def extras():
    for layer, pid in EXTRA.items():
        for kind, suffix in (("diffuse", ""), ("nor_gl", "_normal")):
            src = os.path.join(SRC, pid, f"{pid}_{kind}_1k.jpg")
            if not os.path.exists(src):
                print("  missing", src)
                continue
            im = Image.open(src).convert("RGB")
            if im.size != (SIZE, SIZE):
                im = im.resize((SIZE, SIZE), Image.LANCZOS)
            if kind == "diffuse":
                im = _grey(im, DESATURATE)
            out = os.path.join(DST, f"ep3_{layer}{suffix}.jpg")
            im.save(out, quality=90)
            print("  ok", os.path.relpath(out, ROOT))
    pid, name, size = SKY
    src = os.path.join(ROOT, "assets", "_incoming", "polyhaven", "hdris", pid, f"{pid}_tonemapped.jpg")
    if not os.path.exists(src):
        print("  missing", src)
        return
    Image.MAX_IMAGE_PIXELS = 400_000_000      # a known, md5-checked 24576 x 12288 Poly Haven file
    im = Image.open(src)
    im.draft("RGB", (im.size[0] // 8, im.size[1] // 8))   # JPEG: decode at 1/8 size (no 900 MB in memory)
    im = im.convert("RGB")
    w, h = im.size
    im = im.crop((0, 0, w, h // 2)).resize(size, Image.LANCZOS)   # the upper hemisphere: zenith at the top row
    im = _grey(im, 0.35)
    out = os.path.join(DST, name)
    im.save(out, quality=92)
    print("  ok", os.path.relpath(out, ROOT), im.size)


def main():
    for layer, pid in LAYERS.items():
        for kind, suffix in (("diffuse", ""), ("nor_gl", "_normal")):
            src = os.path.join(SRC, pid, f"{pid}_{kind}_1k.jpg")
            if not os.path.exists(src):
                print("  missing", src, "- run tools/fetch_polyhaven.py first")
                continue
            im = Image.open(src).convert("RGB")
            if im.size != (SIZE, SIZE):
                im = im.resize((SIZE, SIZE), Image.LANCZOS)
            out = os.path.join(DST, f"ep3_{layer}{suffix}.jpg")
            im.save(out, quality=90)
            print("  ok", os.path.relpath(out, ROOT))
    extras()


if __name__ == "__main__":
    sys.exit(main())
