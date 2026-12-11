"""Interaction highlight: what glows, how much, and when (the renderer draws it, see render._highlight).

- Focus: the thing under the crosshair (within reach) fades in over FADE_IN, then breathes slowly
  (BREATHE seconds a cycle, BREATHE_DEPTH of its strength); it fades out over FADE_OUT when you look away.
- Hint pulse (Q): every objective item within PULSE_RANGE glows for PULSE_TIME, a little brighter
  (PULSE_BOOST), also through foliage and darkness (XRAY of it where something is in front); then a
  PULSE_COOLDOWN wait. Collected items are gone, so they stop glowing.
- Setting "highlight": off (nothing glows; prompts stay), subtle (default) or strong (LEVELS).

All tuning numbers are here. The look (a cool-white rim light tinted by the scene's own light, added on
top of the object's texture) is glsl.GLOW_FRAG.
"""
import math

LEVELS = {"off": 0.0, "subtle": 1.0, "strong": 1.8}      # setting -> intensity multiplier
DEFAULT = "subtle"
INTENSITY = 1.0            # overall glow strength (linear light added at the rim; see GLOW_FRAG)
FADE_IN = 0.3              # seconds to full glow when you look at something
FADE_OUT = 0.25            # seconds to nothing when you look away
BREATHE = 2.0              # seconds per breathing cycle
BREATHE_DEPTH = 0.3        # how far the breathing dips (0 = steady, 1 = to nothing)
PULSE_TIME = 3.0           # Q: seconds objective items glow
PULSE_RAMP = 0.4           # Q: fade in / out at the ends of the pulse
PULSE_RANGE = 15.0         # Q: metres
PULSE_BOOST = 1.35         # Q: a little brighter than the focus glow
PULSE_COOLDOWN = 20.0      # Q: seconds before it can be used again (counted from the press)
XRAY = 0.6                 # Q: share of the glow shown where foliage / darkness / walls are in front
PULSE_LIFT = 0.45          # Q: an even soft glow over the whole item (small things are only a few pixels)
RIM_POWER = 2.2            # how tightly the glow hugs the silhouette (higher = thinner rim)
FACE_LIFT = 0.10           # a faint even lift across the whole surface (0 = rim only)
BRIGHTNESS = 0.06          # linear light added at full strength (the scene at night is ~0.01-0.1)


class Highlight:
    def __init__(self):
        self.levels = {}           # interaction id -> current focus glow 0..1 (fading in or out)
        self.focus = None
        self.t = 0.0
        self.pulse_t = 0.0         # seconds left of the current pulse
        self.cooldown = 0.0        # seconds until Q works again

    @staticmethod
    def scale(settings):
        return LEVELS.get(str(settings.get("highlight", DEFAULT)), LEVELS[DEFAULT])

    def pulse(self):
        """Q pressed: start a pulse unless it is cooling down. Returns True if it started."""
        if self.cooldown > 0.0:
            return False
        self.pulse_t = PULSE_TIME
        self.cooldown = PULSE_COOLDOWN
        return True

    def update(self, dt, focus_id):
        self.t += dt
        self.focus = focus_id
        self.pulse_t = max(0.0, self.pulse_t - dt)
        self.cooldown = max(0.0, self.cooldown - dt)
        if focus_id is not None and focus_id not in self.levels:
            self.levels[focus_id] = 0.0
        for k in list(self.levels):
            if k == focus_id:
                self.levels[k] = min(1.0, self.levels[k] + dt / FADE_IN)
            else:
                self.levels[k] -= dt / FADE_OUT
                if self.levels[k] <= 0.0:
                    del self.levels[k]

    def breath(self):
        """0..1 breathing factor (starts at the top, so the fade-in reaches full strength)."""
        return 1.0 - BREATHE_DEPTH * 0.5 * (1.0 - math.cos(2.0 * math.pi * self.t / BREATHE))

    def pulse_level(self):
        if self.pulse_t <= 0.0:
            return 0.0
        k = min(1.0, self.pulse_t / PULSE_RAMP, (PULSE_TIME - self.pulse_t) / PULSE_RAMP + 0.0001)
        return max(0.0, min(1.0, k))

    def strengths(self, items, eye, settings):
        """{id: (strength, xray)} for this frame. items: {id: (x, y, z, objective?)} for what exists now."""
        s = self.scale(settings) * INTENSITY
        if s <= 0.0:
            return {}
        out = {}
        b = self.breath()
        for k, lvl in self.levels.items():
            if k in items and lvl > 0.0:
                out[k] = (s * lvl * b, False)
        p = self.pulse_level()
        if p > 0.0:
            for k, (x, y, z, objective) in items.items():
                if not objective:
                    continue
                if math.dist((x, y, z), eye) > PULSE_RANGE:
                    continue
                v = s * PULSE_BOOST * p
                old = out.get(k, (0.0, False))[0]
                out[k] = (max(old, v), True)
        return out

    def cooldown_fraction(self):
        """0 = ready, 1 = just used (for the HUD's little ring)."""
        return self.cooldown / PULSE_COOLDOWN
