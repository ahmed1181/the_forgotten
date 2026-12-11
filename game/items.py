"""Shapes of the things you can pick up. Pure data: lists of boxes in local space.

Origin = the point the item rests on (the surface below it), +y up. None of these glow:
items are ordinary objects lying where someone left them, lit only by candles and your
flashlight. Each box is (centre, size, material, tint).
"""
import math

STEEL = (1.5, 1.5, 1.6)
BLACK = (0.10, 0.10, 0.11)
PAPER = (3.0, 2.85, 2.5)


def key_boxes(tint, big=False, tag=False):
    s = 1.45 if big else 1.0
    boxes = [
        ((0.0, 0.006, 0.0), (0.05 * s, 0.012, 0.05 * s), "metal", tint),             # bow (ring)
        ((0.0, 0.006, 0.06 * s), (0.014 * s, 0.012, 0.085 * s), "metal", tint),      # shaft
        ((0.014 * s, 0.006, 0.095 * s), (0.024 * s, 0.012, 0.014 * s), "metal", tint),  # teeth
    ]
    if tag:                                                    # a paper tag on a string
        boxes.append(((-0.06, 0.003, -0.05), (0.07, 0.006, 0.045), "wall", (2.6, 2.3, 1.6)))
    return boxes


def pistol_boxes():
    return [
        ((0.0, 0.018, 0.0), (0.035, 0.036, 0.19), "metal", BLACK),          # slide
        ((0.0, 0.016, -0.09), (0.032, 0.03, 0.10), "metal", (0.25, 0.18, 0.12)),  # grip lying flat
        ((0.0, 0.02, 0.10), (0.012, 0.012, 0.02), "metal", (0.4, 0.4, 0.42)),     # muzzle
    ]


def ammo_boxes():
    return [((0.0, 0.025, 0.0), (0.09, 0.05, 0.06), "wall", (0.9, 0.75, 0.35)),
            ((0.0, 0.051, 0.0), (0.06, 0.004, 0.03), "wall", (0.6, 0.12, 0.08))]


def medkit_boxes():
    return [((0.0, 0.06, 0.0), (0.30, 0.12, 0.20), "wall", (2.6, 2.6, 2.5)),
            ((0.0, 0.121, 0.0), (0.12, 0.004, 0.035), "wall", (2.2, 0.15, 0.12)),
            ((0.0, 0.121, 0.0), (0.035, 0.004, 0.12), "wall", (2.2, 0.15, 0.12)),
            ((0.0, 0.13, 0.0), (0.10, 0.02, 0.02), "metal", (0.4, 0.4, 0.4))]


def battery_boxes():
    return [((0.0, 0.10, 0.0), (0.30, 0.20, 0.18), "wall", (0.12, 0.12, 0.13)),
            ((0.0, 0.205, 0.0), (0.30, 0.01, 0.18), "wall", (0.25, 0.25, 0.27)),
            ((-0.10, 0.225, 0.0), (0.03, 0.03, 0.03), "metal", (2.2, 0.3, 0.2)),
            ((0.10, 0.225, 0.0), (0.03, 0.03, 0.03), "metal", (0.5, 0.5, 0.5))]


def plugs_boxes():
    boxes = [((0.0, 0.03, 0.0), (0.16, 0.06, 0.10), "wall", (1.6, 0.9, 0.3))]   # a little box
    for i in range(4):
        boxes.append(((-0.06 + i * 0.04, 0.071, 0.0), (0.018, 0.022, 0.06), "metal", STEEL))
    return boxes


def fuel_boxes():
    return [((0.0, 0.225, 0.0), (0.35, 0.45, 0.18), "metal", (2.8, 0.45, 0.35)),
            ((0.10, 0.47, 0.0), (0.10, 0.05, 0.06), "metal", (2.8, 0.45, 0.35)),
            ((-0.08, 0.48, 0.0), (0.04, 0.06, 0.04), "metal", (0.3, 0.3, 0.3))]


def carkeys_boxes():
    return [((0.0, 0.008, 0.0), (0.03, 0.016, 0.075), "wall", BLACK),            # fob
            ((0.0, 0.004, 0.065), (0.012, 0.008, 0.06), "metal", STEEL),
            ((0.03, 0.004, -0.04), (0.04, 0.008, 0.04), "metal", (1.8, 1.5, 0.6))]  # ring


