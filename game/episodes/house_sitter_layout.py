"""Episode 1 - THE HOUSE-SITTER: the Hallorans' house as DATA (same format as game/layout.py).

The same shell as the old house, re-dressed as an ordinary family home in the woods: real furniture
models (Poly Haven, "prop" pieces), ceiling lights with wall switches, windows, a porch, a gravel
driveway down to the road. The attic above the storage room is where someone has been living.

Furniture: (kind, x, z, rotation, options). Rotation 0..3 = quarter turns; at 0 a piece faces +z.
"prop" pieces take the Poly Haven asset name: ("prop", x, z, rot, dict(asset="Sofa_01", ...)).
"""

P = "prop"


def pr(asset, x, z, rot=0, **kw):
    kw["asset"] = asset
    return (P, x, z, rot, kw)


def lamp(x, z, style="dome", **kw):
    return ("ceiling_lamp", x, z, 0, dict(style=style, **kw))


# light switches: (room, x, z, rotation) - the plate faces into the room
SWITCHES = [
    ("entrance", 10.85, 15.89, 2), ("mainhall", 11.4, 10.89, 2), ("living", 6.89, 12.6, 1),
    ("dining", 13.11, 12.6, 3), ("kitchen", 6.89, 5.0, 1), ("study", 13.11, 6.9, 3),
    ("pantry", 5.4, 2.89, 2), ("sunroom", 18.3, 2.89, 2), ("garage", 20.11, 12.0, 3),
    ("uphall", 12.89, 7.0, 1), ("master", 13.11, 6.9, 3), ("guest", 6.89, 5.0, 1),
    ("bathroom", 6.89, 11.5, 1), ("storage", 10.8, 11.11, 0), ("attic", 12.89, 13.6, 1),
    ("basement", 6.89, 2.2, 1), ("workshop", 7.11, 7.0, 3),
]

