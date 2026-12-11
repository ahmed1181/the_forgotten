"""Procedural furniture built from boxes.

Every builder returns a Piece in local space: origin = centre of the footprint on
the floor, +Y up, and the piece "faces" +Z (its back is toward -Z). World placement
rotates pieces in 90-degree steps (see world.py).
"""
import random
from dataclasses import dataclass, field

from . import people
from .models import furniture_model as model_furniture
from .models import model_meshes

WOOD = (0.95, 0.85, 0.75)
DARK = (0.55, 0.45, 0.40)


@dataclass
class Piece:
    boxes: list                       # {"c": centre, "s": size, "m": material, "t": tint}
    foot: tuple                       # (width, depth) collision footprint
    height: float
    solid: bool = True
    glow: list = field(default_factory=list)      # emissive animated boxes (flames, lamp glass)
    lights: list = field(default_factory=list)    # (lx, ly, lz, (r, g, b), strength)
    decals: list = field(default_factory=list)    # blood pools etc. (alpha-blended)
    hide: dict = None                             # hiding-spot description (see world.HideSpot)
    meshes: list = field(default_factory=list)    # model triangles: (material, tint, (N, 6) local)


def _b(c, s, m="wood", t=(1.0, 1.0, 1.0)):
    return {"c": c, "s": s, "m": m, "t": t}


PORCELAIN = ("ceiling", (1.6, 1.6, 1.55))
STEEL_DARK = ("metal", (0.22, 0.22, 0.24))
GLASS = ("metal", (0.14, 0.16, 0.16))


def _modeled(name, foot, height, looks, **kw):
    """The same piece as a real model (assets/models/furniture/<name>.obj, Kenney, CC0), stretched to
    fill exactly the box the game collides with: foot (width, depth) x height. None = use the boxes."""
    meshes = model_furniture(name, (foot[0], height, foot[1]), looks)
    if not meshes:
        return None
    return Piece([], foot, height, meshes=meshes, **kw)


def bed(w=1.6, l=2.1, cloth=(1.1, 0.95, 0.85)):
    hide = None
    if w >= 1.3:                                   # adults can lie under a double bed
        hide = {"kind": "bed", "name": "BED", "enter": (0, l / 2 + 0.7), "inside": (0, 0),
                "face": (0, 1), "eye": 0.30}
    return Piece([
        _b((0, 0.20, 0), (w, 0.40, l), "wood", DARK),
        _b((0, 0.50, 0.04), (w - 0.1, 0.20, l - 0.15), "carpet", cloth),
        _b((0, 0.67, -l / 2 + 0.35), (w * 0.4, 0.12, 0.35), "carpet", (1.3, 1.3, 1.25)),
        _b((0, 0.80, -l / 2 + 0.04), (w, 1.00, 0.08), "wood", DARK),
    ], (w, l), 1.3, hide=hide)


def nightstand():
    m = _modeled("sideTableDrawers", (0.45, 0.40), 0.55,
                 {"wood": ("wood", DARK), "_defaultMat": ("wood", DARK), "metal": ("metal", (0.5, 0.5, 0.5))})
    if m:
        return m
    return Piece([_b((0, 0.275, 0), (0.45, 0.55, 0.40), "wood", DARK),
                  _b((0, 0.40, 0.205), (0.34, 0.02, 0.01), "metal", (0.5, 0.5, 0.5))], (0.45, 0.40), 0.55)


def wardrobe():
    return Piece([_b((0, 1.0, 0), (1.2, 2.0, 0.6), "wood", DARK),
                  _b((0, 1.0, 0.305), (0.02, 1.8, 0.01), "wood", (0.2, 0.2, 0.2))], (1.2, 0.6), 2.0,
                 hide={"kind": "wardrobe", "name": "WARDROBE", "enter": (0, 0.95), "inside": (0, 0),
                       "face": (0, 1), "eye": 1.5})


def dresser(w=1.1):
    return Piece([_b((0, 0.45, 0), (w, 0.9, 0.5), "wood", DARK),
                  _b((0, 0.92, 0), (w + 0.04, 0.04, 0.54), "wood", (0.7, 0.6, 0.5))], (w, 0.5), 0.94)


def sofa(cloth=(1.0, 0.35, 0.3)):
    m = _modeled("loungeSofa", (2.0, 0.9), 0.95, {"carpet": ("carpet", cloth), "wood": ("wood", DARK)})
    if m:
        return m
    return Piece([
        _b((0, 0.22, 0), (2.0, 0.45, 0.9), "carpet", cloth),
        _b((0, 0.70, -0.35), (2.0, 0.55, 0.2), "carpet", cloth),
        _b((-0.9, 0.40, 0), (0.2, 0.40, 0.9), "carpet", cloth),
        _b((0.9, 0.40, 0), (0.2, 0.40, 0.9), "carpet", cloth),
    ], (2.0, 0.9), 0.95)


def armchair(cloth=(0.35, 0.55, 0.4)):
    m = _modeled("loungeChair", (0.9, 0.85), 0.95, {"carpet": ("carpet", cloth), "wood": ("wood", DARK)})
    if m:
        return m
    return Piece([
        _b((0, 0.22, 0), (0.9, 0.45, 0.85), "carpet", cloth),
        _b((0, 0.70, -0.35), (0.9, 0.55, 0.2), "carpet", cloth),
        _b((-0.38, 0.40, 0), (0.15, 0.40, 0.85), "carpet", cloth),
        _b((0.38, 0.40, 0), (0.15, 0.40, 0.85), "carpet", cloth),
    ], (0.9, 0.85), 0.95)


