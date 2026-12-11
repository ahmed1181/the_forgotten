"""Animated, skinned people (no more box men).

The body is the Quaternius "Universal Animation Library" mannequin (CC0, OpenGameArt), a 1.83 m
human with 53 bones and ~45 motion-captured clips (idle, walk, sprint, crouch, ...). We dress it by
colouring each triangle after the bone that moves it most (hoodie, jeans, boots, skin) and add a
hood that is attached to the head bone. The GPU does the skinning (shaders.SKIN_VERT).

    body = Character("stalker")              # outfit name from OUTFITS
    body.update(dt, speed=1.4)               # picks and cross-fades idle / walk / sprint / crouch
    objects = body.render(x, foot_y, z, yaw) # dicts for the renderer (skinned + plain boxes)

Without the model file (or with FORGOTTEN_NO_MODELS=1) `Character.available()` is False and callers
keep their box fallback.
"""
import math
import os

import numpy as np

from . import models
from .mathutil import rot_y, scale_matrix, translate

PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "models",
                    "characters", "ual_mannequin.glb")

# bone name fragments -> outfit role (first match wins)
ROLES = (("head", "head"), ("neck", "neck"), ("hand", "hand"), ("finger", "hand"), ("thumb", "hand"),
         ("-f_", "hand"), ("palm", "hand"),
         ("toe", "boots"), ("foot", "boots"), ("shin", "pants"), ("thigh", "pants"), ("hips", "pants"),
         ("pelvis", "pants"), ("forearm", "sleeve"), ("upper_arm", "shirt"), ("shoulder", "shirt"),
         ("spine", "shirt"), ("chest", "shirt"), ("breast", "shirt"))

OUTFITS = {
    # the man in the attic: a real, unwashed man - pale skin, long greasy hair, a ragged beard, sunken
    # eyes; a filthy canvas work jacket open over a grey undershirt, dark jeans with a belt, work boots
    "stalker": dict(head=(0.66, 0.52, 0.45), neck=(0.6, 0.47, 0.41), hand=(0.6, 0.47, 0.4),
                    shirt=(0.17, 0.15, 0.1), sleeve=(0.16, 0.14, 0.095), pants=(0.075, 0.085, 0.11),
                    boots=(0.06, 0.045, 0.035),
                    face=dict(hair=(0.075, 0.06, 0.05), hair_long=True, beard=(0.11, 0.085, 0.07),
                              brows=(0.07, 0.055, 0.045), eyes=(0.06, 0.04, 0.04), sockets=(0.38, 0.27, 0.25),
                              lips=(0.42, 0.25, 0.23), dirt=(0.42, 0.35, 0.28)),
                    undershirt=(0.36, 0.35, 0.31), belt=(0.05, 0.04, 0.03), stains=(0.09, 0.08, 0.05)),
    # the gas station clerk: red uniform polo with a name tag, khakis, short brown hair
    "clerk": dict(head=(1.1, 0.83, 0.68), neck=(1.0, 0.76, 0.62), hand=(1.05, 0.8, 0.65),
                  shirt=(0.5, 0.08, 0.07), sleeve=(0.5, 0.08, 0.07), pants=(0.42, 0.37, 0.27),
                  boots=(0.12, 0.09, 0.07),
                  face=dict(hair=(0.2, 0.13, 0.08), brows=(0.16, 0.1, 0.07), eyes=(0.1, 0.07, 0.05),
                            sockets=(0.9, 0.66, 0.55), lips=(0.85, 0.5, 0.45), stubble=(0.72, 0.55, 0.46)),
                  tag=(1.4, 1.4, 1.35), belt=(0.08, 0.06, 0.05)),
    # an ordinary person (photos, later episodes)
    "civilian": dict(head=(0.85, 0.66, 0.55), neck=(0.8, 0.62, 0.52), hand=(0.85, 0.66, 0.55),
                     shirt=(0.35, 0.42, 0.55), sleeve=(0.35, 0.42, 0.55), pants=(0.25, 0.25, 0.3),
                     boots=(0.15, 0.12, 0.1),
                     face=dict(hair=(0.15, 0.1, 0.07), brows=(0.12, 0.08, 0.06), eyes=(0.1, 0.07, 0.05),
                               sockets=(0.72, 0.54, 0.45), lips=(0.68, 0.42, 0.38))),
    # Episode 2: Mr. Hale, the orderly who never left - a white uniform gone grey, dark trousers,
    # a flat cap (boxes on the head bone), grey stubble, hollow eyes
    "orderly": dict(head=(0.72, 0.6, 0.54), neck=(0.68, 0.56, 0.5), hand=(0.66, 0.54, 0.48),
                    shirt=(0.36, 0.4, 0.36), sleeve=(0.34, 0.38, 0.34), pants=(0.13, 0.13, 0.15),
                    boots=(0.05, 0.045, 0.04),
                    face=dict(hair=(0.36, 0.35, 0.33), brows=(0.3, 0.29, 0.27), eyes=(0.05, 0.04, 0.04),
                              sockets=(0.36, 0.28, 0.26), lips=(0.45, 0.32, 0.3), stubble=(0.5, 0.47, 0.44)),
                    belt=(0.05, 0.04, 0.03), stains=(0.42, 0.4, 0.33),
                    cap=(0.16, 0.16, 0.17), cap_brim=(0.1, 0.1, 0.11), apron=(0.16, 0.12, 0.085)),
    # Episode 1: the house-sitter as the home cameras see you - a plain dark-green jacket, jeans, trainers
    "sitter": dict(head=(0.86, 0.67, 0.56), neck=(0.8, 0.62, 0.52), hand=(0.84, 0.65, 0.54),
                   shirt=(0.2, 0.25, 0.19), sleeve=(0.2, 0.25, 0.19), pants=(0.17, 0.22, 0.34),
                   boots=(0.5, 0.5, 0.48),
                   face=dict(hair=(0.13, 0.09, 0.06), brows=(0.11, 0.08, 0.06), eyes=(0.1, 0.07, 0.05),
                             sockets=(0.72, 0.54, 0.45), lips=(0.66, 0.42, 0.38)),
                   undershirt=(0.62, 0.6, 0.56), belt=(0.1, 0.07, 0.05)),
    # Edwin, the last patient: a faded blue hospital gown, white hair, thin and old
    "patient": dict(head=(0.82, 0.68, 0.62), neck=(0.78, 0.64, 0.58), hand=(0.8, 0.66, 0.6),
                    shirt=(0.48, 0.58, 0.66), sleeve=(0.48, 0.58, 0.66), pants=(0.44, 0.54, 0.62),
                    boots=(0.6, 0.6, 0.58),
                    face=dict(hair=(0.82, 0.82, 0.8), brows=(0.75, 0.75, 0.72), eyes=(0.12, 0.1, 0.09),
                              sockets=(0.62, 0.48, 0.44), lips=(0.6, 0.42, 0.4), stubble=(0.72, 0.7, 0.68))),
}

