"""All OpenGL calls live here. Needs a current OpenGL 3.3 core context.

Frame: the 3-D scene is drawn into a small off-screen image (the PSX / camcorder look, and much less
work for the GPU), then `draw_overlay` blows it up to the window with the post-process shader and
draws the crisp UI on top. With `post_enabled = False` the scene goes straight to the window.
"""
import ctypes

import numpy as np
from OpenGL import GL as gl

from . import font, models, shaders, textures
from .config import ANISOTROPY, NUM_LIGHTS
from .mathutil import box_model, look_at, normal_matrix, perspective
from .meshing import CUBE

UP = np.array([0.0, 1.0, 0.0], dtype=np.float32)
FOG_COLOR = (0.006, 0.009, 0.016)
MOON_DIR = np.array([-0.35, 0.8, -0.48], np.float32) / np.linalg.norm([-0.35, 0.8, -0.48])
MOON_COLOR = (0.055, 0.075, 0.13)
STATIC_COLS = 11                      # static vertices: position, normal, tint, uv
MAX_JOINTS = 96

WORLD_UNIFORMS = [
    "model", "view", "projection", "normalMatrix", "albedoMap", "normalMap",
    "objScale", "mapMode", "texScale", "specStrength", "shininess", "emissiveObject",
    "yOrigin", "lightMask", "ambientBoost",
    "viewPosition", "flashlightPosition", "flashlightDirection", "innerCutoff",
    "outerCutoff", "flashlightIntensity", "lightPos[0]", "lightColor[0]",
    "fogDensity", "fogColor", "moonDir", "moonColor", "moonAmount"]


def _matrices(obj):
    """Model + normal matrix; static objects are computed once and cached."""
    if obj.get("dynamic"):
        model = obj["model"] if obj.get("model") is not None else box_model(obj["position"], obj["scale"])
        return model, normal_matrix(model)
    cache = obj.get("_cache")
    if cache is None:
        model = box_model(obj["position"], obj["scale"])
        cache = (model, normal_matrix(model))
        obj["_cache"] = cache
    return cache


def _flat_quad(grey, alpha=1.0):
    """Two UI triangles over the whole screen (UI 'screen' uniform set to 1 x 1) in one flat colour."""
    u, v = font.solid_uv()
    c = (grey, grey, grey, alpha)
    pts = ((0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1))
    return np.array([[x, y, u, v, *c] for x, y in pts], np.float32).ravel()


def pad_static(verts):
    """Static vertex arrays are (N, 11); boxes come as (N, 9) without texture coordinates."""
    verts = np.asarray(verts, np.float32)
    if verts.shape[1] == STATIC_COLS:
        return verts
    out = np.zeros((len(verts), STATIC_COLS), np.float32)
    out[:, :verts.shape[1]] = verts
    return out