def table(w=1.2, d=0.8, h=0.75):
    m = _modeled("table", (w, d), h, {"wood": ("wood", DARK)})
    if m:
        return m
    boxes =[_b((0, h - 0.03, 0), (w, 0.06, d), "wood", DARK)]
    for sx in (-1, 1):
        for sz in (-1, 1):
            boxes.append(_b((sx * (w / 2 - 0.06), (h - 0.06) / 2, sz * (d / 2 - 0.06)), (0.06, h - 0.06, 0.06), "wood", DARK))
    return Piece(boxes, (w, d), h)


def chair():
    m = _modeled("chair", (0.45, 0.45), 0.95, {"wood": ("wood", DARK)})
    if m:
        return m
    boxes =[_b((0, 0.45, 0), (0.45, 0.05, 0.45), "wood", DARK),
             _b((0, 0.72, -0.2), (0.45, 0.5, 0.05), "wood", DARK)]
    for sx in (-1, 1):
        for sz in (-1, 1):
            boxes.append(_b((sx * 0.19, 0.22, sz * 0.19), (0.04, 0.44, 0.04), "wood", DARK))
    return Piece(boxes, (0.45, 0.45), 0.95)


def counter(l=2.0):
    return Piece([_b((0, 0.43, 0), (l, 0.86, 0.6), "wood", (0.7, 0.62, 0.55)),
                  _b((0, 0.88, 0), (l + 0.02, 0.04, 0.64), "tile", (1.0, 1.0, 1.0))], (l, 0.6), 0.92)


def stove():
    m = _modeled("kitchenStove", (0.8, 0.65), 0.92,
                 {"metal": ("metal", (0.6, 0.6, 0.62)), "metalDark": STEEL_DARK, "wood": ("wood", DARK),
                  "carpetWhite": PORCELAIN, "glass": GLASS, "*": ("metal", (0.6, 0.6, 0.62))})
    if m:
        return m
    return Piece([_b((0, 0.45, 0), (0.8, 0.9, 0.65), "metal", (0.6, 0.6, 0.62)),
                  _b((0, 0.91, 0), (0.78, 0.02, 0.62), "metal", (0.25, 0.25, 0.25))], (0.8, 0.65), 0.92)


def fridge():
    m = _modeled("kitchenFridge", (0.8, 0.7), 1.8,
                 {"metalLight": ("metal", (2.0, 2.0, 2.0)), "metal": ("metal", (1.3, 1.3, 1.3)),
                  "metalDark": STEEL_DARK, "glass": GLASS, "*": ("metal", (2.0, 2.0, 2.0))})
    if m:
        return m
    return Piece([_b((0, 0.9, 0), (0.8, 1.8, 0.7), "metal", (2.2, 2.2, 2.2)),
                  _b((0.3, 1.1, 0.36), (0.03, 0.6, 0.03), "metal", (0.5, 0.5, 0.5))], (0.8, 0.7), 1.8)


def bookshelf(w=1.0, seed=1):
    rng = random.Random(seed)
    boxes = [_b((0, 1.0, -0.135), (w, 2.0, 0.03), "wood", DARK)]
    for sx in (-1, 1):
        boxes.append(_b((sx * (w / 2 - 0.015), 1.0, 0), (0.03, 2.0, 0.3), "wood", DARK))
    for y in (0.03, 0.45, 0.85, 1.25, 1.65, 1.985):
        boxes.append(_b((0, y, 0), (w, 0.03, 0.3), "wood", DARK))
    palette = [(0.5, 0.15, 0.12), (0.15, 0.25, 0.4), (0.2, 0.35, 0.2), (0.45, 0.35, 0.15), (0.3, 0.2, 0.3)]
    for y in (0.05, 0.47, 0.87, 1.27):
        x = -w / 2 + 0.06
        while x < w / 2 - 0.1:
            bw, bh = rng.uniform(0.03, 0.07), rng.uniform(0.22, 0.34)
            if rng.random() < 0.88:
                boxes.append(_b((x + bw / 2, y + bh / 2, 0.01), (bw, bh, 0.2), "carpet", rng.choice(palette)))
            x += bw + 0.005
    return Piece(boxes, (w, 0.3), 2.0)


def desk():
    m = _modeled("desk", (1.4, 0.7), 0.78, {"wood": ("wood", DARK), "metal": ("metal", (0.5, 0.5, 0.5)),
                                             "*": ("wood", DARK)})
    if m:
        return m
    return Piece([_b((0, 0.75, 0), (1.4, 0.05, 0.7), "wood", DARK),
                  _b((-0.5, 0.36, 0), (0.4, 0.72, 0.65), "wood", DARK),
                  _b((0.5, 0.36, 0), (0.4, 0.72, 0.65), "wood", DARK)], (1.4, 0.7), 0.78)


def crate(s=0.6):
    return Piece([_b((0, s / 2, 0), (s, s, s), "wood", (0.85, 0.72, 0.55)),
                  _b((0, s / 2, 0), (s + 0.01, 0.05, s + 0.01), "wood", (0.45, 0.35, 0.25))], (s, s), s)