def note_boxes():
    return [((0.0, 0.002, 0.0), (0.21, 0.004, 0.28), "wall", PAPER),
            ((0.0, 0.0045, -0.06), (0.15, 0.001, 0.01), "wall", (0.3, 0.3, 0.35)),
            ((0.0, 0.0045, -0.02), (0.16, 0.001, 0.01), "wall", (0.3, 0.3, 0.35)),
            ((0.0, 0.0045, 0.02), (0.13, 0.001, 0.01), "wall", (0.3, 0.3, 0.35))]


PART_MODELS = {"battery": battery_boxes, "plugs": plugs_boxes, "fuel": fuel_boxes, "carkeys": carkeys_boxes}

# Episode 1: groceries at the gas station (anything with a Poly Haven model, like the milk, uses that)
GOODS_BOXES = {
    "bread": [((0.0, 0.065, 0.0), (0.28, 0.13, 0.13), "wall", (1.3, 0.95, 0.55)),
              ((0.0, 0.075, 0.066), (0.12, 0.06, 0.004), "wall", (0.9, 0.2, 0.15)),
              ((0.15, 0.065, 0.0), (0.03, 0.05, 0.05), "wall", (0.9, 0.85, 0.2))],          # twist tie
    "eggs": [((0.0, 0.035, 0.0), (0.3, 0.07, 0.11), "wall", (0.8, 0.75, 0.65)),
             ((0.0, 0.072, 0.0), (0.29, 0.008, 0.1), "wall", (0.95, 0.9, 0.8)),
             ((0.0, 0.074, 0.0), (0.12, 0.004, 0.06), "wall", (1.4, 1.1, 0.3))],
    "coffee": [((0.0, 0.08, 0.0), (0.11, 0.16, 0.11), "wall", (0.55, 0.12, 0.08)),
               ((0.0, 0.09, 0.056), (0.09, 0.07, 0.004), "wall", (1.5, 1.2, 0.5)),
               ((0.0, 0.165, 0.0), (0.1, 0.012, 0.1), "metal", (0.8, 0.8, 0.8))],
    "batteries": [((0.0, 0.07, 0.0), (0.09, 0.14, 0.02), "wall", (1.6, 0.7, 0.15)),
                  ((0.0, 0.06, 0.012), (0.06, 0.09, 0.006), "metal", (0.25, 0.25, 0.25)),
                  ((0.0, 0.125, 0.0), (0.09, 0.03, 0.022), "wall", (0.1, 0.1, 0.1))],
}


# Episode 2 - THE LAST WARD
def dartgun_boxes():
    """A veterinary tranquilliser pistol lying on its side (long thin barrel, CO2 grip)."""
    return [((0.0, 0.02, 0.02), (0.035, 0.04, 0.32), "metal", (0.18, 0.2, 0.19)),
            ((0.0, 0.018, -0.12), (0.032, 0.035, 0.11), "metal", (0.35, 0.22, 0.12)),
            ((0.0, 0.04, -0.03), (0.04, 0.03, 0.06), "metal", (0.6, 0.6, 0.62)),
            ((0.0, 0.02, 0.19), (0.016, 0.016, 0.04), "metal", (0.5, 0.5, 0.52))]


def darts_boxes():
    out = []
    for k in range(3):
        out += [((-0.03 + k * 0.03, 0.008, 0.0), (0.012, 0.012, 0.09), "metal", (0.75, 0.75, 0.78)),
                ((-0.03 + k * 0.03, 0.008, -0.05), (0.018, 0.018, 0.02), "wall", (1.6, 0.25, 0.15))]
    return out


def cells_boxes():
    """A blister pack of torch batteries."""
    return [((0.0, 0.005, 0.0), (0.09, 0.01, 0.13), "wall", (1.6, 1.5, 1.3)),
            ((-0.018, 0.016, 0.0), (0.03, 0.03, 0.1), "metal", (0.12, 0.12, 0.13)),
            ((0.018, 0.016, 0.0), (0.03, 0.03, 0.1), "metal", (0.12, 0.12, 0.13)),
            ((0.0, 0.016, 0.045), (0.07, 0.031, 0.02), "metal", (1.4, 1.0, 0.2))]


def bandage_boxes():
    return [((0.0, 0.035, 0.0), (0.16, 0.07, 0.1), "wall", (2.4, 2.35, 2.25)),
            ((0.0, 0.071, 0.0), (0.06, 0.003, 0.02), "wall", (2.2, 0.15, 0.12)),
            ((0.0, 0.071, 0.0), (0.02, 0.003, 0.06), "wall", (2.2, 0.15, 0.12))]


