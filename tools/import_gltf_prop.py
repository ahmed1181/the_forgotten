"""Turn a self-contained glTF (buffers and images embedded as data: URIs, as OpenGameArt packs often
ship them) into a game prop folder like the Poly Haven ones:

    assets/models/props/<asset>/<asset>.gltf + <asset>.bin + textures/<image>.jpg (max 512 px)

    py -I tools/import_gltf_prop.py <source.gltf> <asset id>

Only data is copied: JSON, the binary buffer and re-encoded pictures. Nothing is executed.
"""
import base64
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROPS = os.path.join(ROOT, "assets", "models", "props")
MAX_TEX = 512


def convert(src, asset):
    from PIL import Image
    with open(src, encoding="utf-8") as f:
        doc = json.load(f)
    out_dir = os.path.join(PROPS, asset)
    os.makedirs(os.path.join(out_dir, "textures"), exist_ok=True)
    buffers = []
    for b in doc["buffers"]:
        uri = b.get("uri", "")
        if not uri.startswith("data:"):
            raise SystemExit("expected an embedded buffer (data: URI)")
        buffers.append(base64.b64decode(uri.split(",", 1)[1]))
    if len(buffers) != 1:
        raise SystemExit("expected exactly one buffer")
    data = buffers[0]
    for i, img in enumerate(doc.get("images", [])):
        if "bufferView" in img:
            bv = doc["bufferViews"][img["bufferView"]]
            raw = data[bv.get("byteOffset", 0): bv.get("byteOffset", 0) + bv["byteLength"]]
        elif img.get("uri", "").startswith("data:"):
            raw = base64.b64decode(img["uri"].split(",", 1)[1])
        else:
            continue
        pic = Image.open(io.BytesIO(raw)).convert("RGB")
        if max(pic.size) > MAX_TEX:
            pic.thumbnail((MAX_TEX, MAX_TEX), Image.LANCZOS)
        name = re.sub(r"[^A-Za-z0-9_-]+", "_", img.get("name") or f"image{i}") + ".jpg"
        pic.save(os.path.join(out_dir, "textures", name), quality=90)
        doc["images"][i] = {"uri": "textures/" + name, "name": img.get("name", name)}
    with open(os.path.join(out_dir, asset + ".bin"), "wb") as f:
        f.write(data)
    doc["buffers"] = [{"uri": asset + ".bin", "byteLength": len(data)}]
    with open(os.path.join(out_dir, asset + ".gltf"), "w", encoding="utf-8") as f:
        json.dump(doc, f)
    print(f"prop {asset}: {len(doc.get('images', []))} textures -> {out_dir}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    convert(sys.argv[1], sys.argv[2])