def barrel():
    return Piece([_b((0, 0.43, 0), (0.55, 0.86, 0.55), "wood", (0.7, 0.6, 0.5)),
                  _b((0, 0.2, 0), (0.58, 0.04, 0.58), "metal", (0.5, 0.5, 0.5)),
                  _b((0, 0.66, 0), (0.58, 0.04, 0.58), "metal", (0.5, 0.5, 0.5))], (0.55, 0.55), 0.86)


def shelf_metal(w=1.2, seed=3):
    rng = random.Random(seed)
    boxes = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            boxes.append(_b((sx * (w / 2 - 0.02), 0.9, sz * 0.18), (0.04, 1.8, 0.04), "metal", (0.6, 0.6, 0.6)))
    for y in (0.3, 0.7, 1.1, 1.5, 1.8):
        boxes.append(_b((0, y, 0), (w, 0.03, 0.4), "metal", (0.7, 0.7, 0.7)))
    palette = [(0.5, 0.4, 0.2), (0.2, 0.3, 0.2), (0.4, 0.2, 0.15), (0.35, 0.35, 0.4)]
    for y in (0.32, 0.72, 1.12, 1.52):
        for _ in range(rng.randint(2, 4)):
            sz = rng.uniform(0.12, 0.25)
            boxes.append(_b((rng.uniform(-w / 2 + 0.15, w / 2 - 0.15), y + sz / 2, 0), (sz, sz, sz * 0.9),
                            "wood", rng.choice(palette)))
    return Piece(boxes, (w, 0.4), 1.8)


def workbench(l=1.8):
    boxes = [_b((0, 0.92, 0), (l, 0.06, 0.7), "wood", DARK),
             _b((0, 0.25, 0), (l - 0.1, 0.04, 0.6), "wood", DARK),
             _b((l / 2 - 0.2, 1.02, 0.1), (0.12, 0.15, 0.12), "metal", (0.5, 0.5, 0.5))]
    for sx in (-1, 1):
        for sz in (-1, 1):
            boxes.append(_b((sx * (l / 2 - 0.05), 0.45, sz * 0.3), (0.07, 0.9, 0.07), "wood", DARK))
    return Piece(boxes, (l, 0.7), 0.95)


def boiler():
    return Piece([_b((0, 0.85, 0), (0.9, 1.7, 0.9), "metal", (0.55, 0.5, 0.45)),
                  _b((0.2, 2.0, 0), (0.14, 0.6, 0.14), "metal", (0.5, 0.45, 0.4)),
                  _b((-0.2, 1.9, 0.2), (0.12, 0.5, 0.12), "metal", (0.45, 0.4, 0.4))], (0.9, 0.9), 2.3)


BATH_LOOKS = {"carpetWhite": PORCELAIN, "_defaultMat": PORCELAIN, "metalLight": ("metal", (1.3, 1.3, 1.3)),
              "metalDark": STEEL_DARK, "*": PORCELAIN}


def toilet():
    m = _modeled("toilet", (0.4, 0.7), 0.8, BATH_LOOKS)
    if m:
        return m
    return Piece([_b((0, 0.2, 0.05), (0.38, 0.4, 0.5), "tile", (1.5, 1.5, 1.45)),
                  _b((0, 0.6, -0.22), (0.38, 0.4, 0.18), "tile", (1.5, 1.5, 1.45))], (0.4, 0.7), 0.8)


def tub():
    m = _modeled("bathtub", (1.7, 0.75), 0.56, BATH_LOOKS)
    if m:
        return m
    return Piece([_b((0, 0.275, 0), (1.7, 0.55, 0.75), "tile", (1.6, 1.6, 1.55)),
                  _b((0, 0.56, 0), (1.5, 0.02, 0.58), "tile", (0.35, 0.3, 0.25))], (1.7, 0.75), 0.56)


def sink():
    m = _modeled("bathroomSink", (0.55, 0.45), 0.9, BATH_LOOKS)
    if m:
        return m
    return Piece([_b((0, 0.35, 0), (0.15, 0.7, 0.15), "tile", (1.5, 1.5, 1.45)),
                  _b((0, 0.8, 0.02), (0.55, 0.14, 0.45), "tile", (1.5, 1.5, 1.45))], (0.55, 0.45), 0.9)


def rug(w=2.0, d=3.0, tint=(1.0, 1.0, 1.0)):
    return Piece([_b((0, 0.01, 0), (w, 0.02, d), "carpet", tint)], (w, d), 0.02, solid=False)


def painting(variant="painting_a", w=0.9, h=0.7, y=1.55):
    return Piece([_b((0, y, 0), (w, h, 0.04), variant, (1.0, 1.0, 1.0))], (w, 0.04), y + h / 2, solid=False)


def clock():
    return Piece([_b((0, 1.0, 0), (0.5, 2.0, 0.32), "wood", DARK),
                  _b((0, 1.55, 0.165), (0.3, 0.3, 0.02), "painting_b", (1.0, 1.0, 1.0)),
                  _b((0, 0.7, 0.165), (0.2, 0.7, 0.02), "metal", (0.4, 0.35, 0.2))], (0.5, 0.32), 2.0)


def fireplace():
    return Piece([_b((0, 0.55, 0), (1.8, 1.1, 0.5), "brick", (0.9, 0.9, 0.9)),
                  _b((0, 0.4, 0.255), (0.8, 0.7, 0.02), "wall", (0.05, 0.05, 0.05)),
                  _b((0, 1.14, 0.03), (2.0, 0.07, 0.6), "wood", DARK)], (2.0, 0.6), 1.2)


