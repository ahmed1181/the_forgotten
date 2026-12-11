"""Listening (Episode 1, hold V): press your ear to a wall, a door, a vent or the floor and listen.

The screen dims, the house goes quiet, and after a moment an indicator shows where the loudest sound
is coming from and how close it is - or that there is nothing at all, which is scary too.
Pure logic: the episode passes in the sound sources each frame.

A source: SimpleNamespace(kind, x, y, z, level, loud, label)
    kind   "steps" | "creak" | "breath" | "scrape" | "air" | "taps" | "purr" | "drip" | "house"
    level  floor (-1..2), loud 0..1 (how loud it is at the source), label: the caption text
"""
import math

from . import config as C

SETTLE = 0.7                 # seconds of listening before you can make anything out
CUE_EVERY = 1.5              # seconds between the faint sound cues


class Listener:
    def __init__(self):
        self.reset()

    def reset(self):
        self.active = False
        self.t = 0.0
        self.result = None           # what you hear (dict) once settled, else None
        self.cue_t = 0.0
        self.heard = []              # labels heard this night (clues: the tapping in the attic wall)

    def update(self, dt, holding, px, py, pz, fx, fz, level, near_wall, sources):
        """Returns the result dict (or None). A result: kind, label, angle (radians, 0 = straight
        ahead, + = to your right), vertical ("above" / "below" / ""), close 0..1, src (the source).
        kind None = silence."""
        if not holding:
            self.active, self.t, self.result = False, 0.0, None
            return None
        self.active = True
        self.t += dt
        if self.t < SETTLE:
            return None
        reach = C.LISTEN_RANGE if near_wall else C.LISTEN_RANGE_OPEN
        best, best_score = None, 0.0
        for s in sources:
            d = math.hypot(s.x - px, s.z - pz) + 4.0 * abs(s.level - level)
            if d > reach * max(0.2, s.loud):
                continue
            score = s.loud * (1.0 - d / (reach * max(0.2, s.loud)))
            if score > best_score:
                best, best_score = (s, d), score
        if best is None:
            self.result = {"kind": None, "label": "nothing", "angle": 0.0, "vertical": "", "close": 0.0,
                           "src": None}
            return self.result
        s, d = best
        ang = math.atan2(s.x - px, s.z - pz)                  # world heading to the sound
        face = math.atan2(fx, fz)
        rel = (ang - face + math.pi) % (2 * math.pi) - math.pi
        rel = -rel                                            # + = to your right (yaw grows clockwise)
        vertical = "above" if s.level > level else ("below" if s.level < level else "")
        close = max(0.0, min(1.0, 1.0 - d / reach))
        self.result = {"kind": s.kind, "label": s.label, "angle": rel, "vertical": vertical, "close": close,
                       "src": s}
        if s.label not in self.heard:
            self.heard.append(s.label)
        return self.result

    def want_cue(self, dt):
        """True when it is time to play the faint sound of what you hear."""
        if self.result is None or self.result["kind"] is None:
            return False
        self.cue_t -= dt
        if self.cue_t <= 0.0:
            self.cue_t = CUE_EVERY
            return True
        return False


def direction_word(result):
    """'above you', 'behind you, to the left', 'ahead' ... for the caption."""
    if result is None or result["kind"] is None:
        return ""
    a = result["angle"]
    if result["vertical"] == "above" and result["close"] > 0.55:
        return "right above you"
    parts = []
    if result["vertical"]:
        parts.append(result["vertical"])
    if abs(a) < 0.5:
        parts.append("ahead")
    elif abs(a) > 2.5:
        parts.append("behind you")
    else:
        parts.append("to the right" if a > 0 else "to the left")
    return ", ".join(parts)


def distance_word(close):
    return "very close" if close > 0.7 else ("close" if close > 0.4 else "far off")
