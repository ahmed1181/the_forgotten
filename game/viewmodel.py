"""What you hold in front of the camera: the flashlight (also your club) and the pistol.

Boxes are placed in camera space (x right, y up, -z forward) and turned into world matrices,
so the renderer can draw them like any other object (after clearing the depth buffer, so they
never sink into walls).
"""
import math

import numpy as np

from . import models
from .mathutil import normalize, rot_x, scale_matrix, translate

UP = np.array([0.0, 1.0, 0.0], np.float32)
GUNMETAL = (0.16, 0.16, 0.18)
GRIP = (0.28, 0.2, 0.14)
TORCH = (0.30, 0.30, 0.33)
SKIN = (1.5, 1.15, 0.95)
SLEEVE = (0.22, 0.24, 0.30)


def camera_basis(eye, front):
    f = normalize(np.asarray(front, np.float32))
    r = normalize(np.cross(f, UP))
    u = np.cross(r, f)
    m = np.identity(4, dtype=np.float32)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = r, u, -f, eye
    return m


def _obj(model, scale, tint, material="metal", emissive=False):
    return {"model": model.astype(np.float32), "scale": np.array(scale, np.float32), "material": material,
            "tint": tint, "emissive": emissive, "dynamic": True}


def build(eye, front, t, gun_out=False, flashlight_on=True, swing=0.0, recoil=0.0, muzzle=False,
          moving_amp=0.0, bob_phase=0.0):
    """Viewmodel objects. swing 0..1 = flashlight bash progress, recoil 0..1 = gun kick."""
    cam = camera_basis(eye, front)
    sway_x = math.cos(bob_phase * 0.5) * moving_amp * 0.35
    sway_y = abs(math.sin(bob_phase)) * moving_amp * 0.3 + math.sin(t * 1.3) * 0.002
    out = []

    # --- flashlight: right hand normally, left hand when the gun is out
    side = -0.17 if gun_out else 0.19
    bash = math.sin(min(1.0, swing) * math.pi) if swing > 0 else 0.0
    base = cam @ translate(side + sway_x - bash * 0.10 * (1 if side > 0 else -1),
                           -0.20 + sway_y + bash * 0.05, -0.36 - bash * 0.22) @ rot_x(-bash * 1.1)
    for c, s, tint, mat, em in (
        ((0, 0, 0), (0.045, 0.045, 0.20), TORCH, "metal", False),
        ((0, 0, -0.11), (0.06, 0.06, 0.04), TORCH, "metal", False),
        ((0, 0, -0.132), (0.048, 0.048, 0.006), (1.4, 1.35, 1.1) if flashlight_on else (0.2, 0.2, 0.2), "wall",
         flashlight_on),
        ((0, -0.01, 0.06), (0.06, 0.07, 0.10), SKIN, "wall", False),             # hand
        ((0, -0.03, 0.17), (0.08, 0.08, 0.14), SLEEVE, "carpet", False),          # sleeve
    ):
        out.append(_obj(base @ translate(*c) @ scale_matrix(*s), s, tint, mat, em))

    # --- pistol in the right hand
    if gun_out:
        kick = recoil * recoil
        g = cam @ translate(0.13 + sway_x, -0.15 + sway_y + kick * 0.03, -0.32 + kick * 0.07) @ rot_x(kick * 0.45)
        pieces = models.mesh_pieces("pistol")             # the real pistol model, if installed
        if pieces:
            for key, mat, tint in pieces:
                out.append(models.mesh_object(key, g, mat, tint))
            gun_boxes = ()
        else:
            gun_boxes = (
                ((0, 0.0, -0.02), (0.032, 0.040, 0.19), GUNMETAL, "metal"),               # slide
                ((0, -0.06, 0.05), (0.030, 0.10, 0.05), GRIP, "metal"),                    # grip
                ((0, -0.035, -0.005), (0.006, 0.02, 0.04), GUNMETAL, "metal"),            # trigger guard
                ((0, 0.024, -0.105), (0.006, 0.008, 0.006), (1.2, 1.2, 1.2), "metal"),    # front sight
            )
        for c, s, tint, mat in gun_boxes + (
            ((0, -0.07, 0.09), (0.07, 0.08, 0.10), SKIN, "wall"),                      # hand
            ((0, -0.09, 0.19), (0.085, 0.085, 0.15), SLEEVE, "carpet"),
        ):
            out.append(_obj(g @ translate(*c) @ scale_matrix(*s), s, tint, mat))
        if muzzle:
            s = (0.09, 0.09, 0.12)
            out.append(_obj(g @ translate(0, 0.0, -0.18) @ scale_matrix(*s), s, (2.0, 1.5, 0.6), "wall", True))
    return out


