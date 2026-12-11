"""Tile screenshots into one labelled grid (for reviewing many views at once).

    py tools/contact_sheet.py OUT.png DIR "*_high.png" [--cols 4] [--w 480]
"""
import argparse
import glob
import os

from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("dir")
    ap.add_argument("pattern")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--w", type=int, default=480)
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(a.dir, a.pattern)))
    if not files:
        raise SystemExit("no files")
    first = Image.open(files[0])
    w = a.w
    h = int(first.height * w / first.width)
    rows = (len(files) + a.cols - 1) // a.cols
    sheet = Image.new("RGB", (w * a.cols, h * rows), (0, 0, 0))
    d = ImageDraw.Draw(sheet)
    for i, f in enumerate(files):
        im = Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS)
        x, y = (i % a.cols) * w, (i // a.cols) * h
        sheet.paste(im, (x, y))
        label = os.path.splitext(os.path.basename(f))[0]
        d.rectangle([x, y, x + 7 * len(label) + 6, y + 14], fill=(0, 0, 0))
        d.text((x + 3, y + 2), label, fill=(255, 220, 120))
    sheet.save(a.out)
    print(a.out, len(files), "images")


if __name__ == "__main__":
    main()
