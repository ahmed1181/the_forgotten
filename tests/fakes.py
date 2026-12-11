"""Fake `glfw` and `OpenGL.GL` modules so the whole game loop can run headless.

Unknown names raise AttributeError, so a typo in the game's GL/GLFW calls is
caught here. The GL fake also checks uniform-array and buffer sizes.
"""
import sys
import types

import numpy as np

GL_FUNCS = """glGenVertexArrays glBindVertexArray glGenBuffers glBindBuffer glBufferData
glEnableVertexAttribArray glVertexAttribPointer glCreateShader glShaderSource glCompileShader
glGetShaderiv glGetShaderInfoLog glCreateProgram glAttachShader glLinkProgram glGetProgramiv
glGetProgramInfoLog glDeleteShader glUseProgram glGetUniformLocation glUniform1i glUniform1f
glUniform2f glUniform3f glUniform3fv glUniformMatrix4fv glUniformMatrix3fv glGenTextures
glBindTexture glTexImage2D glTexParameteri glTexParameterf glGenerateMipmap glActiveTexture
glPixelStorei glEnable glDisable glBlendFunc glDepthMask glClear glClearColor glViewport
glDrawArrays glGetFloatv glVertexAttrib3f glCullFace glFrontFace glColorMask glDepthFunc
glGenFramebuffers glBindFramebuffer glGenRenderbuffers glBindRenderbuffer glRenderbufferStorage
glFramebufferTexture2D glFramebufferRenderbuffer glCheckFramebufferStatus glDeleteFramebuffers
glDeleteRenderbuffers glDeleteTextures glBlitFramebuffer
glUniform4f glUniform4fv glBufferSubData glBindBufferBase glGetUniformBlockIndex glUniformBlockBinding
glDrawArraysInstanced glVertexAttribDivisor glTexImage3D glTexSubImage2D glReadPixels glDrawElements
glPolygonOffset glDrawBuffer glReadBuffer glVertexAttrib4f glGetString""".split()

GL_CONSTS = """GL_VERTEX_SHADER GL_FRAGMENT_SHADER GL_COMPILE_STATUS GL_LINK_STATUS GL_ARRAY_BUFFER
GL_STATIC_DRAW GL_STREAM_DRAW GL_FLOAT GL_FALSE GL_TRUE GL_TRIANGLES GL_TRIANGLE_STRIP
GL_TEXTURE_2D GL_TEXTURE0 GL_TEXTURE1 GL_R8 GL_RED GL_RGB8 GL_RGB GL_RGBA8 GL_RGBA
GL_UNSIGNED_BYTE GL_UNPACK_ALIGNMENT GL_TEXTURE_WRAP_S GL_TEXTURE_WRAP_T GL_REPEAT
GL_CLAMP_TO_EDGE GL_NEAREST GL_LINEAR GL_LINEAR_MIPMAP_LINEAR GL_TEXTURE_MIN_FILTER
GL_TEXTURE_MAG_FILTER GL_DEPTH_TEST GL_BLEND GL_MULTISAMPLE GL_SRC_ALPHA
GL_ONE_MINUS_SRC_ALPHA GL_COLOR_BUFFER_BIT GL_DEPTH_BUFFER_BIT GL_CULL_FACE GL_BACK GL_CCW
GL_LESS GL_LEQUAL GL_GREATER GL_ONE GL_FRAMEBUFFER GL_RENDERBUFFER GL_DEPTH_COMPONENT24
GL_COLOR_ATTACHMENT0 GL_DEPTH_ATTACHMENT GL_FRAMEBUFFER_COMPLETE GL_DST_COLOR GL_READ_FRAMEBUFFER
GL_DRAW_FRAMEBUFFER
GL_UNIFORM_BUFFER GL_DYNAMIC_DRAW GL_TEXTURE_2D_ARRAY GL_TEXTURE2 GL_TEXTURE3 GL_TEXTURE4 GL_TEXTURE5
GL_TEXTURE6 GL_TEXTURE7 GL_RGBA16F GL_RGBA32F GL_R32F GL_DEPTH_COMPONENT GL_UNSIGNED_INT
GL_TEXTURE_COMPARE_MODE GL_COMPARE_REF_TO_TEXTURE GL_TEXTURE_COMPARE_FUNC GL_NONE GL_POLYGON_OFFSET_FILL
GL_CW GL_CLIP_DISTANCE0 GL_ELEMENT_ARRAY_BUFFER GL_RENDERER GL_VERSION""".split()


