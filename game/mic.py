"""Optional microphone input for the noise bar (menu > Settings > USE MY MICROPHONE, off by default).

PRIVACY: the sound is never saved, recorded, uploaded or shown. Each short block of samples is turned
into ONE loudness number (RMS) inside the audio callback and the block is thrown away immediately.
Only that number (smoothed) reaches the game.

Needs the optional `sounddevice` package (requirements-mic.txt). If it, or a microphone, is missing,
`Mic.start()` returns False and `Mic.error` says why; the game keeps the in-game noise only.

Calibration: "stay quiet" for a few seconds (the room's floor), then "say something" (your loud
level). The bar then maps floor..loud to 0..1, times the sensitivity setting.
"""
import math
import threading
import time

QUIET_TIME = 3.0
LOUD_TIME = 3.0


class Mic:
    def __init__(self, sensitivity=1.0, floor=0.004, loud=0.08):
        self.sensitivity = float(sensitivity)
        self.floor = float(floor)
        self.loud = float(loud)
        self.muted = False
        self.error = None
        self.running = False
        self._stream = None
        self._rms = 0.0                       # newest block's loudness (written by the audio thread)
        self._lock = threading.Lock()
        self.smoothed = 0.0
        self.injected = None                  # tests (and the calibration preview) can feed values
        self.calib = None                     # (phase, seconds left, samples) while calibrating

    # ------------------------------------------------------------------ device
    def start(self):
        """Open the default input device. Returns True on success (never raises)."""
        if self.running:
            return True
        try:
            import sounddevice as sd                       # optional dependency
        except Exception:
            self.error = "the 'sounddevice' package is not installed (py -m pip install -r requirements-mic.txt)"
            return False
        try:
            import numpy as np

            def callback(indata, frames, t, status):      # runs on the audio thread
                rms = math.sqrt(float(np.mean(np.square(indata[:, 0], dtype=np.float64)))) if frames else 0.0
                with self._lock:
                    self._rms = rms                       # one number; `indata` is dropped right here

            self._stream = sd.InputStream(channels=1, samplerate=16000, blocksize=800, callback=callback)
            self._stream.start()
            self.running = True
            self.error = None
            return True
        except Exception as exc:                          # no microphone, permission denied, ...
            self.error = f"no microphone available ({exc}). On Windows, allow microphone access for the app."
            self._stream = None
            return False

    def stop(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
        self._stream = None
        self.running = False
        with self._lock:
            self._rms = 0.0

    # ------------------------------------------------------------------ level
    def raw(self):
        if self.injected is not None:
            return float(self.injected)
        with self._lock:
            return self._rms

    def level(self, dt=1 / 60):
        """0..1 loudness for the noise bar (0 when muted or not running)."""
        if self.muted or (not self.running and self.injected is None):
            self.smoothed = 0.0
            return 0.0
        rms = self.raw()
        span = max(1e-5, self.loud - self.floor)
        x = max(0.0, min(1.0, (rms - self.floor) / span * self.sensitivity))
        k = min(1.0, dt * (14.0 if x > self.smoothed else 3.0))   # rise fast, fall slowly
        self.smoothed += (x - self.smoothed) * k
        return self.smoothed

    # ------------------------------------------------------------------ calibration
    def begin_calibration(self):
        self.calib = ["quiet", QUIET_TIME, []]

    def update_calibration(self, dt):
        """Call every frame while calibrating. Returns None, "loud" (switch prompts) or "done"."""
        if self.calib is None:
            return None
        phase, left, samples = self.calib
        samples.append(self.raw())
        left -= dt
        if left > 0:
            self.calib[1] = left
            return None
        if phase == "quiet":
            self.floor = sorted(samples)[len(samples) // 2] * 1.4 + 1e-4 if samples else self.floor
            self.calib = ["loud", LOUD_TIME, []]
            return "loud"
        loud = sorted(samples)[int(len(samples) * 0.9)] if samples else self.loud
        self.loud = max(self.floor * 3.0, loud)
        self.calib = None
        return "done"

    def settings(self):
        return {"mic_floor": round(self.floor, 6), "mic_loud": round(self.loud, 6)}


def demo():                                                # py -m game.mic : prints your level
    m = Mic()
    if not m.start():
        print("microphone unavailable:", m.error)
        return
    try:
        for _ in range(100):
            time.sleep(0.05)
            print("#" * int(m.level(0.05) * 60))
    finally:
        m.stop()


if __name__ == "__main__":
    demo()