def toychest():
    return Piece([_b((0, 0.22, 0), (0.8, 0.45, 0.45), "wood", (1.0, 0.65, 0.5)),
                  _b((0, 0.46, 0), (0.82, 0.04, 0.47), "wood", (0.6, 0.4, 0.3))], (0.8, 0.45), 0.48)


def console():
    return table(1.2, 0.4, 0.8)


def candle():
    """A real-sized candle (about 13 cm tall) on a little saucer, with a tiny flame."""
    return Piece(
        boxes=[_b((0, 0.006, 0), (0.12, 0.012, 0.12), "metal", (0.8, 0.7, 0.4)),
               _b((0, 0.077, 0), (0.045, 0.13, 0.045), "wall", (3.4, 3.0, 2.4))],
        foot=(0.12, 0.12), height=0.2, solid=False,
        glow=[{"c": (0, 0.165, 0), "s": (0.018, 0.04, 0.018), "t": (1.0, 0.45, 0.1), "kind": "flame"}],
        lights=[(0, 0.2, 0, (1.0, 0.55, 0.22), 0.55)])


def lantern():
    """An oil lantern: brighter and warmer than a candle. Uses assets/models/lantern.obj when it is
    there (about 30 cm tall with a glowing globe), otherwise a simple box version."""
    meshes = model_meshes("lantern")
    if meshes:
        return Piece(boxes=[], foot=(0.14, 0.14), height=0.30, solid=False, meshes=meshes,
                     lights=[(0, 0.2, 0, (1.0, 0.62, 0.25), 1.1)])
    return Piece(
        boxes=[_b((0, 0.01, 0), (0.14, 0.02, 0.14), "metal", (0.5, 0.5, 0.5)),
               _b((0, 0.20, 0), (0.15, 0.015, 0.15), "metal", (0.5, 0.5, 0.5))],
        foot=(0.14, 0.14), height=0.22, solid=False,
        glow=[{"c": (0, 0.105, 0), "s": (0.09, 0.17, 0.09), "t": (0.55, 0.32, 0.10), "kind": "lamp"}],
        lights=[(0, 0.2, 0, (1.0, 0.62, 0.25), 1.1)])


# ---------------------------------------------------------------------------
# Phase 2: clutter, vehicles, plants, yard props and the victims
# ---------------------------------------------------------------------------
SKIN = (3.0, 2.3, 1.9)
PALE = (2.4, 2.2, 2.0)


def _cloth(c, s, tint):
    return _b(c, s, "wall", tint)


def _skin(c, s):
    return _b(c, s, "wall", SKIN)


def body(pose="lying", cloth=(0.5, 0.18, 0.15), pants=(0.15, 0.17, 0.25), v="blood_a"):
    """A stylized victim built from boxes. Poses: lying, sitting (slumped), covered, tub."""
    pool = lambda c, w, d: _b(c, (w, 0.02, d), v, (1, 1, 1))
    if pose == "sitting" and people.available():           # the human model, slumped where he died
        meshes = people.static_meshes(people.victim_outfit(cloth, pants), people.SITTING, offset=(0.0, -0.40, -0.05))
        if meshes:
            return Piece([], (0.5, 0.6), 1.4, solid=True, meshes=meshes,
                         decals=[pool((0, 0.011, 0.35), 1.1, 1.1)])
    if pose == "sitting":
        boxes = [
            _cloth((0, 0.52, 0), (0.38, 0.18, 0.35), pants),
            _cloth((-0.11, 0.50, 0.30), (0.14, 0.14, 0.55), pants), _cloth((0.11, 0.50, 0.30), (0.14, 0.14, 0.55), pants),
            _cloth((-0.11, 0.25, 0.55), (0.13, 0.45, 0.13), pants), _cloth((0.11, 0.25, 0.55), (0.13, 0.45, 0.13), pants),
            _b((-0.11, 0.05, 0.62), (0.14, 0.10, 0.26), "wall", (0.15, 0.12, 0.1)),
            _b((0.11, 0.05, 0.62), (0.14, 0.10, 0.26), "wall", (0.15, 0.12, 0.1)),
            _cloth((0, 0.88, 0.06), (0.42, 0.58, 0.26), cloth),
            _skin((0, 1.27, 0.22), (0.20, 0.22, 0.22)),
            _cloth((-0.27, 0.70, 0.20), (0.10, 0.50, 0.10), cloth), _cloth((0.27, 0.70, 0.20), (0.10, 0.50, 0.10), cloth),
        ]
        return Piece(boxes, (0.5, 0.6), 1.4, solid=True, decals=[pool((0, 0.011, 0.35), 1.1, 1.1)])
    if pose == "covered":
        boxes = [
            _b((0, 0.17, -0.1), (0.75, 0.30, 1.8), "carpet", (2.0, 2.0, 1.9)),
            _b((0, 0.24, -0.85), (0.30, 0.34, 0.30), "carpet", (2.0, 2.0, 1.9)),
            _b((-0.12, 0.06, 1.0), (0.13, 0.10, 0.25), "wall", (0.15, 0.12, 0.1)),
            _b((0.12, 0.06, 1.0), (0.13, 0.10, 0.25), "wall", (0.15, 0.12, 0.1)),
        ]
        return Piece(boxes, (0.8, 2.1), 0.4, decals=[pool((0, 0.011, 0.25), 1.0, 1.2)])
    if pose == "tub":
        boxes = [
            _b((0, 0.575, 0), (1.5, 0.012, 0.58), v, (1, 1, 1)),
            _skin((-0.6, 0.62, 0), (0.20, 0.22, 0.20)),
            _skin((0.1, 0.45, 0.44), (0.10, 0.45, 0.10)), _skin((0.1, 0.18, 0.48), (0.11, 0.1, 0.14)),
        ]
        return Piece(boxes, (0.01, 0.01), 0.1, solid=False)
    boxes = [                                           # lying face up, head toward -Z
        _skin((0, 0.11, -0.85), (0.19, 0.22, 0.22)),
        _cloth((0, 0.12, -0.40), (0.42, 0.20, 0.55), cloth),
        _cloth((0, 0.10, 0.0), (0.36, 0.18, 0.25), pants),
        _cloth((-0.11, 0.075, 0.55), (0.14, 0.15, 0.85), pants), _cloth((0.11, 0.075, 0.55), (0.14, 0.15, 0.85), pants),
        _b((-0.12, 0.05, 1.0), (0.12, 0.10, 0.25), "wall", (0.15, 0.12, 0.1)),
        _b((0.12, 0.05, 1.0), (0.12, 0.10, 0.25), "wall", (0.15, 0.12, 0.1)),
        _cloth((0.30, 0.07, -0.35), (0.10, 0.12, 0.6), cloth),
        _skin((-0.55, 0.06, -0.55), (0.6, 0.10, 0.10)),
    ]
    return Piece(boxes, (0.9, 2.0), 0.25, solid=True, decals=[pool((0, 0.011, -0.3), 1.3, 1.5)])


