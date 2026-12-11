"""THE LAST CAMPFIRE - the outdoor renderer (OpenGL 3.3 core), built on the Phase 0 benchmark.

It draws into the game's own window: moon shadow map -> HDR scene (terrain, instanced pines with three
LODs, ground cards, rocks, logs, the hand-built campground, textured Poly Haven props, the car, the
skinned people, the tents) -> sky -> water -> particles (fire, embers, smoke, mist) -> SSAO, bloom,
god rays -> tone map + grade -> FXAA/upscale into the window. The game's UI is drawn on top afterwards
by the old renderer's overlay pass.

Per-frame input is a `View` (camera, lights, people, tents, fire, time of day) that the episode builds;
the renderer owns no game state.
"""
import ctypes
import math
import os
import time

import numpy as np
from OpenGL import GL as gl

from . import glsl as G
from . import layout as L
from . import tents as TN
from . import terrain as T
from .glkit import (FRAME, Indexed, Mesh, STATS, Target, bleed, cached_images, card_images, compile_program,
                    load_normal,
                    load_tex, look_at, ortho, perspective, rot_y, spray_images, texture_2d, texture_array,
                    tile_noise, translate, water_normals)

# lod = (branch cards -> fewer cards, fewer cards -> impostor) distances, band = half widths of the
# dithered cross-fades there; cover = fraction of the ground cards drawn, fern_dist / debris_dist = how far.
TIERS = {
    "low": dict(scale=0.52, shadow=0, shadow_range=0, taps=1, lod=(14.0, 40.0), band=(2.0, 4.0), far=150.0,
                far_trees=0, cover=0.3, fern_dist=24.0, debris_dist=0.0, ssao=0, bloom=False, rays=False,
                refl=0.0, fxaa=False, particles=0.4, soft=False, vol=0, detail=0, fog=0.02, prepass=True),
    "medium": dict(scale=0.64, shadow=1024, shadow_range=38.0, taps=4, lod=(22.0, 60.0), band=(3.0, 6.0),
                   far=210.0, far_trees=1500, cover=0.55, fern_dist=34.0, debris_dist=16.0, ssao=5, bloom=True,
                   rays=True, refl=0.0, fxaa=True, particles=0.7, soft=True, vol=4, detail=1, fog=0.02, prepass=True),
    "high": dict(scale=0.76, shadow=2048, shadow_range=55.0, taps=9, lod=(30.0, 80.0), band=(4.0, 9.0),
                 far=290.0, far_trees=3000, cover=0.8, fern_dist=45.0, debris_dist=24.0, ssao=6, bloom=True,
                 rays=True, refl=0.5, fxaa=True, particles=1.0, soft=True, vol=6, detail=1, fog=0.02, prepass=True),
    "ultra": dict(scale=0.8, shadow=4096, shadow_range=70.0, taps=9, lod=(40.0, 110.0), band=(5.0, 12.0),
                  far=380.0, far_trees=5000, cover=1.0, fern_dist=60.0, debris_dist=32.0, ssao=8, bloom=True,
                  rays=True, refl=0.75, fxaa=True, particles=1.0, soft=True, vol=8, detail=1, fog=0.02, prepass=True),
}
GROUND_LAYERS = T.SURFACES                       # ep3_<layer>.jpg, in the terrain shader's order
GROUND_FALLBACK = {"grass": (70, 80, 45), "needles": (85, 62, 40), "mud": (60, 48, 36), "rock": (90, 92, 85),
                   "gravel": (110, 100, 85), "dirt": (80, 62, 45)}
GROUND_GAIN = {"grass": (0.52, 0.6, 0.42), "needles": 0.85, "mud": 0.7, "rock": 0.75, "gravel": 0.48, "dirt": 0.75}
SPRAY_LAYER = 8                                  # card array: 8 ground cards, 3 needle sprays, then impostors
IMP_LAYER = 11                                   # + variant (0..3 live conifers, 4 = dead)
NO_FADE = (-2.0, -1.0, 1e9, 2e9)
NEAR, FAR = 0.08, 2600.0
FIRE_COL = np.array([3.2, 1.35, 0.42])
# per-model brightness, matching a scan's albedo to the episode's palette (the asset pass)
MODEL_TINT = {"dead_tree_trunk": 3.0, "fern_02": 2.0, "shrub_03": 1.6}
MAX_JOINTS = 128                                    # rows of the bone-matrix texture
SAMPLERS = {"uLayers": 0, "uBark": 0, "uCards": 0, "uWaterN": 0, "uSrc": 0, "uScene": 0, "uAlbedo": 0,
            "uLayerN": 1, "uRock": 1, "uHeight": 1, "uBloom1": 1,
            "uPlanks": 2, "uRefl": 2, "uBloom2": 2, "uSplatA": 2, "uRays": 3, "uSiding": 3, "uSplatB": 3,
            "uAO": 4, "uJointTex": 4,
            "uShingle": 5, "uDepth": 5, "uNoise": 6, "uShadow": 7,
            "uAsh": 8, "uStars": 8, "uSand": 9}


def _tex_exists(name):
    from .glkit import ROOT
    return (os.environ.get("FORGOTTEN_NO_TEXTURES") != "1"
            and os.path.exists(os.path.join(ROOT, "assets", "textures", name + ".jpg")))


def _stars_texture():
    """The night sky photo (Poly Haven rogland_clear_night, upper hemisphere, zenith in row 0) or a
    black texel (the sky shader then draws its own procedural stars)."""
    if _tex_exists("ep3_stars"):
        try:
            from PIL import Image
            from .glkit import ROOT
            im = Image.open(os.path.join(ROOT, "assets", "textures", "ep3_stars.jpg")).convert("RGB")
            return texture_2d(np.asarray(im, np.uint8), wrap=True), True
        except Exception as exc:
            print(f"[campfire] night sky: {exc}")
    return texture_2d(np.zeros((1, 1, 3), np.uint8), mip=False), False


def _downsample(img):
    """2x2 box filter of an RGBA bake (colour weighted by coverage), alpha cut back to 0/255."""
    a = img.astype(np.float32)
    h, w = a.shape[0] // 2, a.shape[1] // 2
    q = a[: h * 2, : w * 2].reshape(h, 2, w, 2, 4)
    al = q[..., 3:4] / 255.0
    cov = al.sum((1, 3))
    rgb = (q[..., :3] * al).sum((1, 3)) / np.maximum(cov, 1e-6)
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255)
    out[..., 3] = np.where(cov[..., 0] / 4.0 >= 0.5, 255, 0)
    return bleed(out)


class View:
    """What to draw this frame (filled by the episode; defaults = a quiet night at the camp)."""

    def __init__(self):
        self.eye = np.array([L.CAMP[0] - 4.0, 16.0, L.CAMP[1] - 4.0])
        self.target = np.array([L.CAMP[0], 15.2, L.CAMP[1]])
        self.fov = 60.0
        self.time = 0.0
        self.flash = None                 # (pos, dir, intensity) or None
        self.fire_size = 1.0              # 0 = out, 0.3 kindling, 1 good, 1.6 roaring
        self.lights = []                  # up to 4: (pos3, colour3 HDR, range m)
        self.people = []                  # (Character, x, y, z, yaw, extra dict)
        self.tents = []                   # (x, y, z, yaw, kind, yscale[, door open 0..1, lantern 0..1])
        self.logs = []                    # extra log instances: (x, y, z, radius, yaw, length/radius stretch)
        self.models = []                  # extra Poly Haven models: (asset, x, y, z, yaw, scale, emit rgb)
        self.glow = []                    # interaction highlight: dicts (kind, ..., k strength, xray) - _highlight
        self.car = None                   # (x, y, z, yaw) or None
        self.sil = None                   # (x, y, z, strength): a figure's shadow on tent fabric
        self.env = {}                     # time of day: see Env
        self.exposure = 1.55
        self.brightness = 1.0
        self.letterbox = 0.0
        self.aberration = 0.0
        self.grain = 0.035
        self.vignette = 0.55
        self.wind = 0.8
        self.indoors = False              # no rain inside the cabin or the car
        self.porch_lantern = 1.0


# props nobody can make out from 30 m: skipped beyond that
# drawn by the story rather than placed in the level (CampRenderer.preload)
PRELOAD = {"car", "truck", "Lantern_01", "dry_branches_medium_01", "small_plastic_torch", "bolt_action_rifle_7_62",
           "vintage_radio_transceiver", "wooden_crate_01", "metal_jerrycan", "dead_tree_trunk"} | {"kit:" + n for n in (
               "cabin_door cable camera canoe cooler cooler_open dadface dash engine eyes fish_a fish_b flare flaregun float "
               "flood guest hand_wet hanging_rope hoodie log_chunk marshmallow paddle radio_smashed register rod torchstick "
               "walkie wet_patch").split()}