ROOMS = [
    # ------------------------------------------------------------------ ground floor
    dict(id="entrance", name="FOYER", level=0, rect=(7, 11, 13, 16),
         wall="plaster", floor="oakfloor", footsteps="wood", tint=(0.80, 0.82, 0.70), wainscot=(0.92, 0.90, 0.82),
         furniture=[
             ("picture", 7.105, 14.6, 3, dict(w=0.55, h=0.42, n=1)),
             ("picture", 12.895, 12.4, 1, dict(w=0.5, h=0.4, n=3)),
             pr("rubber_boots", 7.95, 15.5, 2, solid=False),
             pr("fishermans_hat", 12.35, 11.4, 0, solid=False, y=0.76),
             ("rug2", 10.0, 13.6, 0, dict(w=1.6, d=2.6, tint=(0.9, 0.55, 0.45))),
             pr("ClassicConsole_01", 12.0, 11.35, 0, scale=0.8),
             pr("wooden_bowl_01", 11.75, 11.35, 0, solid=False, y=0.76, scale=0.8),
             pr("ornate_mirror_01", 12.0, 11.12, 0, solid=False, y=1.15),
             pr("potted_plant_04", 12.5, 11.35, 0, solid=False, y=0.76),
             ("shoes", 7.6, 15.4, 0, {}),
             pr("side_table_tall_01", 7.35, 11.4, 0),
             pr("Lantern_01", 7.35, 11.4, 0, solid=False, y=0.76),
             pr("wall_clock", 12.95, 14.6, 1, solid=False, y=2.0),
             pr("hanging_picture_frame_01", 7.05, 12.4, 3, solid=False, y=1.5),
             lamp(10.0, 13.5),
         ]),
    dict(id="mainhall", name="HALLWAY", level=0, rect=(7, 3, 13, 11),
         wall="plaster", floor="oakfloor", footsteps="wood", tint=(0.80, 0.82, 0.70), wainscot=(0.92, 0.90, 0.82),
         furniture=[
             # asset pass 2026-12-10: books and pictures
             ("books", 11.2, 3.39, 0, dict(y=0.07, w=1.1, seed=10, h=0.26, full=0.8)),
             ("books", 11.2, 3.39, 0, dict(y=0.39, w=1.1, seed=11, h=0.26, full=0.9)),
             ("books", 11.2, 3.39, 0, dict(y=0.66, w=1.1, seed=12, h=0.26, full=0.6)),
             ("books", 11.2, 3.39, 0, dict(y=0.96, w=1.1, seed=13, h=0.24, full=0.7)),
             ("books", 11.2, 3.39, 0, dict(y=1.27, w=1.1, seed=14, h=0.26, full=0.8)),
             ("picture", 8.95, 10.895, 2, dict(w=0.6, h=0.45, n=0)),
             pr("painted_wooden_bench", 12.6, 10.2, 1, scale=0.9),
             ("rug2", 10.7, 7.6, 0, dict(w=1.4, d=4.4, tint=(0.6, 0.65, 0.8))),
             pr("vintage_grandfather_clock_01", 12.68, 8.9, 1),
             pr("side_table_01", 12.66, 4.1, 1),
             pr("mantel_clock_01", 12.66, 4.3, 1, y=0.551, solid=False),
             # the house phone: an old red wall telephone above the little table (the 911 call)
             pr("vintage_telephone_wall_clock", 12.86, 3.95, 1, y=1.1, solid=False),
             pr("wooden_bookshelf_worn", 11.2, 3.39, 0),
             pr("fancy_picture_frame_01", 8.1, 3.12, 0, solid=False, y=1.45),
             ("picture", 12.895, 6.9, 1, dict(w=0.5, h=0.38, n=2)),
             lamp(10.4, 7.2),
         ]),
    dict(id="living", name="LIVING ROOM", level=0, rect=(0, 9, 7, 16),
         wall="wallflower", floor="oakfloor", footsteps="wood", tint=(0.72, 0.78, 0.62), wainscot=(0.88, 0.86, 0.78),
         furniture=[
             ("books", 6.61, 10.6, 1, dict(y=0.07, w=1.1, seed=20, h=0.26, full=0.6)),
             ("books", 6.61, 10.6, 1, dict(y=0.39, w=1.1, seed=21, h=0.26, full=0.7)),
             ("books", 6.61, 10.6, 1, dict(y=0.66, w=1.1, seed=22, h=0.26, full=0.8)),
             ("books", 6.61, 10.6, 1, dict(y=0.96, w=1.1, seed=23, h=0.24, full=0.9)),
             ("picture", 0.105, 10.1, 3, dict(w=0.5, h=0.4, n=3)),
             ("picture", 4.6, 9.105, 0, dict(w=0.7, h=0.5, n=0)),
             ("picture", 6.895, 14.9, 1, dict(w=0.5, h=0.6, n=2)),
             pr("tea_set_01", 2.0, 11.65, 0, solid=False, y=0.38, scale=0.9),
             pr("vintage_radio_transceiver", 6.5, 15.5, 1, solid=False),
             ("rug2", 2.0, 12.0, 0, dict(w=2.6, d=3.2, tint=(0.7, 0.75, 0.6))),
             pr("WoodenTable_01", 1.7, 9.45, 0, scale=0.7),
             pr("Television_01", 1.7, 9.45, 0, y=0.39, solid=False),
             pr("sofa_03", 1.9, 13.45, 2),
             pr("throw_pillows_01", 1.9, 13.55, 2, solid=False, y=0.45, scale=0.9),
             pr("CoffeeTable_01", 1.9, 11.55, 0, scale=0.9),
             pr("book_encyclopedia_set_01", 1.6, 11.55, 0, solid=False, y=0.38, scale=0.5),
             pr("ceramic_vase_01", 2.25, 11.5, 0, solid=False, y=0.38, scale=0.7),
             pr("ArmChair_01", 4.1, 11.4, 1),
             pr("Ottoman_01", 4.6, 12.9, 0, scale=0.8),
             pr("side_table_tall_01", 3.6, 13.6, 0),
             pr("potted_plant_04", 3.6, 13.6, 0, solid=False, y=0.76),
             pr("wooden_bookshelf_worn", 6.61, 10.6, 1),
             pr("boombox", 5.25, 9.35, 0, scale=0.7),
             pr("potted_plant_01", 0.55, 15.4, 0),
             pr("potted_plant_02", 6.45, 9.55, 0),
             pr("fancy_picture_frame_02", 1.9, 15.92, 2, solid=False, y=1.55),
             pr("wall_clock", 6.95, 12.0, 1, solid=False, y=2.05),
             pr("hanging_picture_frame_01", 0.04, 12.7, 3, solid=False, y=1.55),
             lamp(2.6, 12.3),
         ]),
    dict(id="dining", name="DINING ROOM", level=0, rect=(13, 9, 20, 16),
         wall="plaster_b", floor="oakfloor", footsteps="wood", tint=(0.70, 0.38, 0.32), wainscot=(0.90, 0.87, 0.79),
         furniture=[
             ("picture", 13.105, 10.4, 3, dict(w=0.6, h=0.45, n=4)),
             ("picture", 14.6, 15.895, 2, dict(w=0.6, h=0.45, n=5)),
             ("picture", 16.6, 9.105, 0, dict(w=0.9, h=0.6, n=1, y=1.75)),
             pr("potted_plant_01", 13.6, 15.4, 0),
             pr("potted_plant_02", 19.4, 9.6, 0),
             ("rug2", 16.6, 12.5, 0, dict(w=3.2, d=2.4, tint=(0.75, 0.5, 0.4))),
             pr("dining_table", 16.6, 12.5, 0),
             pr("dining_chair_02", 16.0, 11.55, 0), pr("dining_chair_02", 17.2, 11.55, 0),
             pr("dining_chair_02", 16.0, 13.45, 2), pr("dining_chair_02", 17.2, 13.45, 2),
             pr("brass_candleholders", 16.6, 12.5, 0, solid=False, y=0.88, scale=0.6),
             pr("vintage_cabinet_01", 19.64, 14.3, 1),
             pr("ClassicConsole_01", 16.6, 9.4, 0, scale=0.85),
             pr("wine_bottles_01", 16.2, 9.4, 0, solid=False, y=0.81, only="wine_bottles_01_bordeaux"),
             pr("standing_picture_frame_01", 17.2, 9.35, 0, solid=False, y=0.81),
             ("picture", 19.895, 12.5, 1, dict(w=0.5, h=0.38, n=4)),
             ("ceiling_lamp", 16.6, 12.5, 0, dict(style="chandelier")),
         ]),
    dict(id="kitchen", name="KITCHEN", level=0, rect=(0, 3, 7, 9),
         wall="plaster_b", floor="tile", footsteps="tile", tint=(1.0, 0.93, 0.70),
         furniture=[
             ("picture", 0.105, 3.9, 3, dict(w=0.3, h=0.4, n=4)),
             ("picture", 6.895, 5.9, 1, dict(w=0.4, h=0.4, n=4)),
             pr("plastic_broom", 6.75, 8.75, 0, solid=False, yaw=20),
             ("cabinets", 0.85, 3.41, 0, dict(l=1.5)),
             pr("electric_stove", 1.85, 3.43, 0),
             ("kitchen_sink", 2.65, 3.41, 0, dict(l=1.1)),
             ("cabinets", 3.85, 3.41, 0, dict(l=1.3)),
             ("fridge_tall", 4.93, 3.45, 0, {}),
             ("wall_cabinets", 0.85, 3.27, 0, dict(l=1.5)),
             ("wall_cabinets", 3.85, 3.27, 0, dict(l=1.3)),
             pr("vintage_microwave", 3.95, 3.36, 0, y=0.93, scale=0.5, solid=False),
             pr("vintage_electric_kettle", 0.55, 3.36, 0, y=0.93, solid=False),
             pr("wooden_cutting_board", 1.15, 3.45, 0, y=0.93, solid=False),
             pr("pot_enamel_01", 1.85, 3.5, 0, y=0.86, solid=False),
             ("table", 3.6, 6.6, 0, dict(w=1.2, d=0.8, h=0.76)),
             pr("dining_chair_02", 3.6, 7.25, 2),
             pr("wooden_bowl_01", 5.55, 8.7, 0, solid=False, scale=0.6),               # Biscuit's bowls
             pr("wooden_bowl_01", 5.85, 8.7, 0, solid=False, scale=0.6, tint=(0.6, 0.7, 0.9)),
             pr("wooden_bowl_01", 3.35, 6.5, 0, y=0.76, solid=False),
             pr("food_apple_01", 3.33, 6.5, 0, y=0.79, solid=False),
             pr("food_apple_01", 3.4, 6.45, 0, y=0.79, solid=False, yaw=50),
             pr("bananas", 4.1, 3.4, 0, y=0.93, solid=False, scale=0.6),
             pr("multi_cleaner_bottle", 3.05, 3.38, 0, y=0.93, solid=False),
             pr("wooden_spoon", 1.45, 3.5, 0, y=0.94, solid=False, yaw=70),
             pr("jug_01", 0.25, 3.4, 0, y=0.93, solid=False),
             pr("Shelf_01", 6.72, 6.9, 1, scale=0.9),
             pr("jug_01", 6.72, 6.7, 1, y=1.1, solid=False),
             pr("ceramic_vase_03", 6.72, 7.2, 1, y=1.1, solid=False),
             pr("book_encyclopedia_set_01", 6.72, 6.9, 1, y=1.48, solid=False, scale=0.45),
             pr("dustpan", 0.7, 8.65, 0, solid=False, yaw=-20),
             pr("wall_clock", 0.05, 6.8, 3, solid=False, y=2.05),
             pr("wooden_stool_01", 4.5, 6.6, 0, scale=0.9),
             lamp(3.5, 6.0),
         ]),
    dict(id="study", name="OFFICE", level=0, rect=(13, 3, 20, 9),
         wall="plaster", floor="oakfloor", footsteps="wood", tint=(0.50, 0.60, 0.64), wainscot=(0.42, 0.30, 0.22),
         furniture=[
             ("books", 14.4, 8.61, 2, dict(y=0.07, w=1.1, seed=30, h=0.26, full=0.8)),
             ("books", 14.4, 8.61, 2, dict(y=0.39, w=1.1, seed=31, h=0.26, full=0.9)),
             ("books", 14.4, 8.61, 2, dict(y=0.66, w=1.1, seed=32, h=0.26, full=0.6)),
             ("books", 14.4, 8.61, 2, dict(y=0.96, w=1.1, seed=33, h=0.24, full=0.7)),
             ("books", 14.4, 8.61, 2, dict(y=1.27, w=1.1, seed=34, h=0.26, full=0.8)),
             ("books", 15.9, 8.61, 2, dict(y=0.07, w=1.1, seed=40, h=0.26, full=0.6)),
             ("books", 15.9, 8.61, 2, dict(y=0.39, w=1.1, seed=41, h=0.26, full=0.7)),
             ("books", 15.9, 8.61, 2, dict(y=0.66, w=1.1, seed=42, h=0.26, full=0.8)),
             ("books", 15.9, 8.61, 2, dict(y=0.96, w=1.1, seed=43, h=0.24, full=0.9)),
             ("books", 15.9, 8.61, 2, dict(y=1.27, w=1.1, seed=44, h=0.26, full=0.6)),
             ("picture", 18.4, 8.895, 2, dict(w=0.6, h=0.5, n=3)),
             ("picture", 13.105, 7.8, 3, dict(w=0.4, h=0.5, n=4)),
             pr("chess_set", 19.65, 8.35, 1, y=1.2, solid=False, scale=0.8),
             pr("magnifying_glass_01", 16.95, 3.3, 0, y=0.83, solid=False),
             ("rug2", 16.5, 6.0, 0, dict(w=2.4, d=2.0, tint=(0.5, 0.55, 0.7))),
             pr("WoodenTable_03", 16.5, 3.39, 0),
             pr("modern_arm_chair_01", 16.5, 4.45, 2, scale=0.85),
             pr("classic_laptop", 16.6, 3.38, 0, y=0.83, solid=False, scale=0.6,
                only=["classic_laptop", "classic_laptop_screen"]),
             pr("desk_lamp_arm_01", 15.95, 3.35, 0, y=0.83, solid=False, scale=0.8,
                lights=[(0, 1.2, 0.15, (1.0, 0.85, 0.6), 0.9, "electric")]),
             pr("binder_notebook", 17.05, 3.45, 0, y=0.83, solid=False, only="binder_notebook_closed"),
             pr("wooden_bookshelf_worn", 14.4, 8.61, 2),
             pr("wooden_bookshelf_worn", 15.9, 8.61, 2),
             pr("drawer_cabinet", 19.65, 8.2, 1, scale=0.8),
             pr("cassette_player", 19.65, 8.0, 1, y=1.2, solid=False),
             pr("Shelf_01", 13.3, 4.3, 3, scale=0.9),
             pr("book_encyclopedia_set_01", 13.3, 4.3, 3, y=1.1, solid=False),
             pr("book_encyclopedia_set_01", 13.3, 4.4, 3, y=0.62, solid=False, scale=0.45),
             pr("stationery_supplies", 16.2, 3.25, 0, y=0.83, solid=False),      # (on the desk, not past it)
             pr("potted_plant_01", 19.45, 5.6, 0),                 # (not in front of the sunroom door)
             pr("hanging_picture_frame_01", 16.5, 3.05, 0, solid=False, y=1.65),
             pr("wicker_basket_01", 17.2, 4.0, 0, solid=False, scale=1.0),
             lamp(16.5, 6.0),
         ]),
    dict(id="pantry", name="LAUNDRY", level=0, rect=(0, 0, 7, 3),
         wall="plaster_b", floor="tile", footsteps="tile", tint=(0.9, 0.9, 0.85),
         furniture=[
             ("washing_machine", 1.36, 2.67, 2, {}), ("washing_machine", 2.0, 2.67, 2, dict(dryer=True)),
             pr("wicker_basket_01", 2.0, 2.65, 0, y=0.97, solid=False),
             pr("bleach_bottle", 1.2, 2.72, 2, y=0.97, solid=False),
             pr("steel_frame_shelves_02", 3.0, 2.65, 2),
             pr("long_life_food", 3.0, 2.65, 2, y=1.05, solid=False, scale=0.8),
             pr("russian_food_cans_01", 2.9, 2.62, 2, y=1.52, solid=False),
             pr("plastic_bottle_gallon", 3.15, 2.6, 2, y=0.2, solid=False),
             pr("bleach_bottle", 2.6, 2.62, 2, y=1.52, solid=False),
             pr("multi_cleaner_5_litre", 3.75, 2.75, 2, solid=False),
             pr("wooden_bucket_01", 0.4, 2.6, 0, solid=False, scale=0.8),
             pr("plastic_broom", 0.25, 2.2, 0, solid=False, yaw=80),
             pr("mousetrap", 4.6, 2.85, 0, solid=False),
             ("ceiling_lamp", 3.6, 2.2, 0, dict(style="bulb", strength=1.4)),
         ]),
    dict(id="sunroom", name="SUNROOM", level=0, rect=(13, 0, 20, 3),
         wall="plaster_b", floor="tile", footsteps="tile", tint=(0.85, 0.95, 0.85),
         furniture=[
             pr("planter_box_01", 14.2, 0.32, 0), pr("planter_box_01", 15.8, 0.32, 0),
             pr("planter_box_01", 17.4, 0.32, 0),
             pr("potted_plant_04", 14.0, 0.32, 0, y=0.42, solid=False),
             pr("potted_plant_04", 15.9, 0.32, 0, y=0.42, solid=False, yaw=40),
             pr("potted_plant_04", 17.3, 0.32, 0, y=0.42, solid=False, yaw=-30),
             pr("planter_pot_clay", 19.4, 0.4, 0, solid=False),
             pr("Rockingchair_01", 17.7, 1.9, 1, scale=0.95),       # (clear of the door at x 19)
             ("ceiling_lamp", 16.5, 1.6, 0, dict(style="bulb", strength=1.3)),
         ]),
    dict(id="garage", name="GARAGE", level=0, rect=(20, 9, 28, 16),
         wall="cinder", floor="garagefloor", footsteps="stone", tint=(0.9, 0.9, 0.88),
         furniture=[
             ("workbench", 27.55, 13.5, 1, dict(l=2.0)),
             pr("metal_tool_chest", 27.5, 10.3, 1),
             pr("steel_frame_shelves_02", 21.1, 9.35, 0), pr("steel_frame_shelves_02", 21.75, 9.35, 0),
             pr("cardboard_box_01", 21.1, 9.35, 0, y=0.72, solid=False, scale=0.8),
             pr("cardboard_box_01", 21.75, 9.35, 0, y=1.43, solid=False, scale=0.8, yaw=90),
             pr("plastic_crate_01", 21.75, 9.35, 0, y=0.0, solid=False),
             pr("ladder_sectioned_01", 27.8, 15.4, 1),
             pr("portable_generator", 25.4, 9.55, 0),
             pr("old_tyre", 26.6, 15.75, 0, yaw=4), pr("old_tyre", 25.95, 15.75, 0, yaw=-6),
             pr("metal_jerrycan", 20.5, 15.5, 0),
             pr("cardboard_box_01", 23.0, 9.4, 0, scale=1.1),
             pr("cardboard_box_01", 23.0, 9.4, 0, y=0.38, scale=0.9, yaw=12, solid=False),
             pr("tool_cart", 27.4, 11.45, 1),
             pr("metal_toolbox", 27.6, 13.1, 1, y=0.9, solid=False),
             pr("garden_gloves_01", 27.6, 14.1, 0, y=0.9, solid=False),
             pr("compost_bags", 20.6, 13.6, 1, scale=0.8),
             ("ceiling_lamp", 24.0, 12.6, 0, dict(style="industrial", strength=2.0)),
         ]),
    dict(id="shed", name="TOOL SHED", level=0, rect=(22, 3, 27, 7),
         wall="planks", floor="planks", footsteps="wood", tint=(0.75, 0.7, 0.62),
         furniture=[
             ("workbench", 26.55, 5.0, 1, dict(l=1.8)),
             pr("rusted_spade_01", 26.7, 3.3, 0, yaw=10),
             pr("small_lpg_tank", 23.0, 6.5, 0),
             pr("Barrel_01", 23.8, 6.45, 0),
             pr("wooden_crate_01", 25.0, 3.35, 0, only=["wooden_crate_01", "wooden_crate_01_latch"]),
             pr("watering_can_metal_01", 26.55, 4.6, 1, y=0.95, solid=False),
             pr("wooden_axe", 22.3, 3.4, 0, solid=False, yaw=30),
             pr("wooden_bucket_01", 24.6, 6.5, 0, solid=False),
             pr("Lantern_01", 26.55, 5.6, 1, y=0.95, solid=False),
             ("ceiling_lamp", 24.5, 5.0, 0, dict(style="bulb", strength=1.2)),
         ]),
    # ------------------------------------------------------------------ upper floor
    dict(id="uphall", name="UPSTAIRS", level=1, rect=(7, 3, 13, 11),
         wall="plaster", floor="oakfloor", footsteps="wood", tint=(0.80, 0.82, 0.70), wainscot=(0.92, 0.90, 0.82),
         furniture=[
             ("picture", 12.895, 7.9, 1, dict(w=0.5, h=0.4, n=5)),
             ("picture", 8.6, 10.895, 2, dict(w=0.5, h=0.4, n=1)),
             pr("vintage_cabinet_01", 12.6, 9.3, 1, scale=0.6),
             ("rug2", 10.7, 7.6, 0, dict(w=1.2, d=4.6, tint=(0.75, 0.6, 0.5))),
             pr("ClassicConsole_01", 11.2, 3.32, 0, scale=0.7),
             pr("standing_picture_frame_01", 11.5, 3.32, 0, y=0.67, solid=False, yaw=-20),
             pr("potted_plant_04", 10.75, 3.32, 0, y=0.67, solid=False),
             pr("fancy_picture_frame_01", 12.88, 9.3, 1, solid=False, y=1.45),
             lamp(10.5, 7.3),
         ]),
    dict(id="master", name="THE HALLORANS' BEDROOM", level=1, rect=(13, 3, 20, 11),
         wall="wallflower", floor="oakfloor", footsteps="wood", tint=(0.85, 0.68, 0.64), wainscot=(0.92, 0.89, 0.83),
         furniture=[
             ("picture", 19.895, 5.4, 1, dict(w=0.6, h=0.45, n=0)),
             ("picture", 15.2, 10.895, 2, dict(w=0.5, h=0.6, n=4)),
             pr("tea_set_01", 19.6, 8.3, 1, y=1.5, solid=False, scale=0.7),
             ("rug2", 16.5, 6.2, 0, dict(w=2.6, d=2.2, tint=(0.8, 0.65, 0.6))),
             pr("GothicBed_01", 16.5, 4.12, 0,
                hide={"kind": "bed", "name": "BED", "enter": (-1.15, 0.2), "inside": (0, 0.2),
                      "face": (1, 0), "eye": 0.3}),
             pr("ClassicNightstand_01", 15.25, 3.31, 0), pr("ClassicNightstand_01", 17.75, 3.31, 0),
             pr("alarm_clock_01", 17.75, 3.3, 0, y=0.7, solid=False),
             pr("GothicCabinet_01", 18.5, 10.45, 2, scale=0.8,
                hide={"kind": "wardrobe", "name": "WARDROBE", "enter": (0, 1.0), "inside": (0, 0.05),
                      "face": (0, 1), "eye": 1.5}),
             pr("drawer_cabinet", 19.65, 8.3, 1),
             pr("ornate_mirror_01", 13.12, 8.6, 3, solid=False, y=1.1),
             pr("vintage_wooden_drawer_01", 13.55, 10.1, 3, scale=0.85),
             pr("ceramic_vase_01", 13.5, 9.8, 3, y=0.93, solid=False),
             pr("standing_picture_frame_02", 13.5, 10.4, 3, y=0.93, solid=False),
             pr("potted_plant_02", 19.4, 3.65, 0),
             pr("hanging_picture_frame_01", 16.5, 3.05, 0, solid=False, y=1.95),
             pr("wicker_basket_02", 15.1, 10.6, 0, solid=False, scale=1.3),
             lamp(16.5, 6.8),
         ]),
    dict(id="guest", name="GUEST ROOM", level=1, rect=(0, 3, 7, 9),
         wall="plaster", floor="laminate", footsteps="wood", tint=(0.66, 0.78, 0.88),
         furniture=[
             ("picture", 6.895, 6, 1, dict(w=0.5, h=0.4, n=5)),
             pr("rolling_suitcase", 0.6, 8.4, 3, scale=0.9),
             ("rug2", 2.8, 6.2, 0, dict(w=1.8, d=1.4, tint=(0.6, 0.7, 0.85))),
             ("mattress", 1.4, 4.1, 0, {}),                        # the covers are drawn by the episode
             pr("old_bed_frame", 1.4, 4.1, 0,
                hide={"kind": "bed", "name": "BED", "enter": (1.05, 0.3), "inside": (0, 0.3),
                      "face": (-1, 0), "eye": 0.3}),
             pr("painted_wooden_nightstand", 2.4, 3.38, 0, scale=0.9),
             pr("alarm_clock_01", 2.4, 3.38, 0, y=0.56, solid=False),
             pr("WoodenTable_03", 5.4, 8.66, 2, scale=0.85),
             pr("drawer_cabinet", 6.66, 7.3, 1, scale=0.8),
             ("picture", 0.105, 4.6, 3, dict(w=0.5, h=0.38, n=0)),
             pr("potted_plant_04", 5.0, 8.66, 0, y=0.71, solid=False),
             pr("vintage_oil_lamp", 5.8, 8.66, 0, y=0.71, solid=False, scale=0.6),
             pr("fancy_picture_frame_02", 3.5, 8.95, 2, solid=False, y=1.6),
             pr("wicker_basket_01", 4.4, 3.4, 0, solid=False),
             pr("wooden_stool_01", 6.5, 3.6, 0),
             lamp(3.5, 6.0),
         ]),
    dict(id="bathroom", name="BATHROOM", level=1, rect=(0, 9, 7, 16),
         wall="bathtile", floor="tile", footsteps="tile", tint=(0.95, 1.0, 1.0),
         furniture=[
             pr("medical_box", 6.6, 12.6, 1, y=1.3, solid=False),
             ("picture", 6.895, 11.9, 1, dict(w=0.35, h=0.4, n=3)),
             pr("rubber_duck_toy", 0.35, 13.1, 0, y=0.55, solid=False),
             ("bathtub", 0.5, 13.8, 3, {}),
             ("toilet", 6.5, 14.4, 1, {}),
             ("sink", 3.5, 15.6, 2, {}),
             pr("ornate_mirror_01", 3.5, 15.88, 2, solid=False, y=1.25),
             pr("plunger", 6.6, 15.5, 0, solid=False),
             ("rug2", 1.5, 13.8, 0, dict(w=0.7, d=1.2, tint=(0.55, 0.7, 0.8))),
             pr("bleach_bottle", 6.75, 15.6, 0, solid=False),
             pr("all_purpose_cleaner", 6.55, 15.75, 0, solid=False),
             ("shower", 0.5, 9.5, 0, dict(w=1.0, d=1.0)),
             ("vanity", 3.4, 9.28, 0, dict(l=1.4)),
             ("towel_rail", 5.4, 9.02, 0, dict(w=0.7, tint=(0.75, 0.45, 0.4))),
             ("towel_rail", 0.02, 15.0, 3, dict(w=0.6)),
             ("radiator", 0.04, 12.0, 3, dict(l=0.8)),
             pr("painted_wooden_shelves", 0.3, 10.95, 3),
             pr("wicker_basket_02", 0.3, 10.95, 3, y=0.58, solid=False),
             pr("ceramic_vase_03", 0.3, 10.75, 3, y=1.1, solid=False),
             pr("wicker_basket_01", 5.4, 15.6, 0, solid=False, scale=1.3),
             pr("wooden_stool_01", 2.2, 15.4, 0, scale=0.9),
             pr("potted_plant_04", 4.6, 15.75, 0, solid=False),
             lamp(3.5, 12.5),
         ]),
    dict(id="storage", name="STORAGE ROOM", level=1, rect=(7, 11, 13, 16),
         wall="plaster_b", floor="planks", footsteps="wood", tint=(0.78, 0.76, 0.72),
         furniture=[
             pr("cardboard_box_01", 7.5, 11.6, 0), pr("cardboard_box_01", 7.5, 11.6, 0, y=0.34, yaw=8, solid=False),
             pr("cardboard_box_01", 8.15, 11.55, 0, scale=0.9, yaw=-5),
             ("trunk", 12.3, 11.7, 0, dict(w=1.0)),
             ("mannequin", 12.4, 13.0, 1, {}),
             pr("vintage_suitcase", 7.6, 13.2, 1, only="vintage_suitcase_01*"),
             pr("Rockingchair_01", 10.0, 13.4, 2, yaw=15),
             ("ceiling_lamp", 10.0, 12.8, 0, dict(style="bulb", strength=1.2)),
         ]),
    # ------------------------------------------------------------------ attic
    dict(id="attic", name="ATTIC", level=2, rect=(7, 4.8, 13, 16),
         wall="planks", floor="planks", footsteps="wood", tint=(0.62, 0.56, 0.5),
         furniture=[
             # someone has been living up here
             ("sleeping_bag", 8.2, 6.0, 0, {}),
             pr("trashbag", 12.3, 5.4, 0), pr("trashbag", 11.7, 5.35, 0, yaw=60),
             pr("trashbag", 7.5, 8.0, 0, yaw=-30, scale=0.9),
             pr("wooden_crate_01", 10.4, 6.2, 1, only=["wooden_crate_01", "wooden_crate_01_lid"]),
             pr("vintage_video_camera", 10.35, 6.1, 1, y=0.35, solid=False),
             pr("binoculars", 10.5, 6.5, 1, y=0.35, solid=False),
             pr("russian_food_cans_01", 8.9, 7.3, 0, solid=False),
             pr("long_life_food", 9.1, 7.6, 0, solid=False, yaw=70, scale=0.8),
             pr("plastic_bottle_gallon", 7.45, 7.3, 0, solid=False),
             pr("plastic_bottle_gallon", 7.7, 7.25, 0, solid=False, yaw=40),
             pr("cigarette_pack", 8.95, 5.2, 0, solid=False, yaw=20),
             ("photos", 8.4, 4.92, 0, {}),
             ("candle", 9.6, 5.4, 0, {}),
             pr("vintage_oil_lamp", 7.4, 5.7, 0, solid=False, scale=0.6),
             pr("wooden_bucket_01", 7.45, 6.9, 0, solid=False, scale=0.8),
             # old storage further back
             pr("cardboard_box_01", 12.4, 9.6, 0), pr("cardboard_box_01", 12.4, 9.6, 0, y=0.34, yaw=10, solid=False),
             pr("vintage_suitcase", 7.6, 11.5, 1, only="vintage_suitcase_02*"),
             ("trunk", 12.3, 12.6, 1, dict(w=1.0)),
             ("crib", 8.0, 9.5, 0, {}),
             ("ceiling_lamp", 10.0, 10.0, 0, dict(style="bulb", strength=1.1)),
         ]),
    # behind the boarded-up end wall of the attic: the room nobody was meant to find (secret ending)
    dict(id="crawl", name="BEHIND THE BOARDS", level=2, rect=(7, 3, 13, 4.8),
         wall="planks", floor="planks", footsteps="wood", tint=(0.5, 0.46, 0.42),
         furniture=[
             pr("vintage_suitcase", 7.65, 3.45, 1, only="vintage_suitcase_01*"),
             pr("WoodenChair_01", 11.9, 3.55, 0, yaw=20),
             pr("round_spectacles", 11.9, 3.55, 0, y=0.47, solid=False, yaw=30),
             pr("pocket_watch", 8.9, 3.3, 0, solid=False, yaw=60),
             pr("office_notepads", 9.4, 3.35, 0, solid=False, yaw=-15),
             pr("rubber_boots", 12.55, 4.35, 3, solid=False),
             pr("vintage_oil_lamp", 10.6, 3.3, 0, solid=False, scale=0.6),
             ("ceiling_lamp", 10.0, 3.9, 0, dict(style="bulb", strength=0.7)),
         ]),
    # ------------------------------------------------------------------ basement
    dict(id="basement", name="BASEMENT", level=-1, rect=(0, 0, 7, 9),
         wall="cinder", floor="basement", footsteps="stone", tint=(0.85, 0.83, 0.8),
         furniture=[
             ("boiler", 3.5, 8.3, 0, {}),
             pr("power_box_01", 0.32, 5.5, 3, y=1.05, solid=False),
             pr("steel_frame_shelves_02", 0.35, 3.2, 3), pr("steel_frame_shelves_02", 0.35, 7.3, 3),
             pr("cardboard_box_01", 0.35, 3.2, 3, y=0.72, solid=False, scale=0.8),
             pr("plastic_crate_01", 0.35, 7.3, 3, y=0.72, solid=False),
             pr("Barrel_01", 6.3, 8.4, 0),
             pr("wooden_crate_01", 5.3, 8.45, 0, only=["wooden_crate_01", "wooden_crate_01_lid"]),
             pr("painted_wooden_shelves", 6.6, 3.6, 1),
             pr("multi_cleaner_5_litre", 6.6, 3.6, 1, y=0.62, solid=False),
             pr("wooden_bucket_01", 4.6, 8.5, 0, solid=False),
             pr("mousetrap", 2.2, 4.4, 0, solid=False, yaw=40),
             ("ceiling_lamp", 3.5, 3.0, 0, dict(style="bulb", strength=1.3)),
             ("ceiling_lamp", 3.0, 6.8, 0, dict(style="bulb", strength=1.1)),
         ]),
    dict(id="workshop", name="UTILITY ROOM", level=-1, rect=(7, 3, 13, 9),
         wall="cinder", floor="basement", footsteps="stone", tint=(0.8, 0.8, 0.82),
         furniture=[
             ("workbench", 11.0, 3.65, 0, dict(l=1.8)),
             pr("metal_tool_chest", 8.0, 3.45, 0),
             pr("old_tyre", 12.6, 8.6, 0),
             pr("metal_jerrycan", 9.0, 8.6, 0),
             pr("Barrel_01", 8.0, 8.4, 0),
             ("ceiling_lamp", 10.0, 6.0, 0, dict(style="bulb", strength=1.2)),
         ]),
]