class Renderer:
    def __init__(self):
        self.world_prog = self._program(shaders.WORLD_VERT, shaders.WORLD_FRAG)
        self.skin_prog = self._program(shaders.SKIN_VERT, shaders.WORLD_FRAG)
        self.ui_prog = self._program(shaders.UI_VERT, shaders.UI_FRAG)
        self.fx_prog = self._program(shaders.FX_VERT, shaders.FX_FRAG)
        self.post_prog = self._program(shaders.FX_VERT, shaders.POST_FRAG)
        self.copy_prog = self._program(shaders.FX_VERT, shaders.COPY_FRAG)
        self.depth_prog = self._program(shaders.DEPTH_VERT, shaders.DEPTH_FRAG)
        self.du = self._locations(self.depth_prog, ["model", "view", "projection"])
        self.wu = self._locations(self.world_prog, WORLD_UNIFORMS)
        self.su = self._locations(self.skin_prog, WORLD_UNIFORMS + ["joints[0]"])
        self.uu = self._locations(self.ui_prog, ["screen", "atlas"])
        self.fu = self._locations(self.fx_prog, ["fxPass", "fxTime", "vignette", "damage", "grain"])
        self.pu = self._locations(self.post_prog, ["sceneTex", "sceneSize", "fxTime", "vignette", "damage",
                                                   "grain", "glitch", "levels", "aberration", "fade",
                                                   "saturation", "crt", "tint", "contrast", "bloom", "gain"])
        self.feed_prog = self._program(shaders.FX_VERT, shaders.FEED_FRAG)
        self.feu = self._locations(self.feed_prog, ["feedTex", "fxTime", "noise", "online", "nightVision"])
        self.u = self.wu                                  # uniforms of the program in use

        self._init_geometry()
        self._init_textures()

        for prog, u in ((self.world_prog, self.wu), (self.skin_prog, self.su)):
            gl.glUseProgram(prog)
            gl.glUniform1i(u["albedoMap"], 0)
            gl.glUniform1i(u["normalMap"], 1)
        gl.glUseProgram(self.ui_prog)
        gl.glUniform1i(self.uu["atlas"], 0)
        gl.glUseProgram(self.post_prog)
        gl.glUniform1i(self.pu["sceneTex"], 0)
        gl.glUseProgram(self.feed_prog)
        gl.glUniform1i(self.feu["feedTex"], 0)
        self._feed = None                                 # (fbo, texture, depth, w, h): the phone's camera feed
        self.brightness = 1.0                             # the menu's brightness setting
        self.bloom = 0.0                                  # graphics quality "high"

        # off-screen scene image (see module doc)
        self.post_enabled = True
        self.render_height = 405                          # scene pixels tall (window is scaled from this)
        self.scale = 1.0                                  # retro filter off: 3D image size / window size
        self.levels = 40.0
        self._fbo = None
        self._fbo_size = (0, 0)
        self.scene_size = (0, 0)

        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glClearColor(*FOG_COLOR, 1.0)

    # ------------------------------------------------------------------ setup
    @staticmethod
    def _compile(source, kind):
        shader = gl.glCreateShader(kind)
        gl.glShaderSource(shader, source)
        gl.glCompileShader(shader)
        if not gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS):
            raise RuntimeError("Shader compile error:\n" + gl.glGetShaderInfoLog(shader).decode(errors="replace"))
        return shader

    def _program(self, vert, frag):
        vs = self._compile(vert, gl.GL_VERTEX_SHADER)
        fs = self._compile(frag, gl.GL_FRAGMENT_SHADER)
        prog = gl.glCreateProgram()
        gl.glAttachShader(prog, vs)
        gl.glAttachShader(prog, fs)
        gl.glLinkProgram(prog)
        if not gl.glGetProgramiv(prog, gl.GL_LINK_STATUS):
            raise RuntimeError("Program link error:\n" + gl.glGetProgramInfoLog(prog).decode(errors="replace"))
        gl.glDeleteShader(vs)
        gl.glDeleteShader(fs)
        return prog

    @staticmethod
    def _locations(prog, names):
        return {n.replace("[0]", ""): gl.glGetUniformLocation(prog, n) for n in names}

    def _init_geometry(self):
        self._mesh_vaos = {}
        self._skin_vaos = {}
        self.cube_vao = gl.glGenVertexArrays(1)
        self.cube_vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.cube_vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.cube_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, CUBE.nbytes, CUBE, gl.GL_STATIC_DRAW)
        gl.glVertexAttribPointer(0, 3, gl.GL_FLOAT, gl.GL_FALSE, 24, ctypes.c_void_p(0))
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(1, 3, gl.GL_FLOAT, gl.GL_FALSE, 24, ctypes.c_void_p(12))
        gl.glEnableVertexAttribArray(1)

        self.ui_vao = gl.glGenVertexArrays(1)
        self.ui_vbo = gl.glGenBuffers(1)
        gl.glBindVertexArray(self.ui_vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.ui_vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, 8 * 4 * 6, None, gl.GL_STREAM_DRAW)
        gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 32, ctypes.c_void_p(0))
        gl.glEnableVertexAttribArray(0)
        gl.glVertexAttribPointer(1, 2, gl.GL_FLOAT, gl.GL_FALSE, 32, ctypes.c_void_p(8))
        gl.glEnableVertexAttribArray(1)
        gl.glVertexAttribPointer(2, 4, gl.GL_FLOAT, gl.GL_FALSE, 32, ctypes.c_void_p(16))
        gl.glEnableVertexAttribArray(2)

        self.empty_vao = gl.glGenVertexArrays(1)      # core profile needs a VAO even with no inputs
        gl.glBindVertexArray(0)

    @staticmethod
    def _upload(image, mipmaps=True, nearest=False):
        h, w = image.shape[:2]
        channels = 1 if image.ndim == 2 else image.shape[2]
        internal, fmt = {1: (gl.GL_R8, gl.GL_RED), 3: (gl.GL_RGB8, gl.GL_RGB),
                         4: (gl.GL_RGBA8, gl.GL_RGBA)}[channels]
        tex = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, internal, w, h, 0, fmt, gl.GL_UNSIGNED_BYTE,
                        np.ascontiguousarray(image))
        wrap = gl.GL_CLAMP_TO_EDGE if nearest else gl.GL_REPEAT
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, wrap)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, wrap)
        if nearest:
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
        else:
            gl.glGenerateMipmap(gl.GL_TEXTURE_2D)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR_MIPMAP_LINEAR)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
            if ANISOTROPY > 1:
                try:                                   # anisotropic filtering if available
                    top = gl.glGetFloatv(0x84FF)
                    gl.glTexParameterf(gl.GL_TEXTURE_2D, 0x84FE, min(float(ANISOTROPY), float(top)))
                except Exception:
                    pass
        return tex

    def _init_textures(self):
        self.materials = {}
        for name, (albedo, normal, cfg) in textures.build_material_images().items():
            crisp = cfg["mode"] == 5 and not cfg.get("smooth")    # painted PSX model textures stay crisp
            self.materials[name] = {
                "albedo": self._upload(albedo, mipmaps=not crisp, nearest=crisp),
                "normal": self._upload(normal),
                "scale": cfg["tex_scale"], "spec": cfg["spec"],
                "shine": cfg["shine"], "mode": cfg["mode"],
            }
        self._flat_normal = self.materials["wood"]["normal"] if "wood" in self.materials else \
            self._upload(textures.flat_normal())
        self._flat = self._upload(textures.flat_normal())
        self.atlas = self._upload(font.build_atlas(), mipmaps=False, nearest=True)

    def _material(self, name):
        """Settings + GL textures of a material; photo-textured model materials load on first use."""
        mat = self.materials.get(name)
        if mat is None:
            spec = textures.model_material(name)
            if spec is None:
                mat = self.materials["wood"]
            else:
                img = textures.load_model_texture(spec["path"]) if spec.get("path") else None
                albedo = self._upload(img) if img is not None else self._upload(
                    np.full((4, 4, 3), 255, np.uint8), mipmaps=False)
                mat = {"albedo": albedo, "normal": self._flat, "scale": 1.0, "spec": spec.get("spec", 0.12),
                       "shine": spec.get("shine", 16.0), "mode": spec.get("mode", 5)}
            self.materials[name] = mat
        return mat

    def preload(self, names):
        for n in names:
            self._material(n)

    # --------------------------------------------------------------- batching
    def build_batches(self, meshes, replace=True):
        """Upload merged static meshes: {bucket: {material: (N, 9|11) float32}} -> GPU batches.
        replace=False adds buckets (e.g. the intro scene) next to the ones already uploaded."""
        if replace or not hasattr(self, "batches"):
            self.batches = {}
        for bucket, mats in meshes.items():
            self.batches[bucket] = {}
            for material, verts in mats.items():
                if len(verts) == 0:
                    continue
                self._material(material)
                vao = gl.glGenVertexArrays(1)
                vbo = gl.glGenBuffers(1)
                gl.glBindVertexArray(vao)
                gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
                data = np.ascontiguousarray(pad_static(verts), dtype=np.float32)
                gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_STATIC_DRAW)
                stride = 4 * STATIC_COLS
                for loc, off in ((0, 0), (1, 12), (2, 24)):
                    gl.glVertexAttribPointer(loc, 3, gl.GL_FLOAT, gl.GL_FALSE, stride, ctypes.c_void_p(off))
                    gl.glEnableVertexAttribArray(loc)
                gl.glVertexAttribPointer(3, 2, gl.GL_FLOAT, gl.GL_FALSE, stride, ctypes.c_void_p(36))
                gl.glEnableVertexAttribArray(3)
                self.batches[bucket][material] = (vao, len(data))
        gl.glBindVertexArray(0)

    # --------------------------------------------------------------- off-screen target
    def _ensure_fbo(self, w, h):
        if self._fbo is not None and self._fbo_size == (w, h):
            return True
        try:
            if self._fbo is None:
                self._fbo = gl.glGenFramebuffers(1)
                self._fbo_tex = gl.glGenTextures(1)
                self._fbo_depth = gl.glGenRenderbuffers(1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._fbo_tex)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, w, h, 0, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
            gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, self._fbo_depth)
            gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_DEPTH_COMPONENT24, w, h)
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._fbo)
            gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, self._fbo_tex, 0)
            gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER,
                                         self._fbo_depth)
            ok = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER) == gl.GL_FRAMEBUFFER_COMPLETE
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        except Exception as exc:                            # pragma: no cover - very old drivers
            print(f"[renderer] off-screen rendering unavailable: {exc}")
            ok = False
        if not ok:
            self.post_enabled = False
            return False
        self._fbo_size = (w, h)
        return True

    def scene_resolution(self, fb_w, fb_h):
        """Size of the off-screen scene image for a window of fb_w x fb_h."""
        if not self.post_enabled:                           # clean image: optionally smaller, scaled up
            if self.scale >= 0.99 or fb_h < 2:
                return fb_w, fb_h
            return max(1, int(fb_w * self.scale)), max(1, int(fb_h * self.scale))
        if self.render_height <= 0 or self.render_height >= fb_h:
            return fb_w, fb_h
        h = int(self.render_height)
        return max(1, int(round(fb_w * h / fb_h))), h

    # ------------------------------------------------------------------ world
    def _set_material(self, name):
        u, mat = self.u, self._material(name)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, mat["albedo"])
        gl.glActiveTexture(gl.GL_TEXTURE1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, mat["normal"])
        gl.glUniform1i(u["mapMode"], mat["mode"])
        gl.glUniform1f(u["texScale"], mat["scale"])
        gl.glUniform1f(u["specStrength"], mat["spec"])
        gl.glUniform1f(u["shininess"], mat["shine"])

    def _set_room(self, draw):
        u = self.u
        gl.glUniform1f(u["yOrigin"], draw.y_origin)
        gl.glUniform1i(u["lightMask"], draw.mask)
        gl.glUniform1f(u["ambientBoost"], draw.ambient)
        gl.glUniform1f(u["moonAmount"], getattr(draw, "moon", 0.0))

    def _frame_uniforms(self, u, s, view, proj):
        gl.glUniformMatrix4fv(u["view"], 1, gl.GL_TRUE, np.ascontiguousarray(view))
        gl.glUniformMatrix4fv(u["projection"], 1, gl.GL_TRUE, np.ascontiguousarray(proj))
        gl.glUniform3f(u["viewPosition"], *s.eye)
        gl.glUniform3f(u["flashlightPosition"], *s.flash_pos)
        gl.glUniform3f(u["flashlightDirection"], *s.flash_dir)
        gl.glUniform1f(u["innerCutoff"], s.inner)
        gl.glUniform1f(u["outerCutoff"], s.outer)
        gl.glUniform1f(u["flashlightIntensity"], s.flash_intensity)
        gl.glUniform3fv(u["lightPos"], NUM_LIGHTS, np.ascontiguousarray(s.light_pos, dtype=np.float32))
        gl.glUniform3fv(u["lightColor"], NUM_LIGHTS, np.ascontiguousarray(s.light_col, dtype=np.float32))
        gl.glUniform1f(u["fogDensity"], s.fog)
        gl.glUniform3f(u["fogColor"], *getattr(s, "fog_color", FOG_COLOR))
        gl.glUniform3f(u["moonDir"], *MOON_DIR)
        gl.glUniform3f(u["moonColor"], *getattr(s, "moon_color", MOON_COLOR))
        gl.glUniform1f(u["moonAmount"], 0.0)
        gl.glUniform1i(u["emissiveObject"], 0)

    def feed_texture(self, w, h):
        """An off-screen target for the phone's camera feed. Returns (fbo, texture) or None."""
        if self._feed is not None and self._feed[3:] == (w, h):
            return self._feed[0], self._feed[1]
        try:
            fbo = gl.glGenFramebuffers(1)
            tex = gl.glGenTextures(1)
            depth = gl.glGenRenderbuffers(1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, w, h, 0, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
            gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, depth)
            gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_DEPTH_COMPONENT24, w, h)
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
            gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, tex, 0)
            gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_DEPTH_ATTACHMENT, gl.GL_RENDERBUFFER, depth)
            ok = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER) == gl.GL_FRAMEBUFFER_COMPLETE
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        except Exception as exc:                            # pragma: no cover - very old drivers
            print(f"[renderer] camera feed unavailable: {exc}")
            return None
        if not ok:
            return None
        self._feed = (fbo, tex, depth, w, h)
        return fbo, tex

    def draw_feed(self, s, w, h):
        """Render a scene into the camera-feed texture. Returns the texture (or None)."""
        target = self.feed_texture(w, h)
        if target is None:
            return None
        self.draw_scene(s, target=(target[0], w, h))
        return target[1]

    def clear_black(self):
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)

    def draw_scene(self, s, target=None):
        """s.draws is a list of room draws: .bucket .y_origin .mask .ambient .dynamic .decals (.moon)
        target: (fbo, w, h) to draw somewhere else (the phone's camera feed)."""
        w, h = self.scene_resolution(s.width, s.height)
        if target is not None:
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, target[0])
            w, h = target[1], target[2]
        elif (w, h) != (s.width, s.height) and self._ensure_fbo(w, h):
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._fbo)
            self.scene_size = (w, h)
        else:
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
            w, h = s.width, s.height
            self.scene_size = (0, 0)
        gl.glViewport(0, 0, w, h)
        gl.glDepthMask(gl.GL_TRUE)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_BLEND)
        gl.glEnable(gl.GL_CULL_FACE)                   # every box is closed: skip its far side
        gl.glCullFace(gl.GL_BACK)
        gl.glFrontFace(gl.GL_CCW)
        fc = getattr(s, "fog_color", FOG_COLOR)
        gl.glClearColor(fc[0], fc[1], fc[2], 1.0)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)

        view = look_at(s.eye, s.target, getattr(s, "up", UP))
        proj = perspective(s.fov, s.width / s.height, 0.06, 170.0)

        # Pass 0: depth only for the static room meshes (cheap), so lighting runs once per pixel
        gl.glUseProgram(self.depth_prog)
        gl.glUniformMatrix4fv(self.du["view"], 1, gl.GL_TRUE, np.ascontiguousarray(view))
        gl.glUniformMatrix4fv(self.du["projection"], 1, gl.GL_TRUE, np.ascontiguousarray(proj))
        gl.glUniformMatrix4fv(self.du["model"], 1, gl.GL_TRUE, np.identity(4, dtype=np.float32))
        gl.glColorMask(gl.GL_FALSE, gl.GL_FALSE, gl.GL_FALSE, gl.GL_FALSE)
        gl.glDepthFunc(gl.GL_LESS)
        for draw in s.draws:
            for material, (vao, count) in self.batches.get(draw.bucket, {}).items():
                if self._material(material)["mode"] == 7:          # cut-out leaves: depth comes from the lit pass
                    continue
                gl.glBindVertexArray(vao)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, count)
        gl.glColorMask(gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE)
        gl.glDepthFunc(gl.GL_LEQUAL)

        skinned = [o for d in s.draws for o in d.dynamic if o.get("skin")]
        if skinned:
            gl.glUseProgram(self.skin_prog)
            self._frame_uniforms(self.su, s, view, proj)
        self.u = u = self.wu
        gl.glUseProgram(self.world_prog)
        self._frame_uniforms(u, s, view, proj)

        # Pass A: merged static room meshes (already in world space -> identity matrices)
        eye3 = np.identity(3, dtype=np.float32)
        gl.glUniformMatrix4fv(u["model"], 1, gl.GL_TRUE, np.identity(4, dtype=np.float32))
        gl.glUniformMatrix3fv(u["normalMatrix"], 1, gl.GL_TRUE, eye3)
        gl.glUniform3f(u["objScale"], 1.0, 1.0, 1.0)
        last = None
        for draw in s.draws:
            self._set_room(draw)
            for material, (vao, count) in self.batches.get(draw.bucket, {}).items():
                if material != last:
                    self._set_material(material)
                    last = material
                cut = self.materials[material]["mode"] == 7
                if cut:
                    gl.glDisable(gl.GL_CULL_FACE)
                gl.glBindVertexArray(vao)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, count)
                if cut:
                    gl.glEnable(gl.GL_CULL_FACE)

        # Pass B: dynamic objects (door leaves, flames, keys, ...), then skinned people
        gl.glBindVertexArray(self.cube_vao)
        last = None
        for draw in s.draws:
            plain = [o for o in draw.dynamic if not o.get("skin")]
            if plain:
                self._set_room(draw)
                last = self._draw_objects(plain, last)
        if skinned:
            gl.glUseProgram(self.skin_prog)
            self.u = self.su
            for draw in s.draws:
                people = [o for o in draw.dynamic if o.get("skin")]
                if people:
                    self._set_room(draw)
                    self._draw_skinned(people)
            gl.glUseProgram(self.world_prog)
            self.u = self.wu

        # Pass C: blended decals and window glass
        decal_draws = [d for d in s.draws if d.decals]
        if decal_draws:
            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
            gl.glDepthMask(gl.GL_FALSE)
            gl.glDisable(gl.GL_CULL_FACE)
            last = None
            for draw in decal_draws:
                self._set_room(draw)
                last = self._draw_objects(draw.decals, last)
            gl.glEnable(gl.GL_CULL_FACE)
            gl.glDepthMask(gl.GL_TRUE)
            gl.glDisable(gl.GL_BLEND)

        # Pass D: what you hold (fresh depth buffer, so it never clips into walls)
        viewmodel = getattr(s, "viewmodel", None)
        if viewmodel:
            gl.glClear(gl.GL_DEPTH_BUFFER_BIT)
            gl.glBindVertexArray(self.cube_vao)
            self._set_room(s.view_room)
            self._draw_objects(viewmodel, None)
        gl.glDisable(gl.GL_CULL_FACE)
        gl.glDepthFunc(gl.GL_LESS)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)

    def _mesh_vao(self, key):
        """VAO + vertex count for a registered model mesh (models.MESHES), uploaded on first use."""
        hit = self._mesh_vaos.get(key)
        if hit is None:
            data = np.ascontiguousarray(models.MESHES[key], dtype=np.float32)
            vao = gl.glGenVertexArrays(1)
            vbo = gl.glGenBuffers(1)
            gl.glBindVertexArray(vao)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
            gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_STATIC_DRAW)
            stride = 4 * data.shape[1]                   # 6 floats, or 8 with texture coordinates
            gl.glVertexAttribPointer(0, 3, gl.GL_FLOAT, gl.GL_FALSE, stride, ctypes.c_void_p(0))
            gl.glEnableVertexAttribArray(0)
            gl.glVertexAttribPointer(1, 3, gl.GL_FLOAT, gl.GL_FALSE, stride, ctypes.c_void_p(12))
            gl.glEnableVertexAttribArray(1)
            if data.shape[1] >= 8:
                gl.glVertexAttribPointer(3, 2, gl.GL_FLOAT, gl.GL_FALSE, stride, ctypes.c_void_p(24))
                gl.glEnableVertexAttribArray(3)
            hit = self._mesh_vaos[key] = (vao, len(data))
        return hit

    def _skin_vao(self, key):
        """VAO for a skinned mesh (models.SKINNED[key] = (N, 17): pos, normal, tint, joints, weights)."""
        hit = self._skin_vaos.get(key)
        if hit is None:
            data = np.ascontiguousarray(models.SKINNED[key], dtype=np.float32)
            vao = gl.glGenVertexArrays(1)
            vbo = gl.glGenBuffers(1)
            gl.glBindVertexArray(vao)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
            gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_STATIC_DRAW)
            cols = data.shape[1]                          # 17, or 19 with texture coordinates
            stride = 4 * cols
            for loc, size, off in ((0, 3, 0), (1, 3, 12), (2, 3, 24), (4, 4, 36), (5, 4, 52)):
                gl.glVertexAttribPointer(loc, size, gl.GL_FLOAT, gl.GL_FALSE, stride, ctypes.c_void_p(off))
                gl.glEnableVertexAttribArray(loc)
            if cols >= 19:
                gl.glVertexAttribPointer(3, 2, gl.GL_FLOAT, gl.GL_FALSE, stride, ctypes.c_void_p(68))
                gl.glEnableVertexAttribArray(3)
            hit = self._skin_vaos[key] = (vao, len(data))
        return hit

    def _draw_skinned(self, objects):
        u = self.u
        last = None
        for obj in objects:
            if obj["material"] != last:
                self._set_material(obj["material"])
                last = obj["material"]
            vao, count = self._skin_vao(obj["skin"])
            gl.glBindVertexArray(vao)
            model = np.asarray(obj["model"], np.float32)
            gl.glUniformMatrix4fv(u["model"], 1, gl.GL_TRUE, np.ascontiguousarray(model))
            gl.glUniformMatrix3fv(u["normalMatrix"], 1, gl.GL_TRUE, normal_matrix(model))
            joints = np.ascontiguousarray(obj["joints"][:MAX_JOINTS], np.float32)
            gl.glUniformMatrix4fv(u["joints"], len(joints), gl.GL_TRUE, joints)
            gl.glUniform3f(u["objScale"], *obj.get("scale", (1.0, 1.0, 1.0)))
            gl.glUniform1i(u["emissiveObject"], 0)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, count)
        gl.glBindVertexArray(self.cube_vao)

    def _draw_objects(self, objects, last_material):
        u = self.u
        bound = None                                     # None = the unit cube VAO
        gl.glBindVertexArray(self.cube_vao)
        for obj in objects:
            if obj["material"] != last_material:
                self._set_material(obj["material"])
                last_material = obj["material"]
            mesh = obj.get("mesh")
            if mesh != bound:
                gl.glBindVertexArray(self._mesh_vao(mesh)[0] if mesh else self.cube_vao)
                bound = mesh
            model, nmat = _matrices(obj)
            gl.glUniformMatrix4fv(u["model"], 1, gl.GL_TRUE, np.ascontiguousarray(model))
            gl.glUniformMatrix3fv(u["normalMatrix"], 1, gl.GL_TRUE, nmat)
            gl.glVertexAttrib3f(2, *obj["tint"])
            gl.glUniform3f(u["objScale"], *obj["scale"])
            gl.glUniform1i(u["emissiveObject"], 1 if obj["emissive"] else 0)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, self._mesh_vao(mesh)[1] if mesh else 36)
        gl.glUniform1i(u["emissiveObject"], 0)
        gl.glBindVertexArray(self.cube_vao)
        return last_material

    # ---------------------------------------------------------------- overlay
    def draw_overlay(self, ui_w, ui_h, fb_w, fb_h, ui_vertices, vignette, damage, grain, t, post=None,
                     images=None, ui_top=None):
        """Blow the scene image up to the window (post-process), then draw the UI.
        post: optional namespace with glitch, fade, saturation (0..1 each)."""
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glViewport(0, 0, fb_w, fb_h)
        gl.glDisable(gl.GL_DEPTH_TEST)
        glitch = getattr(post, "glitch", 0.0) if post is not None else 0.0
        fade = getattr(post, "fade", 0.0) if post is not None else 0.0
        sat = getattr(post, "saturation", 1.0) if post is not None else 1.0
        crt = getattr(post, "crt", 0.0) if post is not None else 0.0
        levels = getattr(post, "levels", self.levels) if post is not None else self.levels

        if self.scene_size != (0, 0) and not self.post_enabled:
            # retro filter off, scene drawn smaller: stretch it to the window with smooth filtering,
            # then carry on exactly as if it had been drawn there (brightness, vignette, UI)
            # (drawn, not glBlitFramebuffer: a game started on HIGH has an anti-aliased window, and OpenGL refuses
            # to blit into one - the screen stayed black)
            gl.glDisable(gl.GL_BLEND)
            gl.glUseProgram(self.copy_prog)
            gl.glBindVertexArray(self.empty_vao)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._fbo_tex)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
            gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_NEAREST)
            gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_NEAREST)
            self.scene_size = (0, 0)
        if self.scene_size != (0, 0):
            gl.glDisable(gl.GL_BLEND)
            gl.glUseProgram(self.post_prog)
            gl.glBindVertexArray(self.empty_vao)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._fbo_tex)
            gl.glUniform2f(self.pu["sceneSize"], float(self.scene_size[0]), float(self.scene_size[1]))
            gl.glUniform1f(self.pu["fxTime"], t)
            gl.glUniform1f(self.pu["vignette"], vignette)
            gl.glUniform1f(self.pu["damage"], damage)
            gl.glUniform1f(self.pu["grain"], grain)
            gl.glUniform1f(self.pu["glitch"], glitch)
            gl.glUniform1f(self.pu["levels"], levels)
            gl.glUniform1f(self.pu["crt"], crt)
            gl.glUniform1f(self.pu["aberration"], 0.6)
            gl.glUniform1f(self.pu["fade"], fade)
            gl.glUniform1f(self.pu["saturation"], sat)
            gl.glUniform3f(self.pu["tint"], *(getattr(post, "tint", None) or (1.0, 1.0, 1.0)))
            gl.glUniform1f(self.pu["contrast"], getattr(post, "contrast", 1.0) if post is not None else 1.0)
            gl.glUniform1f(self.pu["bloom"], getattr(post, "bloom", self.bloom) if post is not None else self.bloom)
            gl.glUniform1f(self.pu["gain"], self.brightness)
            gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)

        if self.scene_size == (0, 0) and abs(self.brightness - 1.0) > 0.01:
            # no off-screen image (retro filter off): brighten / darken the window in place
            # (dst * dst_colour + dst = dst * (1 + k) with a flat grey k)
            gl.glUseProgram(self.ui_prog)
            gl.glUniform2f(self.uu["screen"], 1.0, 1.0)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self.atlas)
            k = self.brightness - 1.0
            if k > 0:
                gl.glBlendFunc(gl.GL_DST_COLOR, gl.GL_ONE)
                quad = _flat_quad(min(1.0, k))
            else:
                gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
                quad = _flat_quad(0.0, alpha=min(0.9, -k))
            gl.glBindVertexArray(self.ui_vao)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.ui_vbo)
            gl.glBufferData(gl.GL_ARRAY_BUFFER, quad.nbytes, quad, gl.GL_STREAM_DRAW)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 6)
            gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)

        if self.scene_size == (0, 0):
            gl.glUseProgram(self.fx_prog)
            gl.glBindVertexArray(self.empty_vao)
            gl.glUniform1f(self.fu["fxTime"], t)
            gl.glUniform1f(self.fu["vignette"], vignette)
            gl.glUniform1f(self.fu["damage"], damage)
            gl.glUniform1f(self.fu["grain"], grain)
            gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)      # the fx shader outputs premultiplied colour
            gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)                # vignette + damage + grain in one pass
            gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)

        count = len(ui_vertices) // 8
        if count:
            gl.glUseProgram(self.ui_prog)
            gl.glUniform2f(self.uu["screen"], ui_w, ui_h)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self.atlas)
            gl.glBindVertexArray(self.ui_vao)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.ui_vbo)
            gl.glBufferData(gl.GL_ARRAY_BUFFER, ui_vertices.nbytes, ui_vertices, gl.GL_STREAM_DRAW)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, count)

        if images:                                       # camera feeds on the phone (UI coordinates)
            k = fb_h / ui_h
            gl.glDisable(gl.GL_BLEND)
            gl.glUseProgram(self.feed_prog)
            gl.glBindVertexArray(self.empty_vao)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            for img in images:
                tex, x, y, w, h, noise, online = img[:7]
                dark = img[7] if len(img) > 7 else 0.0
                vx, vy = int(x * k), int(fb_h - (y + h) * k)
                gl.glViewport(vx, vy, max(1, int(w * k)), max(1, int(h * k)))
                if tex is not None:
                    gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
                gl.glUniform1f(self.feu["fxTime"], t)
                gl.glUniform1f(self.feu["noise"], noise)
                gl.glUniform1f(self.feu["nightVision"], dark)
                gl.glUniform1f(self.feu["online"], 1.0 if (online and tex is not None) else 0.0)
                gl.glDrawArrays(gl.GL_TRIANGLE_STRIP, 0, 4)
            gl.glViewport(0, 0, fb_w, fb_h)
            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        top = len(ui_top) // 8 if ui_top is not None else 0
        if top:                                          # text drawn over the feeds
            gl.glUseProgram(self.ui_prog)
            gl.glUniform2f(self.uu["screen"], ui_w, ui_h)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self.atlas)
            gl.glBindVertexArray(self.ui_vao)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.ui_vbo)
            gl.glBufferData(gl.GL_ARRAY_BUFFER, ui_top.nbytes, ui_top, gl.GL_STREAM_DRAW)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, top)

        gl.glBindVertexArray(0)
        gl.glDisable(gl.GL_BLEND)
        gl.glEnable(gl.GL_DEPTH_TEST)