def fuse_boxes():
    return [((0.0, 0.03, 0.0), (0.05, 0.05, 0.14), "wall", (1.5, 1.45, 1.35)),
            ((0.0, 0.03, 0.08), (0.04, 0.04, 0.03), "metal", (1.4, 1.1, 0.4)),
            ((0.0, 0.03, -0.08), (0.04, 0.04, 0.03), "metal", (1.4, 1.1, 0.4))]


def valve_boxes():
    """The red flood-gate valve wheel."""
    out = [((0.0, 0.02, 0.0), (0.08, 0.04, 0.08), "metal", (0.4, 0.4, 0.4))]
    for k in range(8):
        a = k * math.pi / 4
        out.append(((0.2 * math.cos(a), 0.02, 0.2 * math.sin(a)),
                    (0.08, 0.035, 0.08), "metal", (0.8, 0.12, 0.08)))
    out += [((0.0, 0.02, 0.0), (0.4, 0.03, 0.03), "metal", (0.8, 0.12, 0.08)),
            ((0.0, 0.02, 0.0), (0.03, 0.03, 0.4), "metal", (0.8, 0.12, 0.08))]
    return out


def keyring_boxes(tint=(1.5, 1.3, 0.7)):
    """A key on a ring with a paper tag (Episode 2 keys have readable tags)."""
    return key_boxes(tint, tag=True) + [((0.03, 0.003, -0.02), (0.05, 0.006, 0.05), "metal", (0.6, 0.6, 0.6))]


def padlock_boxes():
    """A heavy brass padlock (Episode 1: lock him in)."""
    return [((0.0, 0.04, 0.0), (0.07, 0.065, 0.03), "metal", (1.3, 1.0, 0.45)),
            ((-0.022, 0.09, 0.0), (0.01, 0.045, 0.012), "metal", (0.8, 0.8, 0.82)),
            ((0.022, 0.09, 0.0), (0.01, 0.045, 0.012), "metal", (0.8, 0.8, 0.82)),
            ((0.0, 0.11, 0.0), (0.054, 0.01, 0.012), "metal", (0.8, 0.8, 0.82))]


def camera_pack_boxes():
    """A blister pack of three cheap home cameras."""
    out = [((0.0, 0.09, 0.0), (0.3, 0.18, 0.08), "wall", (0.85, 0.85, 0.9)),
           ((0.0, 0.17, 0.042), (0.28, 0.03, 0.002), "wall", (0.2, 0.45, 0.9))]
    for k in (-0.09, 0.0, 0.09):
        out.append(((k, 0.08, 0.04), (0.06, 0.06, 0.03), "metal", (0.9, 0.9, 0.88)))
        out.append(((k, 0.08, 0.056), (0.025, 0.025, 0.006), "metal", (0.05, 0.05, 0.06)))
    return out


WARD_MODELS = {"dartgun": dartgun_boxes, "darts": darts_boxes, "cells": cells_boxes, "bandage": bandage_boxes,
               "fuse": fuse_boxes, "valve": valve_boxes, "padlock": padlock_boxes, "campack": camera_pack_boxes}


def item_boxes(spec):
    """Boxes for an item described by a layout.ITEMS entry."""
    kind = spec["kind"]
    if spec.get("model") in WARD_MODELS:
        return WARD_MODELS[spec["model"]]()
    if kind == "key" and spec.get("ring"):
        return keyring_boxes(spec.get("tint", (1.5, 1.3, 0.7)))
    if kind == "key":
        return key_boxes(spec.get("tint", (1.0, 1.0, 1.0)), spec.get("big", False), spec.get("tag", False))
    if kind == "part":
        return PART_MODELS[spec["model"]]()
    makers = {"pistol": pistol_boxes, "ammo": ammo_boxes, "medkit": medkit_boxes, "note": note_boxes}
    if kind in makers:
        return makers[kind]()
    if kind == "shop" and spec.get("goods") in GOODS_BOXES:
        return GOODS_BOXES[spec["goods"]]
    s = spec.get("box", (0.25, 0.2, 0.2))                    # anything else without a model: a plain box
    return [((0.0, s[1] / 2, 0.0), s, "wood", spec.get("tint", (0.6, 0.55, 0.5)))]