for _room, _x, _z, _rot in SWITCHES:
    next(r for r in ROOMS if r["id"] == _room)["furniture"].append(("switch", _x, _z, _rot, {}))

DOORS = [
    dict(id="front", name="FRONT DOOR", a="entrance", b="yard", x=10.0, z=16.0, axis="x",
         swing="entrance", hinge=-1, locked_by="front_key"),
    dict(id="ent_living", name="LIVING ROOM DOOR", a="entrance", b="living", x=7.0, z=13.5, axis="z",
         swing="living", hinge=-1),
    dict(id="ent_dining", name="DINING ROOM DOOR", a="entrance", b="dining", x=13.0, z=13.5, axis="z",
         swing="entrance", hinge=1),
    dict(id="ent_main", name="ARCHWAY", a="entrance", b="mainhall", x=10.0, z=11.0, axis="x",
         kind="arch", width=1.8),
    dict(id="main_kitchen", name="KITCHEN DOOR", a="mainhall", b="kitchen", x=7.0, z=4.2, axis="z",
         swing="kitchen", hinge=-1),
    dict(id="main_study", name="OFFICE DOOR", a="mainhall", b="study", x=13.0, z=6.0, axis="z",
         swing="study", hinge=-1),
    dict(id="kitchen_living", name="LIVING ROOM DOOR", a="kitchen", b="living", x=3.5, z=9.0, axis="x",
         swing="living", hinge=-1),
    dict(id="kitchen_pantry", name="LAUNDRY DOOR", a="kitchen", b="pantry", x=6.2, z=3.0, axis="x",
         swing="kitchen", hinge=1),
    dict(id="back", name="BACK DOOR", a="kitchen", b="yard", x=0.0, z=7.6, axis="z",
         swing="kitchen", hinge=1, locked_by="front_key"),
    dict(id="study_sunroom", name="SUNROOM DOOR", a="study", b="sunroom", x=19.0, z=3.0, axis="x",
         swing="study", hinge=-1),
    dict(id="dining_garage", name="GARAGE DOOR", a="dining", b="garage", x=20.0, z=11.0, axis="z",
         swing="dining", hinge=-1),
    dict(id="garage_door", name="BIG GARAGE DOOR", a="garage", b="yard", x=24.0, z=16.0, axis="x",
         width=3.2, height=2.4, swing="garage", hinge=-1, locked_by="garage_opener"),
    dict(id="shed_door", name="SHED DOOR", a="shed", b="yard", x=22.0, z=5.0, axis="z",
         swing="shed", hinge=-1),
    dict(id="up_master", name="BEDROOM DOOR", a="uphall", b="master", x=13.0, z=6.0, axis="z",
         swing="master", hinge=1),
    dict(id="up_guest", name="GUEST ROOM DOOR", a="uphall", b="guest", x=7.0, z=4.2, axis="z",
         swing="guest", hinge=-1),
    dict(id="up_bath", name="BATHROOM DOOR", a="uphall", b="bathroom", x=7.0, z=10.45, axis="z",
         swing="bathroom", hinge=1),
    dict(id="up_storage", name="STORAGE ROOM DOOR", a="uphall", b="storage", x=10.0, z=11.0, axis="x",
         swing="storage", hinge=-1, locked_by="storage_stuck"),
    dict(id="base_utility", name="UTILITY ROOM DOOR", a="basement", b="workshop", x=7.0, z=6.0, axis="z",
         swing="basement", hinge=-1),
    # the far end of the attic was boarded up long ago... (the secret ending: pull the boards)
    dict(id="boards", name="BOARDED-UP WALL", a="attic", b="crawl", x=10.0, z=4.8, axis="x",
         swing="crawl", hinge=-1, locked_by="boards", material="planks", tint=(0.8, 0.72, 0.62)),
]