def mannequin():
    if people.available():                                 # a bare, pale human figure on a stand
        meshes = people.static_meshes(people.OUTFITS["mannequin"], dict(out_l=-0.08, out_r=-0.08),
                                      scale=0.97, offset=(0.0, 0.03, 0.0))
        if meshes:
            return Piece([_b((0, 0.015, 0), (0.4, 0.03, 0.4), "metal", (0.4, 0.4, 0.4))], (0.45, 0.45), 1.8,
                         meshes=meshes)
    return Piece([_b((0, 0.015, 0), (0.4, 0.03, 0.4), "metal", (0.4, 0.4, 0.4)),
                  _b((0, 0.55, 0), (0.04, 1.0, 0.04), "metal", (0.4, 0.4, 0.4)),
                  _b((0, 1.25, 0), (0.34, 0.5, 0.2), "wall", PALE),
                  _b((0, 1.55, 0), (0.08, 0.1, 0.08), "wall", PALE),
                  _b((0, 1.70, 0), (0.16, 0.20, 0.16), "wall", PALE)], (0.45, 0.45), 1.8)


def trunk(w=1.0):
    return Piece([_b((0, 0.22, 0), (w, 0.45, 0.55), "wood", (0.6, 0.5, 0.42)),
                  _b((0, 0.50, 0), (w + 0.02, 0.12, 0.57), "wood", (0.5, 0.42, 0.35)),
                  _b((-w / 3, 0.30, 0), (0.06, 0.5, 0.58), "metal", (0.45, 0.4, 0.3)),
                  _b((w / 3, 0.30, 0), (0.06, 0.5, 0.58), "metal", (0.45, 0.4, 0.3))], (w, 0.55), 0.56)


def suitcase():
    return Piece([_b((0, 0.09, 0), (0.6, 0.18, 0.40), "wall", (0.9, 0.55, 0.32)),
                  _b((0, 0.19, 0), (0.14, 0.03, 0.06), "metal", (0.5, 0.45, 0.3))], (0.6, 0.4), 0.2)


def crib():
    boxes = [_b((0, 0.35, 0), (0.7, 0.05, 1.2), "wood", (0.9, 0.85, 0.8)),
             _b((0, 0.65, -0.58), (0.7, 0.6, 0.04), "wood", (0.9, 0.85, 0.8)),
             _b((0, 0.65, 0.58), (0.7, 0.5, 0.04), "wood", (0.9, 0.85, 0.8))]
    for sx in (-1, 1):
        boxes.append(_b((sx * 0.34, 0.88, 0), (0.04, 0.04, 1.2), "wood", (0.9, 0.85, 0.8)))
        for i in range(8):
            boxes.append(_b((sx * 0.34, 0.6, -0.5 + i * 0.143), (0.025, 0.5, 0.025), "wood", (0.9, 0.85, 0.8)))
    return Piece(boxes, (0.7, 1.2), 0.95)


def rocking_horse():
    return Piece([_b((0, 0.55, 0), (0.3, 0.35, 0.9), "wood", (0.7, 0.55, 0.4)),
                  _b((0, 0.85, -0.5), (0.2, 0.32, 0.25), "wood", (0.7, 0.55, 0.4)),
                  _b((-0.15, 0.04, 0), (0.04, 0.04, 1.1), "wood", DARK), _b((0.15, 0.04, 0), (0.04, 0.04, 1.1), "wood", DARK),
                  _b((-0.15, 0.25, -0.3), (0.05, 0.4, 0.05), "wood", DARK), _b((0.15, 0.25, -0.3), (0.05, 0.4, 0.05), "wood", DARK),
                  _b((-0.15, 0.25, 0.3), (0.05, 0.4, 0.05), "wood", DARK), _b((0.15, 0.25, 0.3), (0.05, 0.4, 0.05), "wood", DARK)],
                 (0.45, 1.1), 0.95)