SMALL_MODELS = {"binoculars", "hatchet", "wooden_axe", "pot_enamel_01", "medical_box", "vintage_lighter", "cassette_player",
                "mantel_clock_01", "vintage_oil_lamp", "rubber_boots", "metal_toolbox", "kit:tackle_box", "kit:rod",
                "kit:rope_coil", "kit:calendar", "kit:photo_corner", "kit:wedding", "kit:phone", "kit:keys", "kit:tapes",
                "kit:mugs", "kit:grill_pan", "kit:padlock", "kit:wire_cut", "kit:register", "kit:lake_map", "kit:photo_wall",
                "kit:gun_rack", "WoodenTable_02", "Shelf_01", "vintage_day_bed", "WoodenChair_01", "side_table_01",
                "barrel_stove", "wooden_bucket_01", "kit:carving", "folding_wooden_stool", "plastic_crate_01",
                "kit:radio_ok", "kit:radio_smashed"}


def env_night():
    """Full night (the benchmark's look)."""
    return dict(moon_dir=(0.72, 0.40, 0.56), moon_col=(0.10, 0.13, 0.20), sky_up=(0.010, 0.014, 0.026),
                sky_down=(0.006, 0.006, 0.006), fog_col=(0.006, 0.008, 0.013), fog_p=(0.035, 0.0, 0.10, 0.010),
                glow_dir=(-1.0, 0.1, -0.2), dusk=0.0, dawn=0.0, frost=0.2, wet=0.0, window=(1.0, 0.55, 0.22))


# Every look of the episode, by name (mix_env blends two). "day" = daylight amount, "rain" = rain amount.
def _env(**kw):
    e = env_night()
    e.update(day=0.0, rain=0.0, exposure=1.95, fog_k=1.0, porch=1.0)
    e.update(kw)
    return e


def sky(name):
    W = (0.35, 0.18, 0.07)
    if name == "dusk":
        return _env(**env_dusk(1.0), exposure=2.1)
    if name == "sunset":
        return _env(moon_dir=(-0.93, 0.22, -0.2), moon_col=(1.5, 0.72, 0.3), sky_up=(0.2, 0.19, 0.26),
                    sky_down=(0.07, 0.055, 0.05), fog_col=(0.2, 0.135, 0.115), fog_p=(0.035, 0.0, 0.10, 0.004),
                    dusk=1.0, frost=0.0, exposure=1.5)
    if name == "morning":
        return _env(moon_dir=(0.8, 0.36, -0.45), moon_col=(1.5, 1.15, 0.78), sky_up=(0.27, 0.32, 0.39),
                    sky_down=(0.10, 0.10, 0.085), fog_col=(0.30, 0.32, 0.335), fog_p=(0.05, 0.0, 0.08, 0.0),
                    glow_dir=(0.9, 0.05, -0.45), day=1.0, frost=0.1, window=W, exposure=0.95, porch=0.2, fog_k=0.5)
    if name == "day":
        return _env(moon_dir=(0.35, 0.8, 0.45), moon_col=(2.5, 2.25, 1.85), sky_up=(0.33, 0.43, 0.58),
                    sky_down=(0.11, 0.115, 0.09), fog_col=(0.40, 0.47, 0.53), fog_p=(0.035, 0.0, 0.05, 0.0),
                    day=1.0, frost=0.0, window=W, exposure=0.95, porch=0.15, fog_k=0.35)
    if name == "evening":
        return _env(moon_dir=(-0.9, 0.3, -0.25), moon_col=(2.0, 1.15, 0.5), sky_up=(0.24, 0.25, 0.32),
                    sky_down=(0.09, 0.08, 0.065), fog_col=(0.36, 0.27, 0.21), fog_p=(0.035, 0.0, 0.10, 0.0),
                    day=0.75, frost=0.0, window=(0.7, 0.38, 0.15), exposure=1.15, porch=0.5, fog_k=0.55)
    if name == "grey":
        return _env(moon_dir=(0.3, 0.8, 0.3), moon_col=(0.42, 0.44, 0.46), sky_up=(0.33, 0.36, 0.39),
                    sky_down=(0.10, 0.105, 0.10), fog_col=(0.34, 0.365, 0.385), fog_p=(0.03, 0.0, 0.0, 0.0),
                    day=1.0, frost=0.0, wet=0.4, window=W, exposure=0.95, porch=0.4, fog_k=1.0)
    if name == "rain":
        return _env(moon_dir=(0.3, 0.8, 0.3), moon_col=(0.24, 0.26, 0.28), sky_up=(0.20, 0.225, 0.25),
                    sky_down=(0.06, 0.065, 0.065), fog_col=(0.19, 0.21, 0.225), fog_p=(0.02, 0.0, 0.0, 0.004),
                    day=1.0, frost=0.0, wet=1.0, rain=1.0, exposure=1.1, fog_k=1.6)
    if name == "storm":                                   # the wet end of day 2
        return _env(moon_dir=(0.3, 0.8, 0.3), moon_col=(0.10, 0.11, 0.13), sky_up=(0.085, 0.10, 0.125),
                    sky_down=(0.025, 0.028, 0.03), fog_col=(0.07, 0.085, 0.10), fog_p=(0.02, 0.0, 0.0, 0.006),
                    day=0.8, frost=0.0, wet=1.0, rain=1.0, exposure=2.1, fog_k=1.5)
    if name == "dawn":
        return _env(moon_dir=(0.9, 0.2, -0.45), moon_col=(0.9, 0.5, 0.36), sky_up=(0.15, 0.155, 0.21),
                    sky_down=(0.05, 0.046, 0.046), fog_col=(0.22, 0.185, 0.19), fog_p=(0.05, 0.0, 0.2, 0.004),
                    day=0.55, dawn=0.6, frost=0.3, window=(0.6, 0.35, 0.15), exposure=1.45, fog_k=1.0)
    if name == "fog":                                     # a thick night: the last one
        return _env(fog_k=1.7, fog_col=(0.010, 0.013, 0.018))
    return _env()


def mix_env(a, b, k):
    out = {}
    for key, v in b.items():
        u = a.get(key, v)
        out[key] = tuple(x + (y - x) * k for x, y in zip(u, v)) if isinstance(v, tuple) else u + (v - u) * k
    return out


def env_dusk(k):
    """k = 1 just after sunset (blue hour) .. 0 night."""
    n = env_night()
    lerp = lambda a, b: tuple(x + (y - x) * k for x, y in zip(a, b))
    n.update(moon_col=lerp(n["moon_col"], (0.16, 0.19, 0.30)),
             sky_up=lerp(n["sky_up"], (0.075, 0.09, 0.14)),
             sky_down=lerp(n["sky_down"], (0.02, 0.018, 0.016)),
             fog_col=lerp(n["fog_col"], (0.05, 0.055, 0.085)),
             fog_p=lerp(n["fog_p"], (0.035, 0.0, 0.05, 0.006)),
             dusk=k, frost=0.2 * (1.0 - k))
    return n


