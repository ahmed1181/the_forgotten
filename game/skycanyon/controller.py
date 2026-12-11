"""Motion controller (Arduino + MPU6050 over USB serial) with keyboard fallback.

Protocol (115200 baud, ~50 lines/s):  "pitch,roll,button\\n"  e.g. "-11.3,2.4,0"
  pitch  degrees, + = nose up
  roll   degrees, + = bank right
  button 1 = pressed
Lines starting with '#' are status messages (#READY, #CALIBRATING, #ERROR ...).
Sending b"c" makes the board recalibrate.

Serial is read in a background daemon thread; the game loop calls update()
once per frame and reads the smoothed .roll / .pitch values.
"""
import math
import threading
import time

import pygame
import serial
from serial.tools import list_ports

import config as C


def find_port():
    """Return the device name of the first port that looks like an Arduino, or None."""
    for p in list_ports.comports():
        text = " ".join(str(s) for s in (p.description, p.manufacturer, p.product, p.hwid) if s).lower()
        if (p.vid is not None and p.vid in C.PORT_VIDS) or any(k in text for k in C.PORT_KEYWORDS):
            return p.device
    return None


def _shape(value, invert=False):
    """Clamp, dead zone (rescaled so there is no jump), sensitivity, response curve."""
    if invert:
        value = -value
    m = C.MAX_ANGLE_DEG
    value = max(-m, min(m, value))
    a = abs(value)
    if a < C.DEAD_ZONE_DEG:
        return 0.0
    n = (a - C.DEAD_ZONE_DEG) / (m - C.DEAD_ZONE_DEG) * C.SENSITIVITY   # 0..1 (more with sensitivity > 1)
    n = min(1.0, n) ** C.RESPONSE_EXPONENT          # small tilts stay small, big tilts ramp up fast
    return math.copysign(n * m, value)


def map_axes(raw_pitch, raw_roll):
    """Apply SWAP_AXES. Returns (pitch, roll); inverts, dead zone and curve come after in _shape()."""
    if C.SWAP_AXES:
        raw_pitch, raw_roll = raw_roll, raw_pitch
    return raw_pitch, raw_roll


def _approach(value, target, step):
    if value < target:
        return min(target, value + step)
    return max(target, value - step)


