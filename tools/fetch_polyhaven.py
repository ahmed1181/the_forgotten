"""Download CC0 models and textures from Poly Haven (https://polyhaven.com) into assets/_incoming/polyhaven/.

    py tools/fetch_polyhaven.py            # everything in MODELS and TEXTURES below (skips files already there)

Safety: only .gltf/.bin/.jpg files are written, every file is checked against Poly Haven's md5, and
paths are taken from Poly Haven's own file list (no '..', no absolute paths). Each asset's authors
are saved to meta.json so assets/CREDITS.md can name them. Then run `py tools/import_polyhaven.py`.
"""
import hashlib
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "_incoming", "polyhaven")
API = "https://api.polyhaven.com"
UA = {"User-Agent": "Mozilla/5.0"}
SAFE_EXT = (".gltf", ".bin", ".jpg")

MODELS = [
    # Episode 3, the new story (2026-12-10; the user pre-approved the approved sources)
    "bolt_action_rifle_7_62", "vintage_radio_transceiver", "wooden_table_02", "life_jacket", "lifebuoy",
    "fishermans_hat", "wooden_barrels_01", "painted_wooden_cabinet", "vintage_binocular", "postcard_set_01",
    "wicker_basket_01", "brass_pan_01", "handsaw_wood", "fish_knife", "root_cluster_01",
    "rock_moss_set_02", "Camera_01", "wooden_ladder", "can_rusted", "boulder_01",
    "wooden_stool_01",
    # living room / hall
    "Sofa_01", "ArmChair_01", "CoffeeTable_01", "Television_01", "ClassicConsole_01", "potted_plant_01",
    "potted_plant_04", "wooden_bookshelf_worn", "side_table_01", "mantel_clock_01", "Rockingchair_01",
    "throw_pillows_01", "fancy_picture_frame_01", "hanging_picture_frame_02", "standing_picture_frame_01",
    "vintage_grandfather_clock_01", "Ottoman_01", "book_encyclopedia_set_01", "ornate_mirror_01",
    # dining / kitchen
    "WoodenTable_02", "dining_chair_02", "wine_bottles_01", "electric_stove", "vintage_microwave",
    "vintage_electric_kettle", "wooden_cutting_board", "pot_enamel_01", "food_apple_01", "jug_01",
    "wooden_bowl_01", "Chandelier_02",
    # office
    "WoodenTable_03", "classic_laptop", "desk_lamp_arm_01", "modern_arm_chair_01", "binder_notebook",
    "office_notepads",
    # bedrooms
    "GothicBed_01", "old_bed_frame", "ClassicNightstand_01", "drawer_cabinet", "GothicCabinet_01",
    "alarm_clock_01", "vintage_suitcase", "painted_wooden_nightstand", "vintage_wooden_drawer_01",
    # bathroom
    "plunger",
    # garage / shed / basement
    "metal_tool_chest", "steel_frame_shelves_01", "steel_frame_shelves_02", "cardboard_box_01",
    "metal_jerrycan", "Barrel_01", "portable_generator", "ladder_sectioned_01", "wooden_crate_01",
    "old_tyre", "rusted_spade_01", "power_box_01", "lightbulb_01", "WoodenTable_01", "plastic_crate_01",
    "watering_can_metal_01", "planter_box_01", "planter_pot_clay", "small_lpg_tank",
    # the attic nest
    "trashbag", "plastic_bottle_gallon", "russian_food_cans_01", "long_life_food", "cigarette_pack",
    "binoculars", "vintage_video_camera", "vintage_flashlight",
    # lights
    "modern_ceiling_lamp_01", "hanging_industrial_lamp", "industrial_wall_lamp", "security_light",
    # outside
    "tree_stump_01", "rock_moss_set_01", "fern_02", "shrub_03", "metal_trash_can", "wooden_picnic_table",
    "stone_fire_pit", "garden_gnome", "dead_tree_trunk",
    # 2026-12-01 evening: furnishing pass ("the rooms feel so empty")
    "sofa_03", "coffee_table_round_01", "side_table_tall_01", "wall_clock",
    "ceramic_vase_01", "ceramic_vase_03", "potted_plant_02", "boombox", "cassette_player", "ceiling_fan",
    "dining_table", "tea_set_01", "brass_candleholders", "bananas", "metal_jug", "wooden_spoon",
    "multi_cleaner_bottle", "plastic_broom", "dustpan", "stationery_supplies", "Shelf_01",
    "standing_picture_frame_02", "vintage_cabinet_01", "wicker_basket_01", "wicker_basket_02",
    "rubber_boots", "rubber_duck_toy", "bleach_bottle", "all_purpose_cleaner", "multi_cleaner_5_litre",
    "wooden_bucket_01", "mousetrap", "tool_cart", "metal_toolbox", "compost_bags", "garden_gloves_01",
    "vintage_oil_lamp", "wooden_barrels_01", "painted_wooden_shelves", "outdoor_table_chair_set_01",
    "wooden_axe", "street_lamp_01", "exterior_aircon_unit", "hanging_picture_frame_01",
    "fancy_picture_frame_02", "Lantern_01", "wooden_stool_01",
    # the hallway landline, the gas station shop (2026-12-02)
    "vintage_telephone_wall_clock", "CashRegister_01", "korean_public_payphone_01", "WetFloorSign_01",
    "korean_fire_extinguisher_01", "CheeseBox_01", "food_avocado_01", "food_lime_01", "food_pears_asian_01",
    "plastic_crate_02", "street_lamp_02",
    # Episode 2 - THE LAST WARD: the hospital (2026-12-02)
    "wheelchair_01", "metal_office_desk", "medical_box", "medical_tape", "clipboard",
    "mounted_fluorescent_lights", "caged_hanging_light", "industrial_caged_sconce", "bolt_cutters_01",
    "crowbar_01", "pipe_wrench", "flood_lights", "portable_searchlight", "large_iron_gate", "street_rat",
    "vintage_crutches_01", "vintage_day_bed", "SchoolChair_01", "SchoolDesk_01", "standing_chalkboard_01",
    "painted_wooden_bench", "wooden_candlestick", "industrial_microscope", "chemistry_set",
    "vintage_radio_transceiver", "portable_cassette_player", "metal_stool_01", "plastic_monobloc_chair_01",
    "BarberShopChair_01", "concrete_road_barrier", "industrial_storage_cart", "utility_box_01", "fire_alarm",
    "security_camera_01", "water_manhole_cover", "barrel_stove", "old_gas_mask", "round_spectacles",
    "television_02", "worn_metal_rack", "steel_frame_shelves_03", "metal_jerrycan_green",
    "painted_wooden_cabinet", "modern_wooden_cabinet", "WoodenChair_01", "Camera_01", "modified_thermos",
    "cement_bag", "sledgehammer_01", "GreenChair_01", "vintage_stapler", "decorative_book_set_01",
    "hand_truck", "old_military_crate", "chinese_screen_panels", "pull_chain_light_socket", "pocket_watch",
    "covered_car", "carved_wooden_elephant", "chess_set", "fire_hydrant", "rollershutter_door",
    "SchoolDesk_01", "industrial_wall_sconce", "vintage_microscope", "magnifying_glass_01",
    # Episode 3 - THE LAST CAMPFIRE (2026-12-08): kindling at the forest edge
    "dry_branches_medium_01",
    # Episode 3 asset pass (2026-12-08, docs/ASSET_PLAN.md, approved by the user)
    "folding_wooden_stool", "hatchet", "vintage_lighter", "tree_stump_02", "small_plastic_torch",
]

