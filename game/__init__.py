"""THE FORGOTTEN - first-person horror games (Python + OpenGL 3.3)."""
import os

# PyOpenGL checks for a GL error after every single call; with ~4000 calls a frame that alone cost
# more than the GPU work. Must be set before OpenGL.GL is first imported.
# FORGOTTEN_GL_DEBUG=1 turns the checks back on while developing.
if os.environ.get("FORGOTTEN_GL_DEBUG") != "1":
    try:
        import OpenGL
        OpenGL.ERROR_CHECKING = False
    except Exception:                    # no PyOpenGL / the test fakes: nothing to switch off
        pass
