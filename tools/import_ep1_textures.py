"""Episode 1 asset pass: Poly Haven fabrics -> assets/textures/<material>.jpg + _normal.jpg (512 px).

    py tools/fetch_polyhaven.py        (or with the ids below)
    py -I tools/import_ep1_textures.py
"""
import json
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "_incoming", "polyhaven", "textures")
DST = os.path.join(ROOT, "assets", "textures")
# material -> (Poly Haven id, metres per repeat, colour kept 0..1, average brightness 0..1)
LAYERS = {"wallflower": ("floral_jacquard", 1.0, 0.6, 0.55), "quilt": ("gingham_check", 0.5, 0.2, 0.6),
          "towel": ("terry_cloth", 0.4, 0.1, 0.7), "linen": ("rough_linen", 0.5, 0.2, 0.7),
          "drape": ("quatrefoil_jacquard_fabric", 0.6, 0.1, 0.68), "velvet": ("velour_velvet", 0.5, 0.1, 0.6),
          "marble": ("marble_01", 1.2, 0.5, 0.65), "splash": ("rounded_square_tiled_wall", 0.8, 0.3, 0.7)}


def main():
    path = os.path.join(DST, "textures.json")
    with open(path, encoding="utf-8") as f:
        meta = json.load(f)
    for mat, (pid, scale, keep, mean) in LAYERS.items():
        src = os.path.join(SRC, pid, f"{pid}_diffuse_1k.jpg")
        if not os.path.exists(src):
            print("missing", src)
            continue
        a = np.asarray(Image.open(src).convert("RGB").resize((512, 512), Image.LANCZOS), np.float32) / 255.0
        g = a.mean(axis=2, keepdims=True)
        a = g + (a - g) * keep
        a = np.clip(a * (mean / max(float(a.mean()), 1e-3)), 0, 1)
        Image.fromarray((a * 255).astype(np.uint8)).save(os.path.join(DST, mat + ".jpg"), quality=90)
        n = src.replace("_diffuse_", "_nor_gl_")
        if os.path.exists(n):
            Image.open(n).convert("RGB").resize((512, 512), Image.LANCZOS).save(
                os.path.join(DST, mat + "_normal.jpg"), quality=90)
        meta[mat] = {"tex_scale": scale, "source": f"Poly Haven / {pid}"}
        print("ok", mat)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


if __name__ == "__main__":
    main()