TEXTURES = [
    "old_wood_floor", "wood_floor_worn", "laminate_floor_02", "beige_wall_001", "painted_plaster_wall",
    "decrepit_wallpaper", "worn_plaster_wall", "floor_tiles_06", "interior_tiles", "ceiling_interior",
    "weathered_plank_siding", "roof_slates_02", "concrete_floor_worn_001", "garage_floor",
    "forest_leaves_02", "forrest_ground_01", "gravel_road", "pine_bark", "dirty_carpet", "raw_plank_wall",
    "brick_wall_006", "kitchen_wood", "wood_table_worn", "rusty_metal_02", "dark_wooden_planks",
    "rough_pine_door",
    # Episode 2 - THE LAST WARD
    "peeling_painted_wall", "old_linoleum_flooring_01", "dirty_tiles", "long_white_tiles",
    "worn_cracked_plaster", "terrazzo_tiles", "dirty_concrete", "slumped_mortar_brick", "red_brick_03",
    "sparse_grass", "muddy_tracks", "leather_white", "blue_plaster_weathered", "worn_tile_floor",
    # Episode 3 - THE LAST CAMPFIRE forest pass (ground layers; forest_leaves_04 + rocky_trail are from
    # Poly Haven's "pine_forest" collection)
    "forest_leaves_04", "mud_forest", "mossy_rock", "rocky_trail", "forest_ground_04",
    # Episode 3 asset pass (docs/ASSET_PLAN.md): ash round the fire, the lake edge, the cabin's log walls
    "burned_ground_01", "damp_beach_sand", "wood_trunk_wall",
    # Episode 1 asset pass (2026-12-10): fabrics and wallpaper for the house
    "floral_jacquard", "quatrefoil_jacquard_fabric", "terry_cloth", "rough_linen", "gingham_check", "velour_velvet",
    "marble_01", "rounded_square_tiled_wall", ]

