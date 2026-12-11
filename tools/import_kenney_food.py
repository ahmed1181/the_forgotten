"""Kenney Food Kit (CC0, https://opengameart.org/content/food-kit) -> game-ready grocery models.

    py tools/import_kenney_food.py

Reads assets/_incoming/zips/kenney_food-kit.zip (check it first with tools/check_zip.py), extracts ONLY
the .glb models listed in FOODS below, the shared colour atlas (Textures/colormap.png) and License.txt
into assets/_incoming/opengameart/kenney_food/, then copies the models and the atlas to
assets/models/props/kenney_food/ where game/props.py loads them as "kenney:<name>".
"""
import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIP = os.path.join(ROOT, "assets", "_incoming", "zips", "kenney_food-kit.zip")
RAW = os.path.join(ROOT, "assets", "_incoming", "opengameart", "kenney_food")
OUT = os.path.join(ROOT, "assets", "models", "props", "kenney_food")

FOODS = ("carton", "carton-small", "loaf", "bread", "loaf-round", "egg", "can", "can-small",
         "soda-bottle", "soda-can", "soda", "cheese", "bag", "candy-bar", "chocolate", "peanut-butter",
         "bottle-ketchup", "bottle-musterd", "bottle-oil", "honey", "cup-coffee", "donut", "croissant",
         "muffin", "cookie", "orange", "lemon", "styrofoam")


def main():
    if not os.path.exists(ZIP):
        sys.exit(f"missing {ZIP}")
    want = {f"Models/GLB format/{n}.glb": f"{n}.glb" for n in FOODS}
    want["Models/GLB format/Textures/colormap.png"] = "Textures/colormap.png"
    want["License.txt"] = "License.txt"
    with zipfile.ZipFile(ZIP) as z:
        names = set(z.namelist())
        for src, dst in want.items():
            if src not in names:
                print("not in the zip:", src)
                continue
            if not dst.endswith((".glb", ".png", ".txt")) or ".." in dst or os.path.isabs(dst):
                raise ValueError(f"unsafe entry {src}")
            path = os.path.join(RAW, dst)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with z.open(src) as f, open(path, "wb") as o:
                o.write(f.read())
    os.makedirs(os.path.join(OUT, "Textures"), exist_ok=True)
    n = 0
    for dst in want.values():
        if dst.endswith((".glb", ".png")) and os.path.exists(os.path.join(RAW, dst)):
            shutil.copyfile(os.path.join(RAW, dst), os.path.join(OUT, dst))
            n += 1
    print(f"{n} files -> {OUT}")


if __name__ == "__main__":
    main()