# Episode 3 - THE LAST CAMPFIRE
# Mr. Walter Pryce, the campground host: 58, a retired logger. A red-brown flannel check shirt, canvas
# work trousers, an olive cap, grey hair and grey stubble, weathered skin. Warm, tidy, a little too tidy.
OUTFITS["pryce"] = dict(head=(0.76, 0.58, 0.49), neck=(0.7, 0.53, 0.45), hand=(0.7, 0.54, 0.46),
                        shirt=(0.34, 0.1, 0.07), sleeve=(0.32, 0.095, 0.065), pants=(0.25, 0.22, 0.16),
                        boots=(0.09, 0.06, 0.04), plaid=(0.07, 0.05, 0.045),
                        face=dict(hair=(0.45, 0.44, 0.42), brows=(0.38, 0.37, 0.35), eyes=(0.07, 0.06, 0.05),
                                  sockets=(0.5, 0.36, 0.32), lips=(0.55, 0.35, 0.32), stubble=(0.56, 0.54, 0.51)),
                        belt=(0.07, 0.05, 0.035), cap=(0.15, 0.17, 0.11), cap_brim=(0.11, 0.12, 0.08))
# Omar Haddad: a dark red hoodie, jeans, white trainers, short black hair and a trimmed beard
OUTFITS["omar"] = dict(head=(0.6, 0.43, 0.33), neck=(0.56, 0.4, 0.31), hand=(0.58, 0.42, 0.32),
                       shirt=(0.36, 0.06, 0.07), sleeve=(0.36, 0.06, 0.07), pants=(0.12, 0.15, 0.24),
                       boots=(0.55, 0.54, 0.52),
                       face=dict(hair=(0.04, 0.035, 0.03), brows=(0.04, 0.035, 0.03), eyes=(0.05, 0.035, 0.03),
                                 sockets=(0.45, 0.32, 0.25), lips=(0.45, 0.28, 0.24), beard=(0.06, 0.045, 0.035)))