# HDRIs: only Poly Haven's tonemapped JPG (the .hdr/.exr types are not on the allowed list); it is
# full size (about 50 MB), tools/import_polyhaven.py shrinks it for the sky
HDRIS = ["rogland_clear_night"]


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception as exc:                       # network hiccup: retry
            if i == tries - 1:
                raise
            print("  retry", url, exc)
            time.sleep(2)


def safe_rel(rel):
    rel = rel.replace("\\", "/")
    if rel.startswith("/") or ".." in rel.split("/") or ":" in rel:
        raise ValueError(f"unsafe path from API: {rel}")
    if not rel.lower().endswith(SAFE_EXT):
        raise ValueError(f"unexpected file type: {rel}")
    return rel


def save(path, data, md5):
    if md5 and hashlib.md5(data).hexdigest() != md5:
        raise ValueError(f"md5 mismatch for {path}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def fetch_one(asset, kind):
    folder = os.path.join(OUT, kind, asset)
    meta_path = os.path.join(folder, "meta.json")
    if os.path.exists(meta_path):
        return
    files = json.loads(get(f"{API}/files/{asset}"))
    info = json.loads(get(f"{API}/info/{asset}"))
    jobs = []
    if kind == "hdris":
        f = files["tonemapped"]
        jobs.append((safe_rel(f"{asset}_tonemapped.jpg"), f["url"], f.get("md5")))
    elif kind == "models":
        g = files["gltf"]["1k"]["gltf"]
        jobs.append((safe_rel(os.path.basename(g["url"])), g["url"], g.get("md5")))
        for rel, f in g["include"].items():
            rel = safe_rel(rel)
            name = os.path.basename(rel)
            if rel.endswith(".bin") or "_diff_" in name or "_nor_gl_" in name:
                jobs.append((rel, f["url"], f.get("md5")))
    else:
        for key in ("Diffuse", "nor_gl"):
            f = files[key]["1k"]["jpg"]
            jobs.append((safe_rel(f"{asset}_{key.lower()}_1k.jpg"), f["url"], f.get("md5")))
    for rel, url, md5 in jobs:
        save(os.path.join(folder, rel), get(url), md5)
    meta = {"id": asset, "name": info.get("name", asset), "authors": list(info.get("authors", {}).keys()),
            "url": f"https://polyhaven.com/a/{asset}", "license": "CC0", "files": [j[0] for j in jobs]}
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    print("  ok", kind, asset, len(jobs), "files")


def main(only=None):
    for kind, names in (("models", MODELS), ("textures", TEXTURES), ("hdris", HDRIS)):
        for a in names:
            if only and a not in only:
                continue
            try:
                fetch_one(a, kind)
            except Exception as exc:
                print("  FAILED", a, exc)


if __name__ == "__main__":
    main(set(sys.argv[1:]) or None)
