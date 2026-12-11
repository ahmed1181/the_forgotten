"""Turn the raw downloads in assets/_incoming/ into game-ready files.

    py tools/import_assets.py

- Textures (Poly Haven): resized to 512x512 and colour-matched to the game's own generated
  texture of the same material, so the photo keeps its detail but the house keeps its dark mood.
  Written to assets/textures/<material>.jpg and <material>_normal.jpg (+ textures.json for scale).
- Sounds (Freesound): decoded, trimmed, faded, normalised; ambience is made into a seamless loop
  (cross-fade). Written to assets/sounds/<name>.wav, where the game picks them up by name.
- Models (OpenGameArt): copied to assets/models/.

Needs Pillow (textures) and pygame-ce (sounds). Safe to run again: it overwrites its own output.
See assets/CREDITS.md for where every file came from.
"""
import json
import os
import shutil
import sys
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
INCOMING = os.path.join(ROOT, "assets", "_incoming")
TEX_OUT = os.path.join(ROOT, "assets", "textures")
SND_OUT = os.path.join(ROOT, "assets", "sounds")
MDL_OUT = os.path.join(ROOT, "assets", "models")

# game material -> (Poly Haven id, metres per texture repeat, how much to keep the photo's own colour 0..1)
TEXTURES = {
    "wall":      ("damaged_plaster",   2.0, 0.35),
    "ceiling":   ("ceiling_interior",  2.0, 0.20),
    "woodfloor": ("old_wood_floor",    2.0, 0.40),
    "floor":     ("concrete_floor_02", 2.5, 0.30),
    "brick":     ("red_brick_03",      1.3, 0.50),
    "tile":      ("floor_tiles_06",    1.8, 0.35),
    "wood":      ("wood_table_001",    1.2, 0.25),
    "metal":     ("rusty_metal_02",    1.0, 0.20),
    "dirt":      ("forest_ground_04",  3.0, 0.40),
    "bark":      ("bark_brown_02",     2.0, 0.40),
    "shingle":   ("roof_slates_02",    2.0, 0.30),
    "siding":    ("weathered_planks",  2.0, 0.35),
    "carpet":    ("dirty_carpet",      1.5, 0.20),
    "asphalt":   ("asphalt_02",        3.0, 0.30),
    "gravel":    ("gravel_road",       2.5, 0.40),
    "concrete":  ("painted_concrete",  2.5, 0.05),
    "corrugated": ("corrugated_iron",  1.5, 0.30),
    "burlap":    ("hessian_230",       0.35, 0.70),
    "leather":   ("fabric_leather_01", 0.6, 0.30),
}
# painted model textures (UV-mapped, the model's own picture): game material -> file in _incoming/opengameart
PAINTS = {
    "car_paint":     "psx_cars/Car 05/car5.png",
    "truck_paint":   "psx_cars/Car 08/Car8.png",
    "wreck_paint":   "psx_cars/Car 06/car6.png",
    "station_paint": "suburb/models/textures/buildings-houses_v1.jpg",
}
TEX_SIZE = 512