STAIRS = [
    dict(id="grand", name="STAIRS", lower=0, upper=1, lower_room="mainhall", upper_room="uphall",
         rect=(7.1, 5.4, 8.5, 10.0), axis="z", bottom=10.0, top=5.4, sides=["E"]),
    dict(id="cellar_stairs", name="BASEMENT STAIRS", lower=-1, upper=0, lower_room="basement", upper_room="pantry",
         rect=(1.0, 0.1, 6.0, 1.5), axis="x", bottom=6.0, top=1.0, sides=["S"]),
    dict(id="attic_stairs", name="ATTIC STAIRS", lower=1, upper=2, lower_room="storage", upper_room="attic",
         rect=(8.0, 14.4, 12.2, 15.8), axis="x", bottom=8.0, top=12.2, sides=["N"]),
]

WINDOWS = [
    dict(room="entrance", side="S", at=8.2, width=0.9), dict(room="entrance", side="S", at=11.8, width=0.9),
    dict(room="mainhall", side="N", at=9.6, width=1.0),
    dict(room="living", side="W", at=11.2, width=1.2), dict(room="living", side="W", at=14.2, width=1.2),
    dict(room="living", side="S", at=3.5, width=1.4),
    dict(room="dining", side="S", at=16.6, width=1.6),
    dict(room="kitchen", side="W", at=4.8, width=1.0, sill=1.05),
    dict(room="study", side="E", at=6.0, width=1.2),
    dict(room="sunroom", side="N", at=14.2, width=1.3, sill=0.6, top=2.3),
    dict(room="sunroom", side="N", at=15.8, width=1.3, sill=0.6, top=2.3),
    dict(room="sunroom", side="N", at=17.4, width=1.3, sill=0.6, top=2.3),
    dict(room="sunroom", side="E", at=1.5, width=1.4, sill=0.6, top=2.3),
    dict(room="garage", side="E", at=12.5, width=1.0, sill=1.2),
    dict(room="uphall", side="N", at=9.4, width=1.0),
    dict(room="master", side="N", at=14.3, width=1.0), dict(room="master", side="E", at=7.4, width=1.2),
    dict(room="guest", side="W", at=6.0, width=1.1), dict(room="guest", side="N", at=4.5, width=1.0),
    dict(room="bathroom", side="W", at=12.0, width=0.8, sill=1.3, top=2.0),
    dict(room="storage", side="E", at=12.6, width=0.9),
    dict(room="attic", side="S", at=10.0, width=0.7, sill=0.9, top=1.6),
    dict(room="crawl", side="N", at=11.6, width=0.7, sill=0.9, top=1.6),
    dict(room="shed", side="E", at=5.0, width=0.8, sill=1.1, top=1.8),
]