class Controller:
    def __init__(self, port=None):
        self.port_override = port
        self._lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._serial = None
        self._port_name = None
        self._raw_pitch = 0.0
        self._raw_roll = 0.0
        self._button = False
        self._button_raw_last = None
        self._last_data = 0.0
        self._status_msg = ""
        self._status_time = 0.0
        self._running = True
        self._warned_no_port = False

        # outputs, read by the game every frame (main thread only)
        self.roll = 0.0
        self.pitch = 0.0
        self.kb_roll = 0.0
        self.kb_pitch = 0.0
        self.raw_roll = 0.0       # last values exactly as received (for the debug display)
        self.raw_pitch = 0.0

        self._thread = threading.Thread(target=self._run, name="controller-serial", daemon=True)
        self._thread.start()

    # ------------------------------------------------------------ thread ---
    def _run(self):
        buf = b""
        last_check = time.monotonic()
        while self._running:
            if self._serial is None:
                buf = b""
                if not self._try_connect():
                    time.sleep(C.RECONNECT_INTERVAL_SEC)
                continue
            try:
                data = self._serial.read(self._serial.in_waiting or 1)   # waits up to the timeout
            except (serial.SerialException, OSError, TypeError, AttributeError) as e:
                if not self._running:          # close() was called
                    break
                self._disconnect(f"read failed ({e})")
                continue
            if data:
                buf += data
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    self._handle_line(line)
                if len(buf) > 1024:          # garbage without newlines
                    buf = b""
            # some drivers don't raise when unplugged: check the port still exists
            now = time.monotonic()
            if now - last_check > 2.0:
                last_check = now
                with self._lock:
                    silent = now - self._last_data > 2.0
                if silent and self._port_name not in [p.device for p in list_ports.comports()]:
                    self._disconnect("device removed")

    def _try_connect(self):
        port = self.port_override or find_port()
        if not port:
            if not self._warned_no_port:
                print("[controller] no controller found - keyboard mode (still looking...)")
                self._warned_no_port = True
            return False
        try:
            ser = serial.Serial(port, C.SERIAL_BAUD, timeout=0.1, write_timeout=0.5)
        except (serial.SerialException, OSError, ValueError) as e:
            if not self._warned_no_port:
                print(f"[controller] could not open {port}: {e} - keyboard mode (still trying...)")
                self._warned_no_port = True
            return False
        with self._lock:
            self._serial = ser
            self._port_name = port
            self._last_data = 0.0
        self._warned_no_port = False
        print(f"[controller] connected on {port}")
        return True

    def _disconnect(self, reason):
        print(f"[controller] disconnected from {self._port_name}: {reason} - keyboard mode")
        with self._lock:
            ser, self._serial = self._serial, None
            self._button = False
        try:
            if ser:
                ser.close()
        except Exception:
            pass

    def _handle_line(self, raw):
        text = raw.decode("ascii", errors="ignore").strip()
        if not text:
            return
        if text.startswith("#"):
            print(f"[controller] {text}")
            with self._lock:
                self._status_msg = text
                self._status_time = time.monotonic()
            return
        parts = text.split(",")
        if len(parts) != 3:
            return
        try:
            pitch = float(parts[0])
            roll = float(parts[1])
            button_raw = parts[2].strip()
            button = float(button_raw) != 0          # any non-zero value counts as 1
        except ValueError:
            return
        if not (math.isfinite(pitch) and math.isfinite(roll)):
            return
        if button_raw != self._button_raw_last:
            print(f"[controller] button field: {self._button_raw_last!r} -> {button_raw!r}")
            self._button_raw_last = button_raw
        with self._lock:
            self._raw_pitch = pitch
            self._raw_roll = roll
            self._button = button
            self._last_data = time.monotonic()

    # ------------------------------------------------------- main thread ---
    def update(self, dt, keys):
        """Call once per frame with pygame.key.get_pressed()."""
        # keyboard: simulated angles that ramp up while held and return to 0
        right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        left = keys[pygame.K_LEFT] or keys[pygame.K_a]
        up = keys[pygame.K_UP] or keys[pygame.K_w]
        down = keys[pygame.K_DOWN] or keys[pygame.K_s]
        m = C.MAX_ANGLE_DEG
        roll_t = m * (right - left)
        pitch_t = m * (up - down)
        self.kb_roll = _approach(self.kb_roll, roll_t, (C.KEY_RAMP_DEG_PER_SEC if roll_t else C.KEY_RETURN_DEG_PER_SEC) * dt)
        self.kb_pitch = _approach(self.kb_pitch, pitch_t, (C.KEY_RAMP_DEG_PER_SEC if pitch_t else C.KEY_RETURN_DEG_PER_SEC) * dt)

        target_roll = target_pitch = 0.0
        with self._lock:
            self.raw_pitch, self.raw_roll = self._raw_pitch, self._raw_roll
        if self.has_data:
            p, r = map_axes(self.raw_pitch, self.raw_roll)
            target_roll = _shape(r, C.INVERT_ROLL)
            target_pitch = _shape(p, C.INVERT_PITCH)
        # keyboard overrides the controller while a key is in use
        if abs(self.kb_roll) > 0.01 or abs(self.kb_pitch) > 0.01:
            target_roll, target_pitch = self.kb_roll, self.kb_pitch

        # low-pass filter, frame-rate independent version of value += (t - value) * SMOOTHING
        k = 1.0 - (1.0 - C.SMOOTHING) ** (dt * 60.0)
        self.roll += (target_roll - self.roll) * k
        self.pitch += (target_pitch - self.pitch) * k

    def recalibrate(self):
        """Ask the board to recalibrate. Returns False if no controller is connected."""
        with self._write_lock:
            ser = self._serial
            if ser is None:
                return False
            try:
                ser.write(b"c")
                return True
            except (serial.SerialException, OSError) as e:
                print(f"[controller] could not send calibrate: {e}")
                return False

    @property
    def connected(self):
        return self._serial is not None

    @property
    def has_data(self):
        with self._lock:
            return self._serial is not None and time.monotonic() - self._last_data < C.CONTROLLER_STALE_SEC

    @property
    def button(self):
        with self._lock:
            fresh = self._serial is not None and time.monotonic() - self._last_data < C.CONTROLLER_STALE_SEC
            return fresh and (self._button != C.BUTTON_ACTIVE_LOW)

    @property
    def button_raw(self):
        """The button field exactly as last received ('' if none yet)."""
        return self._button_raw_last or ""

    def status_text(self):
        if self.connected:
            if self.has_data:
                return f"Controller: connected on {self._port_name}"
            return f"Controller: {self._port_name} open, waiting for data - keyboard mode"
        return "Keyboard mode"

    def recent_message(self, max_age=4.0):
        with self._lock:
            if self._status_msg and time.monotonic() - self._status_time < max_age:
                return self._status_msg
        return ""

    def close(self):
        self._running = False
        with self._lock:
            ser, self._serial = self._serial, None
        try:
            if ser:
                ser.close()
        except Exception:
            pass