# game sound -> (Freesound preview file, options)
#   start/end: seconds to keep;  fade: fade-out seconds;  loop: cross-fade seconds (makes a loop)
#   peak: normalise to this peak;  rms: normalise to this loudness instead;  mono/rate: shrink loops
SOUNDS = {
    "door_open":      ("219499_4056007-hq.ogg", dict(peak=0.8)),
    "door_close":     ("117614_1160789-hq.ogg", dict(peak=0.85)),
    "door_locked":    ("321087_1196020-hq.ogg", dict(peak=0.8)),
    "door_unlock":    ("494128_3782735-hq.ogg", dict(peak=0.8)),
    "gunshot":        ("427592_3094998-hq.ogg", dict(peak=0.95)),
    "glass_break":    ("221528_1038806-hq.ogg", dict(peak=0.95, fade=0.3)),
    "knock":          ("249539_1750308-hq.ogg", dict(peak=0.9)),
    "engine_fail":    ("520773_2313592-hq.ogg", dict(end=2.3, fade=0.35, peak=0.85)),
    "engine_start":   ("50898_179538-hq.ogg",   dict(end=4.2, fade=0.9, peak=0.85)),
    "rat_squeak":     ("288941_34567-hq.ogg",   dict(peak=0.7)),
    "heartbeat":      ("22440_120830-hq.ogg",   dict(peak=0.85, fade=0.1)),
    "ambient_forest": ("175020_2979997-hq.ogg", dict(start=2.0, end=44.0, loop=4.0, rms=0.07, mono=True, rate=22050)),
    "ambient_house":  ("397091_3287894-hq.ogg", dict(start=4.0, end=42.0, loop=5.0, rms=0.06, mono=True, rate=22050)),
    # split=N: cut a recording of several footsteps into N single steps (name.wav, name_2.wav ...)
    "step_wood":      ("119914_1990698-hq.ogg", dict(split=4, peak=0.55)),
    "step_stone":     ("521590_9395330-hq.ogg", dict(split=4, peak=0.55)),
    "step_dirt":      ("353799_5337613-hq.ogg", dict(split=4, peak=0.55)),
    "killer_step":    ("798871_3821443-hq.ogg", dict(split=4, peak=0.9)),
    "gun_reload":     ("177863_1046667-hq.ogg", dict(fade=0.2, peak=0.75)),
    "gun_empty":      ("523087_11537497-hq.ogg", dict(fade=0.2, peak=0.8)),
    "flashlight_click": ("410360_1196020-hq.ogg", dict(peak=0.6)),
    "paper":          ("136778_2207512-hq.ogg", dict(fade=0.2, peak=0.6)),
    "item_pickup":    ("459694_6142149-hq.ogg", dict(peak=0.6)),
    "swing":          ("60013_71257-hq.ogg",    dict(peak=0.55)),
    "heal":           ("800275_16752880-hq.ogg", dict(fade=0.1, peak=0.7)),
    "car_part":       ("151624_71257-hq.ogg",   dict(fade=0.1, peak=0.65)),
    "killer_breath":  ("204963_3030084-hq.ogg", dict(end=3.2, fade=0.6, peak=0.7)),
    "gasp":           ("341908_5395569-hq.ogg", dict(fade=0.2, peak=0.8)),
    # the drivable road (2026-11-30); a name with "/" is a file in _incoming/opengameart (the PSX car pack)
    "engine_loop":    ("369053_1535801-hq.ogg", dict(start=0.5, end=14.5, loop=1.0, rms=0.20, mono=True, rate=22050)),
    "engine_drive":   ("psx_cars/Sound effects/Car_Engine_Loop.ogg", dict(loop=0.4, rms=0.22, mono=True, rate=22050)),
    "horn":           ("psx_cars/Sound effects/Car_Horn.ogg", dict(fade=0.05, peak=0.9)),
    "tires_gravel":   ("529225_1138214-hq.ogg", dict(start=3.0, end=11.0, loop=1.0, rms=0.12, mono=True, rate=22050)),
    "car_door":       ("208695_1756543-hq.ogg", dict(peak=0.85)),
    "pour":           ("432775_2731617-hq.ogg", dict(start=0.3, fade=0.4, peak=0.7)),
    # Episode 1: the gas station and the police (2026-12-02)
    "siren":          ("156869_2538033-hq.ogg", dict(start=3.5, end=24.0, fade=4.0, peak=0.9)),
    "siren_loop":     ("52906_101023-hq.ogg",   dict(start=1.0, end=13.0, loop=1.0, rms=0.16, mono=True, rate=22050)),
    "fuel_pump":      ("451551_2863569-hq.ogg", dict(start=8.0, end=32.0, loop=1.0, rms=0.12, mono=True, rate=22050)),
    "register":       ("209578_2558531-hq.ogg", dict(end=1.6, fade=0.4, peak=0.8)),
    "shop_bell":      ("57743_571436-hq.ogg",   dict(end=3.0, fade=1.0, peak=0.7)),
    "scanner_beep":   ("144418_62484-hq.ogg",   dict(end=0.3, fade=0.05, peak=0.5)),
    # Episode 2 - THE LAST WARD (2026-12-02, fetched by tools/fetch_freesound.py)
    "amb_rain":       ("238431_4205952-hq.ogg", dict(start=1.0, end=30.0, loop=2.0, rms=0.10, mono=True, rate=22050)),
    "amb_rain_in":    ("242889_4047489-hq.ogg", dict(end=30.0, loop=2.0, rms=0.07, mono=True, rate=22050)),
    "thunder":        ("169534_1648170-hq.ogg", dict(end=12.0, fade=3.0, peak=0.9)),
    "hale_keys":      ("321476_5485024-hq.ogg", dict(end=2.5, loop=0.3, rms=0.10, mono=True, rate=22050)),
    "keys_close":     ("321483_5485024-hq.ogg", dict(fade=0.1, peak=0.8)),
    "hale_lock":      ("407310_612689-hq.ogg",  dict(end=3.0, fade=0.4, peak=0.8)),
    "fluoro_hum":     ("638895_11418394-hq.ogg", dict(start=1.0, end=15.0, loop=1.0, rms=0.05, mono=True, rate=22050)),
    "generator_run":  ("182329_3348293-hq.ogg", dict(loop=0.5, rms=0.16, mono=True, rate=22050)),
    "generator_pull": ("450929_612689-hq.ogg",  dict(end=4.0, fade=0.6, peak=0.9)),
    "camera_shutter": ("271010_2276808-hq.ogg", dict(fade=0.05, peak=0.8)),
    "dart_shot":      ("466310_9395330-hq.ogg", dict(end=1.2, fade=0.3, peak=0.85)),
    "pipe_hit":       ("455808_612689-hq.ogg",  dict(end=1.5, fade=0.4, peak=0.85)),
    "chain_rattle":   ("593458_11182796-hq.ogg", dict(end=3.0, fade=0.6, peak=0.8)),
    "bulldozer_far":  ("737208_2397507-hq.ogg", dict(start=2.0, end=30.0, loop=2.0, rms=0.12, mono=True, rate=22050)),
    "radio_static":   ("476694_901927-hq.ogg",  dict(end=12.0, loop=1.0, rms=0.08, mono=True, rate=22050)),
    "piano_note":     ("794463_5287430-hq.ogg", dict(end=5.0, fade=2.0, peak=0.7)),
    "wheelchair_roll": ("389687_6861640-hq.ogg", dict(end=4.0, fade=0.8, peak=0.7)),
    "amb_tunnel":     ("177958_985466-hq.ogg",  dict(end=30.0, loop=2.0, rms=0.08, mono=True, rate=22050)),
    "wind":           ("84914_854782-hq.ogg",   dict(end=30.0, loop=2.0, rms=0.08, mono=True, rate=22050)),
    "collapse":       ("712918_15139380-hq.ogg", dict(end=12.0, fade=3.0, peak=0.95)),
    "hale_breath":    ("538870_6801313-hq.ogg", dict(end=4.0, fade=0.6, peak=0.6)),
    "hale_hum":       ("368817_6397583-hq.ogg", dict(end=10.0, loop=1.0, rms=0.10, mono=True, rate=22050)),
    "gate_open":      ("637583_612689-hq.ogg",  dict(end=5.0, fade=1.0, peak=0.85)),
    # LAST ROUND, the arcade shooting gallery -> assets/sounds/minigame/ (2026-12-03)
    "gal_shot":           ("427592_3094998-hq.ogg",  dict(start=0.08, end=1.4, fade=0.6, peak=0.9)),
    "gal_dryfire":        ("881271_19512113-hq.ogg", dict(end=0.28, fade=0.06, peak=0.75)),
    "gal_slide_forward":  ("589849_3670066-hq.ogg",  dict(split=1, length=0.7, peak=0.8)),
    "gal_mag_out":        ("812532_15622542-hq.ogg", dict(start=0.86, end=1.5, fade=0.25, peak=0.75)),
    "gal_mag_in":         ("880839_16682330-hq.ogg", dict(split=1, length=0.5, peak=0.8)),
    "gal_casing":         ("210102_3278936-hq.ogg",  dict(split=1, length=0.9, peak=0.6)),
    "gal_hit_metal":      ("675951_2524442-hq.ogg",  dict(split=1, length=0.7, peak=0.85)),
    "gal_miss_ricochet":  ("213925_3930831-hq.ogg",  dict(end=2.0, fade=0.8, peak=0.7)),
    "gal_level_complete": ("457547_2770604-hq.ogg",  dict(end=1.85, fade=0.35, peak=0.75)),
    "gal_level_fail":     ("878327_19512113-hq.ogg", dict(fade=0.3, peak=0.75)),
    "gal_amb_forest":     ("475376_9749402-hq.ogg",  dict(start=2.0, end=60.0, loop=3.0, rms=0.07, mono=True,
                                                          rate=22050)),
    # Episode 1, the seven-night week + the old Episode 1 stand-ins (2026-12-06, tools/fetch_freesound.py)
    "meow":         ("110011_1537422-hq.ogg",  dict(start=0.12, fade=0.15, peak=0.75)),
    "purr":         ("508688_10953321-hq.ogg", dict(end=16.0, loop=1.0, rms=0.08, mono=True, rate=22050)),
    "hiss":         ("146963_2580450-hq.ogg",  dict(start=0.3, fade=0.2, peak=0.8)),
    "drip":         ("568057_12456089-hq.ogg", dict(end=15.0, loop=1.0, rms=0.06, mono=True, rate=22050)),
    "scratch":      ("390869_5956166-hq.ogg",  dict(fade=0.3, peak=0.7)),
    "vent_breath":  ("422342_6613494-hq.ogg",  dict(start=0.55, fade=0.4, peak=0.55)),
    "creak":        ("367053_6090639-hq.ogg",  dict(fade=0.5, peak=0.7)),
    "latch":        ("213404_3156517-hq.ogg",  dict(start=0.17, fade=0.15, peak=0.75)),
    "dog_bark":     ("581478_11015511-hq.ogg", dict(fade=0.4, peak=0.7)),
    "camera_beep":  ("459992_6253486-hq.ogg",  dict(fade=0.2, peak=0.5)),
    "phone_ring":   ("275163_476277-hq.ogg",   dict(loop=0.2, rms=0.14, mono=True, rate=22050)),
    "rain_roof":    ("333509_5887515-hq.ogg",  dict(start=1.0, end=24.0, loop=2.0, rms=0.10, mono=True, rate=22050)),
    "hide_amb":     ("761024_9616576-hq.ogg",  dict(end=25.0, loop=2.0, rms=0.03, mono=True, rate=22050)),
    "boarder_hum":  ("693937_7369543-hq.ogg",  dict(start=1.65, end=9.0, fade=1.5, peak=0.6)),
    "night_amb":    ("477863_10100504-hq.ogg", dict(end=12.0, loop=1.5, rms=0.06, mono=True, rate=22050)),
    "phone_buzz":   ("782969_71257-hq.ogg",    dict(fade=0.1, peak=0.6)),
    "switch":       ("788643_11135759-hq.ogg", dict(peak=0.6)),
    "breaker":      ("131599_823769-hq.ogg",   dict(start=0.25, fade=0.3, peak=0.85)),
    "tv_static":    ("721495_2381713-hq.ogg",  dict(end=7.0, loop=0.5, rms=0.08, mono=True, rate=22050)),
    "microwave":    ("383791_7146007-hq.ogg",  dict(start=3.0, end=33.0, loop=1.0, rms=0.08, mono=True, rate=22050)),
    "fridge_hum":   ("485953_7932944-hq.ogg",  dict(start=1.0, end=27.0, loop=2.0, rms=0.05, mono=True, rate=22050)),
    "ding":         ("699188_2383863-hq.ogg",  dict(fade=0.8, peak=0.7)),
    "power_down":   ("400194_6392380-hq.ogg",  dict(start=1.5, fade=0.5, peak=0.85)),
    "door_slam":    ("571797_5620304-hq.ogg",  dict(start=0.9, fade=0.4, peak=0.9)),
    "far_steps":    ("475339_2798390-hq.ogg",  dict(end=5.0, fade=1.0, peak=0.6)),
    "step_stairs":  ("398784_5923045-hq.ogg",  dict(split=4, peak=0.55)),
    "step_tile":    ("117631_1160789-hq.ogg",  dict(split=4, peak=0.5)),
    "thump":        ("332667_950925-hq.ogg",   dict(fade=0.1, peak=0.85)),
    "whisper":      ("446580_9134393-hq.ogg",  dict(fade=0.5, peak=0.6)),
}
# Episode 3 - THE LAST CAMPFIRE (2026-12-08, tools/fetch_freesound.py EP3_SOUNDS); the file names carry the
# uploader id, so they are looked up from tools/freesound_meta.json
EP3_CUTS = {
    # the new story (2026-12-10)
    "splash":       dict(start=0.2, end=3.0, fade=1.2, peak=0.85),
    "splash_small": dict(end=1.2, fade=0.3, peak=0.7),
    "paddle":       dict(start=1.5, end=3.4, fade=0.6, peak=0.6),
    "wood_chop":    dict(peak=0.9),
    "tape_click":   dict(start=1.22, end=1.75, fade=0.2, peak=0.7),
    "rope_creak":   dict(start=1.3, end=4.4, fade=0.6, peak=0.6),
    "hand_slap":    dict(peak=0.9),
    "flare":        dict(start=3.75, end=7.0, fade=1.5, peak=0.9),
    "birds_day":    dict(start=10.0, end=60.0, loop=3.0, rms=0.05, mono=True, rate=22050),
    "underwater":   dict(start=2.0, end=32.0, loop=3.0, rms=0.07, mono=True, rate=22050),
    "mus_cozy":     dict(end=27.0, loop=1.5, rms=0.05, mono=True, rate=22050),
    "mus_unease":   dict(start=5.0, end=95.0, loop=5.0, rms=0.05, mono=True, rate=22050),
    "mus_dawn":     dict(end=31.0, loop=1.0, rms=0.05, mono=True, rate=22050),
    "step_dock":    dict(split=4, peak=0.5),
    "fire_crackle": dict(start=2.0, end=32.0, loop=2.0, rms=0.08, mono=True, rate=22050),
    "fire_big":     dict(end=25.0, loop=2.0, rms=0.07, mono=True, rate=22050),
    "fire_ignite":  dict(start=1.35, end=5.5, fade=2.5, peak=0.8),
    "match_strike": dict(start=1.08, end=4.0, fade=1.5, peak=0.8),
    "zipper":       dict(start=0.3, end=2.6, fade=0.3, peak=0.85),
    "tent_rustle":  dict(start=1.2, end=6.0, fade=1.0, peak=0.7),
    "twig_snap":    dict(fade=0.1, peak=0.9),
    "owl":          dict(fade=0.5, peak=0.7),
    "lake_lap":     dict(start=5.0, end=45.0, loop=3.0, rms=0.06, mono=True, rate=22050),
    "step_leaves":  dict(start=10.0, end=40.0, split=4, peak=0.55),
    "step_gravel":  dict(split=4, peak=0.55),
    "step_grass":   dict(split=4, peak=0.5),
    "step_mud":     dict(split=4, peak=0.5),
    "step_needles": dict(split=4, peak=0.5),
    "wood_drop":    dict(start=6.2, end=7.8, fade=0.6, peak=0.85),
    "pen_scratch":  dict(start=1.0, end=3.0, fade=0.4, peak=0.5),
    "camp_amb":     dict(start=10.0, end=70.0, loop=3.0, rms=0.06, mono=True, rate=22050),
    "dusk_amb":     dict(start=4.0, end=50.0, loop=3.0, rms=0.06, mono=True, rate=22050),
    "lantern_creak": dict(start=1.6, end=4.6, fade=1.0, peak=0.7),
    "stinger_low":  dict(end=5.5, fade=3.0, peak=0.9),
    # asset pass (docs/ASSET_PLAN.md): loops for inside the tent, the night, his lantern; one rustle
    "tent_flap":       dict(start=2.0, end=42.0, loop=3.0, rms=0.06, mono=True, rate=22050),
    "tent_flap_light": dict(start=1.0, end=25.0, loop=2.0, rms=0.05, mono=True, rate=22050),
    "insects_night":   dict(start=5.0, end=65.0, loop=3.0, rms=0.05, mono=True, rate=22050),
    "lantern_hiss":    dict(start=2.0, end=22.0, loop=2.0, rms=0.05, mono=True, rate=22050),
    "bag_rustle":      dict(start=0.0, end=2.2, fade=0.5, peak=0.6),
}