# curtains on the windows of the rooms people lived in (the rest stay bare)
CURTAINS = {"entrance": (0.45, 0.5, 0.42), "living": (0.55, 0.32, 0.28), "dining": (0.6, 0.5, 0.35),
            "study": (0.35, 0.4, 0.5), "master": (0.6, 0.38, 0.4), "guest": (0.4, 0.5, 0.6),
            "kitchen": (0.75, 0.7, 0.55), "uphall": (0.55, 0.45, 0.38)}
_ROT = {"N": 0, "S": 2, "W": 3, "E": 1}
for _w in WINDOWS:
    if _w["room"] in CURTAINS:
        _r = next(r for r in ROOMS if r["id"] == _w["room"])
        x0, z0, x1, z1 = _r["rect"]
        _side = _w["side"]
        _x, _z = {"N": (_w["at"], z0 + 0.03), "S": (_w["at"], z1 - 0.03),
                  "W": (x0 + 0.03, _w["at"]), "E": (x1 - 0.03, _w["at"])}[_side]
        _r["furniture"].append(("curtains", _x, _z, _ROT[_side],
                                dict(w=_w["width"], top=_w.get("top", 2.1), tint=CURTAINS[_w["room"]],
                                     long=_w["room"] not in ("kitchen",))))

GATE = None

