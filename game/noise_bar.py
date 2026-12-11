"""The noise bar (Episode 1): how much sound you make while you hide - and, when he is close, while
you move around. Pure Python so it can be unit-tested.

Every frame the game feeds it what you are doing (turning your head, breathing hard after a run,
holding your breath, a gasp, the cat, creaky furniture, the microphone if you switched it on).
The bar rises toward the loudest steady source and jumps on sudden noises, then drains slowly.

Above the "he can hear you" line a hearing check runs; stay above it for HOLD seconds (difficulty)
and `update()` returns "heard": the game sends him to look at your hiding place.

    bar = NoiseBar("normal")
    bar.impulse(0.4)                       # something rattled
    ev = bar.update(dt, steady={"look": 0.2, "breath": 0.1})
"""
from . import config as C


class NoiseBar:
    DRAIN = 0.55                 # per second, when nothing keeps it up
    RISE = 3.5                   # how fast it climbs toward a steady source (per second)

    def __init__(self, difficulty="normal"):
        self.set_difficulty(difficulty)
        self.reset()

    def set_difficulty(self, difficulty):
        d = C.EP1_DIFFICULTY.get(difficulty) or C.EP1_DIFFICULTY["normal"]
        self.difficulty = difficulty if difficulty in C.EP1_DIFFICULTY else "normal"
        self.threshold = d["noise_threshold"]           # the "he can hear you" line (0..1)
        self.hold = d["noise_hold"]                     # seconds above the line before he comes
        self.gain = d["noise_gain"]                     # everything you do is this loud

    def reset(self):
        self.level = 0.0
        self.over = 0.0                  # seconds spent above the line (the hearing check)
        self.warnings = 0                # how many times he heard you (for the stats screen)
        self.peak = 0.0
        self.sources = {}                # last frame's steady sources (for the HUD's little labels)
        self.cooldown = 0.0              # after a "heard", a moment before it can trigger again

    @property
    def checking(self):
        """0..1: how far the hearing check has got (drawn as the marker filling up)."""
        return min(1.0, self.over / max(self.hold, 0.01))

    @property
    def danger(self):
        return self.level >= self.threshold

    def impulse(self, amount):
        """A sudden noise (a rattle, a gasp, a door): the bar jumps."""
        self.level = min(1.0, self.level + max(0.0, amount) * self.gain)
        self.peak = max(self.peak, self.level)

    def update(self, dt, steady=None):
        """steady: {name: 0..1} sources that keep the bar up this frame. Returns "heard" or None."""
        self.sources = dict(steady or {})
        target = max([0.0] + [v * self.gain for v in self.sources.values()])
        target = min(1.0, target)
        if target > self.level:
            self.level = min(target, self.level + self.RISE * dt)
        else:
            self.level = max(target, self.level - self.DRAIN * dt)
        self.peak = max(self.peak, self.level)
        self.cooldown = max(0.0, self.cooldown - dt)
        if self.level >= self.threshold and self.cooldown <= 0.0:
            self.over += dt
            if self.over >= self.hold:
                self.over = 0.0
                self.warnings += 1
                self.cooldown = 4.0
                return "heard"
        else:
            self.over = max(0.0, self.over - dt * 1.5)
        return None


def look_noise(deg_per_s):
    """Turning your head fast inside a wardrobe rustles the clothes: 0 below ~60 deg/s."""
    return max(0.0, min(1.0, (deg_per_s - 60.0) / 260.0))