PHONE_BODY = (0.05, 0.05, 0.06)
PHONE_EDGE = (0.12, 0.12, 0.14)
PHONE_SKIN = (0.85, 0.64, 0.52)


def phone(eye, front, t, light_on=True, moving_amp=0.0, bob_phase=0.0, buzz=0.0):
    """Your phone, held low in the right hand with its torch pointing ahead (Episode 1).
    Screen toward you (lock screen glow), torch LED on the back. buzz > 0 shakes it (a new text)."""
    cam = camera_basis(eye, front)
    sway_x = math.cos(bob_phase * 0.5) * moving_amp * 0.35
    sway_y = abs(math.sin(bob_phase)) * moving_amp * 0.3 + math.sin(t * 1.3) * 0.002
    shake = math.sin(t * 70.0) * 0.004 * buzz
    base = (cam @ translate(0.19 + sway_x + shake, -0.2 + sway_y, -0.4) @ rot_x(-0.45)
            @ _rot_y(-0.28))
    w, h, d = 0.064, 0.132, 0.008
    out = []
    lit_screen = (0.03, 0.035, 0.045) if buzz <= 0 else (0.45, 0.55, 0.85)
    for c, s, tint, mat, em in (
        ((0, 0, 0), (w, h, d), PHONE_BODY, "metal", False),                               # body
        ((0, 0, 0.0002), (w + 0.003, h + 0.003, d - 0.002), PHONE_EDGE, "metal", False),  # rim
        ((0, 0.002, d / 2 + 0.0004), (w - 0.006, h - 0.016, 0.001), lit_screen, "wall", buzz > 0),   # screen
        ((0, 0.045, d / 2 + 0.001), (0.03, 0.008, 0.001), (1.3, 1.3, 1.4) if buzz > 0 else (0.03, 0.035, 0.045),
         "wall", buzz > 0),                                                                   # clock
        ((-0.022, 0.06, -d / 2 - 0.002), (0.022, 0.022, 0.004), (0.08, 0.08, 0.09), "metal", False),  # camera
        ((-0.006, 0.066, -d / 2 - 0.003), (0.008, 0.008, 0.003),
         (2.2, 2.1, 1.9) if light_on else (0.25, 0.25, 0.25), "wall", light_on),           # torch LED
        ((0.012, -0.045, 0.0), (0.05, 0.07, 0.03), PHONE_SKIN, "wall", False),                   # palm
        ((-0.04, -0.01, 0.006), (0.016, 0.09, 0.018), PHONE_SKIN, "wall", False),                # thumb side
        ((0.045, -0.02, -0.006), (0.016, 0.1, 0.018), PHONE_SKIN, "wall", False),                # fingers
        ((0.02, -0.11, 0.04), (0.07, 0.08, 0.13), SLEEVE, "carpet", False),                # sleeve
    ):
        out.append(_obj(base @ translate(*c) @ scale_matrix(*s), s, tint, mat, em))
    return out


def _rot_y(a):
    c, s = math.cos(a), math.sin(a)
    m = np.identity(4, dtype=np.float32)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def muzzle_position(eye, front):
    cam = camera_basis(eye, front)
    return (cam @ np.array([0.13, -0.15, -0.55, 1.0], np.float32))[:3]


# ------------------------------------------------------------------ Episode 2: torch + crowbar / dart gun / camera
CROWBAR = (0.55, 0.08, 0.06)
DARTGUN = (0.2, 0.22, 0.21)