# Your car, parked on the gravel in front of the house, facing the driveway out (+z).
CAR = dict(x=6.4, z=21.6, yaw=0.0, room="yard", parts=(),
           path=((6.4, 21.6), (6.6, 25.0), (9.0, 28.5), (10.0, 32.0), (10.0, 41.0), (10.6, 45.0),
                 (16.0, 46.6), (40.0, 46.6), (80.0, 46.6)))

ITEMS = [
    # Night 1
    dict(id="front_key", name="SPARE KEY", kind="key", room="yard", pos=(11.75, 0.0, 18.62),
         tint=(1.9, 1.6, 0.8)),
    # a hard-shell rolling suitcase (Loafbrr, CC0) standing by the back of your car
    dict(id="bag", name="YOUR BAG", kind="carry", room="yard", pos=(7.62, 0.0, 19.95), prop="rolling_suitcase",
         only="Suit*", yaw=75.0, tint=(0.42, 0.52, 0.78)),
    dict(id="note_diane", name="NOTE FROM DIANE", kind="note", note="note_diane", room="kitchen",
         pos=(3.85, 0.76, 6.75)),
    dict(id="watering_can", name="WATERING CAN", kind="carry", room="sunroom", pos=(19.3, 0.0, 2.4),
         prop="watering_can_metal_01", yaw=-20.0),
    dict(id="trash", name="TRASH BAG", kind="carry", room="kitchen", pos=(6.45, 0.0, 8.45), prop="trashbag",
         scale=0.85),
    # Night 2
    dict(id="groceries", name="GROCERIES", kind="carry", room="yard", pos=(5.3, 0.0, 22.6), prop="cardboard_box_01",
         scale=0.8, yaw=20.0),
    dict(id="power_bill", name="LETTER", kind="note", note="note_bill", room="yard", pos=(7.2, 1.2, 42.6)),
    # Night 3: in the attic
    dict(id="journal", name="NOTEBOOK", kind="note", note="note_journal", room="attic", pos=(10.45, 0.35, 5.85)),
    dict(id="polaroids", name="PHOTOS", kind="note", note="note_photos", room="attic", pos=(9.0, 0.0, 6.6)),
    dict(id="car_keys", name="YOUR CAR KEYS", kind="key", room="attic", pos=(8.4, 0.1, 6.9),
         tint=(1.6, 1.6, 1.7)),
    # Night 3: the neighbours' casserole dish; the toolbox for the banging shed door
    dict(id="dish", name="CASSEROLE DISH", kind="carry", room="kitchen", pos=(3.95, 0.76, 6.75), prop="pot_enamel_01",
         tint=(0.95, 0.75, 0.6)),
    dict(id="toolbox", name="TOOLBOX", kind="carry", room="garage", pos=(27.6, 0.9, 13.1), prop="metal_toolbox",
         yaw=90.0),
    # Night 4: a bucket for the leak, a spare fuse
    dict(id="bucket", name="BUCKET", kind="carry", room="pantry", pos=(0.45, 0.0, 2.55), prop="wooden_bucket_01",
         scale=0.8),
    dict(id="fuse", name="SPARE FUSE", kind="carry", room="workshop", pos=(10.6, 0.92, 3.6), model="fuse"),
    # Night 5: the camera 3-pack on the gas station counter (placed by gas_station below)
    # Night 7: a padlock in the garage (lock him in)
    dict(id="padlock", name="PADLOCK", kind="carry", room="garage", pos=(27.5, 0.9, 12.2), model="padlock"),
    # the guest book (a clue) and the twelve collectibles: the Vance family, and Eli
    dict(id="guestbook", name="GUEST BOOK", kind="note", note="note_guestbook", room="dining",
         pos=(16.95, 0.81, 9.42)),
    dict(id="c_photo", name="OLD PHOTO", kind="note", note="c_photo", room="living", pos=(2.15, 0.38, 11.75)),
    dict(id="c_foreclosure", name="LETTER", kind="note", note="c_foreclosure", room="study", pos=(14.5, 0.0, 8.05)),
    dict(id="c_clipping", name="NEWSPAPER CLIPPING", kind="note", note="c_clipping", room="kitchen",
         pos=(3.95, 0.76, 6.4)),
    dict(id="c_list", name="LIST OF NAMES", kind="note", note="c_list", room="attic", pos=(11.6, 0.0, 8.6)),
    dict(id="c_drawing", name="CHILD'S DRAWING", kind="note", note="c_drawing", room="guest", pos=(4.9, 0.0, 8.2)),
    dict(id="c_mother", name="LETTER", kind="note", note="c_mother", room="master", pos=(15.25, 0.7, 3.35)),
    dict(id="c_polaroid", name="POLAROID", kind="note", note="c_polaroid", room="garage", pos=(22.6, 0.0, 13.9)),
    dict(id="c_receipt", name="RECEIPT", kind="note", note="c_receipt", room="shed", pos=(26.5, 0.95, 5.35)),
    dict(id="c_phone", name="A DEAD PHONE", kind="note", note="c_phone", room="yard", pos=(-0.4, 0.0, 27.6)),
    dict(id="c_deed", name="OLD DEED", kind="note", note="c_deed", room="basement", pos=(5.6, 0.0, 6.1)),
    dict(id="c_eli", name="NOTE", kind="note", note="c_eli", room="bathroom", pos=(5.6, 0.0, 11.2)),
    dict(id="c_signed", name="PAGE", kind="note", note="c_signed", room="crawl", pos=(9.5, 0.0, 3.9)),
]