# Tessa Rowe: a green parka, dark leggings, brown boots, long auburn hair (on the same mannequin body as
# everyone else - a known limit until real character models arrive, see docs/CHARACTER_REVIEW.md)
OUTFITS["tessa"] = dict(head=(0.9, 0.71, 0.61), neck=(0.85, 0.66, 0.57), hand=(0.88, 0.69, 0.59),
                        shirt=(0.16, 0.22, 0.14), sleeve=(0.15, 0.21, 0.13), pants=(0.08, 0.08, 0.1),
                        boots=(0.26, 0.17, 0.1),
                        face=dict(hair=(0.32, 0.13, 0.06), hair_long=True, brows=(0.26, 0.12, 0.06),
                                  eyes=(0.08, 0.1, 0.06), sockets=(0.78, 0.6, 0.52), lips=(0.75, 0.42, 0.4)),
                        undershirt=(0.62, 0.58, 0.52))

# Episode 1: the same man hiding in the woods, his face and hands a touch paler, so the little light there
# is (the moon, a porch lamp, your phone) catches the sliver of him that shows
OUTFITS["watcher"] = dict(OUTFITS["stalker"], head=(0.8, 0.66, 0.58), neck=(0.72, 0.58, 0.51),
                          hand=(0.76, 0.62, 0.54))

# Where the face is on the mannequin (bind pose, metres; the head bone's mesh spans x +-0.087,
# y 1.551..1.829, and it looks toward +z with the front of the face at z ~ 0.11)
EYE_Y, EYE_X = 1.713, 0.033
MOUTH_Y = 1.632
HAIRLINE_Y = 1.772