def ward(eye, front, t, hand=None, torch_on=True, swing=0.0, recoil=0.0, flash=0.0, moving_amp=0.0,
         bob_phase=0.0, torch_level=1.0):
    """Nora's hands. The torch is always in the left hand; the right holds the crowbar, the dart
    gun or the camera (camera = both hands up to the face, the torch tucked under it).
    swing 0..1 = crowbar swing, recoil 0..1 = dart gun kick, flash > 0 = the camera's flash."""
    cam = camera_basis(eye, front)
    sway_x = math.cos(bob_phase * 0.5) * moving_amp * 0.35
    sway_y = abs(math.sin(bob_phase)) * moving_amp * 0.3 + math.sin(t * 1.3) * 0.002
    out = []
    lens = (1.4 * torch_level + 0.1, 1.3 * torch_level + 0.1, 1.0 * torch_level + 0.1)
    if hand == "camera":
        base = cam @ translate(0.0 + sway_x * 0.3, -0.07 + sway_y * 0.3, -0.24)
        for c, s, tint, mat, em in (
            ((0, 0, 0), (0.13, 0.08, 0.05), (0.06, 0.06, 0.07), "metal", False),             # body
            ((0, 0.0, -0.04), (0.055, 0.055, 0.04), (0.04, 0.04, 0.045), "metal", False),    # lens
            ((0, 0.0, -0.061), (0.04, 0.04, 0.002), (0.12, 0.14, 0.2), "wall", False),       # glass
            ((0.045, 0.03, -0.026), (0.03, 0.014, 0.003), (2.6, 2.6, 2.4) if flash > 0 else (0.5, 0.5, 0.5),
             "wall", flash > 0),                                                             # flash window
            ((-0.09, -0.02, 0.01), (0.05, 0.08, 0.06), SKIN, "wall", False),                  # left hand
            ((0.09, -0.02, 0.01), (0.05, 0.08, 0.06), SKIN, "wall", False),                   # right hand
            ((-0.11, -0.08, 0.1), (0.07, 0.07, 0.14), SLEEVE, "carpet", False),
            ((0.11, -0.08, 0.1), (0.07, 0.07, 0.14), SLEEVE, "carpet", False),
        ):
            out.append(_obj(base @ translate(*c) @ scale_matrix(*s), s, tint, mat, em))
        return out
    # the torch, left hand
    base = cam @ translate(-0.2 + sway_x, -0.22 + sway_y, -0.4) @ _rot_y(-0.2) @ rot_x(0.08)
    for c, s, tint, mat, em in (
        ((0, 0, 0), (0.04, 0.04, 0.19), (0.12, 0.12, 0.13), "metal", False),
        ((0, 0, -0.105), (0.055, 0.055, 0.035), (0.3, 0.3, 0.32), "metal", False),
        ((0, 0, -0.124), (0.044, 0.044, 0.005), lens if torch_on else (0.2, 0.2, 0.2), "wall", torch_on),
        ((0, -0.01, 0.06), (0.06, 0.07, 0.10), SKIN, "wall", False),
        ((0, -0.03, 0.17), (0.08, 0.08, 0.14), SLEEVE, "carpet", False),
    ):
        out.append(_obj(base @ translate(*c) @ scale_matrix(*s), s, tint, mat, em))
    if hand == "crowbar":
        arc = math.sin(min(1.0, swing) * math.pi) if swing > 0 else 0.0
        g = (cam @ translate(0.2 + sway_x - arc * 0.16, -0.22 + sway_y + arc * 0.08, -0.36 - arc * 0.12)
             @ rot_x(0.5 - arc * 1.5) @ _rot_y(-0.25 - arc * 0.6))
        for c, s, tint, mat in (
            ((0, 0.12, -0.0), (0.022, 0.46, 0.022), CROWBAR, "metal"),                    # shaft (up the screen)
            ((0, 0.36, -0.035), (0.022, 0.03, 0.08), CROWBAR, "metal"),                   # hook
            ((0, 0.34, -0.075), (0.02, 0.05, 0.02), CROWBAR, "metal"),
            ((0, -0.08, 0.0), (0.06, 0.08, 0.06), SKIN, "wall"),                          # hand
            ((0, -0.12, 0.1), (0.085, 0.085, 0.15), SLEEVE, "carpet"),
        ):
            out.append(_obj(g @ translate(*c) @ scale_matrix(*s), s, tint, mat))
    elif hand == "dartgun":
        kick = recoil * recoil
        g = cam @ translate(0.14 + sway_x, -0.16 + sway_y + kick * 0.03, -0.34 + kick * 0.06) @ rot_x(kick * 0.4)
        for c, s, tint, mat in (
            ((0, 0.0, -0.05), (0.03, 0.036, 0.30), DARTGUN, "metal"),                     # long barrel
            ((0, 0.03, 0.02), (0.034, 0.026, 0.06), (0.55, 0.55, 0.58), "metal"),         # CO2 housing
            ((0, -0.06, 0.06), (0.03, 0.1, 0.05), GRIP, "metal"),                         # grip
            ((0, -0.03, 0.025), (0.006, 0.02, 0.04), DARTGUN, "metal"),                   # trigger guard
            ((0, 0.0, -0.205), (0.014, 0.014, 0.02), (0.5, 0.5, 0.52), "metal"),          # muzzle
            ((0, -0.07, 0.10), (0.07, 0.08, 0.10), SKIN, "wall"),
            ((0, -0.09, 0.20), (0.085, 0.085, 0.15), SLEEVE, "carpet"),
        ):
            out.append(_obj(g @ translate(*c) @ scale_matrix(*s), s, tint, mat))
    return out
