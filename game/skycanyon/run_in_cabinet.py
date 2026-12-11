"""Runs SKY CANYON as the arcade cabinet in Episode 1's gas station.

The game itself (main.py and the rest of this folder) is the user's own and unchanged: tilt the MPU6050
controller (or use the keyboard) to fly. It needs an old-style OpenGL window, so it runs as its own
process, in a window laid exactly over the horror game's. ESC comes back.

    py run_in_cabinet.py X Y WIDTH HEIGHT [--port COM5]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main(argv):
    x, y, w, h = (int(v) for v in argv[:4])
    sys.argv = ["main.py"] + argv[4:]
    os.environ["SDL_VIDEO_WINDOW_POS"] = f"{x},{y}"
    import config as C
    C.WINDOW_WIDTH, C.WINDOW_HEIGHT, C.FULLSCREEN = w, h, False
    if os.name == "nt":                                   # real pixels, like the game's own window
        import ctypes
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except OSError:
            pass
    import pygame
    real = pygame.display.set_mode

    def borderless(size, flags=0, **kw):
        return real(size, flags | pygame.NOFRAME, **kw)
    pygame.display.set_mode = borderless
    import main as sky
    return sky.main()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