def _smooth(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def paint(outfit, pos, role, tint):
    """Paint a face, hair and clothing details onto the per-vertex colours (pos: bind-pose positions,
    role: each vertex's outfit role). Soft edges: the shader blends vertex colours across triangles."""
    col = OUTFITS[outfit]
    x, y, z = pos[:, 0], pos[:, 1], pos[:, 2]
    tint = tint.copy()

    def mix(mask, colour, w=1.0):
        a = np.clip(np.asarray(mask, np.float32) * w, 0.0, 1.0)[:, None]
        tint[:] = tint * (1 - a) + np.asarray(colour, np.float32) * a

    face = col.get("face")
    if face:
        front = _smooth(0.02, 0.07, z) * (role == "head")                        # the face side of the head
        if "dirt" in face:                                                        # grime in the creases
            mix((role == "head") * _smooth(0.0, 1.0, np.sin(x * 97.0 + y * 61.0) * np.sin(z * 83.0)) * 0.5,
                face["dirt"])
        if "sockets" in face:                                                     # shadowed eye sockets
            d = np.hypot(np.abs(x) - EYE_X, (y - EYE_Y) * 1.25)
            mix(front * (1 - _smooth(0.012, 0.03, d)), face["sockets"])
        d = np.hypot(np.abs(x) - EYE_X, (y - EYE_Y) * 1.6)                        # the eyes themselves
        mix(front * (1 - _smooth(0.006, 0.013, d)), face["eyes"])
        brow = (1 - _smooth(0.004, 0.009, np.abs(y - (EYE_Y + 0.024)))) * (1 - _smooth(0.05, 0.058, np.abs(x)))
        mix(front * brow * _smooth(0.008, 0.014, np.abs(x)), face["brows"])
        lips = (1 - _smooth(0.003, 0.008, np.abs(y - MOUTH_Y))) * (1 - _smooth(0.016, 0.024, np.abs(x)))
        mix(front * lips, face["lips"])
        if "stubble" in face:                                                     # a five o'clock shadow
            jaw = _smooth(MOUTH_Y + 0.02, MOUTH_Y - 0.01, y) * _smooth(1.555, 1.585, y)
            mix(front * jaw, face["stubble"], 0.6)
        if "beard" in face:                                                       # a ragged full beard
            jaw = _smooth(MOUTH_Y + 0.035, MOUTH_Y + 0.005, y) * _smooth(1.545, 1.57, y)
            cheek = _smooth(-0.03, 0.02, z)
            ragged = 0.75 + 0.25 * np.sin(x * 140.0) * np.sin(y * 170.0)
            stache = (1 - _smooth(0.004, 0.01, np.abs(y - (MOUTH_Y + 0.014)))) * (1 - _smooth(0.022, 0.03, np.abs(x)))
            mix((role == "head") * np.maximum(jaw * cheek * ragged, front * stache), face["beard"])
            mix(front * lips, face["lips"], 0.6)                                  # lips show through
        # the hair: everything above the hairline, the back of the head, the sides above the ears
        top = _smooth(HAIRLINE_Y - 0.008, HAIRLINE_Y + 0.006, y)
        back = _smooth(0.0, -0.035, z) * _smooth(1.6 if face.get("hair_long") else 1.665, 1.69, y)
        sides = _smooth(0.07, 0.082, np.abs(x)) * _smooth(1.69, 1.72, y) * _smooth(0.07, 0.03, z)
        hair = np.maximum(np.maximum(top, back), sides)
        if face.get("hair_long"):                                                 # greasy strands over the brow
            strands = (1 - _smooth(0.0, 0.5, np.sin(x * 210.0) + 0.4)) * _smooth(HAIRLINE_Y - 0.035, HAIRLINE_Y, y)
            hair = np.maximum(hair, strands * (role == "head"))
            mix((role == "neck") * _smooth(-0.03, -0.07, z) * _smooth(1.52, 1.56, y), face["hair"])
        mix((role == "head") * hair, face["hair"])

    shirt = np.isin(role, ("shirt", "sleeve"))
    if "undershirt" in col:                                                       # the jacket hangs open
        opening = (1 - _smooth(0.03, 0.05, np.abs(x))) * _smooth(0.05, 0.08, z) * _smooth(1.05, 1.1, y)
        mix(shirt * opening * (y < 1.5), col["undershirt"])
    if "plaid" in col:                                                            # a flannel check
        # (vertex colours: the bands are wide on purpose, finer lines would alias into blotches)
        bands = np.maximum(1 - _smooth(0.12, 0.22, np.abs(((y * 6.0) % 1.0) - 0.5)),
                           1 - _smooth(0.12, 0.22, np.abs(((x * 6.0 + z * 3.0) % 1.0) - 0.5)))
        mix(shirt * bands, col["plaid"], 0.6)
    if "stains" in col:
        blotch = _smooth(0.55, 0.9, np.sin(x * 23.0 + 1.3) * np.sin(y * 19.0) * np.sin(z * 29.0 + 0.7) + 0.4)
        mix(np.isin(role, ("shirt", "sleeve", "pants")) * blotch, col["stains"], 0.8)
    if "tag" in col:                                                              # the clerk's name tag
        tag = (1 - _smooth(0.02, 0.026, np.abs(x - 0.075))) * (1 - _smooth(0.012, 0.018, np.abs(y - 1.38)))
        mix(shirt * tag * _smooth(0.06, 0.09, z), col["tag"])
    if "belt" in col:
        mix((role == "pants") * (1 - _smooth(0.015, 0.025, np.abs(y - 1.045))), col["belt"])
    return tint
SKIN_ROLES = ("head", "neck", "hand")
SKIN_GAIN = 1.85

CLIPS = {"idle": "Idle_Loop", "walk": "Walk_Loop", "run": "Sprint_Loop", "crouch": "Crouch_Fwd_Loop",
         "crouch_idle": "Crouch_Idle_Loop", "sit": "Sitting_Idle_Loop", "interact": "Interact",
         "death": "Death01", "hit": "Hit_Chest", "punch": "Punch_Cross", "push": "Push_Loop",
         "torch": "Idle_Torch_Loop", "drive": "Driving_Loop", "kneel": "Fixing_Kneeling", "tpose": "A_TPose",
         "walk_formal": "Walk_Formal_Loop", "talk": "Idle_Talking_Loop", "sit_talk": "Sitting_Talking_Loop",
         "sit_enter": "Sitting_Enter", "pickup": "PickUp_Table"}
# clips only the real character models have -> the mannequin's nearest one (it stands in when they are not there)
CLIP_STAND_IN = {"terrified": "crouch_idle", "cry": "crouch_idle", "aim": "torch", "look": "idle", "lift": "pickup",
                 "point": "interact", "attack": "punch"}


def mannequin_clip(clip):
    return CLIPS.get(clip) or CLIPS[CLIP_STAND_IN.get(clip, "idle")]


WALK_SPEED, RUN_SPEED = 1.35, 4.6          # metres per second the walk / sprint clips cover

_skel = None
_failed = False


def skeleton():
    """The shared gltf.Skinned (loaded once), or None."""
    global _skel, _failed
    if _skel is None and not _failed:
        if os.environ.get("FORGOTTEN_NO_MODELS") or not os.path.exists(PATH):
            _failed = True
            return None
        try:
            from . import gltf
            _skel = gltf.Skinned(PATH)
        except Exception as exc:                      # broken file: callers fall back to boxes
            print(f"[characters] could not load the character model: {exc}")
            _failed = True
    return _skel


def available():
    return skeleton() is not None


def _role(name):
    n = name.lower()
    for frag, role in ROLES:
        if frag in n:
            return role
    return "shirt"


def build_outfit(outfit):
    """Register the skinned vertex arrays of one outfit: keys 'skin/<outfit>/cloth' and '/skin'."""
    s = skeleton()
    if s is None:
        return None
    keys = (f"skin/{outfit}/cloth", f"skin/{outfit}/skin")
    if keys[0] in models.SKINNED:
        return keys
    colours = OUTFITS[outfit]
    roles = [_role(n) for n in s.joint_names]
    data = np.concatenate([p[:, :14] for _, p in s.parts])          # (N, 14) pos nrm joints weights
    joints = data[:, 6:10].astype(np.int64)
    weights = data[:, 10:14]
    dominant = joints[np.arange(len(data)), np.argmax(weights, axis=1)]
    # one role per triangle (the most common among its three corners) so seams stay clean
    tri_dom = dominant.reshape(-1, 3)
    tri_role = []
    for a, b, c in tri_dom:
        ra, rb, rc = roles[a], roles[b], roles[c]
        tri_role.append(ra if ra in (rb, rc) else (rb if rb == rc else ra))
    tri_role = np.array(tri_role)
    tint = np.array([colours.get(r, colours["shirt"]) for r in tri_role], np.float32)
    tint = np.repeat(tint, 3, axis=0)
    tint = paint(outfit, data[:, 0:3], np.repeat(tri_role, 3), tint).astype(np.float32)
    # the "flesh" texture is dark (people.py uses tints ~1.5): lift the skin so the colours read true
    tint[np.repeat(np.isin(tri_role, SKIN_ROLES), 3)] *= SKIN_GAIN
    out = np.concatenate([data[:, 0:6], tint, data[:, 6:14]], axis=1).astype(np.float32)   # (N, 17)
    skin_tri = np.isin(tri_role, SKIN_ROLES)
    skin_v = np.repeat(skin_tri, 3)
    models.SKINNED[keys[0]] = np.ascontiguousarray(out[~skin_v])
    models.SKINNED[keys[1]] = np.ascontiguousarray(out[skin_v])
    return keys


def _box(m, c, size, material, tint):
    """A plain box object in the frame `m` (a 4x4 matrix), centred at c with the given size."""
    model = m @ translate(*c) @ scale_matrix(*size)
    return {"model": model.astype(np.float32), "scale": tuple(size), "material": material, "tint": tint,
            "emissive": False, "dynamic": True}


class Character:
    FADE = 0.25                                    # seconds to cross-fade between clips

    def __init__(self, outfit="stalker", height=1.83):
        self.outfit = outfit
        self.keys = build_outfit(outfit)
        self.scale = height / 1.83
        self.clip, self.t = "idle", 0.0
        self.prev, self.prev_t, self.fade = None, 0.0, 0.0
        self.once = None                           # a one-off clip (no loop): name
        self.rate = 1.0
        s = skeleton()
        self.head = s.node_index("DEF-head") if s else None
        self.hand_r = s.node_index("DEF-hand.R") if s else None
        try:
            self.hips = s.node_index("DEF-hips") if s else None
        except Exception:
            self.hips = None
        self._cache = None

    @staticmethod
    def available():
        return available()

    def play(self, clip, once=False):
        """Switch to a clip (a CLIPS key) with a cross-fade."""
        if clip == self.clip and not once:
            return
        self.prev, self.prev_t, self.fade = self.clip, self.t, self.FADE
        self.clip, self.t = clip, 0.0
        self.once = clip if once else None
        self._cache = None

    def update(self, dt, speed=0.0, crouch=False, clip=None):
        """Advance the animation. Picks the clip from the speed unless `clip` is given."""
        if clip is None and self.once is None:
            if crouch:
                clip = "crouch" if speed > 0.2 else "crouch_idle"
            elif speed > 3.0:
                clip = "run"
            elif speed > 0.15:
                clip = "walk"
            else:
                clip = "idle"
        if clip is not None and self.once is None:
            self.play(clip)
        if self.clip == "walk":
            self.rate = max(0.6, min(1.6, speed / WALK_SPEED))
        elif self.clip == "run":
            self.rate = max(0.7, min(1.4, speed / RUN_SPEED))
        elif self.clip == "crouch":
            self.rate = max(0.6, min(1.5, speed / 1.0))
        else:
            self.rate = 1.0
        self.t += dt * self.rate
        self.prev_t += dt
        self.fade = max(0.0, self.fade - dt)
        if self.once is not None:
            s = skeleton()
            clip_obj = s.clips.get(mannequin_clip(self.once)) if s else None
            if clip_obj is None or self.t >= clip_obj.duration:
                self.once = None                   # stay on the last frame until the next play()
                self.t = clip_obj.duration if clip_obj else 0.0
        self._cache = None

    def _pose(self):
        s = skeleton()
        loop = self.once is None and self.clip not in ("death",)
        pose = s.local_pose(mannequin_clip(self.clip), self.t, loop=loop)
        if self.prev is not None and self.fade > 0.0:
            old = s.local_pose(mannequin_clip(self.prev), self.prev_t)
            pose = s.blend(old, pose, 1.0 - self.fade / self.FADE)
        return pose

    def joints(self, head_turn=0.0, head_tilt=0.0):
        """(global bone matrices, skinning matrices) - cached until the next update() (posing the
        skeleton is the expensive part; a second render in the same frame costs nothing)."""
        key = (round(float(head_turn), 4), round(float(head_tilt), 4))
        if self._cache is not None and self._cache[0] == key:
            return self._cache[1]
        out = self._joints(head_turn, head_tilt)
        self._cache = (key, out)
        return out

    def _joints(self, head_turn=0.0, head_tilt=0.0):
        s = skeleton()
        over = None
        if self.head is not None and (head_turn or head_tilt):
            c, sn = math.cos(head_tilt), math.sin(head_tilt)
            tilt = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1]], np.float32)
            over = {self.head: rot_y(head_turn)[:3, :3].astype(np.float32) @ tilt}
        glob = s.globals(self._pose(), over)
        # keep the root in place: the clips are 'in place', but zero any hips drift sideways
        return glob, s.joint_matrices(glob)

    def render(self, x, foot_y, z, yaw, head_turn=0.0, head_tilt=0.0, lean=0.0):
        """Objects for the renderer: the skinned body (two materials) and the hood boxes."""
        if self.keys is None:
            return []
        root = translate(x, foot_y, z) @ rot_y(yaw) @ scale_matrix(self.scale, self.scale, self.scale)
        if lean:
            c, s = math.cos(lean), math.sin(lean)
            root = root @ np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]], np.float32)
        glob, J = self.joints(head_turn, head_tilt)
        root = root.astype(np.float32)
        out = [{"skin": self.keys[0], "joints": J, "model": root, "material": "cloth", "tint": (1, 1, 1),
                "scale": (1.0, 1.0, 1.0), "emissive": False},
               {"skin": self.keys[1], "joints": J, "model": root, "material": "flesh", "tint": (1, 1, 1),
                "scale": (1.0, 1.0, 1.0), "emissive": False}]
        col = OUTFITS[self.outfit]
        if "hood" in col and self.head is not None:
            hm = root @ glob[self.head]
            hood, dark = col["hood"], col["hood_inside"]
            # head bone: +y up the head, +z forward. A hood: back, two sides, top, and a dark face hole
            out += [_box(hm, (0.0, 0.13, -0.075), (0.25, 0.32, 0.06), "cloth", hood),
                    _box(hm, (-0.112, 0.12, 0.02), (0.035, 0.3, 0.2), "cloth", hood),
                    _box(hm, (0.112, 0.12, 0.02), (0.035, 0.3, 0.2), "cloth", hood),
                    _box(hm, (0.0, 0.285, 0.0), (0.25, 0.05, 0.22), "cloth", hood),
                    _box(hm, (0.0, 0.25, 0.115), (0.2, 0.04, 0.04), "cloth", hood),
                    _box(hm, (0.0, -0.02, -0.02), (0.22, 0.06, 0.18), "cloth", hood),
                    _box(hm, (0.0, 0.12, 0.085), (0.19, 0.22, 0.02), "wall", dark)]
        if "apron" in col and self.hips is not None:            # a long stained rubber apron
            am = root @ glob[self.hips]
            a = col["apron"]
            out += [_box(am, (0.0, 0.2, 0.125), (0.36, 0.56, 0.018), "carpet", a),
                    _box(am, (0.0, -0.2, 0.115), (0.4, 0.42, 0.018), "carpet", a),
                    _box(am, (0.0, 0.2, 0.137), (0.12, 0.1, 0.004), "carpet", (0.25, 0.06, 0.04))]
        if "cap" in col and self.head is not None:              # a flat cap with a short brim
            hm = root @ glob[self.head]
            cap, brim = col["cap"], col["cap_brim"]
            out += [_box(hm, (0.0, 0.255, -0.005), (0.2, 0.07, 0.23), "cloth", cap),
                    _box(hm, (0.0, 0.29, -0.01), (0.18, 0.025, 0.2), "cloth", cap),
                    _box(hm, (0.0, 0.235, 0.13), (0.19, 0.015, 0.09), "cloth", brim)]
        return out

    def point(self, node_name, x, foot_y, z, yaw, head_turn=0.0, head_tilt=0.0):
        """World position of a bone (for attaching things, e.g. a light in the hand). Pass the same
        head_turn/head_tilt as render() to reuse its pose."""
        s = skeleton()
        i = s.node_index(node_name)
        glob, _ = self.joints(head_turn, head_tilt)
        root = translate(x, foot_y, z) @ rot_y(yaw) @ scale_matrix(self.scale, self.scale, self.scale)
        return (root @ glob[i])[:3, 3]