HOTSPOTS = [
    dict(id="gnome", name="GARDEN GNOME", room="yard", pos=(11.75, 0.3, 18.62), size=(0.4, 0.6, 0.4)),
    dict(id="fridge", name="FRIDGE", room="kitchen", pos=(4.93, 0.9, 3.85), size=(0.8, 1.8, 0.1)),
    dict(id="microwave", name="MICROWAVE", room="kitchen", pos=(3.95, 1.07, 3.4), size=(0.55, 0.3, 0.4)),
    dict(id="sink", name="SINK", room="kitchen", pos=(2.65, 0.95, 3.45), size=(0.65, 0.2, 0.5)),
    dict(id="tv", name="TV", room="living", pos=(1.7, 0.62, 9.45), size=(0.62, 0.48, 0.5)),
    dict(id="plants", name="PLANTS", room="sunroom", pos=(15.8, 0.55, 0.35), size=(4.6, 0.5, 0.5)),
    dict(id="bin", name="TRASH CAN", room="yard", pos=(13.3, 0.45, 42.6), size=(0.6, 0.9, 0.6)),
    dict(id="mailbox", name="MAILBOX", room="yard", pos=(7.2, 1.2, 42.6), size=(0.3, 0.3, 0.55)),
    dict(id="guest_bed", name="BED", room="guest", pos=(1.4, 0.5, 4.4), size=(0.95, 0.4, 1.8)),
    dict(id="breaker", name="FUSE BOX", room="basement", pos=(0.32, 1.3, 5.5), size=(0.3, 0.5, 0.5)),
    dict(id="phone", name="PHONE", room="mainhall", pos=(12.84, 1.35, 3.95), size=(0.3, 0.55, 0.4)),
    # places to sit down (HouseSitter.SEATS)
    dict(id="sofa", name="COUCH", room="living", pos=(1.9, 0.45, 13.4), size=(2.0, 0.8, 0.8)),
    dict(id="dinner_seat", name="CHAIR", room="dining", pos=(16.0, 0.55, 13.45), size=(0.5, 0.95, 0.5)),
    # nights 3-7
    dict(id="bowls", name="BISCUIT'S BOWLS", room="kitchen", pos=(5.7, 0.08, 8.7), size=(0.7, 0.18, 0.4)),
    dict(id="pruitt_door", name="THE PRUITTS' DOOR", room="yard", pos=(18.2, 1.1, 57.85), size=(1.1, 2.1, 0.3)),
    dict(id="shed_latch", name="SHED DOOR", room="yard", pos=(21.8, 1.1, 5.0), size=(0.25, 1.8, 1.0)),
    dict(id="shutter:living", name="WINDOW", room="living", pos=(0.12, 1.5, 11.2), size=(0.2, 1.2, 1.3)),
    dict(id="shutter:kitchen", name="WINDOW", room="kitchen", pos=(0.12, 1.55, 4.8), size=(0.2, 1.0, 1.1)),
    dict(id="shutter:dining", name="WINDOW", room="dining", pos=(16.6, 1.5, 15.88), size=(1.7, 1.2, 0.2)),
    dict(id="leak", name="DRIP", room="uphall", pos=(11.6, 0.06, 9.6), size=(0.6, 0.12, 0.6)),
    dict(id="stove", name="STOVE", room="kitchen", pos=(1.85, 0.95, 3.45), size=(0.6, 0.2, 0.5)),
]
from .house_sitter_nights import MOUNTS as _MOUNTS  # noqa: E402
HOTSPOTS += [dict(id="mount:" + m["id"], name="CAMERA SPOT", room=m["room"], pos=m["pos"], size=(0.35, 0.35, 0.35))
             for m in _MOUNTS]
