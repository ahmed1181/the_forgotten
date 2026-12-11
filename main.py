"""THE FORGOTTEN - entry point.  Run with:  py main.py   (or: python main.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# PyOpenGL checks for errors after every call, which is slow. Turn that off
# unless debugging:  set FORGOTTEN_DEBUG=1   (Windows)  /  export FORGOTTEN_DEBUG=1
if os.environ.get("FORGOTTEN_DEBUG") != "1":
    import OpenGL
    OpenGL.ERROR_CHECKING = False
    OpenGL.ERROR_LOGGING = False


def main():
    from game.game import Game
    game = Game()
    if "--demo" in sys.argv[1:]:                          # the hands-free tour, made to be filmed
        game.start_demo()
    game.run()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("\nTHE FORGOTTEN crashed. If this is an OpenGL/driver error, update your "
              "graphics driver (OpenGL 3.3 is required).\n"
              "For detailed GL errors run with FORGOTTEN_DEBUG=1.\n")
        raise
