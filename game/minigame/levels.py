"""The 30 levels of LAST ROUND, as a data table.

Each level is a dict:
    n, theme ("range" | "junkyard" | "forest"), name,
    targets  [target specs, see targets.Target]
    spare    spare magazines at the start (7 rounds each, plus the one in the gun)
    timer    seconds, or None
    par      seconds for the full speed bonus
    wind     metres of drift per (10 m)^2 of flight, signed (+ = to the right); shown by a flag
    fog      extra fog density
    bonus    seconds into the level when the bonus star flies over (None = no bonus)

A target spec: dict(x, z, size, kind="target"|"decoy"|"boss", motion=None|dict(...), hits=1)
    motion: {"type": "slide", "amp": m, "speed": rad/s, "phase": rad}
            {"type": "popup", "up": s, "down": s, "phase": s}       (rises from behind cover)
            {"type": "spin", "speed": rad/s, "phase": rad}           (only the painted side scores)
Motions can be combined with "slide" + another key: {"type": "popup", ..., "slide": {...}}.
"""
from .. import config as C

THEMES = ("range", "junkyard", "forest")
THEME_NAMES = {"range": "THE RANGE", "junkyard": "THE JUNKYARD", "forest": "THE FOREST ROAD"}
COUNT = 30
CHECKPOINT_EVERY = 5                    # you may start again from levels 1, 6, 11, 16, 21, 26