# ------------------------------------------------------------------------------------------------
# Real character models (Episode 3 on): one .glb per person made by tools/import_fbx_character.py
# from the FBX files you supply - its own skeleton, its own photo texture and its own clips.
MODEL_DIR = os.path.join(os.path.dirname(PATH), "")
# game clip -> the clips to try, in order (a model only has the clips that were downloaded for it)
MODEL_CLIP_FALLBACK = {
    "idle": ("idle",), "walk": ("walk",), "run": ("run", "walk"), "crouch": ("crouch", "walk"),
    "crouch_idle": ("crouch_idle", "idle"), "sit": ("sit", "idle"), "sit_talk": ("sit_talk", "sit", "idle"),
    "sit_enter": ("sit",), "talk": ("talk", "idle"), "walk_formal": ("walk",), "interact": ("lift", "idle"),
    "pickup": ("lift", "idle"), "kneel": ("crouch_idle", "idle"), "torch": ("idle",), "look": ("look", "idle"),
    "terrified": ("terrified", "idle"), "hit": ("hit", "idle"), "death": ("death", "idle"),
    "punch": ("attack", "lift", "idle"),
    "point": ("point", "idle"), "lift": ("lift", "idle"),
}
_models = {}


def model_path(name):
    return os.path.join(MODEL_DIR, name, f"{name}.glb")