class CampRenderer:
    def __init__(self, world, tier="medium", retro=False):
        self.world = world
        self.tier_name = None
        self.retro = None
        self.size = None
        self.time = 0.0
        self._programs()
        self._textures()
        self._meshes()
        self._bake_impostors()
        self._particles()
        self.ubos = []
        for _ in range(6):                     # a ring of uniform buffers: never rewrite one in use
            u = int(gl.glGenBuffers(1))
            gl.glBindBuffer(gl.GL_UNIFORM_BUFFER, u)
            gl.glBufferData(gl.GL_UNIFORM_BUFFER, G.FRAME_FLOATS * 4, None, gl.GL_DYNAMIC_DRAW)
            self.ubos.append(u)
        self.ubo_i = 0
        self._refl_ready = False
        self._model_cache = {}
        self._model_m = {}                 # (x, y, z, yaw, scale) -> matrix
        self._char_cache = {}
        self.targets_ok = False
        self.configure(tier, retro, (1280, 720))

    def preload(self, chars=()):
        """Load every model and animation now, behind the loading card: read from disk when they first came
        into range they froze the walk for up to 1.7 s each."""
        for asset in sorted({m[0] for m in self.world.level.models} | PRELOAD):
            self._model(asset)
        for char in chars:
            if getattr(char, "keys", None) is None:
                continue
            self._char_vaos(char.keys)
            self._char_texture(getattr(char, "texture", None))
            model = getattr(char, "model", None)
            for clip in (model.clips if model is not None else ()):
                model._baked(clip)

    # ------------------------------------------------------------------ setup
    def _programs(self):
        P = compile_program
        sm = SAMPLERS
        self.p_terrain = P(G.TERRAIN_VERT, G.TERRAIN_FRAG, sm)
        # trees and cards: alpha / LOD-dither tested and shaded; DEPTH_ONLY = the cheap depth pre-pass
        self.p_tree = P(G.TREE_VERT, G.variant(G.TREE_FRAG, "ALPHA_TEST"), sm)
        self.p_card = P(G.CARD_VERT, G.variant(G.CARD_FRAG, "ALPHA_TEST"), sm)
        self.p_tree_pre = P(G.TREE_VERT, G.depth_only(G.TREE_FRAG), sm)
        self.p_card_pre = P(G.CARD_VERT, G.depth_only(G.CARD_FRAG), sm)
        self.p_prop = P(G.PROP_VERT, G.PROP_FRAG, sm)
        self.p_model = P(G.MODEL_VERT, G.MODEL_FRAG, sm)
        self.p_skin = P(G.SKIN_VERT, G.SKIN_FRAG, sm)
        # the interaction highlight: one rim-light fragment shader over three kinds of geometry
        self.p_glow_prop = P(G.PROP_VERT, G.GLOW_FRAG, sm)
        self.p_glow_model = P(G.MODEL_VERT, G.GLOW_FRAG, sm)
        self.p_glow_skin = P(G.SKIN_VERT, G.GLOW_FRAG, sm)
        self.glow_mesh = {}                  # interaction id -> Mesh of its campground pieces
        self.p_shadow = P(G.SHADOW_VERT, G.SHADOW_FRAG, sm)
        self.p_shadow_skin = P(G.SHADOW_SKIN_VERT, G.SHADOW_FRAG, sm)
        self.p_sky = P(G.SKY_VERT, G.SKY_FRAG, sm)
        self.p_water = P(G.WATER_VERT, G.WATER_FRAG, sm)
        self.p_part = P(G.PARTICLE_VERT, G.PARTICLE_FRAG, sm)
        fs = G.FULLSCREEN_VERT
        self.p_ssao = P(fs, G.SSAO_FRAG, sm)
        self.p_aoblur = P(fs, G.BLUR_AO_FRAG, sm)
        self.p_bright = P(fs, G.BRIGHT_FRAG, sm)
        self.p_blur = P(fs, G.BLUR_FRAG, sm)
        self.p_raysrc = P(fs, G.RAYSRC_FRAG, sm)
        self.p_rays = P(fs, G.GODRAY_FRAG, sm)
        self.p_comp = P(fs, G.COMPOSITE_FRAG, sm)
        self.p_fxaa = P(fs, G.FXAA_FRAG, sm)
        self.p_bake = P(G.BAKE_VERT, G.BAKE_FRAG, sm)
        self.p_bake_card = P(G.BAKE_CARD_VERT, G.BAKE_CARD_FRAG, sm)
        self.p_canary = P(G.CANARY_VERT, G.CANARY_FRAG, sm)
        self.empty_vao = gl.glGenVertexArrays(1)

    def _textures(self):
        imgs = []
        for n in GROUND_LAYERS:                  # colour in rgb, a height map (from brightness) in alpha
            a = load_tex("ep3_" + n, GROUND_FALLBACK[n], 1024).astype(np.float32)
            lum = a.mean(-1)
            lo, hi = np.percentile(lum, (3, 97))
            h = np.clip((lum - lo) / max(hi - lo, 1.0), 0.0, 1.0) * 255.0
            rgb = np.clip(a * np.asarray(GROUND_GAIN[n], np.float32), 0, 255)   # a gain or an rgb tint
            imgs.append(np.concatenate([rgb, h[..., None]], -1).astype(np.uint8))
        self.t_layers = texture_array(imgs)
        self.t_layer_n = texture_array([load_normal("ep3_" + n, 512) for n in GROUND_LAYERS])
        sa, sb = self.world.splat.textures()
        self.t_splat_a = texture_2d(sa, mip=False, wrap=False)
        self.t_splat_b = texture_2d(sb, mip=False, wrap=False)
        self.t_bark = texture_2d(load_tex("pinebark"))
        self.t_rock = texture_2d(load_tex("cracked"))
        self.t_planks = texture_2d(load_tex("planks"))
        # the cabin's board siding (Poly Haven wood_trunk_wall, asset pass); the Ep1 planks if it is missing
        siding = "ep3_logwall" if _tex_exists("ep3_logwall") else "darkwood"
        self.t_siding = texture_2d(load_tex(siding, (70, 52, 38), 1024 if siding == "ep3_logwall" else 512))
        # ground decals: ash round the fire pit, damp sand along the lake shore (prop kinds 27, 28)
        self.t_ash = texture_2d(load_tex("ep3_ash", (52, 44, 38)))
        self.t_sand = texture_2d(load_tex("ep3_sand", (96, 86, 70)))
        self.t_stars, self.stars_on = _stars_texture()
        self.t_shingle = texture_2d(load_tex("shingle", (40, 38, 36)))
        self.t_noise = texture_2d((tile_noise(256) * 255).astype(np.uint8))
        self.t_waterN = texture_2d(water_normals())
        self.t_black = texture_2d(np.zeros((4, 4, 3), np.uint8), mip=False)
        self.t_white = texture_2d(np.full((4, 4), 255, np.uint8), mip=False)
        self.t_white3 = texture_2d(np.full((4, 4, 3), 255, np.uint8), mip=False)
        hf = self.world.hf
        self.t_height = texture_2d(hf.h.astype(np.float32), mip=False, wrap=False, internal=gl.GL_R32F,
                                   fmt=gl.GL_RED, dtype=gl.GL_FLOAT)
        self.t_joints = {}

    def _meshes(self):
        W = self.world
        (iv, ii), (ov, oi) = T.terrain_meshes(W.hf)
        self.terrain = Indexed(iv, ii)
        self.horizon = Indexed(ov, oi)
        V = range(T.TREE_VARIANTS)
        self.bark = [[Mesh(T.conifer_bark(v, lod)) for lod in (0, 1)] for v in V]       # trunk + dark core
        self.branches = [[Mesh(T.conifer_cards(v, lod)) for lod in (0, 1)] for v in V]  # needle cards
        self.shadow_tree = [Mesh(T.conifer_bark(v, 1, core=0.8)) for v in V]          # fuller core: casts
        self.pine_var = np.clip(np.floor(W.pines[:, 6]).astype(np.int64), 0, T.TREE_VARIANTS - 1)
        self.pine_rows = np.concatenate([W.pines, self.pine_var[:, None].astype(np.float32)], 1)  # + variant
        self.sph_pines = T.tree_spheres(W.pines)
        self.sph_dead = T.tree_spheres(W.dead)
        self.deadm = Mesh(T.dead_tree_mesh())
        self.imp = Mesh(T.impostor_quads())
        self.card = Mesh(T.card_mesh(3))
        self.flat = Mesh(T.flat_card_mesh())
        self.rock = Mesh(T.rock_mesh(1))
        self.log = Mesh(T.log_mesh(10))
        self.kit = Mesh(W.level.kit)
        self.kit.set_instances(np.array([[0, 0, 0, 1, 0, 1, 0, 1]], np.float32))
        self.tent = {k: Mesh(TN.body(k)) for k in TN.KINDS}              # tents.py: dome / ridge
        self.tent_door = {}                                               # (kind, open level) -> Mesh
        self.rock.set_instances(W.rocks)
        self.static_logs = W.logs
        self.pebble = Mesh(T.rock_mesh(0))                   # near-only detail: pebbles, fallen branches
        self.twig = Mesh(T.log_mesh(5))
        self.near_detail = (np.zeros((0, 8), np.float32),) * 2
        lx0, lx1 = T.LAKE_C[0] - T.LAKE_R[0] * 1.3, T.LAKE_C[0] + T.LAKE_R[0] * 1.3
        lz0, lz1 = T.LAKE_C[1] - T.LAKE_R[1] * 1.3, T.LAKE_C[1] + T.LAKE_R[1] * 1.3
        q = np.array([[lx0, 0, lz0], [lx0, 0, lz1], [lx1, 0, lz0], [lx1, 0, lz0], [lx0, 0, lz1], [lx1, 0, lz1]], np.float32)
        q = np.concatenate([q, np.tile([0, 1, 0, 0, 0], (6, 1))], 1).astype(np.float32)
        self.water = Mesh(q, instanced=False)
        self.far = np.zeros((0, 8), np.float32)
        self.sph_far = T.tree_spheres(self.far)
        cube =T.box_tris((0.0, 0.5, 0.0), (1.0, 1.0, 1.0), 0, 1.0)
        cube[:, 6:8] = 0.5
        self.cube = self._upload_model(cube)

    def _bake_impostors(self):
        """Render every conifer variant (branch cards included) and the dead tree from the side into
        textures: the far LOD. Baked at 2x and averaged down, so the far forest is not aliased."""
        size = 512
        cards = [c[::-1].copy() for c in cached_images("cards", card_images, size)]
        sprays = [c[::-1].copy() for c in cached_images("sprays", spray_images, size)]
        t_sprays = texture_array(sprays)
        big = size * 2
        tgt = Target(big, big, color=gl.GL_RGBA8, depth="buffer")
        vp = ortho(-0.32, 0.32, 0.0, 1.0, -2, 2) @ look_at((0, 0, 1), (0, 0, 0))
        imgs = []
        jobs = [(self.bark[v][0], self.branches[v][0], T.CROWNS[v]["tex"]) for v in range(T.TREE_VARIANTS)]
        jobs.append((self.deadm, None, 0))
        for bark, branches, tex in jobs:
            tgt.bind()
            gl.glClearColor(0, 0, 0, 0)
            gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
            gl.glEnable(gl.GL_DEPTH_TEST)
            gl.glDisable(gl.GL_CULL_FACE)
            self.p_bake.use()
            self.p_bake.m4("uVP", vp)
            self._bind(6, self.t_noise)
            gl.glBindVertexArray(bark.vao)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, bark.count)
            if branches is not None:
                p = self.p_bake_card.use()
                p.m4("uVP", vp)
                p.f("uLayer", float(tex))
                self._bind(0, t_sprays, gl.GL_TEXTURE_2D_ARRAY)
                gl.glBindVertexArray(branches.vao)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, branches.count)
            data = gl.glReadPixels(0, 0, big, big, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)
            imgs.append(_downsample(np.frombuffer(data, np.uint8).reshape(big, big, 4)))
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glClearColor(0, 0, 0, 1)
        self.t_cards = texture_array(cards + sprays + imgs)

    def _particles(self):
        n = 4100
        seeds = np.arange(n, dtype=np.float32) * 1.618 + 0.5
        self.part_vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.part_vao)
        vbo = gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, seeds.nbytes, seeds, gl.GL_STATIC_DRAW)
        gl.glVertexAttribPointer(1, 1, gl.GL_FLOAT, gl.GL_FALSE, 4, ctypes.c_void_p(0))
        gl.glEnableVertexAttribArray(1)
        gl.glVertexAttribDivisor(1, 1)
        # keep one per-vertex array in every instanced VAO (UHD 630: instance-only input draws nothing)
        corners = np.array([-1, -1, 1, -1, 1, 1, -1, -1, 1, 1, -1, 1], np.float32)
        cbo = gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, cbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, corners.nbytes, corners, gl.GL_STATIC_DRAW)
        gl.glVertexAttribPointer(0, 2, gl.GL_FLOAT, gl.GL_FALSE, 8, ctypes.c_void_p(0))
        gl.glEnableVertexAttribArray(0)
        gl.glBindVertexArray(0)

    def configure(self, tier, retro, size):
        """Pick a quality tier / the retro look / the window size; rebuild targets only on a change."""
        tier = tier if tier in TIERS else "medium"
        size = (max(1, int(size[0])), max(1, int(size[1])))
        if (tier, bool(retro), size) == (self.tier_name, self.retro, self.size):
            return
        changed_tier = tier != self.tier_name
        self.tier_name, self.retro, self.size = tier, bool(retro), size
        t = self.tier = dict(TIERS[tier])
        if self.retro:
            t.update(dict(ssao=0, bloom=False, rays=False, fxaa=False, refl=0.0, vol=0))
        if changed_tier:
            self.far = T.scatter_far_trees(t["far_trees"]) if t["far_trees"] else np.zeros((0, 8), np.float32)
            if len(self.far):
                self.far[:, 7] = IMP_LAYER + np.clip(np.floor(self.far[:, 6]), 0, T.TREE_VARIANTS - 1)
            self.sph_far = T.tree_spheres(self.far)
            p = t["particles"]
            self.part_counts = {0: 16, 1: int(220 * p), 2: int(48 * p) + 6, 3: int(4000 * p), 4: int(44 * p) + 6}
        self._targets()

    def _targets(self):
        t = self.tier
        win_w, win_h = self.size
        if self.retro:
            sh = 240
            sw = int(round(win_w * sh / win_h))
        else:
            sw, sh = max(1, int(win_w * t["scale"])), max(1, int(win_h * t["scale"]))
        self.sw, self.sh = sw, sh
        self.scene = Target(sw, sh, gl.GL_RGBA16F, depth="texture")
        self.depth_copy = Target(sw, sh, None, depth="texture") if t["soft"] else None
        self.ldr = Target(sw, sh, gl.GL_RGBA8, linear=not self.retro)
        hw, hh = max(1, sw // 2), max(1, sh // 2)
        self.ao_a = Target(hw, hh, gl.GL_R8) if t["ssao"] else None
        self.ao_b = Target(hw, hh, gl.GL_R8) if t["ssao"] else None
        self.bright = Target(hw, hh, gl.GL_RGBA16F) if t["bloom"] else None
        qw, qh = max(1, sw // 4), max(1, sh // 4)
        ew, eh = max(1, sw // 8), max(1, sh // 8)
        self.bq = [Target(qw, qh, gl.GL_RGBA16F), Target(qw, qh, gl.GL_RGBA16F)] if t["bloom"] else None
        self.be = [Target(ew, eh, gl.GL_RGBA16F), Target(ew, eh, gl.GL_RGBA16F)] if t["bloom"] else None
        self.rays_src = Target(qw, qh, gl.GL_RGBA16F) if t["rays"] else None
        self.rays = Target(qw, qh, gl.GL_RGBA16F) if t["rays"] else None
        self.shadow = Target(t["shadow"], t["shadow"], None, depth="texture", compare=True) if t["shadow"] else None
        if t["refl"] > 0:
            self.refl = Target(max(1, int(sw * t["refl"])), max(1, int(sh * t["refl"])), gl.GL_RGBA16F, depth="buffer")
        else:
            self.refl = None
        self._refl_ready = False
        # (old targets are left to the driver: a tier change happens a handful of times per session)

    # ------------------------------------------------------------------ uploads
    def _upload_model(self, tris):
        tris = np.ascontiguousarray(tris, np.float32)
        vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(vao)
        vbo = gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, tris.nbytes, tris, gl.GL_STATIC_DRAW)
        for loc, size, off in ((0, 3, 0), (1, 3, 12), (2, 2, 24)):
            gl.glVertexAttribPointer(loc, size, gl.GL_FLOAT, gl.GL_FALSE, 32, ctypes.c_void_p(off))
            gl.glEnableVertexAttribArray(loc)
        gl.glBindVertexArray(0)
        return vao, len(tris)

    def _model(self, asset):
        """[(vao, count, texture, rough)] for a Poly Haven model (or the car), uploaded once."""
        if asset in self._model_cache:
            return self._model_cache[asset]
        parts = []
        try:
            if asset in ("car", "truck"):
                from .. import vehicles
                tris = vehicles.fitted(asset)
                if tris is not None:
                    img = load_tex_png(asset + "_paint")
                    tex = texture_2d(img[::-1].copy(), nearest=False) if img is not None else self.t_white3
                    vao, n = self._upload_model(tris)
                    parts.append((vao, n, tex, 0.45))
            elif asset.startswith("kit:"):                # hand-built props and pictures (kitparts.py)
                from . import kitparts
                for tris, img, rough in kitparts.parts(asset[4:]):
                    vao, n = self._upload_model(tris)
                    parts.append((vao, n, texture_2d(img), rough))
            else:
                from .. import props, textures
                for material, colour, tris in props.load(asset) or []:
                    info = textures.model_material(material) or {}
                    img = textures.load_model_texture(info["path"]) if info.get("path") else None
                    if img is not None and max(img.shape[:2]) > 1024:          # 1K is plenty for small props
                        step = int(math.ceil(max(img.shape[:2]) / 1024))
                        img = np.ascontiguousarray(img[::step, ::step])
                    tex = texture_2d(img) if img is not None else self.t_white3
                    vao, n = self._upload_model(tris)
                    parts.append((vao, n, tex, 0.8))
        except Exception as exc:                          # a broken prop: skip it, keep running
            print(f"[campfire] could not load model {asset}: {exc}")
        self._model_cache[asset] = parts
        return parts

    def _char_vaos(self, keys):
        if keys in self._char_cache:
            return self._char_cache[keys]
        from .. import models
        out = []
        for key, skin in ((keys[0], 0.0), (keys[1], 1.0)):
            if key is None:
                continue
            data = np.ascontiguousarray(models.SKINNED[key], np.float32)
            textured = data.shape[1] >= 19                  # a real model: + uv, drawn with its texture
            stride = data.shape[1] * 4
            vao = gl.glGenVertexArrays(1)
            gl.glBindVertexArray(vao)
            vbo = gl.glGenBuffers(1)
            gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
            gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_STATIC_DRAW)
            attrs = [(0, 3, 0), (1, 3, 12), (2, 3, 24), (4, 4, 36), (5, 4, 52)] + ([(3, 2, 68)] if textured else [])
            for loc, size, off in attrs:
                gl.glVertexAttribPointer(loc, size, gl.GL_FLOAT, gl.GL_FALSE, stride, ctypes.c_void_p(off))
                gl.glEnableVertexAttribArray(loc)
            out.append((vao, len(data), 2.0 if textured else skin))
        gl.glBindVertexArray(0)
        self._char_cache[keys] = out
        return out

    def _char_texture(self, path):
        """A character model's photo texture (mipmapped), loaded once; grey if missing."""
        cache = self.__dict__.setdefault("_char_tex", {})
        if path not in cache:
            img = None
            if path and os.path.exists(path):
                try:
                    from PIL import Image
                    im = Image.open(path).convert("RGB")
                    # glTF uv: v = 0 is the image's top row = the first row uploaded (no flip)
                    img = np.ascontiguousarray(np.asarray(im, np.uint8))
                except Exception as exc:
                    print(f"[campfire] character texture {path}: {exc}")
            if img is None:
                img = np.full((4, 4, 3), 140, np.uint8)
            cache[path] = texture_2d(img)
        return cache[path]

    def _joint_tex(self, i, J):
        t = self.t_joints.get(i)
        if t is None:
            t = self.t_joints[i] = gl.glGenTextures(1)
            gl.glBindTexture(gl.GL_TEXTURE_2D, t)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA32F, 4, MAX_JOINTS, 0, gl.GL_RGBA, gl.GL_FLOAT, None)
            for p in (gl.GL_TEXTURE_MIN_FILTER, gl.GL_TEXTURE_MAG_FILTER):
                gl.glTexParameteri(gl.GL_TEXTURE_2D, p, gl.GL_NEAREST)
        J = np.asarray(J[:MAX_JOINTS], np.float32)
        cols = np.ascontiguousarray(J.transpose(0, 2, 1).reshape(len(J), 16))
        gl.glBindTexture(gl.GL_TEXTURE_2D, t)
        gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, 4, len(J), gl.GL_RGBA, gl.GL_FLOAT, cols)
        return t

    # ------------------------------------------------------------------ per frame
    def _ubo(self, v, view, proj, eye, shadow_mat, clip=(0.0, 0.0, 0.0, 1.0), target=(1, 1)):
        t = self.tier
        e = v.env or env_night()
        vp = proj @ view
        mats = [view, proj, vp, shadow_mat, np.linalg.inv(vp)]
        flick = 0.82 + 0.1 * math.sin(self.time * 7.3) + 0.08 * math.sin(self.time * 17.9 + 1.3)
        fs = max(0.0, v.fire_size)
        fire = FIRE_COL * flick * min(1.6, fs) * (0.7 if fs < 0.5 else 1.0)
        if v.flash is not None:
            fpos, fdir, fint = v.flash
        else:
            fpos, fdir, fint = eye, (0.0, 0.0, -1.0), 0.0
        md = np.asarray(e["moon_dir"], float)
        md = md / np.linalg.norm(md)
        gd = np.asarray(e["glow_dir"], float)
        gd = gd / np.linalg.norm(gd)
        dawn = e.get("dawn", 0.0)
        sil = v.sil if v.sil is not None else (0.0, -100.0, 0.0, 0.0)
        vecs = [
            (*eye, self.time),
            (*md, 1.0 if self.shadow is not None else 0.0),
            (*np.asarray(e["moon_col"]) * (1.0 + dawn), 1.0 / t["shadow"] if t["shadow"] else 0.0),
            (*e["sky_up"], e.get("frost", 0.2)),
            (*e["sky_down"], e.get("wet", 0.0)),
            (*e["fog_col"], t["fog"] * e.get("fog_k", 1.0)),
            tuple(e["fog_p"]),
            (*self.world.fire, 16.0 * max(0.35, min(1.4, fs)) if fs > 0.0 else 0.0),
            (*fire, flick),
            (*fpos, fint),
            (*fdir, math.cos(math.radians(21.0))),
            (1.0, 0.93, 0.8, math.cos(math.radians(7.0))),
            (0.8, 0.6, 0.5 * v.wind, 0.8),
            (float(t["taps"]), 1.0 if self.retro else 0.0, dawn, float(t["vol"])),
            clip,
            (target[0], target[1], 1.0 / target[0], 1.0 / target[1]),
            (*gd, -e["day"] if e.get("day", 0.0) > 0.01 else e.get("dusk", 0.0)),
            tuple(sil),
        ]
        lights = list(v.lights[:4])
        pos = [(*l[0], l[2]) for l in lights] + [(0.0, 0.0, 0.0, 0.0)] * (4 - len(lights))
        col = [(*l[1], 0.0) for l in lights] + [(0.0, 0.0, 0.0, 0.0)] * (4 - len(lights))
        vec_arr = np.array(vecs + pos + col, np.float32)
        mat_arr = np.array([np.asarray(m, np.float64).T for m in mats], np.float32).reshape(-1)
        data = np.concatenate([mat_arr, vec_arr.reshape(-1)]).astype(np.float32)
        FRAME.mats = [np.ascontiguousarray(np.asarray(m, np.float32)) for m in mats]
        FRAME.vecs = np.ascontiguousarray(vec_arr[: len(G.FRAME_VECS)])
        FRAME.version += 1
        ubo = self.ubos[self.ubo_i % len(self.ubos)]
        self.ubo_i += 1
        gl.glBindBuffer(gl.GL_UNIFORM_BUFFER, ubo)
        gl.glBufferSubData(gl.GL_UNIFORM_BUFFER, 0, data.nbytes, data)
        gl.glBindBufferBase(gl.GL_UNIFORM_BUFFER, 0, ubo)

    def _shadow_matrix(self, eye, fwd, moon_dir):
        t = self.tier
        R = t["shadow_range"]
        center = eye + fwd * R * 0.55
        light_view = look_at(center + moon_dir * 250.0, center, (0.0, 1.0, 0.0))
        texel = 2 * R / t["shadow"]
        c = light_view @ np.append(center, 1.0)
        snap = np.array([math.floor(c[0] / texel) * texel - c[0], math.floor(c[1] / texel) * texel - c[1], 0, 0])
        proj = ortho(-R, R, -R, R, 1.0, 520.0)
        return proj @ translate(*snap[:3]) @ light_view, center

    def _fades(self, reflection=False):
        """uFade for (lod0, lod1, impostors): see glsl.FADE_VS."""
        if reflection:
            return NO_FADE, NO_FADE, NO_FADE
        (e0, e1), (b0, b1) = self.tier["lod"], self.tier["band"]
        return ((-2.0, -1.0, e0 - b0, e0 + b0), (e0 - b0, e0 + b0, e1 - b1, e1 + b1),
                (e1 - b1, e1 + b1, 1e9, 2e9))

    def _split(self, eye, vp, far_scale=1.0, reflection=False):
        """This frame's instances: live conifers per (lod, variant), dead trees, impostors, ground cards,
        flat debris. Near trees first (less overdraw)."""
        t = self.tier
        W = self.world
        planes = T.frustum_planes(vp)
        far = t["far"] * far_scale
        band = (0.0, 0.0) if reflection else t["band"]
        lod0, lod1, imp = T.split_lods(self.pine_rows, eye, planes, t["lod"], far, band, self.sph_pines)
        if reflection:
            imp = np.concatenate([lod0, lod1, imp])
            lod0, lod1 = lod0[:0], lod1[:0]
        lods = [[l[l[:, 8] == v, :8] for v in range(T.TREE_VARIANTS)] for l in (lod0, lod1)]
        imp = imp[:, :8].copy()
        imp[:, 7] = IMP_LAYER + imp[:, 6] // 1.0
        e1, b1 = t["lod"][1], band[1]
        dead, _, dimp = T.split_lods(W.dead, eye, planes, (e1, e1), far, (b1, b1), self.sph_dead)
        if reflection:
            dimp, dead = np.concatenate([dead, dimp]), dead[:0]
        dimp = dimp.copy()
        dimp[:, 7] = IMP_LAYER + T.TREE_VARIANTS
        parts = [imp, dimp]
        if len(self.far):
            parts.append(T.split_lods(self.far, eye, planes, (0, 0), 1e9, spheres=self.sph_far)[2])
        imp = np.concatenate(parts)
        ground = debris = W.cover[:0]
        if not reflection:
            g = W.cover_index.near(eye[0], eye[2], t["fern_dist"], t["cover"])
            if len(g):
                g = g[T.sphere_visible(planes, g[:, 0:3].astype(np.float64), g[:, 3].astype(np.float64))]
            ground = g
            if t["debris_dist"] > 0:
                debris = W.debris_index.near(eye[0], eye[2], t["debris_dist"], t["cover"])
            reach = max(t["fern_dist"], 24.0)
            self.near_detail = (W.pebble_index.near(eye[0], eye[2], reach * 0.8),
                                W.branch_index.near(eye[0], eye[2], reach * 1.2))
        else:
            self.near_detail = (W.pebbles[:0], W.branches[:0])
        return dict(lods=lods, dead=dead, imp=imp, ground=ground, debris=debris)

    def _logs(self, v):
        if not v.logs:
            return self.static_logs
        extra = np.array([[x, y, z, r, -yaw, st, 0.0, 0.0] for x, y, z, r, yaw, st in v.logs], np.float32)
        return np.concatenate([self.static_logs, extra])

    def _bind(self, unit, tex, target=None):
        gl.glActiveTexture(gl.GL_TEXTURE0 + unit)
        gl.glBindTexture(target or gl.GL_TEXTURE_2D, tex)

    def _draw_props(self, v, shadow=False):
        """The kit (campground), rocks, logs, tents. In the shadow pass the shadow program is bound."""
        self.rock.draw()
        self.log.set_instances(self._logs(v))
        self.log.draw()
        self.kit.draw()
        if not shadow:                                        # too small to cast a moon shadow
            pebbles, twigs = self.near_detail
            if len(pebbles):
                self.pebble.set_instances(pebbles)
                self.pebble.draw()
            if len(twigs):
                self.twig.set_instances(twigs)
                self.twig.draw()
        bodies, doors = {}, {}
        for t in v.tents:
            x, y, z, yaw, kind, ys = t[:6]
            if ys <= 0.02:
                continue
            open_ = t[6] if len(t) > 6 else 1.0
            lamp = t[7] if len(t) > 7 else 0.0
            inst = (x, y, z, 1.0, -yaw, 1.0, lamp, ys)
            bodies.setdefault(int(kind), []).append(inst)
            doors.setdefault((int(kind), TN.door_level(open_)), []).append(inst)
        for k, inst in bodies.items():
            self.tent[k].set_instances(np.array(inst, np.float32))
            self.tent[k].draw()
        for (k, level), inst in doors.items():
            mesh = self.tent_door.get((k, level))
            if mesh is None:
                mesh = self.tent_door[(k, level)] = Mesh(TN.door(k, level / (TN.DOOR_LEVELS - 1)))
            mesh.set_instances(np.array(inst, np.float32))
            mesh.draw()

    def _model_list(self, v):
        porch = getattr(v, "porch_lantern", 1.0)
        out = [(m[0], m[1], m[2], m[3], m[4], m[5],
                (0.9 * porch, 0.55 * porch, 0.2 * porch) if m[0] == "Lantern_01" else None) + tuple(m[6:])
               for m in self.world.level.models]
        out += list(v.models)
        if v.car is not None:
            x, y, z, yaw = v.car
            out.append(("car", x, y, z, yaw, 1.0, None))
        return out

    def _sky(self):
        p = self.p_sky.use()
        self._bind(6, self.t_noise)
        self._bind(8, self.t_stars)
        p.f("uStarsOn", 1.0 if self.stars_on else 0.0)
        self._fullscreen()

    def _draw_models(self, v, prog, shadow=False, eye=None, ahead=None):
        for item in self._model_list(v):
            asset, x, y, z, yaw, s, emit = item[:7]
            pitch = item[7] if len(item) > 7 else 0.0           # a hand-held model tilts with your view
            if eye is not None and not asset.startswith("kit:trail"):
                dx, dz = x - eye[0], z - eye[2]
                if dx * dx + dz * dz > (140.0 if asset == "car" or s > 3.0 else 75.0) ** 2:
                    continue
                if ahead is not None and asset != "car":
                    d2, along = dx * dx + dz * dz, dx * ahead[0] + dz * ahead[2]
                    if along < -5.0 or d2 > 60.0 and along < 0.45 * math.sqrt(d2):
                        continue                                # behind you or well out of view
                    if d2 > 900.0 and s <= 1.0 and asset in SMALL_MODELS:
                        continue                                # a mug at 30 m is less than a pixel
            place = (x, y, z, yaw, s)
            m = None if pitch else self._model_m.get(place)
            if m is None and not pitch:
                m = translate(x, y, z) @ rot_y(yaw) @ np.diag([s, s, s, 1.0])
                if len(self._model_m) > 600:
                    self._model_m.clear()
                self._model_m[place] = m
            if pitch:
                c, sn = math.cos(pitch), math.sin(pitch)
                m = translate(x, y, z) @ rot_y(yaw) @ np.array(
                    [[1, 0, 0, 0], [0, c, -sn, 0], [0, sn, c, 0], [0, 0, 0, 1.0]]) @ np.diag([s, s, s, 1.0])
            prog.m4("uModelS" if shadow else "uModel", m)
            k = MODEL_TINT.get(asset, 1.0)
            for vao, n, tex, rough in self._model(asset):
                if not shadow:
                    self._bind(0, tex)
                    prog.f("uTint", k, k, k, rough)
                    e = emit or (0.0, 0.0, 0.0)
                    prog.f("uEmit", float(e[0]), float(e[1]), float(e[2]), 0.0)
                gl.glBindVertexArray(vao)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, n)
                STATS.draws += 1
        # boxes attached to people (caps, aprons): unit cubes
        if not shadow:
            self._bind(0, self.t_white3)
        for i, (char, x, y, z, yaw, extra) in enumerate(v.people):
            for b in self._person_boxes(char, x, y, z, yaw, extra):
                m = np.asarray(b["model"], np.float64) @ translate(0.0, -0.5, 0.0)
                prog.m4("uModelS" if shadow else "uModel", m)
                if not shadow:
                    tint = b["tint"]
                    prog.f("uTint", float(tint[0]), float(tint[1]), float(tint[2]), 0.9)
                    prog.f("uEmit", 0.0, 0.0, 0.0, 0.0)
                gl.glBindVertexArray(self.cube[0])
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, self.cube[1])

    @staticmethod
    def _person_boxes(char, x, y, z, yaw, extra):
        objs = char.render(x, y, z, yaw, extra.get("head_turn", 0.0), extra.get("head_tilt", 0.0))
        return [o for o in objs if "skin" not in o]

    def _draw_people(self, v, prog, shadow=False):
        for i, (char, x, y, z, yaw, extra) in enumerate(v.people):
            if char.keys is None:
                continue
            _, J = char.joints(extra.get("head_turn", 0.0), extra.get("head_tilt", 0.0))
            s = char.scale
            m = translate(x, y, z) @ rot_y(yaw)
            if extra.get("flip"):                              # hanging by the ankle (the snare)
                m = m @ np.diag([-1.0, -1.0, 1.0, 1.0])
            prog.m4("uModel", m @ np.diag([s, s, s, 1.0]))
            if not shadow:
                prog.f("uFx", *(float(q) for q in extra.get("fx", (0.0, 0.0, 0.0))), 0.0)
            tex = self._joint_tex(i, J) if not shadow else self.t_joints[i]
            self._bind(4, tex)
            for vao, count, skin in self._char_vaos(char.keys):
                if not shadow:
                    prog.f("uSkin", skin)
                    if skin > 1.5:
                        self._bind(0, self._char_texture(getattr(char, "texture", None)))
                gl.glBindVertexArray(vao)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, count)
                STATS.draws += 1

    def _vegetation(self, S, reflection, pre, single=False):
        """Terrain, conifers (trunk + dark core, then the needle cards), impostors, ground cards and debris.
        pre=True: the depth pre-pass (cheap shaders: alpha test / LOD dither, depth only; uploads the
        instances). pre=False: the shading pass over the same draws (depth writes off, so it shades each
        visible pixel once). single=True: no pre-pass (the lake reflection).
        The shading pass still alpha-tests and uses LEQUAL against a pre-pass pushed back one depth
        unit: the Intel driver does not give two programs bit-identical depth, so an EQUAL test left
        black dots. Depth writes are off in it, so the early depth test still rejects hidden pixels."""
        t = self.tier
        f0, f1, fi = self._fades(reflection)

        def draw(mesh, inst):
            if pre or single:
                mesh.set_instances(inst)
            mesh.draw(len(inst))

        def pick(depth, shade):
            return depth if pre else shade
        if pre:
            gl.glEnable(gl.GL_POLYGON_OFFSET_FILL)
            gl.glPolygonOffset(0.0, 1.0)
        pt = pick(self.p_tree_pre, self.p_tree).use()
        self._bind(0, self.t_bark)
        gl.glDisable(gl.GL_CULL_FACE)
        for lod, fade in ((0, f0), (1, f1)):               # near trees first: they hide costly ground
            pt.f("uFade", *fade)
            for var, inst in enumerate(S["lods"][lod]):
                if len(inst):
                    draw(self.bark[var][lod], inst)
        pt.f("uFade", *(NO_FADE if reflection else (-2.0, -1.0) + f1[2:]))
        if len(S["dead"]):
            draw(self.deadm, S["dead"])
        pc = pick(self.p_card_pre, self.p_card).use()
        self._bind(0, self.t_cards, gl.GL_TEXTURE_2D_ARRAY)
        pc.i("uMode", 2)
        for lod, fade in ((0, f0), (1, f1)):
            pc.f("uFade", *fade)
            for var, inst in enumerate(S["lods"][lod]):
                if len(inst):
                    pc.f("uLayer", float(SPRAY_LAYER + T.CROWNS[var]["tex"]))
                    draw(self.branches[var][lod], inst)
        gl.glEnable(gl.GL_CULL_FACE)
        gl.glFrontFace(gl.GL_CW if reflection else gl.GL_CCW)
        if not pre:
            # the ground is not in the pre-pass (180k triangles, no cut-outs, so the early depth test
            # already skips what the trees hide): draw it once here with a normal depth test. Anything
            # the pre-pass put behind a hill then fails its depth test below, which is right.
            if not single:
                gl.glDepthFunc(gl.GL_LEQUAL)
                gl.glDepthMask(gl.GL_TRUE)
            ptr = self.p_terrain.use()
            ptr.f("uDetail", 0.0 if reflection else float(t["detail"]))
            self._bind(0, self.t_layers, gl.GL_TEXTURE_2D_ARRAY)
            self._bind(1, self.t_layer_n, gl.GL_TEXTURE_2D_ARRAY)
            self._bind(2, self.t_splat_a)
            self._bind(3, self.t_splat_b)
            self.terrain.draw()
            self.horizon.draw()
            if not single:
                gl.glDepthMask(gl.GL_FALSE)
        pc = pick(self.p_card_pre, self.p_card).use()
        self._bind(0, self.t_cards, gl.GL_TEXTURE_2D_ARRAY)
        pc.i("uMode", 1)                                   # impostors: both windings, so cull the back one
        pc.f("uFade", *fi)
        if len(S["imp"]):
            draw(self.imp, S["imp"])
        gl.glDisable(gl.GL_CULL_FACE)
        pc.f("uFade", *NO_FADE)
        if len(S["ground"]):
            pc.i("uMode", 0)
            pc.f("uShrink", t["fern_dist"] * 0.72, t["fern_dist"])
            draw(self.card, S["ground"])
        if len(S["debris"]):
            pc.i("uMode", 3)
            pc.f("uShrink", t["debris_dist"] * 0.7, t["debris_dist"])
            gl.glEnable(gl.GL_POLYGON_OFFSET_FILL)
            gl.glPolygonOffset(-1.0, -1.0 if pre else -2.0)      # (the pre-pass is one unit further)
            draw(self.flat, S["debris"])
        gl.glDisable(gl.GL_POLYGON_OFFSET_FILL)

    def _draw_world(self, v, S, eye, reflection=False):
        if reflection or not self.tier["prepass"]:
            gl.glDepthFunc(gl.GL_LEQUAL)
            self._vegetation(S, reflection, pre=False, single=True)
        else:
            gl.glColorMask(gl.GL_FALSE, gl.GL_FALSE, gl.GL_FALSE, gl.GL_FALSE)
            gl.glDepthFunc(gl.GL_LESS)
            self._vegetation(S, reflection, pre=True)
            gl.glColorMask(gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE, gl.GL_TRUE)
            gl.glDepthFunc(gl.GL_LEQUAL)
            gl.glDepthMask(gl.GL_FALSE)
            self._vegetation(S, reflection, pre=False)
            gl.glDepthMask(gl.GL_TRUE)
        gl.glDepthFunc(gl.GL_LEQUAL)
        gl.glDisable(gl.GL_CULL_FACE)
        p = self.p_prop.use()
        self._bind(0, self.t_bark)
        self._bind(1, self.t_rock)
        self._bind(2, self.t_planks)
        self._bind(3, self.t_siding)
        self._bind(5, self.t_shingle)
        self._bind(8, self.t_ash)
        self._bind(9, self.t_sand)
        e = v.env or env_night()
        w = e.get("window", (1.0, 0.55, 0.22))
        p.f("uGlow", float(w[0]), float(w[1]), float(w[2]), 2.5)
        self._draw_props(v)
        if not reflection:
            pm = self.p_model.use()
            f = np.asarray(v.target, float) - np.asarray(v.eye, float)
            self._draw_models(v, pm, eye=eye, ahead=f / max(np.linalg.norm(f), 1e-9))
        ps = self.p_skin.use()
        self._draw_people(v, ps)

    def _shadow_pass(self, v, light_vp, center):
        t = self.tier
        self.shadow.bind()
        gl.glClear(gl.GL_DEPTH_BUFFER_BIT)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_CULL_FACE)
        gl.glEnable(gl.GL_POLYGON_OFFSET_FILL)
        gl.glPolygonOffset(1.5, 2.0)
        p = self.p_shadow.use()
        p.m4("uLightVP", light_vp)
        p.i("uMode", 1)
        R = t["shadow_range"] * 1.15                 # (the map spans +-range round a centre ahead of you)
        W = self.world
        d = np.hypot(W.pines[:, 0] - center[0], W.pines[:, 2] - center[2])
        near = d < R
        for var, mesh in enumerate(self.shadow_tree):
            inst = W.pines[near & (self.pine_var == var)]
            if len(inst):
                mesh.set_instances(inst)
                mesh.draw()
        d = np.hypot(W.dead[:, 0] - center[0], W.dead[:, 2] - center[2])
        self.deadm.set_instances(W.dead[d < R])
        self.deadm.draw()
        p.i("uMode", 2)
        self._draw_props(v, shadow=True)
        p.i("uMode", 3)
        self._draw_models(v, p, shadow=True, eye=center)
        if v.people:
            ps = self.p_shadow_skin.use()
            ps.m4("uLightVP", light_vp)
            for i, (char, x, y, z, yaw, extra) in enumerate(v.people):     # joints first (main pass reuses)
                if char.keys is not None:
                    self._joint_tex(i, char.joints(extra.get("head_turn", 0.0), extra.get("head_tilt", 0.0))[1])
            self._draw_people(v, ps, shadow=True)
        gl.glDisable(gl.GL_POLYGON_OFFSET_FILL)

    def _particles_pass(self, v):
        gl.glEnable(gl.GL_BLEND)
        gl.glDepthMask(gl.GL_FALSE)
        p = self.p_part.use()
        p.f("uNearFar", NEAR, FAR)
        p.i("uSoftOn", 1 if self.depth_copy is not None else 0)
        p.f("uFireSize", float(max(0.05, min(1.6, v.fire_size))))
        self._bind(5, self.depth_copy.depth if self.depth_copy else 0)
        p.f("uArea", T.LAKE_C[0], T.LAKE_C[1], T.LAKE_R[0] * 0.85, T.LAKE_R[1] * 0.85)
        gl.glBindVertexArray(self.part_vao)
        fire_on = v.fire_size > 0.02
        rain = float((v.env or {}).get("rain", 0.0))
        kinds = [4] + ([2, 0, 1] if fire_on else []) + ([3] if rain > 0.02 and not v.indoors else [])
        for k in kinds:
            if k in (0, 1):
                gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE)
            else:
                gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE_MINUS_SRC_ALPHA)
            p.i("uKind", k)
            n = self.part_counts[k]
            if k in (0, 1):
                n = max(2, int(n * min(1.6, v.fire_size)))
            elif k == 3:
                n = max(2, int(n * rain))
            gl.glDrawArraysInstanced(gl.GL_TRIANGLES, 0, 6, n)
            STATS.draws += 1
        gl.glDepthMask(gl.GL_TRUE)
        gl.glDisable(gl.GL_BLEND)

    def _highlight(self, v):
        """The interaction highlight (see highlight.py, glsl.GLOW_FRAG): the glowing things' own triangles
        again, added on top with additive blending - first, for a hint pulse, the parts hidden behind
        something (depth GREATER, weaker), then the visible parts (depth LEQUAL, pulled a hair forward so
        it never fights the surface it lies on). Depth writes off; costs a few hundred triangles a frame."""
        from . import highlight as H
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_ONE, gl.GL_ONE)
        gl.glDepthMask(gl.GL_FALSE)
        gl.glDisable(gl.GL_CULL_FACE)
        gl.glEnable(gl.GL_POLYGON_OFFSET_FILL)
        gl.glPolygonOffset(-1.0, -2.0)
        for hidden in (True, False):
            items = [g for g in v.glow if g["xray"]] if hidden else list(v.glow)
            if not items:
                continue
            gl.glDepthFunc(gl.GL_GREATER if hidden else gl.GL_LEQUAL)
            for g in items:
                k = g["k"] * (H.XRAY if hidden else 1.0)
                if k > 0.002:
                    lift = H.PULSE_LIFT if g["xray"] else H.FACE_LIFT
                    self._glow_draw(v, g, (k, H.RIM_POWER, lift, H.BRIGHTNESS))
        gl.glDisable(gl.GL_POLYGON_OFFSET_FILL)
        gl.glDepthFunc(gl.GL_LEQUAL)
        gl.glDepthMask(gl.GL_TRUE)
        gl.glDisable(gl.GL_BLEND)

    def _glow_draw(self, v, g, K):
        kind = g["kind"]
        if kind in ("kit", "tent", "logs"):
            p = self.p_glow_prop.use()
            p.f("uGlowK", *K)
            if kind == "kit":
                mesh = self.glow_mesh.get(g["id"])
                if mesh is None:
                    rows = self.world.level.glow_rows(g["id"])
                    mesh = self.glow_mesh[g["id"]] = Mesh(rows) if len(rows) else False
                    if mesh:
                        mesh.set_instances(np.array([[0, 0, 0, 1, 0, 1, 0, 1]], np.float32))
                if mesh:
                    mesh.draw()
                models = [m[:6] for m in self.world.level.glow_models(g["id"])]
                if models:
                    pm = self.p_glow_model.use()
                    pm.f("uGlowK", *K)
                    for asset, x, y, z, yaw, s_ in models:
                        self._glow_model(pm, asset, x, y, z, yaw, s_, 0.0)
            elif kind == "tent":
                mesh = self.tent.get(int(g["tent_kind"]))
                if mesh is not None:
                    mesh.set_instances(np.array([g["inst"]], np.float32))
                    mesh.draw()
            else:
                self.log.set_instances(np.array(g["inst"], np.float32))
                self.log.draw()
        elif kind == "model":
            p = self.p_glow_model.use()
            p.f("uGlowK", *K)
            self._glow_model(p, g["asset"], *g["m"])
        elif kind == "person":
            i = g["index"]
            if i >= len(v.people) or i not in self.t_joints:
                return
            char, x, y, z, yaw, extra = v.people[i]
            if char.keys is None:
                return
            p = self.p_glow_skin.use()
            p.f("uGlowK", *K)
            s_ = char.scale
            p.m4("uModel", translate(x, y, z) @ rot_y(yaw) @ np.diag([s_, s_, s_, 1.0]))
            self._bind(4, self.t_joints[i])
            for vao, count, _ in self._char_vaos(char.keys):
                gl.glBindVertexArray(vao)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, count)
                STATS.draws += 1

    def _glow_model(self, prog, asset, x, y, z, yaw, s, pitch=0.0):
        m = translate(x, y, z) @ rot_y(yaw)
        if pitch:
            c, sn = math.cos(pitch), math.sin(pitch)
            m = m @ np.array([[1, 0, 0, 0], [0, c, -sn, 0], [0, sn, c, 0], [0, 0, 0, 1.0]])
        prog.m4("uModel", m @ np.diag([s, s, s, 1.0]))
        for vao, n, _, _ in self._model(asset):
            gl.glBindVertexArray(vao)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, n)
            STATS.draws += 1

    def _fullscreen(self):
        gl.glBindVertexArray(self.empty_vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        STATS.draws += 1

    def render(self, v, fb_w, fb_h):
        """Draw one frame of the outdoor world into the window's framebuffer (0)."""
        t = self.tier
        STATS.draws = STATS.tris = 0
        self.time = v.time
        aspect = self.sw / self.sh
        proj = perspective(v.fov, aspect, NEAR, FAR)
        eye = np.asarray(v.eye, float)
        target = np.asarray(v.target, float)
        view = look_at(eye, target)
        vp = proj @ view
        fwd = target - eye
        fwd /= max(np.linalg.norm(fwd), 1e-9)
        e = v.env or env_night()
        moon = np.asarray(e["moon_dir"], float)
        moon /= np.linalg.norm(moon)
        splits = self._split(eye, vp)
        if self.shadow is not None:
            light_vp, center = self._shadow_matrix(eye, fwd, moon)
            self._ubo(v, view, proj, eye, light_vp)
            self._shadow_pass(v, light_vp, center)
        else:
            light_vp = np.eye(4)
        self._bind(6, self.t_noise)
        self._bind(7, self.shadow.depth if self.shadow else 0)
        self.refl_valid = self.refl is not None and self._refl_ready
        self._ubo(v, view, proj, eye, light_vp, target=(self.sw, self.sh))
        self.scene.bind()
        gl.glClearColor(0, 0, 0, 1)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glDepthFunc(gl.GL_LEQUAL)
        self._draw_world(v, splits, eye)
        gl.glDepthMask(gl.GL_FALSE)
        self._sky()
        gl.glDepthMask(gl.GL_TRUE)
        if self.depth_copy is not None:
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, self.scene.fbo)
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, self.depth_copy.fbo)
            gl.glBlitFramebuffer(0, 0, self.sw, self.sh, 0, 0, self.sw, self.sh, gl.GL_DEPTH_BUFFER_BIT, gl.GL_NEAREST)
            self.scene.bind()
        self._water()
        self._particles_pass(v)
        if v.glow:
            self._highlight(v)
        gl.glDisable(gl.GL_DEPTH_TEST)
        self._post(v, proj, vp, eye, fwd, moon, fb_w, fb_h)
        if self.refl is not None:
            self._refl_ready = False
            if self._lake_visible(vp):
                self._reflection_pass(v, view, eye, aspect, light_vp, fb_w, fb_h)
                self._refl_ready = True

    def _post(self, v, proj, vp, eye, fwd, moon, fb_w, fb_h):
        t = self.tier
        if self.ao_a is not None:
            self.ao_a.bind()
            p = self.p_ssao.use()
            self._bind(5, self.scene.depth)
            p.m4("uInvProj", np.linalg.inv(proj))
            p.m4("uProjM", proj)
            p.i("uSamples", t["ssao"])
            p.f("uRadius", 0.9)
            self._fullscreen()
            self.ao_b.bind()
            p = self.p_aoblur.use()
            self._bind(0, self.ao_a.color)
            p.f("uTexel", 1.0 / self.ao_a.w, 1.0 / self.ao_a.h)
            self._fullscreen()
        if self.bright is not None:
            self.bright.bind()
            p = self.p_bright.use()
            self._bind(0, self.scene.color)
            p.f("uTexel", 1.0 / self.sw, 1.0 / self.sh)
            p.f("uThreshold", 0.9)
            self._fullscreen()
            src = self.bright
            for a, b in (self.bq, self.be):
                p = self.p_blur.use()
                a.bind()
                self._bind(0, src.color)
                p.f("uDir", 1.0 / a.w, 0.0)
                self._fullscreen()
                b.bind()
                self._bind(0, a.color)
                p.f("uDir", 0.0, 1.0 / a.h)
                self._fullscreen()
                src = b
        rays_on = False
        if self.rays is not None:
            sp = vp @ np.append(eye + moon * 1000.0, 1.0)
            if sp[3] > 0:
                luv = (sp[:2] / sp[3]) * 0.5 + 0.5
                strength = max(0.0, min(1.0, (float(np.dot(fwd, moon)) - 0.25) / 0.5))
                if strength > 0.0 and -0.5 < luv[0] < 1.5 and -0.5 < luv[1] < 1.5:
                    rays_on = True
                    self.rays_src.bind()
                    p = self.p_raysrc.use()
                    self._bind(0, self.scene.color)
                    self._bind(5, self.scene.depth)
                    p.f("uTexel", 1.0 / self.sw, 1.0 / self.sh)
                    self._fullscreen()
                    self.rays.bind()
                    p = self.p_rays.use()
                    self._bind(0, self.rays_src.color)
                    p.f("uLightUV", float(luv[0]), float(luv[1]))
                    p.i("uSamples", 32)
                    p.f("uStrength", 0.28 * strength)         # the moon is not a searchlight
                    self._fullscreen()
        self.ldr.bind()
        p = self.p_comp.use()
        self._bind(0, self.scene.color)
        self._bind(1, self.bq[1].color if self.bq else self.t_black)
        self._bind(2, self.be[1].color if self.be else self.t_black)
        self._bind(3, self.rays.color if rays_on else self.t_black)
        self._bind(4, self.ao_b.color if self.ao_b else self.t_white)
        p.f("uBloomOn", 1.0 if self.bq else 0.0)
        p.f("uRaysOn", 1.0 if rays_on else 0.0)
        p.f("uAOOn", 1.0 if self.ao_b else 0.0)
        p.f("uExposure", v.exposure * v.brightness)
        p.f("uTime", v.time)
        p.f("uGrain", v.grain if not self.retro else 0.02)
        p.f("uVignette", v.vignette)
        p.f("uAberration", v.aberration)
        p.f("uRetro", 1.0 if self.retro else 0.0)
        p.f("uLetterbox", v.letterbox)
        p.f("uSize", float(self.sw), float(self.sh))
        self._fullscreen()
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glViewport(0, 0, fb_w, fb_h)
        p = self.p_fxaa.use()
        self._bind(0, self.ldr.color)
        p.f("uTexel", 1.0 / self.sw, 1.0 / self.sh)
        p.i("uOn", 1 if t["fxaa"] else 0)
        self._fullscreen()

    def _reflection_pass(self, v, view, eye, aspect, light_vp, fb_w, fb_h):
        """The lake reflection for the NEXT frame (see tools/bench/bench.py and BUG-001)."""
        M = np.diag([1.0, -1.0, 1.0, 1.0])
        rview = view @ M
        reye = eye * np.array([1, -1, 1])
        rproj = perspective(v.fov, aspect, NEAR, FAR)
        self._ubo(v, rview, rproj, reye, light_vp, clip=(0.0, 1.0, 0.0, 0.02), target=(self.refl.w, self.refl.h))
        self.refl.bind()
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_CLIP_DISTANCE0)
        rs = self._split(reye, rproj @ rview, far_scale=0.7, reflection=True)
        self._draw_world(v, rs, reye, reflection=True)
        gl.glDisable(gl.GL_CLIP_DISTANCE0)
        gl.glFrontFace(gl.GL_CCW)
        gl.glDepthMask(gl.GL_FALSE)
        self._sky()
        gl.glDepthMask(gl.GL_TRUE)
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        gl.glViewport(0, 0, fb_w, fb_h)

    def _lake_visible(self, vp):
        planes = T.frustum_planes(vp)
        c = np.array([[T.LAKE_C[0], 0.0, T.LAKE_C[1]]])
        return bool(T.sphere_visible(planes, c, np.array([max(T.LAKE_R) * 1.2]))[0])

    def _water(self):
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        gl.glDepthMask(gl.GL_FALSE)
        p = self.p_water.use()
        self._bind(0, self.t_waterN)
        self._bind(1, self.t_height)
        ok = self.refl is not None and self.refl_valid
        self._bind(2, self.refl.color if ok else self.t_black)
        p.i("uReflOn", 1 if ok else 0)
        p.f("uTerrain", T.HALF, 1.0 / (2 * T.HALF), 0.0, 0.0)
        gl.glBindVertexArray(self.water.vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, self.water.count)
        gl.glDepthMask(gl.GL_TRUE)
        gl.glDisable(gl.GL_BLEND)

    def canary(self):
        """True if a vertex stage can read the frame values right now (1 pixel read back; stalls)."""
        if not hasattr(self, "_canary_t"):
            self._canary_t = Target(1, 1, gl.GL_RGBA8)
        self._canary_t.bind()
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_BLEND)
        self.p_canary.use()
        gl.glBindVertexArray(self.part_vao)
        gl.glDrawArraysInstanced(gl.GL_TRIANGLES, 0, 6, 1)
        px = np.frombuffer(gl.glReadPixels(0, 0, 1, 1, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE), np.uint8)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
        return bool(len(px) >= 3 and px[0] > 200 and px[1] > 200 and px[2] > 200)


def load_tex_png(name):
    """An RGB texture from assets/textures/<name>.png (the PSX car paint), or None."""
    import os
    from .glkit import ROOT
    path = os.path.join(ROOT, "assets", "textures", name + ".png")
    if os.environ.get("FORGOTTEN_NO_TEXTURES") == "1" or not os.path.exists(path):
        return None
    try:
        from PIL import Image
        return np.ascontiguousarray(np.asarray(Image.open(path).convert("RGB"), np.uint8))
    except Exception:
        return None