def teddy():
    t = (0.45, 0.3, 0.18)
    return Piece([_b((0, 0.09, 0), (0.14, 0.17, 0.10), "carpet", t), _b((0, 0.22, 0), (0.10, 0.10, 0.09), "carpet", t),
                  _b((-0.09, 0.09, 0), (0.05, 0.12, 0.05), "carpet", t), _b((0.09, 0.09, 0), (0.05, 0.12, 0.05), "carpet", t)],
                 (0.15, 0.1), 0.3, solid=False)


def blocks():
    return Piece([_b((0, 0.04, 0), (0.08, 0.08, 0.08), "wood", (1.6, 0.4, 0.3)),
                  _b((0.12, 0.04, 0.05), (0.08, 0.08, 0.08), "wood", (0.4, 0.9, 1.6)),
                  _b((0.05, 0.12, 0.02), (0.08, 0.08, 0.08), "wood", (1.6, 1.4, 0.3))], (0.3, 0.2), 0.1, solid=False)


CAR_PAINT = (0.78, 0.30, 0.16)                 # rust red, like the painted car model
SEAT = (0.42, 0.30, 0.24)

def car_boxes(hood_open=False, lights=False, battery=True, paint=CAR_PAINT, shell=True):
    """The player's car, front toward +z. The cabin is hollow (open windows) so the camera can sit
    inside it; the driver sits on the left (+x when facing +z). Boxes with "glow" are lamps.
    shell=False leaves out the outside (body, roof, wheels, bumpers, closed hood, tail lights) for
    when the painted car model draws it; the cabin, the open hood and the headlight glow stay."""
    dark, tyre, trim = (0.05, 0.05, 0.06), (0.06, 0.06, 0.065), (0.25, 0.25, 0.27)
    boxes = []
    if shell:
        for sx in (-1, 1):
            for sz in (-1, 1):
                boxes.append(_b((sx * 0.80, 0.32, sz * 1.35), (0.26, 0.64, 0.64), "wall", tyre))
                boxes.append(_b((sx * 0.935, 0.32, sz * 1.35), (0.02, 0.26, 0.26), "metal", (0.8, 0.8, 0.82)))
        boxes += [
            _b((0, 0.62, 0), (1.8, 0.55, 4.3), "metal", paint),                     # lower body
            _b((0, 1.405, -0.25), (1.56, 0.05, 1.9), "metal", paint),               # roof
            _b((0, 0.42, 2.17), (1.82, 0.12, 0.06), "metal", trim),                 # bumpers
            _b((0, 0.42, -2.17), (1.82, 0.12, 0.06), "metal", trim),
        ]
    else:
        boxes += [
            _b((0, 1.40, -0.30), (1.10, 0.03, 1.10), "carpet", (0.30, 0.27, 0.24)),   # roof lining
            _b((0, 0.80, -0.10), (1.50, 0.03, 2.10), "carpet", (0.16, 0.14, 0.13)),   # floor
        ]
    if shell:
        boxes.append(_b((0, 0.92, 0.64), (1.5, 0.10, 0.3), "wall", dark))       # dashboard
    else:
        boxes += [_b((0, 0.86, 0.70), (1.5, 0.10, 0.34), "leather", (0.2, 0.17, 0.15)),       # dashboard
                  _b((0.38, 0.93, 0.66), (0.30, 0.05, 0.12), "wall", (0.02, 0.02, 0.02)),     # gauges hood
                  _b((-0.15, 0.78, 0.84), (0.30, 0.16, 0.03), "wall", (0.07, 0.07, 0.08))]    # radio panel
    wheel = (0.03, 0.03, 0.03)                                                   # steering wheel rim
    boxes += [_b((0.38, 1.02, 0.42), (0.32, 0.03, 0.03), "wall", wheel),
              _b((0.38, 0.78, 0.42), (0.32, 0.03, 0.03), "wall", wheel),
              _b((0.235, 0.90, 0.42), (0.03, 0.24, 0.03), "wall", wheel),
              _b((0.525, 0.90, 0.42), (0.03, 0.24, 0.03), "wall", wheel),
              _b((0.38, 0.88, 0.50), (0.05, 0.05, 0.14), "wall", wheel)]
    for sx in (-1, 1):
        if shell:           # (with the car model, its inside-out copy draws the pillars: vehicles.inner_mesh_key)
            boxes += [
                _b((sx * 0.76, 1.15, 0.66), (0.06, 0.50, 0.06), "metal", paint),    # A pillar
                _b((sx * 0.76, 1.15, -0.62), (0.06, 0.50, 0.08), "metal", paint),   # B pillar (behind your head)
                _b((sx * 0.76, 1.15, -1.10), (0.06, 0.50, 0.22), "metal", paint),   # C pillar
            ]
        boxes += [
            _b((sx * 0.38, 1.08, -0.58), (0.50, 0.46, 0.12), "leather", SEAT),  # seat back
            _b((sx * 0.38, 0.92, -0.30), (0.50, 0.10, 0.45), "leather", SEAT),  # seat
        ]
        if shell:
            boxes.append(_b((sx * 0.6, 0.66, -2.155), (0.30, 0.14, 0.03), "wall", (2.4, 0.2, 0.2), ))    # tail lights
        if shell:
            boxes.append(dict(_b((sx * 0.6, 0.70, 2.155), (0.30, 0.14, 0.03), "wall",
                                 (1.6, 1.5, 1.2) if lights else (0.7, 0.7, 0.65)), glow=lights))   # headlights
        elif lights:                                                             # glow over the model's lamps
            boxes.append(dict(_b((sx * 0.62, 0.58, 2.16), (0.28, 0.10, 0.02), "wall", (1.6, 1.5, 1.2)), glow=True))
    if hood_open:
        boxes.append(_b((0, 0.90, 1.48), (1.4, 0.02, 1.2), "wall", (0.03, 0.03, 0.03)))            # empty engine bay
        boxes.append(_b((0, 1.40, 0.92), (1.7, 0.95, 0.05), "metal", paint))                       # hood, propped up
        if battery:
            boxes.append(_b((0.45, 0.99, 1.65), (0.30, 0.18, 0.18), "wall", (0.12, 0.12, 0.13)))
    elif shell:
        boxes.append(_b((0, 0.90, 1.48), (1.74, 0.02, 1.3), "metal", paint))                       # hood, closed
    return boxes

