"""Turn the raw Poly Haven downloads (assets/_incoming/polyhaven/) into game-ready assets.

    py tools/import_polyhaven.py

Models  -> assets/models/props/<asset>/<asset>.gltf + .bin + <asset>_diff.jpg (colour texture only,
           shrunk to at most 512 px; the glTF is rewritten to reference just that texture).
Textures -> assets/textures/<material>.jpg + <material>_normal.jpg (512 px) for the materials in
           TEXTURE_MAP, and their sources are recorded in assets/textures/textures.json.
Everything imported is listed in assets/CREDITS.md (Poly Haven section is rewritten).
"""
import json
import os
import shutil
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IN = os.path.join(ROOT, "assets", "_incoming", "polyhaven")
PROPS = os.path.join(ROOT, "assets", "models", "props")
TEX = os.path.join(ROOT, "assets", "textures")
MAX_PX = 512

# game material -> (Poly Haven texture, metres per repeat)
TEXTURE_MAP = {
    "plaster": ("beige_wall_001", 2.0),
    "plaster_b": ("painted_plaster_wall", 2.0),
    "oakfloor": ("wood_floor_worn", 2.0),
    "laminate": ("laminate_floor_02", 2.0),
    "bathtile": ("interior_tiles", 1.5),
    "tile": ("floor_tiles_06", 1.8),
    "garagefloor": ("garage_floor", 3.0),
    "forest": ("forest_leaves_02", 3.0),
    "pinebark": ("pine_bark", 1.5),
    "planks": ("raw_plank_wall", 2.0),
    "clapboard": ("weathered_plank_siding", 2.5),
    "basement": ("concrete_floor_worn_001", 2.5),
    "cinder": ("brick_wall_006", 2.0),
    "counter": ("kitchen_wood", 1.5),
    "darkwood": ("dark_wooden_planks", 1.5),
    "ceiling": ("ceiling_interior", 2.0),
    "shingle": ("roof_slates_02", 2.0),
    "gravel": ("gravel_road", 2.5),
    "carpet": ("dirty_carpet", 1.5),
    "wood": ("wood_table_worn", 1.2),
    "metal": ("rusty_metal_02", 1.0),
    # Episode 2 - THE LAST WARD (the hospital)
    "peeling": ("peeling_painted_wall", 2.0),
    "linoleum": ("old_linoleum_flooring_01", 2.0),
    "dirtytile": ("dirty_tiles", 1.5),
    "whitetile": ("long_white_tiles", 1.5),
    "cracked": ("worn_cracked_plaster", 2.0),
    "terrazzo": ("terrazzo_tiles", 2.0),
    "wetconcrete": ("dirty_concrete", 2.5),
    "oldbrick": ("slumped_mortar_brick", 2.0),
    "hospbrick": ("red_brick_03", 2.0),
    "grass": ("sparse_grass", 3.0),
    "mud": ("muddy_tracks", 3.0),
    "padded": ("leather_white", 0.8),
    "paleplaster": ("blue_plaster_weathered", 2.0),
    "decrepit": ("decrepit_wallpaper", 2.0),
    "wardfloor": ("worn_tile_floor", 1.8),
}


def shrink(src, dst, quality=88):
    img = Image.open(src).convert("RGB")
    if max(img.size) > MAX_PX:
        img.thumbnail((MAX_PX, MAX_PX), Image.LANCZOS)
    img.save(dst, quality=quality)


