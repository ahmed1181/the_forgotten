"""Visual-novel style dialogue: a text box, no voices, press to advance one sentence at a time.

Text types out letter by letter; pressing once shows the whole sentence, pressing again goes to
the next one. Pure Python (no OpenGL) - the HUD draws `speaker` and `visible`.
"""


class Dialogue:
    CPS = 42.0                       # letters per second while typing

    def __init__(self, on_blip=None):
        self.on_blip = on_blip       # called now and then while letters appear (a soft click)
        self.reset()

    def reset(self):
        self.lines = []
        self.index = 0
        self.shown = 0.0
        self.on_done = None
        self.scene = None
        self.age = 0.0               # seconds the current sentence has been on screen
        self.history = []            # scenes played this run (tests + "only once" checks)
        self._blip_at = 0

    @property
    def active(self):
        return self.index < len(self.lines)

    @property
    def speaker(self):
        return self.lines[self.index][0] if self.active else ""

    @property
    def text(self):
        return self.lines[self.index][1] if self.active else ""

    @property
    def visible(self):
        return self.text[:int(self.shown)]

    @property
    def typing(self):
        return self.active and int(self.shown) < len(self.text)

    def start(self, lines, on_done=None, scene=None):
        """Show `lines` = [(speaker, sentence), ...]. `on_done` runs after the last one."""
        self.lines = [(s, t) for s, t in lines]
        self.index, self.shown, self.age = 0, 0.0, 0.0
        self.on_done, self.scene = on_done, scene
        self._blip_at = 0
        if scene:
            self.history.append(scene)
        if not self.lines:
            self._finish()

    def update(self, dt):
        if not self.active:
            return
        self.age += dt
        if self.typing:
            self.shown = min(len(self.text), self.shown + dt * self.CPS)
            if self.on_blip and int(self.shown) >= self._blip_at:
                self._blip_at = int(self.shown) + 3
                self.on_blip()

    def advance(self):
        """The player pressed the 'next' key."""
        if not self.active or self.age < 0.12:          # ignore the key press that opened the box
            return
        if self.typing:
            self.shown = float(len(self.text))
            return
        self.index += 1
        self.shown, self.age, self._blip_at = 0.0, 0.0, 0
        if not self.active:
            self._finish()

    def skip_all(self):
        if self.active:
            self.index = len(self.lines)
            self._finish()

    def _finish(self):
        cb, self.on_done = self.on_done, None
        self.lines, self.index = [], 0
        if cb:
            cb()