def car(hood_open=False, lights=False):
    """A car as a static prop (the intro uses one; the house's car is a dynamic world.Car)."""
    return Piece(car_boxes(hood_open, lights), (1.8, 4.3), 1.45)


def tires():
    return Piece([_b((0, 0.1 + 0.2 * i, 0), (0.7, 0.2, 0.7), "wall", (0.12, 0.12, 0.12)) for i in range(3)], (0.7, 0.7), 0.6)


def jerrycan():
    return Piece([_b((0, 0.225, 0), (0.35, 0.45, 0.18), "metal", (3.0, 0.5, 0.4)),
                  _b((0.1, 0.47, 0), (0.1, 0.05, 0.06), "metal", (3.0, 0.5, 0.4))], (0.35, 0.18), 0.5)


def toolchest():
    boxes = [_b((0, 0.45, 0), (0.7, 0.9, 0.45), "metal", (2.4, 0.35, 0.3))]
    for y in (0.2, 0.4, 0.6, 0.8):
        boxes.append(_b((0, y, 0.23), (0.62, 0.02, 0.01), "metal", (0.3, 0.3, 0.3)))
    return Piece(boxes, (0.7, 0.45), 0.9)


def planter(w=4.0, seed=1):
    rng = random.Random(seed)
    boxes = [_b((0, 0.22, 0), (w, 0.45, 0.9), "wood", (0.6, 0.5, 0.4)),
             _b((0, 0.46, 0), (w - 0.1, 0.05, 0.8), "dirt", (0.8, 0.8, 0.8))]
    for _ in range(int(w * 4)):
        h = rng.uniform(0.25, 0.7)
        x, z = rng.uniform(-w / 2 + 0.2, w / 2 - 0.2), rng.uniform(-0.3, 0.3)
        boxes.append(_b((x, 0.48 + h / 2, z), (0.02, h, 0.02), "wood", (0.7, 0.55, 0.35)))
        boxes.append(_b((x + 0.04, 0.48 + h, z), (0.12, 0.02, 0.06), "wood", (0.6, 0.5, 0.3)))
    return Piece(boxes, (w, 0.9), 0.5)


def pot():
    return Piece([_b((0, 0.14, 0), (0.30, 0.28, 0.30), "wall", (2.0, 0.9, 0.55)),
                  _b((0, 0.45, 0), (0.02, 0.35, 0.02), "wood", (0.7, 0.55, 0.35))], (0.3, 0.3), 0.6)


def wheelbarrow():
    return Piece([_b((0, 0.45, 0.1), (0.6, 0.25, 0.9), "metal", (0.5, 0.6, 0.4)),
                  _b((0, 0.2, -0.45), (0.1, 0.4, 0.4), "wall", (0.1, 0.1, 0.1)),
                  _b((-0.25, 0.3, 0.7), (0.04, 0.04, 0.8), "wood", DARK), _b((0.25, 0.3, 0.7), (0.04, 0.04, 0.8), "wood", DARK)],
                 (0.7, 1.4), 0.6)


def plate():
    return Piece([_b((0, 0.008, 0), (0.22, 0.016, 0.22), "tile", (1.6, 1.6, 1.5)),
                  _b((0.02, 0.025, 0), (0.12, 0.02, 0.1), "wall", (0.25, 0.12, 0.08)),
                  _b((0.17, 0.03, 0.02), (0.06, 0.06, 0.06), "tile", (1.6, 1.6, 1.5))], (0.25, 0.25), 0.05, solid=False)


def bottle():
    return Piece([_b((0, 0.1, 0), (0.07, 0.2, 0.07), "wall", (0.1, 0.25, 0.12)),
                  _b((0, 0.24, 0), (0.03, 0.08, 0.03), "wall", (0.1, 0.25, 0.12))], (0.07, 0.07), 0.3, solid=False)


def papers():
    return Piece([_b((0, 0.004, 0), (0.30, 0.008, 0.22), "wall", (3.0, 2.8, 2.4)),
                  _b((0.08, 0.012, 0.03), (0.28, 0.008, 0.2), "wall", (2.8, 2.6, 2.2))], (0.3, 0.22), 0.02, solid=False)