def model_available(name):
    return not os.environ.get("FORGOTTEN_NO_MODELS") and os.path.exists(model_path(name))


def _load_model(name):
    if name not in _models:
        try:
            from . import gltf
            import json
            s = gltf.Skinned(model_path(name))
            meta_path = os.path.join(MODEL_DIR, name, f"{name}.json")
            meta = {}
            if os.path.exists(meta_path):
                with open(meta_path, encoding="utf-8") as f:
                    meta = json.load(f)
            _models[name] = (s, meta)
        except Exception as exc:                      # a broken file: the caller falls back
            print(f"[characters] could not load {name}: {exc}")
            _models[name] = None
    return _models[name]


class ModelCharacter(Character):
    """A real, textured character model (same interface as Character: update / play / joints / render
    / point). `keys` = (key, None): one textured skinned mesh, registered in models.SKINNED as rows of
    19 floats [pos nrm tint(1) joints weights uv]; `texture` = its image file."""

    def __init__(self, name, height=1.8):
        s, meta = _load_model(name)
        self.model, self.meta, self.name = s, meta, name
        self.outfit = name
        key = f"model/{name}"
        if key not in models.SKINNED:
            data = np.concatenate([p for _, p in s.parts])
            if data.shape[1] < 16:
                data = np.concatenate([data, np.zeros((len(data), 2), np.float32)], 1)
            ones = np.ones((len(data), 3), np.float32)
            models.SKINNED[key] = np.ascontiguousarray(
                np.concatenate([data[:, 0:6], ones, data[:, 6:14], data[:, 14:16]], 1), np.float32)
        self.keys = (key, None)
        self.texture = next((t for t in s.textures if t), None)
        self.scale = height / max(float(meta.get("height", 1.8)), 0.5)
        self.clip, self.t = "idle", 0.0
        self.prev, self.prev_t, self.fade = None, 0.0, 0.0
        self.once = None
        self.rate = 1.0
        self.head = s.node_index(meta["head"]) if meta.get("head") else None
        self.hand_r = s.node_index(meta["hand_r"]) if meta.get("hand_r") else None
        self.hips = s.node_index(meta["hip"]) if meta.get("hip") else None
        sp = meta.get("speeds", {})
        self.walk_speed = sp.get("walk", WALK_SPEED) if sp.get("walk", 0) > 0.3 else WALK_SPEED
        self.run_speed = sp.get("run", RUN_SPEED) if sp.get("run", 0) > 0.3 else RUN_SPEED
        self.crouch_speed = sp.get("crouch", 1.0) if sp.get("crouch", 0) > 0.3 else 1.0
        self._cache = None

    @staticmethod
    def available(name="omar"):
        return model_available(name) and _load_model(name) is not None

    def _clip_name(self, clip):
        for c in MODEL_CLIP_FALLBACK.get(clip, (clip, "idle")):
            if c in self.model.clips:
                return c
        return next(iter(self.model.clips), None)

    def update(self, dt, speed=0.0, crouch=False, clip=None):
        if clip is None and self.once is None:
            if crouch:
                clip = "crouch" if speed > 0.2 else "crouch_idle"
            elif speed > 3.0:
                clip = "run"
            elif speed > 0.15:
                clip = "walk"
            else:
                clip = "idle"
        if clip is not None and self.once is None:
            self.play(clip)
        if self.clip == "walk":
            self.rate = max(0.5, min(1.6, speed / self.walk_speed))
        elif self.clip == "run":
            self.rate = max(0.6, min(1.4, speed / self.run_speed))
        elif self.clip == "crouch":
            self.rate = max(0.6, min(1.5, speed / self.crouch_speed))
        else:
            self.rate = 1.0
        self.t += dt * self.rate
        self.prev_t += dt
        self.fade = max(0.0, self.fade - dt)
        if self.once is not None:
            c = self.model.clips.get(self._clip_name(self.once))
            if c is None or self.t >= c.duration:
                self.once = None
                self.t = c.duration if c else 0.0
        self._cache = None

    def _pose(self):
        s = self.model
        loop = self.once is None and self.clip not in ("death",)
        pose = s.local_pose(self._clip_name(self.clip), self.t, loop=loop)
        if self.prev is not None and self.fade > 0.0:
            old = s.local_pose(self._clip_name(self.prev), self.prev_t)
            pose = s.blend(old, pose, 1.0 - self.fade / self.FADE)
        return pose

    def _joints(self, head_turn=0.0, head_tilt=0.0):
        s = self.model
        over = None
        if self.head is not None and (head_turn or head_tilt):
            c, sn = math.cos(head_tilt), math.sin(head_tilt)
            tilt = np.array([[1, 0, 0], [0, c, -sn], [0, sn, c]], np.float32)
            over = {self.head: rot_y(head_turn)[:3, :3].astype(np.float32) @ tilt}
        glob = s.globals(self._pose(), over)
        return glob, s.joint_matrices(glob)

    def render(self, x, foot_y, z, yaw, head_turn=0.0, head_tilt=0.0, lean=0.0):
        return []                                    # no extra boxes: the model is the whole person

    def point(self, node_name, x, foot_y, z, yaw, head_turn=0.0, head_tilt=0.0):
        alias = {"DEF-hand.R": self.meta.get("hand_r"), "DEF-head": self.meta.get("head")}
        i = self.model.node_index(alias.get(node_name) or node_name)
        glob, _ = self.joints(head_turn, head_tilt)
        root = translate(x, foot_y, z) @ rot_y(yaw) @ scale_matrix(self.scale, self.scale, self.scale)
        return (root @ glob[i])[:3, 3]