def _ep3_sounds():
    try:
        with open(os.path.join(ROOT, "tools", "freesound_meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, ValueError):
        return {}
    return {n: (meta[n]["file"], o) for n, o in EP3_CUTS.items() if n in meta}


SOUNDS.update(_ep3_sounds())

MODELS = {"lantern.obj": "polygondan_lantern.obj", "pistol.obj": "pistol_0.obj",
          "person.obj": "LowPolyDude/lowpolyguyone.obj",
          "car.obj": "psx_cars/Car 05/Car5.obj", "truck.obj": "psx_cars/Car 08/Car8.obj",
          "wreck.obj": "psx_cars/Car 06/Car6.obj", "gas_station.obj": "suburb/models/gas-station.obj"}
# Kenney "Furniture Kit" models used in place of box furniture (their .mtl only names the colours;
# game/furniture.py maps those names to the game's own materials)
KENNEY = ("chair", "table", "desk", "sideTableDrawers", "loungeSofa", "loungeChair", "kitchenStove",
          "kitchenFridge", "toilet", "bathtub", "bathroomSink", "kitchenCoffeeMachine")
for _n in KENNEY:
    MODELS[f"furniture/{_n}.obj"] = f"kenney_furniture/Models/{_n}.obj"


# ------------------------------------------------------------------ textures
def import_textures():
    from PIL import Image
    from game import textures as T

    os.makedirs(TEX_OUT, exist_ok=True)
    scales = {}
    for mat, (pid, scale, keep) in TEXTURES.items():
        src = os.path.join(INCOMING, "polyhaven", f"{pid}_diff_1k.jpg")
        nsrc = os.path.join(INCOMING, "polyhaven", f"{pid}_nor_gl_1k.jpg")
        if not os.path.exists(src):
            print(f"  skip {mat}: {os.path.basename(src)} not downloaded")
            continue
        photo = np.asarray(Image.open(src).convert("RGB").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS),
                           np.float32) / 255.0
        cfg = T.MATERIALS[mat]
        ref, _ = cfg["maker"](cfg["size"], np.random.default_rng(cfg["seed"]))
        ref_mean = ref[..., :3].reshape(-1, 3).mean(0) / 255.0
        p_mean = photo.reshape(-1, 3).mean(0)
        # match the average colour of the game's texture; `keep` blends some of the photo's tint back in
        gain = np.clip(ref_mean / np.maximum(p_mean, 1e-3), 0.25, 2.5)
        own = ref_mean.mean() / max(p_mean.mean(), 1e-3)
        gain = gain * (1.0 - keep) + own * keep
        out = np.clip(photo * gain, 0.0, 1.0)
        Image.fromarray((out * 255 + 0.5).astype(np.uint8)).save(os.path.join(TEX_OUT, f"{mat}.jpg"), quality=90)
        if os.path.exists(nsrc):
            Image.open(nsrc).convert("RGB").resize((TEX_SIZE, TEX_SIZE), Image.LANCZOS).save(
                os.path.join(TEX_OUT, f"{mat}_normal.jpg"), quality=92)
        scales[mat] = {"tex_scale": scale, "source": f"Poly Haven / {pid}"}
        print(f"  texture {mat:10s} <- {pid}")
    for mat, src in PAINTS.items():                      # copied as they are (PNG keeps the pixel art crisp)
        p = os.path.join(INCOMING, "opengameart", *src.split("/"))
        if os.path.exists(p):
            img = Image.open(p).convert("RGB")
            img.save(os.path.join(TEX_OUT, f"{mat}.png"))
            print(f"  texture {mat:10s} <- {src}")
    with open(os.path.join(TEX_OUT, "textures.json"), "w", encoding="utf-8") as f:
        json.dump(scales, f, indent=2)


# ------------------------------------------------------------------ sounds
def _write_wav(path, data, rate):
    data = np.clip(data, -1.0, 1.0)
    pcm = (data * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1 if pcm.ndim == 1 else pcm.shape[1])
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def process_sound(a, rate, o):
    """a: float32 (n, 2). Returns (processed array, rate)."""
    s = int(o.get("start", 0.0) * rate)
    e = int(o["end"] * rate) if "end" in o else len(a)
    a = a[s:e].copy()
    a -= a.mean(axis=0)                                      # remove DC offset
    if o.get("mono"):
        a = a.mean(axis=1)
    if "rate" in o and o["rate"] != rate:                    # simple resample (linear; fine for ambience)
        n = int(len(a) * o["rate"] / rate)
        x = np.linspace(0, len(a) - 1, n)
        a = (np.interp(x, np.arange(len(a)), a) if a.ndim == 1 else
             np.stack([np.interp(x, np.arange(len(a)), a[:, c]) for c in range(a.shape[1])], 1))
        rate = o["rate"]
    a = a.astype(np.float32)
    if "loop" in o:                                          # seamless: cross-fade the tail into the head
        n = int(o["loop"] * rate)
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        if a.ndim == 2:
            ramp = ramp[:, None]
        head, tail = a[:n], a[-n:]
        a = np.concatenate([tail * np.sqrt(1 - ramp) + head * np.sqrt(ramp), a[n:-n]])
    else:
        fi = min(int(0.004 * rate), len(a))                  # 4 ms fade-in against clicks
        r = np.linspace(0, 1, fi, dtype=np.float32)
        a[:fi] *= r if a.ndim == 1 else r[:, None]
        if "fade" in o:
            n = min(int(o["fade"] * rate), len(a))
            r = np.linspace(1, 0, n, dtype=np.float32)
            a[-n:] *= r if a.ndim == 1 else r[:, None]
    if "rms" in o:
        a *= o["rms"] / max(float(np.sqrt(np.mean(a ** 2))), 1e-6)
    else:
        a *= o.get("peak", 0.9) / max(float(np.abs(a).max()), 1e-6)
    return np.clip(a, -1.0, 1.0), rate


def split_steps(a, rate, n, length=0.38):
    """Cut a recording of several footsteps into the n loudest single steps, in time order.
    a: float32 (samples, channels). Returns a list of arrays."""
    mono = np.abs(a.mean(axis=1) if a.ndim == 2 else a)
    win = max(1, int(0.01 * rate))
    env = np.convolve(mono, np.ones(win) / win, mode="same")
    gap = int(0.25 * rate)
    thresh = env.max() * 0.25
    onsets, i = [], 0
    while i < len(env):
        if env[i] > thresh:
            j = min(len(env), i + gap)
            onsets.append((float(env[i:j].max()), i))
            i = j
        else:
            i += 1
    best = sorted(sorted(onsets, reverse=True)[:n], key=lambda o: o[1])
    out = []
    for _, i in best:
        s = max(0, i - int(0.02 * rate))
        out.append(a[s:s + int(length * rate)].copy())
    return out


def _out_dir(name):
    """The arcade's sounds (gal_*) live in their own folder, assets/sounds/minigame/."""
    d = os.path.join(SND_OUT, "minigame") if name.startswith("gal_") else SND_OUT
    os.makedirs(d, exist_ok=True)
    return d


def import_sounds():
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    pygame.mixer.init(44100, -16, 2, 512)
    rate = pygame.mixer.get_init()[0]
    os.makedirs(SND_OUT, exist_ok=True)
    for name, (fn, opts) in SOUNDS.items():
        src = os.path.join(INCOMING, *(("opengameart", *fn.split("/")) if "/" in fn else ("freesound", fn)))
        if not os.path.exists(src):
            print(f"  skip {name}: {fn} not downloaded")
            continue
        raw = pygame.sndarray.array(pygame.mixer.Sound(file=src)).astype(np.float32) / 32768.0
        if "split" in opts:
            o = dict(opts, fade=0.12)
            o.pop("split")
            o.pop("length", None)
            s0 = int(o.pop("start", 0.0) * rate)                # cut the walk first, then find its steps
            s1 = int(o.pop("end") * rate) if "end" in o else len(raw)
            clips = split_steps(raw[s0:s1], rate, opts["split"], opts.get("length", 0.38))
            for k, clip in enumerate(clips):
                out, r = process_sound(clip, rate, o)
                _write_wav(os.path.join(_out_dir(name), f"{name}.wav" if k == 0 else f"{name}_{k + 1}.wav"), out, r)
            print(f"  sound   {name:14s} <- {fn}  ({len(clips)} single steps)")
            continue
        out, r = process_sound(raw, rate, opts)
        _write_wav(os.path.join(_out_dir(name), f"{name}.wav"), out, r)
        print(f"  sound   {name:14s} <- {fn}  ({len(out) / r:.1f} s)")


# ------------------------------------------------------------------ models
def import_models():
    os.makedirs(MDL_OUT, exist_ok=True)
    for dst, src in MODELS.items():
        p = os.path.join(INCOMING, "opengameart", *src.split("/"))
        if os.path.exists(p):
            os.makedirs(os.path.dirname(os.path.join(MDL_OUT, dst)), exist_ok=True)
            shutil.copyfile(p, os.path.join(MDL_OUT, dst))
            print(f"  model   {dst} <- {src}")


if __name__ == "__main__":
    if "--sounds" in sys.argv:                   # only the sounds (e.g. after tools/fetch_freesound.py)
        print("sounds:"); import_sounds()
        sys.exit(0)
    print("textures:"); import_textures()
    print("sounds:");   import_sounds()
    print("models:");   import_models()
    print("done. Credits: assets/CREDITS.md")