class FakeGL(types.ModuleType):
    def __init__(self):
        super().__init__("OpenGL.GL")
        self.calls = {}
        self.draws = 0
        self.uniform_errors = []
        self._next = 0
        for i, name in enumerate(GL_CONSTS):
            setattr(self, name, 100 + i)
        self.GL_TRUE, self.GL_FALSE = 1, 0

    def _id(self):
        self._next += 1
        return self._next

    def __getattr__(self, name):
        if name not in GL_FUNCS:
            raise AttributeError(f"unknown / unsupported GL name used: {name}")

        def fn(*args):
            self.calls[name] = self.calls.get(name, 0) + 1
            if name in ("glGenVertexArrays", "glGenBuffers", "glGenTextures",
                        "glCreateShader", "glCreateProgram", "glGetUniformLocation",
                        "glGenFramebuffers", "glGenRenderbuffers"):
                return self._id()
            if name == "glCheckFramebufferStatus":
                return self.GL_FRAMEBUFFER_COMPLETE
            if name in ("glGetShaderiv", "glGetProgramiv"):
                return 1
            if name == "glGetFloatv":
                return 16.0
            if name in ("glDrawArrays", "glDrawArraysInstanced", "glDrawElements"):
                self.draws += 1
            if name == "glReadPixels":                    # (x, y, w, h, format, type): black RGBA pixels
                return bytes(int(args[2]) * int(args[3]) * 4)
            if name == "glGetString":
                return b"fake"
            if name == "glGetUniformBlockIndex":
                return 0
            if name == "glUniform4fv":
                count, data = args[1], np.asarray(args[2])
                if data.size != count * 4:
                    self.uniform_errors.append(("glUniform4fv", count, data.shape))
            if name == "glUniform3fv":
                count, data = args[1], np.asarray(args[2])
                if data.size != count * 3 or data.dtype != np.float32:
                    self.uniform_errors.append(("glUniform3fv", count, data.shape, data.dtype))
            if name == "glUniformMatrix4fv" and np.asarray(args[3]).shape not in ((4, 4), (args[1], 4, 4)):
                self.uniform_errors.append(("mat4", np.asarray(args[3]).shape))
            if name == "glUniformMatrix3fv" and np.asarray(args[3]).shape != (3, 3):
                self.uniform_errors.append(("mat3", np.asarray(args[3]).shape))
            if name == "glBufferData" and args[2] is not None:
                if np.asarray(args[2]).nbytes != args[1]:
                    self.uniform_errors.append(("glBufferData size", args[1], np.asarray(args[2]).nbytes))
            return None
        return fn


class FakeGlfw(types.ModuleType):
    """Scripted input: `script` maps frame number -> callable(fake) to change state."""

    KEYS = ("W A S D E F P R M C Q H TAB F11 LEFT_BRACKET RIGHT_BRACKET LEFT_CONTROL SPACE ENTER KP_ENTER "
            "ESCAPE UP DOWN LEFT RIGHT LEFT_SHIFT RIGHT_SHIFT BACKSPACE G T L 1 2 3 V F3 F4 F6 F10").split()

    def __init__(self, frames, script):
        super().__init__("glfw")
        for i, k in enumerate(self.KEYS):
            setattr(self, "KEY_" + k, 10 + i)
        for name in ("PRESS", "RELEASE", "TRUE", "CURSOR", "CURSOR_DISABLED", "RAW_MOUSE_MOTION",
                     "SAMPLES", "CONTEXT_VERSION_MAJOR", "CONTEXT_VERSION_MINOR", "OPENGL_PROFILE",
                     "OPENGL_CORE_PROFILE", "OPENGL_FORWARD_COMPAT", "MOUSE_BUTTON_LEFT", "MOUSE_BUTTON_RIGHT"):
            setattr(self, name, {"PRESS": 1, "RELEASE": 0}.get(name, 50 + len(name)))
        self.frame, self.frames, self.script = 0, frames, script
        self.keys, self.mouse, self.mouse_right, self.fb = set(), False, False, (1280, 720)
        self.cursor_cb = None
        self.titles = []

    def press(self, *names):
        self.keys |= {getattr(self, "KEY_" + n) for n in names}

    def release(self, *names):
        self.keys -= {getattr(self, "KEY_" + n) for n in names}

    # --- API used by the game
    def init(self): return True
    def terminate(self): pass
    def window_hint(self, *a): pass
    def create_window(self, *a): return object()
    def make_context_current(self, w): pass
    def swap_interval(self, n): pass

    def extension_supported(self, name): return False
    def set_input_mode(self, *a): pass
    def raw_mouse_motion_supported(self): return True
    def set_cursor_pos_callback(self, w, cb): self.cursor_cb = cb
    def set_window_focus_callback(self, w, cb): self.focus_cb = cb
    def focus_window(self, w): pass
    def restore_window(self, w): pass
    def get_window_pos(self, w): return (80, 80)
    def get_window_size(self, w): return self.fb
    def get_key(self, w, k): return self.PRESS if k in self.keys else self.RELEASE
    def get_mouse_button(self, w, b):
        held = self.mouse_right if b == self.MOUSE_BUTTON_RIGHT else self.mouse
        return self.PRESS if held else self.RELEASE
    def get_time(self): return self.frame / 60.0
    def poll_events(self):
        action = self.script.get(self.frame)
        if action:
            action(self)
    def get_framebuffer_size(self, w): return self.fb
    def get_primary_monitor(self): return object()
    def get_video_mode(self, m):
        return types.SimpleNamespace(size=types.SimpleNamespace(width=1920, height=1080), refresh_rate=60)
    def set_window_monitor(self, *a): self.fb = (a[4], a[5]) if a[1] is not None else (1280, 720)
    def swap_buffers(self, w): self.frame += 1
    def window_should_close(self, w): return self.frame >= self.frames
    def set_window_should_close(self, w, v): self.frames = self.frame
    def set_window_title(self, w, t): self.titles.append(t)


def install(frames, script, story=False, legacy=True):
    """story=False skips the intro and the dialogue scenes (most tests drive the house directly).
    legacy=True: ENTER on the menu starts the original house run (the old tests); False: the episode menu."""
    import os
    os.environ["FORGOTTEN_NO_STORY"] = "0" if story else "1"
    os.environ["FORGOTTEN_LEGACY"] = "1" if legacy else "0"
    import tempfile                                   # saves and settings never touch the real profile
    os.environ["FORGOTTEN_SAVE_DIR"] = tempfile.mkdtemp(prefix="forgotten_test_")
    fake_glfw, fake_gl = FakeGlfw(frames, script), FakeGL()
    pkg = types.ModuleType("OpenGL")
    pkg.GL = fake_gl
    sys.modules.update({"glfw": fake_glfw, "OpenGL": pkg, "OpenGL.GL": fake_gl})
    for name in [m for m in sys.modules if m == "game" or m.startswith("game.")]:
        del sys.modules[name]
    return fake_glfw, fake_gl
