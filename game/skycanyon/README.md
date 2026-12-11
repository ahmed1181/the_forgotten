# Sky Canyon

A low-poly 3D arcade flying game. Steer a small plane down a sunset city street
by tilting a motion controller (Arduino + MPU6050), or with the keyboard.
Fly through all 30 rings without losing your 3 lives.

## Install

Python 3.10 or newer.

```
pip install -r requirements.txt
```

## Run

```
python main.py                 # auto-detects the controller, keyboard always works
python main.py --port COM5     # use a specific serial port (Linux/macOS: /dev/ttyUSB0, /dev/cu.usbmodem...)
python main.py --autopilot     # demo: the plane flies itself through the rings
```

## Controls

| Action        | Controller                 | Keyboard              |
|---------------|----------------------------|-----------------------|
| Bank / move sideways | tilt left / right   | Left/Right or A/D     |
| Climb / dive  | tilt back / forward        | Up/Down or W/S        |
| Boost         | hold the button            | hold SPACE            |
| Restart (after game over / win) | press the button | SPACE           |
| Recalibrate controller | hold it level, press **C** for ~2 s | C          |
| Pause         |                            | P                     |
| Quit          |                            | ESC                   |

The keyboard takes over whenever a steering key is held, even with the controller connected.

## Connecting the controller

1. Plug the Arduino into USB. The game looks for a port whose name or USB ID
   matches Arduino, CH340, CP210x or FTDI. If it picks the wrong one, pass `--port`.
2. The board resets when the port opens. Hold it level while it prints `#CALIBRATING`.
3. The bottom-left corner shows `Controller: connected on COM3` and the live
   `ROLL` / `PITCH` angles. If you unplug it, the game switches to keyboard mode
   and reconnects automatically when you plug it back in.
4. If the controller drifts, hold it level and press **C**.
5. If tilting moves the plane the wrong way, press **F1** (swap axes), **F2** (invert roll)
   or **F3** (invert pitch) while flying until it feels right. The console prints the
   `SWAP_AXES / INVERT_ROLL / INVERT_PITCH` values to copy into `config.py`.
   The bottom-left corner shows the RAW values from the board and the processed OUT values.
6. If the button does nothing, watch the `BUTTON raw` line in the bottom-left corner while pressing it.
   If it shows `PRESSED` when you're not touching it, press **F4** (`BUTTON_ACTIVE_LOW`).
   If the raw value never changes, the board isn't sending the press: check the wiring and the sketch.

Controller protocol (115200 baud, about 50 lines/s): `pitch,roll,button\n`, e.g. `-11.3,2.4,0`.
Positive pitch means nose up, positive roll means bank right, and button `1` means pressed.
Lines starting with `#` are status messages; the game prints them to the console.
Sending the character `c` makes the board recalibrate.

## Gameplay

- The plane flies forward on its own and slowly speeds up.
- Each ring is worth 100 points times your combo. Consecutive rings raise the
  multiplier (x1, x2, x3 ... up to x10). Missing a ring resets it, and a
  replacement ring appears further down the street.
- Hitting a building or the road costs a life, followed by 2 seconds of invincibility.
  0 lives means game over.
- Collect all 30 rings to win.

## Tuning

All tunable numbers live in `config.py`: speeds, sensitivity, `DEAD_ZONE_DEG`,
`SMOOTHING`, `INVERT_PITCH`, ring count, lives, colours, fog and window size.
If tilting forward makes the plane climb, set `INVERT_PITCH = True`.

## Files

| File | Purpose |
|------|---------|
| `main.py` | window, game loop, states, camera, collisions |
| `controller.py` | serial reader thread, auto-detect, smoothing, keyboard fallback |
| `world.py` | endless street segments (display lists), sky gradient, fog |
| `plane.py` | plane model and movement |
| `rings.py` | rings, scoring, combo |
| `hud.py` | score panel, hearts, debug text, end screens |
| `config.py` | all settings |