def theme_of(n):
    return THEMES[min(2, (n - 1) // 10)]


def checkpoint_of(n):
    """The checkpoint level at or below level n."""
    return ((n - 1) // CHECKPOINT_EVERY) * CHECKPOINT_EVERY + 1


def checkpoints_up_to(n):
    return list(range(1, max(1, n) + 1, CHECKPOINT_EVERY))


# the classic row: five targets, the middle one the biggest
ROW_X = (-3.2, -1.6, 0.0, 1.6, 3.2)
ROW_SIZE = (0.8, 0.9, 1.1, 0.9, 0.8)


def _row(z, scale=1.0, spread=1.0, kinds=None, motions=None):
    out = []
    for i, (x, s) in enumerate(zip(ROW_X, ROW_SIZE)):
        spec = dict(x=x * spread, z=z, size=s * scale, kind="target", motion=None, hits=1)
        if kinds and kinds[i]:
            spec["kind"] = kinds[i]
        if motions and motions[i]:
            spec["motion"] = motions[i]
        out.append(spec)
    return out


def _slide(amp, speed, phase):
    return {"type": "slide", "amp": amp, "speed": speed, "phase": phase}


def _popup(up, down, phase, slide=None):
    m = {"type": "popup", "up": up, "down": down, "phase": phase}
    if slide:
        m["slide"] = slide
    return m


def _spin(speed, phase):
    return {"type": "spin", "speed": speed, "phase": phase}


def build(n):
    """The level table entry for level n (1..30)."""
    if not 1 <= n <= COUNT:
        raise ValueError(f"no level {n}")
    G = C.GALLERY
    lvl = dict(n=n, theme=theme_of(n), spare=G["spare_mags"], timer=None, wind=0.0, fog=0.0,
               bonus=None, targets=[])
    lvl["name"] = THEME_NAMES[lvl["theme"]]
    k = (n - 1) % 10                                  # 0..9 inside a theme
    if n <= 3:                                        # five fixed targets, getting further away
        lvl["targets"] = _row(-8.0 - 2.0 * k)
        lvl["par"] = 9.0
    elif n <= 6:                                      # sliding left and right
        sp = G["slide_speed"][0] + 0.15 * (n - 4)
        lvl["targets"] = _row(-11.0 - (n - 4), motions=[_slide(0.5 + 0.2 * (n - 4), sp, i * 1.3)
                                                         for i in range(5)])
        lvl["par"] = 12.0
        if n == 6:
            lvl["timer"] = 40.0
    elif n <= 10:                                     # pop-ups from behind cover, on the clock
        up = G["popup_up"][1] - 0.35 * (n - 7)
        lvl["targets"] = _row(-12.0, motions=[_popup(up, 1.6, i * 0.9 + (n % 2) * 0.4) for i in range(5)])
        if n >= 9:
            lvl["targets"] += [dict(x=x, z=-17.0, size=0.75, kind="target", hits=1,
                                    motion=_popup(up, 2.2, 1.7 + j)) for j, x in enumerate((-2.4, 2.4))]
        lvl["timer"] = 42.0 - 2.0 * (n - 7)
        lvl["par"] = 16.0
        lvl["bonus"] = 6.0 if n in (8, 10) else None
    elif n <= 15:                                     # the junkyard: smaller, two distances, faster
        sp = G["slide_speed"][1] + 0.12 * k
        near = _row(-11.0, scale=0.75, motions=[_slide(0.7, sp, i * 1.1) if i % 2 == 0 else None
                                                  for i in range(5)])
        far = [dict(x=x, z=-18.0 - k, size=0.65, kind="target", hits=1,
                    motion=_slide(1.4, sp * 1.2, j * 2.0) if n >= 13 else None)
               for j, x in enumerate((-2.2, 0.0, 2.2))]
        lvl["targets"] = near + far
        lvl["timer"] = 40.0 - 1.5 * k
        lvl["par"] = 17.0
        lvl["bonus"] = 9.0 if n in (12, 15) else None
    elif n <= 20:                                     # decoys and spinning targets
        decoys = [None] * 5
        decoys[(n * 2) % 5] = "decoy"
        if n >= 18:
            decoys[(n * 2 + 2) % 5] = "decoy"
        motions = [_spin(1.6 + 0.2 * (n - 16), i * 1.2) if i % 2 == 1 else _slide(0.6, 1.2, i)
                   for i in range(5)]
        lvl["targets"] = _row(-12.0, scale=0.72, kinds=decoys, motions=motions)
        lvl["targets"] += [dict(x=x, z=-19.0, size=0.6, kind="target", hits=1,
                                motion=_popup(2.0, 1.8, 1.0 + j, _slide(1.0, 1.5, j)))
                           for j, x in enumerate((-2.0, 2.0))]
        lvl["timer"] = 38.0 - 1.5 * (n - 16)
        lvl["par"] = 18.0
        lvl["bonus"] = 8.0 if n in (17, 20) else None
    elif n <= 25:                                     # the forest road: wind, fog, moving decoys
        sign = 1.0 if n % 2 else -1.0
        lvl["wind"] = sign * (0.12 + 0.05 * (n - 21))
        lvl["fog"] = 0.018 + 0.006 * (n - 21)
        decoys = [None] * 5
        decoys[(n + 1) % 5] = "decoy"
        motions = [_slide(0.9, 1.3 + 0.1 * (n - 21), i * 0.8) for i in range(5)]
        lvl["targets"] = _row(-13.0, scale=0.7, kinds=decoys, motions=motions)
        lvl["targets"] += [dict(x=x, z=-20.0, size=0.62, kind="target", hits=1,
                                motion=_popup(1.8, 2.0, 0.6 + j * 1.3)) for j, x in enumerate((-3.0, 0.0, 3.0))]
        lvl["timer"] = 40.0 - 1.5 * (n - 21)
        lvl["par"] = 20.0
        lvl["bonus"] = 10.0
    else:                                             # 26-30: everything at once
        sign = -1.0 if n % 2 else 1.0
        lvl["wind"] = sign * 0.18
        lvl["fog"] = 0.02
        decoys = [None] * 5
        decoys[n % 5] = "decoy"
        motions = [_popup(1.4, 1.6, i * 0.7, _slide(0.8, 1.6, i)) if i % 2 == 0 else _spin(2.2, i)
                   for i in range(5)]
        lvl["targets"] = _row(-13.0, scale=0.6, kinds=decoys, motions=motions)
        lvl["targets"] += [dict(x=x, z=-21.0, size=0.55, kind="target", hits=1,
                                motion=_slide(1.6, 1.8, j * 1.7)) for j, x in enumerate((-2.0, 2.0))]
        lvl["timer"] = 36.0 - 1.5 * (n - 26)
        lvl["par"] = 20.0
        lvl["bonus"] = 7.0
        if n == 30:                                   # the boss row: one big moving target, 5 hits
            lvl["targets"].append(dict(x=0.0, z=-24.0, size=1.9, kind="boss", hits=5,
                                       motion=_slide(3.2, 0.9, 0.0)))
            lvl["timer"] = 50.0
            lvl["par"] = 28.0
            lvl["name"] = "LAST ROUND"
    return lvl


LEVELS = [build(n) for n in range(1, COUNT + 1)]


def level(n):
    return LEVELS[n - 1]


def required(lvl):
    """How many targets must go down to clear the level (decoys never count)."""
    return sum(1 for t in lvl["targets"] if t["kind"] != "decoy")