HOTSPOTS += [dict(id="switch:" + r, name="LIGHT SWITCH", room=r, pos=(x, 1.25, z),
                  size=(0.25, 0.3, 0.25)) for r, x, z, _ in SWITCHES]

YARD_PROPS = [
    ("porch", 10.0, 16.0, 0, dict(w=4.6, d=2.0)),
    ("prop", 11.75, 18.62, 0, dict(asset="garden_gnome", yaw=200, solid=False, scale=0.9)),
    ("prop", 13.3, 42.6, 0, dict(asset="metal_trash_can", only=["metal_trash_can", "metal_trash_can_lid",
                                                                   "metal_trash_can_handle_left",
                                                                   "metal_trash_can_handle_right"])),
    ("mailbox_post", 7.2, 42.6, 0, {}),
    ("prop", 2.5, 24.0, 1, dict(asset="wooden_picnic_table")),
    ("prop", -1.5, 26.5, 0, dict(asset="stone_fire_pit")),
    ("prop", -7.0, 14.0, 0, dict(asset="tree_stump_01")),
    ("prop", 29.0, 26.0, 0, dict(asset="tree_stump_01", yaw=120)),
    ("prop", -9.0, 2.0, 0, dict(asset="rock_moss_set_01", only="rock_moss_set_01_rock02")),
    ("prop", 30.0, -6.0, 0, dict(asset="rock_moss_set_01", only="rock_moss_set_01_rock04")),
    ("prop", 18.0, 27.5, 0, dict(asset="rock_moss_set_01", only="rock_moss_set_01_rock05")),
    ("prop", -8.5, 22.0, 0, dict(asset="dead_tree_trunk", yaw=30, solid=False)),
    ("log", 21.2, 2.0, 0, {}), ("log", 21.2, 2.35, 0, {}),
    ("prop", 11.2, 15.95, 0, dict(asset="industrial_wall_lamp", y=1.9, solid=False,
                                  lights=[(0, -0.1, 0.35, (1.0, 0.75, 0.45), 1.6, "electric")])),
    # the road: two street lamps (pools of light you drive through) and the neighbours' things
    ("prop", -38.0, 49.7, 2, dict(asset="street_lamp_01",
                                  lights=[(0, 3.6, 0.35, (1.0, 0.8, 0.5), 2.6, "electric")])),
    ("prop", 36.0, 49.7, 2, dict(asset="street_lamp_01",
                                 lights=[(0, 3.6, 0.35, (1.0, 0.8, 0.5), 2.6, "electric")])),
    ("prop", 25.4, 62.0, 1, dict(asset="exterior_aircon_unit")),
    ("prop", -46.9, 62.0, 1, dict(asset="exterior_aircon_unit")),
    ("prop", 16.0, 55.5, 0, dict(asset="outdoor_table_chair_set_01")),
    ("prop", 24.0, 16.1, 0, dict(asset="security_light", y=2.55, solid=False, scale=0.8,
                                 lights=[(0, -0.2, 0.5, (0.85, 0.9, 1.0), 2.2, "electric")])),
]

STYLE = dict(
    yard="forest", siding="clapboard", trim=True, clearing=(-12.0, -12.0, 33.0, 30.0),
    driveway_x=(8.4, 11.6), road_z=46.0, trees=440, seed=9,
    # five pines at the edge of the clearing, 12-13 m from the sunroom, kitchen and living room windows:
    # cover for the man in the woods (the forest is thin there: the next trunk was over 20 m out)
    cover_trees=[(12.6, -11.4), (19.4, -11.0), (-10.6, 3.9), (-11.4, 6.8), (-11.0, 13.6)],
    roam=(-150.0, -42.0, 100.0, 80.0),         # how far you can walk (the world's edge, hidden in trees)
    station=dict(x=-120.0),                    # the GAS-N-GO, at the west end of the road (game/gas_station.py)
    # the neighbours, all across the road (the Hallorans' is the only driveway on the left going east)
    neighbors=[
        dict(x=-52.0, w=9.0, d=8.0, setback=8.0, floors=1, wall="clapboard", tint=(0.72, 0.78, 0.82),
             lit=(1,), porch=True, seed=1, car=(0.35, 0.36, 0.4)),
        dict(x=-24.0, w=11.0, d=8.5, setback=10.0, floors=2, wall="brick", tint=(0.8, 0.7, 0.65),
             lit=(), porch=False, seed=2),                                   # nobody home
        dict(x=20.0, w=10.0, d=8.0, setback=9.0, floors=2, wall="siding", tint=(0.9, 0.88, 0.8),
             lit=(4, 6), porch=True, seed=3, car=(0.45, 0.12, 0.1)),        # right across the road
        dict(x=50.0, w=9.5, d=7.5, setback=8.0, floors=1, wall="clapboard", tint=(0.86, 0.82, 0.7),
             lit=(), porch=True, seed=4),
        dict(x=78.0, w=12.0, d=9.0, setback=11.0, floors=2, wall="siding", tint=(0.6, 0.66, 0.62),
             lit=(0, 2), porch=True, seed=5, car=(0.2, 0.25, 0.2)),
    ],
    roofs=[  # gable roofs (rect, eaves height, rise, ridge axis)
        dict(rect=(7, 3, 13, 16), base=8.95, rise=1.9, axis="z"),
        dict(rect=(13, 3, 20, 11), base=5.95, rise=1.6, axis="x", flush="W"),
        dict(rect=(0, 3, 7, 16), base=5.95, rise=1.7, axis="z", flush="E"),
        dict(rect=(20, 9, 28, 16), base=2.95, rise=1.3, axis="x", flush="W"),
        dict(rect=(13, 11, 20, 16), base=2.95, rise=1.0, axis="x", flush="WN"),
    ],
)

PLAYER_START = (8.4, 21.0)
KILLER_SPAWN = (8.6, 12.5, 2)          # in the attic, behind the boxes
PLAYER_YAW = -90.0

# the gas station's goods (night 2) and its pump / counter / coffee machine
from .. import gas_station as _gs  # noqa: E402
ITEMS += _gs.items(STYLE, STYLE["road_z"])
_cx, _cz = _gs.to_world(_gs.spec(STYLE), STYLE["road_z"], 20.45, 4.2)
ITEMS.append(dict(id="campack", name="CAMERA 3-PACK", kind="carry", room="yard", pos=(_cx, 1.045, _cz),
                  model="campack", yaw=90.0))
HOTSPOTS += _gs.hotspots(STYLE, STYLE["road_z"])