def books_pile():
    return Piece([_b((0, 0.03, 0), (0.25, 0.06, 0.18), "carpet", (0.9, 0.5, 0.3)),
                  _b((0.02, 0.09, 0), (0.22, 0.05, 0.16), "carpet", (0.3, 0.5, 0.9))], (0.25, 0.18), 0.12, solid=False)


def shoes():
    return Piece([_b((-0.07, 0.04, 0), (0.09, 0.08, 0.26), "wall", (0.15, 0.12, 0.1)),
                  _b((0.09, 0.04, 0.05), (0.09, 0.08, 0.26), "wall", (0.15, 0.12, 0.1))], (0.3, 0.3), 0.1, solid=False)


def bucket():
    return Piece([_b((0, 0.15, 0), (0.30, 0.30, 0.30), "metal", (0.6, 0.6, 0.62))], (0.3, 0.3), 0.3)


def chair_fallen():
    return Piece([_b((0.0, 0.22, 0.0), (0.05, 0.45, 0.45), "wood", DARK),
                  _b((-0.25, 0.27, 0), (0.5, 0.45, 0.05), "wood", DARK),
                  _b((0.1, 0.05, -0.19), (0.04, 0.04, 0.04), "wood", DARK),
                  _b((0.1, 0.05, 0.19), (0.04, 0.04, 0.04), "wood", DARK),
                  _b((0.2, 0.2, -0.19), (0.04, 0.4, 0.04), "wood", DARK),
                  _b((0.2, 0.2, 0.19), (0.04, 0.4, 0.04), "wood", DARK)], (0.6, 0.5), 0.5, solid=False)


def grave():
    return Piece([_b((0, 0.13, 0), (0.9, 0.26, 1.8), "dirt", (1.0, 0.9, 0.8)),
                  _b((0, 0.7, -0.95), (0.08, 0.9, 0.08), "wood", DARK),
                  _b((0, 0.95, -0.95), (0.5, 0.08, 0.08), "wood", DARK)], (0.9, 1.9), 1.0)


def log():
    return Piece([_b((0, 0.2, 0), (0.4, 0.4, 2.2), "bark", (1.0, 1.0, 1.0))], (0.4, 2.2), 0.4)


def bush(s=1.0):
    g = (0.45, 1.5, 0.4)
    return Piece([_b((0, 0.3 * s, 0), (1.0 * s, 0.6 * s, 1.0 * s), "dirt", g),
                  _b((0.25 * s, 0.55 * s, 0.1 * s), (0.6 * s, 0.5 * s, 0.6 * s), "dirt", g)], (1.0 * s, 1.0 * s), 0.8 * s)


def well():
    return Piece([_b((0, 0.4, 0), (1.2, 0.8, 1.2), "brick", (0.9, 0.9, 0.9)),
                  _b((0, 0.81, 0), (0.85, 0.02, 0.85), "wall", (0.02, 0.02, 0.02)),
                  _b((-0.55, 1.4, 0), (0.1, 1.2, 0.1), "wood", DARK), _b((0.55, 1.4, 0), (0.1, 1.2, 0.1), "wood", DARK),
                  _b((0, 2.05, 0), (1.3, 0.1, 0.12), "wood", DARK)], (1.2, 1.2), 2.1)


def mailbox():
    return Piece([_b((0, 0.6, 0), (0.08, 1.2, 0.08), "wood", DARK),
                  _b((0, 1.3, 0), (0.22, 0.2, 0.42), "metal", (0.6, 0.15, 0.12))], (0.25, 0.4), 1.4)


def bloodfloor(w=1.4, d=1.4, v="blood_a"):
    return Piece([], (w, d), 0.0, solid=False, decals=[_b((0, 0.011, 0), (w, 0.02, d), v, (1, 1, 1))])


def bloodwall(w=1.2, h=1.2, y=1.2, v="blood_b"):
    return Piece([], (w, 0.02), 0.0, solid=False, decals=[_b((0, y, 0.01), (w, h, 0.02), v, (1, 1, 1))])


FURNITURE = {
    "bed": bed, "nightstand": nightstand, "wardrobe": wardrobe, "dresser": dresser, "sofa": sofa,
    "armchair": armchair, "table": table, "chair": chair, "counter": counter, "stove": stove,
    "fridge": fridge, "bookshelf": bookshelf, "desk": desk, "crate": crate, "barrel": barrel,
    "shelf_metal": shelf_metal, "workbench": workbench, "boiler": boiler, "toilet": toilet,
    "tub": tub, "sink": sink, "rug": rug, "painting": painting, "clock": clock,
    "fireplace": fireplace, "toychest": toychest, "console": console, "candle": candle,
    "lantern": lantern,
    "body": body, "mannequin": mannequin, "trunk": trunk, "suitcase": suitcase, "crib": crib,
    "rocking_horse": rocking_horse, "teddy": teddy, "blocks": blocks, "car": car, "tires": tires,
    "jerrycan": jerrycan, "toolchest": toolchest, "planter": planter, "pot": pot,
    "wheelbarrow": wheelbarrow, "plate": plate, "bottle": bottle, "papers": papers,
    "books_pile": books_pile, "shoes": shoes, "bucket": bucket, "chair_fallen": chair_fallen,
    "grave": grave, "log": log, "bush": bush, "well": well, "mailbox": mailbox,
    "bloodfloor": bloodfloor, "bloodwall": bloodwall,
}


def build_piece(kind, **kwargs):
    return FURNITURE[kind](**kwargs)