def import_model(asset):
    src = os.path.join(IN, "models", asset)
    gl_path = os.path.join(src, asset + "_1k.gltf")
    if not os.path.exists(gl_path):
        return None
    with open(gl_path, encoding="utf-8") as f:
        j = json.load(f)
    dst = os.path.join(PROPS, asset)
    os.makedirs(dst, exist_ok=True)
    # keep only the base-colour textures
    keep_images = {}
    for mat in j.get("materials", []):
        pbr = mat.get("pbrMetallicRoughness", {})
        for k in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            mat.pop(k, None)
        pbr.pop("metallicRoughnessTexture", None)
        mat.pop("extensions", None)
        bct = pbr.get("baseColorTexture")
        if bct:
            img = j["textures"][bct["index"]]["source"]
            if not os.path.exists(os.path.join(src, j["images"][img]["uri"])):
                pbr.pop("baseColorTexture")          # (e.g. an opacity map we never download: plain colour)
                continue
            keep_images.setdefault(img, None)
    new_images, remap = [], {}
    for old in sorted(keep_images):
        uri = j["images"][old]["uri"]
        name = f"{asset}_diff{'' if not new_images else '_' + str(len(new_images))}.jpg"
        shrink(os.path.join(src, uri), os.path.join(dst, name))
        remap[old] = len(new_images)
        new_images.append({"uri": name, "mimeType": "image/jpeg"})
    new_textures, tex_remap = [], {}
    for mat in j.get("materials", []):
        bct = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if bct:
            src_img = j["textures"][bct["index"]]["source"]
            if src_img not in tex_remap:
                tex_remap[src_img] = len(new_textures)
                new_textures.append({"source": remap[src_img]})
            bct["index"] = tex_remap[src_img]
            bct.pop("texCoord", None)
    j["images"], j["textures"] = new_images, new_textures
    j.pop("samplers", None)
    j.pop("extensionsUsed", None)
    j.pop("extensionsRequired", None)
    for b in j.get("buffers", []):
        name = os.path.basename(b["uri"])
        shutil.copyfile(os.path.join(src, name), os.path.join(dst, asset + ".bin"))
        b["uri"] = asset + ".bin"
    with open(os.path.join(dst, asset + ".gltf"), "w", encoding="utf-8") as f:
        json.dump(j, f)
    with open(os.path.join(src, "meta.json"), encoding="utf-8") as f:
        return json.load(f)


def import_texture(material, asset, scale):
    src = os.path.join(IN, "textures", asset)
    meta_path = os.path.join(src, "meta.json")
    if not os.path.exists(meta_path):
        return None
    shrink(os.path.join(src, f"{asset}_diffuse_1k.jpg"), os.path.join(TEX, material + ".jpg"))
    shrink(os.path.join(src, f"{asset}_nor_gl_1k.jpg"), os.path.join(TEX, material + "_normal.jpg"), 92)
    with open(meta_path, encoding="utf-8") as f:
        meta = json.load(f)
    meta["material"], meta["tex_scale"] = material, scale
    return meta


def write_credits(models, texs):
    path = os.path.join(ROOT, "assets", "CREDITS.md")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    start, end = "<!-- polyhaven-props:start -->", "<!-- polyhaven-props:end -->"
    lines = [start, "", "## Poly Haven models and textures (Episode 1) - CC0", "",
             "All from https://polyhaven.com, license CC0 1.0 (public domain). Imported by tools/import_polyhaven.py.", "",
             "| File(s) | Asset | Author(s) | Source |", "|---|---|---|---|"]
    for m in models:
        lines.append(f"| models/props/{m['id']}/ | {m['name']} | {', '.join(m['authors'])} | {m['url']} |")
    for t in texs:
        lines.append(f"| textures/{t['material']}.jpg, textures/{t['material']}_normal.jpg | {t['name']} | "
                     f"{', '.join(t['authors'])} | {t['url']} |")
    lines += ["", end]
    block = "\n".join(lines)
    if start in text:
        text = text[:text.index(start)] + block + text[text.index(end) + len(end):]
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    os.makedirs(PROPS, exist_ok=True)
    models = []
    for asset in sorted(os.listdir(os.path.join(IN, "models"))):
        try:
            meta = import_model(asset)
        except Exception as exc:
            print("  FAILED", asset, exc)
            continue
        if meta:
            models.append(meta)
            print("  model", asset)
    texs = []
    tj_path = os.path.join(TEX, "textures.json")
    with open(tj_path, encoding="utf-8") as f:
        tj = json.load(f)
    for material, (asset, scale) in TEXTURE_MAP.items():
        meta = import_texture(material, asset, scale)
        if meta:
            texs.append(meta)
            tj[material] = {"tex_scale": scale, "source": f"Poly Haven / {asset}"}
            print("  texture", material, "<-", asset)
    with open(tj_path, "w", encoding="utf-8") as f:
        json.dump(tj, f, indent=2)
    write_credits(models, texs)
    print(f"imported {len(models)} models, {len(texs)} textures")


if __name__ == "__main__":
    sys.exit(main())