class Person(ModelCharacter):
    """A real character model drawn by the house renderer (Episode 1): render() gives its objects."""

    def __init__(self, name, height=1.8):
        super().__init__(name, height)
        from . import textures
        self.material = "person_" + name
        if textures.model_material(self.material) is None:
            textures.register_model_material(self.material, self.texture, spec=0.06, shine=14.0)
            textures.MODEL_MATERIALS[self.material]["smooth"] = True

    def render(self, x, foot_y, z, yaw, head_turn=0.0, head_tilt=0.0, lean=0.0):
        s = self.scale
        root = translate(x, foot_y, z) @ rot_y(yaw) @ scale_matrix(s, s, s)
        if lean:
            c, sn = math.cos(lean), math.sin(lean)
            root = root @ np.array([[1, 0, 0, 0], [0, c, -sn, 0], [0, sn, c, 0], [0, 0, 0, 1]], np.float32)
        _, J = self.joints(head_turn, head_tilt)
        return [{"skin": self.keys[0], "joints": J, "model": root.astype(np.float32), "material": self.material,
                 "tint": (1, 1, 1), "scale": (1.0, 1.0, 1.0), "emissive": False, "dynamic": True}]


def person(name, height, outfit):
    """The real model `name` when its file is there, else the painted mannequin `outfit`, else None."""
    if ModelCharacter.available(name):
        return Person(name, height)
    return Character(outfit, height=height) if available() else None
