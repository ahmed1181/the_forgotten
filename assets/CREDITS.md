# Asset credits

Every file below is **CC0 1.0 (public domain dedication)**, except the three Episode 3 characters (Omar, Tessa, Pryce:
Renderpeople + Adobe Mixamo, see their sections below), which have their own licences. CC0 needs no attribution, but we list
the authors anyway because it is fair and makes the source of every file traceable.
License text: https://creativecommons.org/publicdomain/zero/1.0/

The original downloads are kept unchanged in `assets/_incoming/`. `py tools/import_assets.py`
turns them into the files the game uses (resized / colour-matched textures, trimmed / looped
sounds) in `assets/textures/`, `assets/sounds/` and `assets/models/`.
Downloaded on 2026-11-29.

## Textures - Poly Haven (polyhaven.com)

Each texture = a colour map (`_diff_1k.jpg`) and an OpenGL normal map (`_nor_gl_1k.jpg`), 1024 px.
Download URLs: `https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/<id>/<file>`

| Game material | Poly Haven asset | Author(s) | Source page | License |
|---|---|---|---|---|
| wall | Damaged Plaster (`damaged_plaster`) | Amal Kumar | https://polyhaven.com/a/damaged_plaster | CC0 |
| ceiling | Ceiling Interior (`ceiling_interior`) | Dimitrios Savva | https://polyhaven.com/a/ceiling_interior | CC0 |
| woodfloor | Old Wood Floor (`old_wood_floor`) | Guillaume Monsergent | https://polyhaven.com/a/old_wood_floor | CC0 |
| floor | Concrete Floor 02 (`concrete_floor_02`) | Rob Tuytel | https://polyhaven.com/a/concrete_floor_02 | CC0 |
| brick | Red Brick 03 (`red_brick_03`) | Rob Tuytel | https://polyhaven.com/a/red_brick_03 | CC0 |
| tile | Floor Tiles 06 (`floor_tiles_06`) | Rob Tuytel | https://polyhaven.com/a/floor_tiles_06 | CC0 |
| wood | Wood Table 001 (`wood_table_001`) | Dimitrios Savva, Rico Cilliers | https://polyhaven.com/a/wood_table_001 | CC0 |
| metal | Rusty Metal 02 (`rusty_metal_02`) | Rob Tuytel | https://polyhaven.com/a/rusty_metal_02 | CC0 |
| dirt | Forest Ground 04 (`forest_ground_04`) | Rob Tuytel, Rico Cilliers | https://polyhaven.com/a/forest_ground_04 | CC0 |
| bark | Bark Brown 02 (`bark_brown_02`) | Rob Tuytel | https://polyhaven.com/a/bark_brown_02 | CC0 |
| shingle | Roof Slates 02 (`roof_slates_02`) | Rob Tuytel | https://polyhaven.com/a/roof_slates_02 | CC0 |
| siding | Weathered Planks (`weathered_planks`) | Dario Barresi, Dimitrios Savva | https://polyhaven.com/a/weathered_planks | CC0 |
| carpet | Dirty Carpet (`dirty_carpet`) | Rohit Seervi | https://polyhaven.com/a/dirty_carpet | CC0 |

Added on 2026-11-30 (the drivable road, the new gas station, the killer's sack, the car seats):

| Game material | Poly Haven asset | Author(s) | Source page | License |
|---|---|---|---|---|
| asphalt | Asphalt 02 (`asphalt_02`) | Rob Tuytel | https://polyhaven.com/a/asphalt_02 | CC0 |
| gravel | Gravel Road (`gravel_road`) | Amal Kumar | https://polyhaven.com/a/gravel_road | CC0 |
| concrete | Painted Concrete (`painted_concrete`) | Dario Barresi, Dimitrios Savva | https://polyhaven.com/a/painted_concrete | CC0 |
| corrugated | Corrugated Iron (`corrugated_iron`) | Jenelle van Heerden, Dimitrios Savva | https://polyhaven.com/a/corrugated_iron | CC0 |
| burlap | Hessian 230 (`hessian_230`) | colormass, Rico Cilliers | https://polyhaven.com/a/hessian_230 | CC0 |
| leather | Fabric Leather 01 (`fabric_leather_01`) | Rob Tuytel | https://polyhaven.com/a/fabric_leather_01 | CC0 |

Files in `assets/_incoming/polyhaven/`:
`<id>_diff_1k.jpg` and `<id>_nor_gl_1k.jpg` for each id above (38 files).

## Sounds - Freesound (freesound.org)

These are Freesound's public high-quality previews (`-hq.ogg`), downloaded from
`https://cdn.freesound.org/previews/<first digits>/<file>`. All were found with the
"Creative Commons 0" license filter and the license was checked on the sound page.

| Game sound | Freesound title | Author | Sound page | File in `_incoming/freesound/` | License |
|---|---|---|---|---|---|
| door_open | Door - Creak.wav | JarredGibb | https://freesound.org/people/JarredGibb/sounds/219499/ | 219499_4056007-hq.ogg | CC0 |
| door_close | Door close.wav | soundmary | https://freesound.org/people/soundmary/sounds/117614/ | 117614_1160789-hq.ogg | CC0 |
| door_locked | Door Locked | BenjaminNelan | https://freesound.org/people/BenjaminNelan/sounds/321087/ | 321087_1196020-hq.ogg | CC0 |
| door_unlock | Hotel room door unlocking | wlabarron | https://freesound.org/people/wlabarron/sounds/494128/ | 494128_3782735-hq.ogg | CC0 |
| gunshot | 9mm pistol shot | michorvath | https://freesound.org/people/michorvath/sounds/427592/ | 427592_3094998-hq.ogg | CC0 |
| glass_break | Glass Break | unfa | https://freesound.org/people/unfa/sounds/221528/ | 221528_1038806-hq.ogg | CC0 |
| knock | Knocking on a window | aalgar | https://freesound.org/people/aalgar/sounds/249539/ | 249539_1750308-hq.ogg | CC0 |
| engine_fail | Car not starting.wav | Ika.Komura | https://freesound.org/people/Ika.Komura/sounds/520773/ | 520773_2313592-hq.ogg | CC0 |
| engine_start | Car Ignition Key - Engine Starting Running Idle 2.wav | RutgerMuller | https://freesound.org/people/RutgerMuller/sounds/50898/ | 50898_179538-hq.ogg | CC0 |
| rat_squeak | rat-squeak.wav | toefur | https://freesound.org/people/toefur/sounds/288941/ | 288941_34567-hq.ogg | CC0 |
| heartbeat | Single Heartbeat Clean HQ_BeatSmith.wav | Lunardrive | https://freesound.org/people/Lunardrive/sounds/22440/ | 22440_120830-hq.ogg | CC0 |
| ambient_forest | AMBIENCE NIGHT FIELD CRICKET 01.wav | sengjinn | https://freesound.org/people/sengjinn/sounds/175020/ | 175020_2979997-hq.ogg | CC0 |
| ambient_house | Soft Tonal Wind_01 | janbezouska | https://freesound.org/people/janbezouska/sounds/397091/ | 397091_3287894-hq.ogg | CC0 |

Added on 2026-11-30:

| Game sound | Freesound title | Author | Sound page | File in `_incoming/freesound/` | License |
|---|---|---|---|---|---|
| step_wood (4 steps) | Footsteps on Wooden Floor.aif | ftpalad | https://freesound.org/people/ftpalad/sounds/119914/ | 119914_1990698-hq.ogg | CC0 |
| step_stone (4 steps) | Hiking Boot Footsteps on Stone | Fission9 | https://freesound.org/people/Fission9/sounds/521590/ | 521590_9395330-hq.ogg | CC0 |
| step_dirt (4 steps) | Footsteps_6_Dirt_shoe.wav | monte32 | https://freesound.org/people/monte32/sounds/353799/ | 353799_5337613-hq.ogg | CC0 |
| killer_step (4 steps) | Work boots on wood floor | Stefan021 | https://freesound.org/people/Stefan021/sounds/798871/ | 798871_3821443-hq.ogg | CC0 |
| gun_reload | Clean Revolver Reload | Dredile | https://freesound.org/people/Dredile/sounds/177863/ | 177863_1046667-hq.ogg | CC0 |
| gun_empty | Gun Hammer Click | magnuswaker | https://freesound.org/people/magnuswaker/sounds/523087/ | 523087_11537497-hq.ogg | CC0 |
| flashlight_click | Torch Click 2 | BenjaminNelan | https://freesound.org/people/BenjaminNelan/sounds/410360/ | 410360_1196020-hq.ogg | CC0 |
| paper | Page Turn | davidbain | https://freesound.org/people/davidbain/sounds/136778/ | 136778_2207512-hq.ogg | CC0 |
| item_pickup | Key Pickup | LilMati | https://freesound.org/people/LilMati/sounds/459694/ | 459694_6142149-hq.ogg | CC0 |
| swing | Whoosh | qubodup | https://freesound.org/people/qubodup/sounds/60013/ | 60013_71257-hq.ogg | CC0 |
| heal | Tape Bandages Rip | SecureSubset | https://freesound.org/people/SecureSubset/sounds/800275/ | 800275_16752880-hq.ogg | CC0 |
| car_part | Clank Car Crash Collision | qubodup | https://freesound.org/people/qubodup/sounds/151624/ | 151624_71257-hq.ogg | CC0 |
| killer_breath | Scary_Breath.wav | titsher | https://freesound.org/people/titsher/sounds/204963/ | 204963_3030084-hq.ogg | CC0 |
| gasp | Gasp. | bacruz666 | https://freesound.org/people/bacruz666/sounds/341908/ | 341908_5395569-hq.ogg | CC0 |

Added later on 2026-11-30 (the drivable road):

| Game sound | Freesound title | Author | Sound page | File in `_incoming/freesound/` | License |
|---|---|---|---|---|---|
| engine_loop (idling) | car_idle_loop.wav | AndrewAlexander | https://freesound.org/people/AndrewAlexander/sounds/369053/ | 369053_1535801-hq.ogg | CC0 |
| car_door | car door close.wav | monotraum | https://freesound.org/people/monotraum/sounds/208695/ | 208695_1756543-hq.ogg | CC0 |
| pour | Pouring coffee | Maajora | https://freesound.org/people/Maajora/sounds/432775/ | 432775_2731617-hq.ogg | CC0 |
| tires_gravel | Car Tires Start and Stop on Gravel Shoulder.wav | UnplugTheFridge | https://freesound.org/people/UnplugTheFridge/sounds/529225/ | 529225_1138214-hq.ogg | CC0 |
| siren | Police siren.mp3 | MultiMax2121 | https://freesound.org/people/MultiMax2121/sounds/156869/ | 156869_2538033-hq.ogg | CC0 |
| siren_loop | police siren.wav | vlammenos | https://freesound.org/people/vlammenos/sounds/52906/ | 52906_101023-hq.ogg | CC0 |
| fuel_pump | Gas Pump.wav | WryFighter | https://freesound.org/people/WryFighter/sounds/451551/ | 451551_2863569-hq.ogg | CC0 |
| register | Cash Register Purchase | Zott820 | https://freesound.org/people/Zott820/sounds/209578/ | 209578_2558531-hq.ogg | CC0 |
| shop_bell | shop_door_bell.wav | 3bagbrew | https://freesound.org/people/3bagbrew/sounds/57743/ | 57743_571436-hq.ogg | CC0 |
| scanner_beep | Store Scanner Beep | zerolagtime | https://freesound.org/people/zerolagtime/sounds/144418/ | 144418_62484-hq.ogg | CC0 |

Two more sounds come from inside GGBotNet's "PSX Style Cars" pack (see 3D models below):
`engine_drive` <- `Sound effects/Car_Engine_Loop.ogg` and `horn` <- `Sound effects/Car_Horn.ogg`.

Changes made by `tools/import_assets.py`: trimmed (engine_fail to 2.3 s, engine_start to 4.2 s,
killer_breath to 3.2 s), fades, volume normalised, the two ambiences cut to 33-38 s, cross-faded
into seamless loops and stored as mono 22 kHz; the four footstep recordings are cut into single
steps (the 4 loudest of each), saved as `<name>.wav`, `<name>_2.wav` ... so the game varies them.

## 3D models - OpenGameArt (opengameart.org)

| Used for | Title | Author | Source page | File | License |
|---|---|---|---|---|---|
| all 11 oil lanterns in the house (downloaded 2026-11-29) | low poly Lantern Game asset | PolygonDan | https://opengameart.org/content/low-poly-lantern-game-asset | `polygondan_lantern.obj` (from https://opengameart.org/sites/default/files/polygondan_lantern.obj) | CC0 |

The model's .mtl file was not downloaded (not needed: the game colours the parts itself, see
`game/models.py`).

Added on 2026-11-30 (all CC0, all from OpenGameArt; download URLs are
`https://opengameart.org/sites/default/files/<file>`):

| Used for | Title | Author | Source page | File | License |
|---|---|---|---|---|---|
| the pistol (in your hand and on the study desk) | LOW POLY GUNS (the separate pistol file) | byzmod3d | https://opengameart.org/content/low-poly-guns-0 | `pistol_0.obj` | CC0 |
| the killer, the 6 seated victims, the 4 mannequins, the gas-station clerk | Low Poly Dude | GameMonk | https://opengameart.org/content/low-poly-dude | `zips/LowPolyDude.zip` -> `LowPolyDude/lowpolyguyone.obj` | CC0 |
| chairs, tables, desk, nightstands, sofa, armchairs, stove, fridge, toilet, bathtub, sink, the gas station's coffee machine | Furniture Kit (Kenney, www.kenney.nl) | Kenney | https://opengameart.org/content/furniture-kit | `zips/kenney_furniturePack.zip` -> `kenney_furniture/` (License.txt inside: CC0) | CC0 |
| not used (the pistol looked better) | Revolver (lowpoly) | Teh_Bucket | https://opengameart.org/content/revolver-lowpoly | `revolver.obj`, `revolver_diffuse.png` | CC0 |
| not used (Low Poly Dude has separate clothes, which made it easier to dress) | Low Poly Male Base Mesh | Shingox | https://opengameart.org/content/low-poly-male-base-mesh | `HumanoidBaseMeshOBJ.obj` | CC0 |

Added later on 2026-11-30 (the drivable car, the road, the gas station):

| Used for | Title | Author | Source page | File | License |
|---|---|---|---|---|---|
| **your car** (Car 05; used again since the evening of 2026-12-01), the delivery truck on the road (Car 08), the rusted wreck at the rest area (Car 06); the engine and horn sounds | PSX Style Cars | GGBotNet | https://opengameart.org/content/psx-style-cars | `zips/psx_style_cars_by_ggbot_august2023.zip` -> `psx_cars/` | CC0 |
| not used (a toy-style map tile; the station was rebuilt with photo textures instead) | Suburb Asset pt1 (gas-station.obj) | eracoon | https://opengameart.org/content/suburb-asset-pt1 | `zips/suburb_assets_pt1.zip` -> `suburb/` (license.txt inside: CC0) | CC0 |

The car models keep their own small painted textures (`car5.png`, `Car8.png`, `car6.png`, 128 px,
copied to `assets/textures/car_paint.png`, `truck_paint.png`, `wreck_paint.png`).

Added on 2026-12-01 (late; the gas station's groceries):

| Used for | Title | Author | Source page | File | License |
|---|---|---|---|---|---|
| groceries at the gas station: milk cartons, loaves, eggs, tins (coffee), soda bottles and cans in the coolers, chips, jars, sauces, candy, cheese, coffee cups | Food Kit (2.0) | Kenney (www.kenney.nl) | https://opengameart.org/content/food-kit | `zips/kenney_food-kit.zip` -> `kenney_food/` (28 .glb models + `Textures/colormap.png` + License.txt: CC0), copied by `tools/import_kenney_food.py` to `assets/models/props/kenney_food/` | CC0 |

Added on 2026-12-01 (late; the gas station's groceries):

| Used for | Title | Author | Source page | File | License |
|---|---|---|---|---|---|
| groceries at the gas station: milk cartons, loaves, eggs, tins (coffee), soda bottles and cans in the coolers, chips, jars, sauces, candy, cheese, coffee cups | Food Kit (2.0) | Kenney (www.kenney.nl) | https://opengameart.org/content/food-kit | `zips/kenney_food-kit.zip` -> `kenney_food/` (28 .glb models + `Textures/colormap.png` + License.txt: CC0), copied by `tools/import_kenney_food.py` to `assets/models/props/kenney_food/` | CC0 |

### How the .zip files were checked

Zip files were allowed on 2026-11-30 on condition that they are safe. Each was inspected
**before** anything was extracted, by reading only its table of contents (Python `zipfile`):
no executables or scripts (.exe .dll .bat .cmd .ps1 .vbs .js .py .jar .msi .lnk ...), no nested
archives, no absolute paths or `..` in names, no encryption, a sane compression ratio (zip-bomb
check: limit 100x per file, 200 MB total) and a sane total size.

| Zip | Entries | Packed -> unpacked | Result |
|---|---|---|---|
| LowPolyDude.zip | 4 (.blend, .blend1, .fbx, .obj) | 0.43 MB -> 1.82 MB (4.2x) | safe |
| kenney_furniturePack.zip | 987 (.png .fbx .mtl .obj .mat .url .txt .unitypackage) | 5.31 MB -> 9.66 MB (1.8x) | safe |
| psx_style_cars_by_ggbot_august2023.zip | 95 (.png .ogg .blend .mtl .obj .url) | 2.60 MB -> 11.11 MB (4.3x) | safe |
| suburb_assets_pt1.zip | 35 (.mtl .obj .txt .jpg .blend) | 0.92 MB -> 3.38 MB (3.7x) | safe |
| kenney_food-kit.zip | 1018 (.png .fbx .glb .mtl .obj .url .txt .html) | 4.32 MB -> 13.64 MB (3.2x) | safe (only .glb, the colour atlas .png and License.txt extracted) |

From the first two zips only `.obj`, `.mtl` (plain-text colour names) and `.txt` (licence) files
were extracted; from the car pack also its `.png` textures and `.ogg` sounds, from the suburb pack
its `.jpg` texture. Nothing was run. `.url`, `.unitypackage`, `.fbx` and `.blend` files stayed
inside the zips.

Added on 2026-12-01 for Episode 1 (the animated people):

| Used for | Title | Author | Source page | File | License |
|---|---|---|---|---|---|
| the man in the attic (Episode 1) and every animated person: skinned body + idle/walk/sprint/crouch/punch clips | Universal Animation Library | Quaternius | https://opengameart.org/content/universal-animation-library | `zips/universal_animation_librarystandard.zip` -> `ual/AnimationLibrary_Godot_Standard.glb` (+ `License.txt`: CC0), copied to `assets/models/characters/ual_mannequin.glb` | CC0 |
| not used (fewer animations than the library above) | Animated Human Low Poly | Quaternius | https://opengameart.org/content/animated-human-low-poly | `zips/animated_human_quaternius.zip` (from `Animated%20Human%20by%20%40Quaternius_0.zip`) | CC0 |

| Zip | Result of `tools/check_zip.py` |
|---|---|
| universal_animation_librarystandard.zip | safe: no executables/scripts, no nested archives, no unsafe paths; only the .glb and License.txt were extracted |
| animated_human_quaternius.zip | safe; nothing extracted |

The character is coloured in code (hoodie, jeans, boots, skin) by which bone moves each triangle
(`game/characters.py`); the file's own materials are not used.

Added on 2026-12-01 (Episode 1 polish: a better car and suitcase):

| Used for | Title | Author | Source page | File | License |
|---|---|---|---|---|---|
| NOT USED any more (was your car for part of 2026-12-01; kept only as a raw download) | Car VW Corradon | rohezal | https://opengameart.org/content/car-vw-corradon | `zips/corrado_car_rohezal.zip` (from `car_0.zip`) -> `corrado/car.obj` + `corrado/corradon.png` | CC0 |
| **your bag** (the hard-shell rolling suitcase by your car, night 1) | Cases (suitcase and briefcase) | Loafbrr | https://opengameart.org/content/cases | `zips/suitcase_loafbrr.zip` (from `suitcase_fbx_gltf_blend_textures.zip`) -> `suitcase/GLTF/Cases.gltf` (+ textures, `README.txt`: CC0); converted by `tools/import_gltf_prop.py` to `assets/models/props/rolling_suitcase/` | CC0 |

| Zip | Result of `tools/check_zip.py` |
|---|---|
| corrado_car_rohezal.zip | safe: 11 entries (.png .max .obj .3ds .dae .avi), 4.18 MB -> 6.53 MB (1.6x); only the .obj and .png files were extracted |
| suitcase_loafbrr.zip | safe: 24 entries (.png .fbx .exr .blend .gltf .txt), 8.67 MB -> 10.60 MB (1.2x); only .gltf, .png and README.txt were extracted |

The car's texture is a set of photos of a red hatchback (number plates blank); the model name on
the tailgate is painted over when the texture is copied (`remove_badge` in `tools/import_assets.py`).
Only the suitcase is used from the second pack (`only="Suit*"`); the briefcase stays in the file.

## Not used

- **ambientCG**: CC0 too, but nothing there was needed this time.
- **Decrepit Wallpaper** by Rob Tuytel, CC0, https://polyhaven.com/a/decrepit_wallpaper
  (`polyhaven/textures/decrepit_wallpaper/`): downloaded for Episode 1, not used (the Hallorans'
  house is clean; kept for a later, more run-down episode).
- Also downloaded for Episode 1 and not used (other textures fitted better), all CC0 from Poly Haven:
  **Forest Ground 01** by Rob Tuytel, https://polyhaven.com/a/forrest_ground_01;
  **Rough Pine Door** by Dimitrios Savva, https://polyhaven.com/a/rough_pine_door;
  **Worn Plaster Wall** by Dimitrios Savva, https://polyhaven.com/a/worn_plaster_wall.

<!-- polyhaven-props:start -->

## Poly Haven models and textures (Episode 1) - CC0

All from https://polyhaven.com, license CC0 1.0 (public domain). Imported by tools/import_polyhaven.py.

| File(s) | Asset | Author(s) | Source |
|---|---|---|---|
| models/props/ArmChair_01/ | Arm Chair 01 | Kirill Sannikov | https://polyhaven.com/a/ArmChair_01 |
| models/props/BarberShopChair_01/ | Barber Shop Chair 01 | Fernando Quinn | https://polyhaven.com/a/BarberShopChair_01 |
| models/props/Barrel_01/ | Barrel_01 | Jorge Camacho | https://polyhaven.com/a/Barrel_01 |
| models/props/Camera_01/ | Camera 01 | Rajil Jose Macatangay | https://polyhaven.com/a/Camera_01 |
| models/props/CashRegister_01/ | Cash Register 01 | Joe Seabuhr | https://polyhaven.com/a/CashRegister_01 |
| models/props/Chandelier_02/ | Chandelier 02 | Kirill Sannikov | https://polyhaven.com/a/Chandelier_02 |
| models/props/CheeseBox_01/ | CheeseBox_01 | Gabriel Radić | https://polyhaven.com/a/CheeseBox_01 |
| models/props/ClassicConsole_01/ | Classic Console 01 | Kirill Sannikov | https://polyhaven.com/a/ClassicConsole_01 |
| models/props/ClassicNightstand_01/ | Classic Nightstand 01 | Kirill Sannikov | https://polyhaven.com/a/ClassicNightstand_01 |
| models/props/CoffeeTable_01/ | Coffee Table 01 | Fernando Quinn | https://polyhaven.com/a/CoffeeTable_01 |
| models/props/GothicBed_01/ | Gothic Bed 01 | Kirill Sannikov | https://polyhaven.com/a/GothicBed_01 |
| models/props/GothicCabinet_01/ | Gothic Cabinet 01 | Kirill Sannikov | https://polyhaven.com/a/GothicCabinet_01 |
| models/props/GreenChair_01/ | Green Chair 01 | Kirill Sannikov | https://polyhaven.com/a/GreenChair_01 |
| models/props/Lantern_01/ | Lantern 01 | Rajil Jose Macatangay | https://polyhaven.com/a/Lantern_01 |
| models/props/Ottoman_01/ | Ottoman 01 | Caspian Fortune | https://polyhaven.com/a/Ottoman_01 |
| models/props/Rockingchair_01/ | Rockingchair 01 | Jorge Camacho | https://polyhaven.com/a/Rockingchair_01 |
| models/props/SchoolChair_01/ | School Chair 01 | Ethan Place | https://polyhaven.com/a/SchoolChair_01 |
| models/props/SchoolDesk_01/ | School Desk 01 | Ethan Place | https://polyhaven.com/a/SchoolDesk_01 |
| models/props/Shelf_01/ | Shelf 01 | Gabriel Radić | https://polyhaven.com/a/Shelf_01 |
| models/props/Sofa_01/ | Sofa 01 | Kirill Sannikov | https://polyhaven.com/a/Sofa_01 |
| models/props/Television_01/ | Television 01 | Gabriel Radić | https://polyhaven.com/a/Television_01 |
| models/props/WetFloorSign_01/ | Wet Floor Sign 01 | Fran Calvente | https://polyhaven.com/a/WetFloorSign_01 |
| models/props/WoodenChair_01/ | Wooden Chair 01 | Jake Mobley | https://polyhaven.com/a/WoodenChair_01 |
| models/props/WoodenTable_01/ | Wooden Table 01 | Ethan Place | https://polyhaven.com/a/WoodenTable_01 |
| models/props/WoodenTable_02/ | Wooden Table 02 | Fran Calvente | https://polyhaven.com/a/WoodenTable_02 |
| models/props/WoodenTable_03/ | Wooden Table 03 | Gabriel Radić | https://polyhaven.com/a/WoodenTable_03 |
| models/props/alarm_clock_01/ | Alarm Clock 01 | Yann Kervran, James Ray Cock | https://polyhaven.com/a/alarm_clock_01 |
| models/props/all_purpose_cleaner/ | All Purpose Cleaner | Kuutti Siitonen | https://polyhaven.com/a/all_purpose_cleaner |
| models/props/bananas/ | Bananas | Alexander Shulha | https://polyhaven.com/a/bananas |
| models/props/barrel_stove/ | Barrel Stove | MP | https://polyhaven.com/a/barrel_stove |
| models/props/bench_vice_01/ | Bench Vice 01 | Yann Kervran, Antanas Kep | https://polyhaven.com/a/bench_vice_01 |
| models/props/binder_notebook/ | Binder Notebook | DaDrood | https://polyhaven.com/a/binder_notebook |
| models/props/binoculars/ | Binoculars | Derek Wight | https://polyhaven.com/a/binoculars |
| models/props/bleach_bottle/ | Bleach Bottle | James Ray Cock | https://polyhaven.com/a/bleach_bottle |
| models/props/bolt_action_rifle_7_62/ | Bolt Action Rifle 7.62 | Mateusz Sadek | https://polyhaven.com/a/bolt_action_rifle_7_62 |
| models/props/bolt_cutters_01/ | Bolt Cutters 01 | Yann Kervran, Antanas Kep | https://polyhaven.com/a/bolt_cutters_01 |
| models/props/book_encyclopedia_set_01/ | Book Encyclopedia Set 01 | John Malcolm | https://polyhaven.com/a/book_encyclopedia_set_01 |
| models/props/boombox/ | Boombox | Thomas Paul Mouilleron | https://polyhaven.com/a/boombox |
| models/props/boulder_01/ | Boulder 01 | Rico Cilliers | https://polyhaven.com/a/boulder_01 |
| models/props/brass_candleholders/ | Brass Candleholders | Tina | https://polyhaven.com/a/brass_candleholders |
| models/props/brass_pan_01/ | Brass Pan 01 | Rico Cilliers | https://polyhaven.com/a/brass_pan_01 |
| models/props/caged_hanging_light/ | Caged Hanging Light | Ulan Cabanilla | https://polyhaven.com/a/caged_hanging_light |
| models/props/can_rusted/ | Can Rusted | Rahul Chaudhary | https://polyhaven.com/a/can_rusted |
| models/props/cardboard_box_01/ | Cardboard Box 01 | Rahul Chaudhary | https://polyhaven.com/a/cardboard_box_01 |
| models/props/carved_wooden_elephant/ | Carved Wooden Elephant | Greg Zaal | https://polyhaven.com/a/carved_wooden_elephant |
| models/props/cassette_player/ | Cassette Player | Oday Abuzaeed | https://polyhaven.com/a/cassette_player |
| models/props/ceiling_fan/ | Ceiling Fan | Ulan Cabanilla | https://polyhaven.com/a/ceiling_fan |
| models/props/cement_bag/ | Cement Bag | PierreB3D | https://polyhaven.com/a/cement_bag |
| models/props/ceramic_vase_01/ | Ceramic Vase 01 | James Ray Cock | https://polyhaven.com/a/ceramic_vase_01 |
| models/props/ceramic_vase_03/ | Ceramic Vase 03 | James Ray Cock | https://polyhaven.com/a/ceramic_vase_03 |
| models/props/chemistry_set/ | Chemistry Set | Jiří Ptáček | https://polyhaven.com/a/chemistry_set |
| models/props/chess_set/ | Chess Set | Riley Queen | https://polyhaven.com/a/chess_set |
| models/props/chinese_screen_panels/ | Chinese Screen Panels | Kirill Sannikov | https://polyhaven.com/a/chinese_screen_panels |
| models/props/cigarette_pack/ | Cigarette Pack | Ulrich Büch | https://polyhaven.com/a/cigarette_pack |
| models/props/classic_laptop/ | Classic Laptop | Arrangemonk | https://polyhaven.com/a/classic_laptop |
| models/props/clipboard/ | Clipboard | ProgrammerOnCoffee | https://polyhaven.com/a/clipboard |
| models/props/coffee_table_round_01/ | Coffee Table Round 01 | Ulan Cabanilla | https://polyhaven.com/a/coffee_table_round_01 |
| models/props/compost_bags/ | Compost Bags | James Ray Cock | https://polyhaven.com/a/compost_bags |
| models/props/concrete_road_barrier/ | Concrete Road Barrier | Amal Kumar | https://polyhaven.com/a/concrete_road_barrier |
| models/props/covered_car/ | Covered Car | MP | https://polyhaven.com/a/covered_car |
| models/props/crowbar_01/ | Crowbar 01 | Alexander Otterbeck | https://polyhaven.com/a/crowbar_01 |
| models/props/dead_tree_trunk/ | Dead Tree Trunk | Rob Tuytel | https://polyhaven.com/a/dead_tree_trunk |
| models/props/desk_lamp_arm_01/ | Desk Lamp Arm 01 | Yann Kervran, Kuutti Siitonen | https://polyhaven.com/a/desk_lamp_arm_01 |
| models/props/dining_chair_02/ | Dining Chair 02 | James Ray Cock | https://polyhaven.com/a/dining_chair_02 |
| models/props/dining_table/ | Dining Table | Aron Łyczek | https://polyhaven.com/a/dining_table |
| models/props/drawer_cabinet/ | Drawer Cabinet | Ulan Cabanilla | https://polyhaven.com/a/drawer_cabinet |
| models/props/dry_branches_medium_01/ | Dry Branches Medium 01 | Rico Cilliers | https://polyhaven.com/a/dry_branches_medium_01 |
| models/props/dustpan/ | Dustpan | Balen | https://polyhaven.com/a/dustpan |
| models/props/electric_stove/ | Electric Stove | Kuutti Siitonen | https://polyhaven.com/a/electric_stove |
| models/props/exterior_aircon_unit/ | Exterior Aircon Unit | Monsta3D | https://polyhaven.com/a/exterior_aircon_unit |
| models/props/fancy_picture_frame_01/ | Fancy Picture Frame 01 | Rob Tuytel, Rico Cilliers | https://polyhaven.com/a/fancy_picture_frame_01 |
| models/props/fancy_picture_frame_02/ | Fancy Picture Frame 02 | Rob Tuytel, Rico Cilliers | https://polyhaven.com/a/fancy_picture_frame_02 |
| models/props/fern_02/ | Fern 02 | Rob Tuytel, Rico Cilliers | https://polyhaven.com/a/fern_02 |
| models/props/fire_alarm/ | Fire Alarm | Slinc | https://polyhaven.com/a/fire_alarm |
| models/props/fire_hydrant/ | Fire Hydrant | Gonçalo Felício | https://polyhaven.com/a/fire_hydrant |
| models/props/fish_knife/ | Fish Knife | Mateusz Sadek | https://polyhaven.com/a/fish_knife |
| models/props/fishermans_hat/ | Fishermans Hat | PierreB3D | https://polyhaven.com/a/fishermans_hat |
| models/props/flood_lights/ | Flood Lights | James Ray Cock | https://polyhaven.com/a/flood_lights |
| models/props/folding_wooden_stool/ | Folding Wooden Stool | Ulan Cabanilla | https://polyhaven.com/a/folding_wooden_stool |
| models/props/food_apple_01/ | Food Apple 01 | Oliver Harries | https://polyhaven.com/a/food_apple_01 |
| models/props/food_avocado_01/ | Food Avocado 01 | Oliver Harries | https://polyhaven.com/a/food_avocado_01 |
| models/props/food_lime_01/ | Food Lime 01 | Oliver Harries | https://polyhaven.com/a/food_lime_01 |
| models/props/food_pears_asian_01/ | Pears Asian 01 | Amal Kumar | https://polyhaven.com/a/food_pears_asian_01 |
| models/props/garden_gloves_01/ | Garden Gloves 01 | Satyaki Mandal | https://polyhaven.com/a/garden_gloves_01 |
| models/props/garden_gnome/ | Garden Gnome | Bhargav Kubal | https://polyhaven.com/a/garden_gnome |
| models/props/hand_truck/ | Hand Truck | Mutanzom3D | https://polyhaven.com/a/hand_truck |
| models/props/handsaw_wood/ | Handsaw Wood | Konrad Szałankiewicz | https://polyhaven.com/a/handsaw_wood |
| models/props/hanging_industrial_lamp/ | Hanging Industrial Lamp | Kuutti Siitonen | https://polyhaven.com/a/hanging_industrial_lamp |
| models/props/hanging_picture_frame_01/ | Hanging Picture Frame 01 | James Ray Cock | https://polyhaven.com/a/hanging_picture_frame_01 |
| models/props/hanging_picture_frame_02/ | Hanging Picture Frame 02 | James Ray Cock | https://polyhaven.com/a/hanging_picture_frame_02 |
| models/props/hatchet/ | Hatchet | James Ray Cock, Ulan Cabanilla | https://polyhaven.com/a/hatchet |
| models/props/industrial_caged_sconce/ | Industrial Caged Sconce | Ulan Cabanilla | https://polyhaven.com/a/industrial_caged_sconce |
| models/props/industrial_microscope/ | Industrial Microscope | Lukas Walzer | https://polyhaven.com/a/industrial_microscope |
| models/props/industrial_storage_cart/ | Industrial Storage Cart | Jule Bielitz | https://polyhaven.com/a/industrial_storage_cart |
| models/props/industrial_wall_lamp/ | Industrial Wall Lamp | Kuutti Siitonen | https://polyhaven.com/a/industrial_wall_lamp |
| models/props/industrial_wall_sconce/ | Industrial Wall Sconce | Ulan Cabanilla | https://polyhaven.com/a/industrial_wall_sconce |
| models/props/jug_01/ | Jug 01 | Kuutti Siitonen | https://polyhaven.com/a/jug_01 |
| models/props/korean_fire_extinguisher_01/ | Korean Fire Extinguisher 01 | UM JOORIN | https://polyhaven.com/a/korean_fire_extinguisher_01 |
| models/props/korean_public_payphone_01/ | Korean Public Payphone 01 | UM JOORIN | https://polyhaven.com/a/korean_public_payphone_01 |
| models/props/ladder_sectioned_01/ | Ladder Sectioned 01 | MP | https://polyhaven.com/a/ladder_sectioned_01 |
| models/props/large_iron_gate/ | Large Iron Gate | Josh Dean | https://polyhaven.com/a/large_iron_gate |
| models/props/life_jacket/ | Life Jacket | PierreB3D | https://polyhaven.com/a/life_jacket |
| models/props/lifebuoy/ | Lifebuoy | Hank Kaamura | https://polyhaven.com/a/lifebuoy |
| models/props/lightbulb_01/ | Lightbulb 01 | Josh Dean | https://polyhaven.com/a/lightbulb_01 |
| models/props/long_life_food/ | Long Life Food | Mia Pecina Zorko | https://polyhaven.com/a/long_life_food |
| models/props/magnifying_glass_01/ | Magnifying Glass 01 | Nazar Borodavka | https://polyhaven.com/a/magnifying_glass_01 |
| models/props/mantel_clock_01/ | Mantel Clock 01 | Yann Kervran, Rico Cilliers | https://polyhaven.com/a/mantel_clock_01 |
| models/props/medical_box/ | Medical Box | Ulan Cabanilla | https://polyhaven.com/a/medical_box |
| models/props/medical_tape/ | Medical Tape | Miroslav Turura | https://polyhaven.com/a/medical_tape |
| models/props/metal_jerrycan/ | Metal Jerrycan | Sean Buckley | https://polyhaven.com/a/metal_jerrycan |
| models/props/metal_jerrycan_green/ | Metal Jerrycan Green | Ulan Cabanilla | https://polyhaven.com/a/metal_jerrycan_green |
| models/props/metal_jug/ | Metal Jug | Anzor Lezhava | https://polyhaven.com/a/metal_jug |
| models/props/metal_office_desk/ | Metal Office Desk | Ulan Cabanilla | https://polyhaven.com/a/metal_office_desk |
| models/props/metal_stool_01/ | Metal Stool 01 | Ulan Cabanilla | https://polyhaven.com/a/metal_stool_01 |
| models/props/metal_tool_chest/ | Metal Tool Chest | Yann Kervran, John Hutcheson | https://polyhaven.com/a/metal_tool_chest |
| models/props/metal_toolbox/ | Metal Toolbox | Mateusz Sadek | https://polyhaven.com/a/metal_toolbox |
| models/props/metal_trash_can/ | Metal Trash Can | GurJas Studios | https://polyhaven.com/a/metal_trash_can |
| models/props/modern_arm_chair_01/ | Modern Arm Chair 01 | Vibrant Nordic | https://polyhaven.com/a/modern_arm_chair_01 |
| models/props/modern_ceiling_lamp_01/ | Modern Ceiling Lamp 01 | James Ray Cock | https://polyhaven.com/a/modern_ceiling_lamp_01 |
| models/props/modern_wooden_cabinet/ | Modern Wooden Cabinet | Patrik Pangerl | https://polyhaven.com/a/modern_wooden_cabinet |
| models/props/modified_thermos/ | Modified Thermos | Alex Weber | https://polyhaven.com/a/modified_thermos |
| models/props/mounted_fluorescent_lights/ | Mounted Fluorescent Lights | Ulan Cabanilla | https://polyhaven.com/a/mounted_fluorescent_lights |
| models/props/mousetrap/ | Mousetrap | GreenPixel | https://polyhaven.com/a/mousetrap |
| models/props/multi_cleaner_5_litre/ | Multi Cleaner 5 Litre | James Ray Cock | https://polyhaven.com/a/multi_cleaner_5_litre |
| models/props/multi_cleaner_bottle/ | Multi Cleaner Bottle | James Ray Cock | https://polyhaven.com/a/multi_cleaner_bottle |
| models/props/office_notepads/ | Office Notepads | Ulan Cabanilla | https://polyhaven.com/a/office_notepads |
| models/props/old_bed_frame/ | Old Bed Frame | Luca B | https://polyhaven.com/a/old_bed_frame |
| models/props/old_gas_mask/ | Old Gas Mask | Michał Wiśniewski | https://polyhaven.com/a/old_gas_mask |
| models/props/old_military_crate/ | Old Military Crate | Jack Mava | https://polyhaven.com/a/old_military_crate |
| models/props/old_tyre/ | Old Tyre | MP | https://polyhaven.com/a/old_tyre |
| models/props/ornate_mirror_01/ | Ornate Mirror 01 | James Ray Cock | https://polyhaven.com/a/ornate_mirror_01 |
| models/props/outdoor_table_chair_set_01/ | Outdoor Table Chair Set 01 | James Ray Cock | https://polyhaven.com/a/outdoor_table_chair_set_01 |
| models/props/painted_wooden_bench/ | Painted Wooden Bench | Kirill Sannikov | https://polyhaven.com/a/painted_wooden_bench |
| models/props/painted_wooden_cabinet/ | Painted Wooden Cabinet | Kirill Sannikov | https://polyhaven.com/a/painted_wooden_cabinet |
| models/props/painted_wooden_nightstand/ | Painted Wooden Nightstand | Kirill Sannikov | https://polyhaven.com/a/painted_wooden_nightstand |
| models/props/painted_wooden_shelves/ | Painted Wooden Shelves | Kirill Sannikov | https://polyhaven.com/a/painted_wooden_shelves |
| models/props/pipe_wrench/ | Pipe Wrench | Will Evarts | https://polyhaven.com/a/pipe_wrench |
| models/props/planter_box_01/ | Planter Box 01 | James Ray Cock | https://polyhaven.com/a/planter_box_01 |
| models/props/planter_pot_clay/ | Planter Pot Clay | Amal Kumar | https://polyhaven.com/a/planter_pot_clay |
| models/props/plastic_bottle_gallon/ | Plastic Bottle Gallon | Rahul Chaudhary | https://polyhaven.com/a/plastic_bottle_gallon |
| models/props/plastic_broom/ | Plastic Broom | L | https://polyhaven.com/a/plastic_broom |
| models/props/plastic_crate_01/ | Plastic Crate 01 | PierreB3D | https://polyhaven.com/a/plastic_crate_01 |
| models/props/plastic_crate_02/ | Plastic Crate 02 | Fabi_G | https://polyhaven.com/a/plastic_crate_02 |
| models/props/plastic_monobloc_chair_01/ | Plastic Monobloc Chair 01 | Kuutti Siitonen | https://polyhaven.com/a/plastic_monobloc_chair_01 |
| models/props/plunger/ | Plunger | James Ray Cock | https://polyhaven.com/a/plunger |
| models/props/pocket_watch/ | Pocket Watch | PierreB3D | https://polyhaven.com/a/pocket_watch |
| models/props/portable_cassette_player/ | Portable Cassette Player | Mateusz Sadek | https://polyhaven.com/a/portable_cassette_player |
| models/props/portable_generator/ | Portable Generator | James Ray Cock | https://polyhaven.com/a/portable_generator |
| models/props/portable_searchlight/ | Portable Searchlight | Elijah Cragg | https://polyhaven.com/a/portable_searchlight |
| models/props/postcard_set_01/ | Postcard Set 01 | James Ray Cock, Jurita Burger | https://polyhaven.com/a/postcard_set_01 |
| models/props/pot_enamel_01/ | Pot Enamel 01 | Kuutti Siitonen | https://polyhaven.com/a/pot_enamel_01 |
| models/props/potted_plant_01/ | Potted Plant 01 | Rico Cilliers | https://polyhaven.com/a/potted_plant_01 |
| models/props/potted_plant_02/ | Potted Plant 02 | Rico Cilliers | https://polyhaven.com/a/potted_plant_02 |
| models/props/potted_plant_04/ | Potted Plant 04 | James Ray Cock | https://polyhaven.com/a/potted_plant_04 |
| models/props/power_box_01/ | Power Box 01 | Rico Cilliers, Yann Kervran | https://polyhaven.com/a/power_box_01 |
| models/props/pull_chain_light_socket/ | Pull Chain Light Socket | Josh Dean | https://polyhaven.com/a/pull_chain_light_socket |
| models/props/rock_moss_set_01/ | Rock Moss Set 01 | Kless Gyzen | https://polyhaven.com/a/rock_moss_set_01 |
| models/props/rock_moss_set_02/ | Rock Moss Set 02 | Kless Gyzen | https://polyhaven.com/a/rock_moss_set_02 |
| models/props/rollershutter_door/ | Rollershutter Door | MP | https://polyhaven.com/a/rollershutter_door |
| models/props/root_cluster_01/ | Root Cluster 01 | Jenelle van Heerden, Rico Cilliers | https://polyhaven.com/a/root_cluster_01 |
| models/props/round_spectacles/ | Round Spectacles | Sean Buckley | https://polyhaven.com/a/round_spectacles |
| models/props/rubber_boots/ | Rubber Boots | L | https://polyhaven.com/a/rubber_boots |
| models/props/rubber_duck_toy/ | Rubber Duck Toy | Plat251 | https://polyhaven.com/a/rubber_duck_toy |
| models/props/russian_food_cans_01/ | Russian Food Cans 01 | Kosan Aziz | https://polyhaven.com/a/russian_food_cans_01 |
| models/props/rusted_spade_01/ | Rusted Spade 01 | Blemonade | https://polyhaven.com/a/rusted_spade_01 |
| models/props/security_camera_01/ | Security Camera 01 | Alexander Otterbeck, Yann Kervran | https://polyhaven.com/a/security_camera_01 |
| models/props/security_light/ | Security Light | Maximilian Schuster | https://polyhaven.com/a/security_light |
| models/props/shrub_03/ | Shrub 03 | Rico Cilliers | https://polyhaven.com/a/shrub_03 |
| models/props/side_table_01/ | Side Table 01 | James Ray Cock | https://polyhaven.com/a/side_table_01 |
| models/props/side_table_tall_01/ | Side Table Tall 01 | James Ray Cock | https://polyhaven.com/a/side_table_tall_01 |
| models/props/sledgehammer_01/ | Sledgehammer 01 | Dylan Guzman | https://polyhaven.com/a/sledgehammer_01 |
| models/props/small_lpg_tank/ | Small Lpg Tank | Ulan Cabanilla | https://polyhaven.com/a/small_lpg_tank |
| models/props/small_plastic_torch/ | Small Plastic Torch | Abiyyu Panggalih (Abiyyu_xyz) | https://polyhaven.com/a/small_plastic_torch |
| models/props/sofa_03/ | Sofa 03 | Fran Calvente | https://polyhaven.com/a/sofa_03 |
| models/props/standing_chalkboard_01/ | Standing Chalkboard 01 | ParzivalCG | https://polyhaven.com/a/standing_chalkboard_01 |
| models/props/standing_picture_frame_01/ | Standing Picture Frame 01 | James Ray Cock | https://polyhaven.com/a/standing_picture_frame_01 |
| models/props/standing_picture_frame_02/ | Standing Picture Frame 02 | James Ray Cock | https://polyhaven.com/a/standing_picture_frame_02 |
| models/props/stationery_supplies/ | Stationery Supplies | Mateusz Sadek | https://polyhaven.com/a/stationery_supplies |
| models/props/steel_frame_shelves_01/ | Steel Frame Shelves 01 | James Ray Cock | https://polyhaven.com/a/steel_frame_shelves_01 |
| models/props/steel_frame_shelves_02/ | Steel Frame Shelves 02 | James Ray Cock | https://polyhaven.com/a/steel_frame_shelves_02 |
| models/props/steel_frame_shelves_03/ | Steel Frame Shelves 03 | Ulan Cabanilla | https://polyhaven.com/a/steel_frame_shelves_03 |
| models/props/stone_fire_pit/ | Stone Fire Pit | Sebastian Platen | https://polyhaven.com/a/stone_fire_pit |
| models/props/street_lamp_01/ | Street Lamp 01 | Josh Dean | https://polyhaven.com/a/street_lamp_01 |
| models/props/street_lamp_02/ | Street Lamp 02 | Josh Dean | https://polyhaven.com/a/street_lamp_02 |
| models/props/street_rat/ | Street Rat | Sean Buckley | https://polyhaven.com/a/street_rat |
| models/props/tea_set_01/ | Tea Set 01 | James Ray Cock, Rico Cilliers, Jurita Burger | https://polyhaven.com/a/tea_set_01 |
| models/props/television_02/ | Television 02 | Benny Weimer | https://polyhaven.com/a/television_02 |
| models/props/throw_pillows_01/ | Throw Pillows 01 | Serhii Khromov | https://polyhaven.com/a/throw_pillows_01 |
| models/props/tool_cart/ | Tool Cart | Savva Zakharov | https://polyhaven.com/a/tool_cart |
| models/props/trashbag/ | Trashbag | Benny Weimer | https://polyhaven.com/a/trashbag |
| models/props/tree_stump_01/ | Tree Stump 01 | Rob Tuytel | https://polyhaven.com/a/tree_stump_01 |
| models/props/tree_stump_02/ | Tree Stump 02 | Rob Tuytel | https://polyhaven.com/a/tree_stump_02 |
| models/props/utility_box_01/ | Utility Box 01 | James Ray Cock | https://polyhaven.com/a/utility_box_01 |
| models/props/vintage_binocular/ | Vintage Binoculars | Luke | https://polyhaven.com/a/vintage_binocular |
| models/props/vintage_cabinet_01/ | Vintage Cabinet 01 | Rico Cilliers | https://polyhaven.com/a/vintage_cabinet_01 |
| models/props/vintage_crutches_01/ | Vintage Crutches 01 | James Ray Cock | https://polyhaven.com/a/vintage_crutches_01 |
| models/props/vintage_day_bed/ | Vintage Day Bed | Aron Łyczek | https://polyhaven.com/a/vintage_day_bed |
| models/props/vintage_electric_kettle/ | Vintage Electric Kettle | SV Garip | https://polyhaven.com/a/vintage_electric_kettle |
| models/props/vintage_flashlight/ | Vintage Flashlight | Omar M. El-Safy | https://polyhaven.com/a/vintage_flashlight |
| models/props/vintage_grandfather_clock_01/ | Vintage Grandfather Clock 01 | Yann Kervran, James Ray Cock | https://polyhaven.com/a/vintage_grandfather_clock_01 |
| models/props/vintage_lighter/ | Vintage Lighter | Slinc | https://polyhaven.com/a/vintage_lighter |
| models/props/vintage_microscope/ | Vintage Microscope | Luis José Fernández Rodríguez | https://polyhaven.com/a/vintage_microscope |
| models/props/vintage_microwave/ | Vintage Microwave | Adam Nekola | https://polyhaven.com/a/vintage_microwave |
| models/props/vintage_oil_lamp/ | Vintage Oil Lamp | Monsta3D | https://polyhaven.com/a/vintage_oil_lamp |
| models/props/vintage_radio_transceiver/ | Vintage Radio Transceiver | Mateusz Sadek | https://polyhaven.com/a/vintage_radio_transceiver |
| models/props/vintage_stapler/ | Vintage Stapler | Mateusz Sadek | https://polyhaven.com/a/vintage_stapler |
| models/props/vintage_suitcase/ | Vintage Suitcase | Maximilian Schuster | https://polyhaven.com/a/vintage_suitcase |
| models/props/vintage_telephone_wall_clock/ | Vintage Telephone Wall Clock | Adrian C | https://polyhaven.com/a/vintage_telephone_wall_clock |
| models/props/vintage_video_camera/ | Vintage Video Camera | James Ray Cock, Jenelle van Heerden | https://polyhaven.com/a/vintage_video_camera |
| models/props/vintage_wooden_drawer_01/ | Vintage Wooden Drawer 01 | James Ray Cock | https://polyhaven.com/a/vintage_wooden_drawer_01 |
| models/props/wall_clock/ | Wall Clock | PierreB3D | https://polyhaven.com/a/wall_clock |
| models/props/water_manhole_cover/ | Water Manhole Cover | Raunox | https://polyhaven.com/a/water_manhole_cover |
| models/props/watering_can_metal_01/ | Watering Can Metal 01 | Charles Nderitu | https://polyhaven.com/a/watering_can_metal_01 |
| models/props/wheelchair_01/ | Wheelchair 01 | Garreth Dean | https://polyhaven.com/a/wheelchair_01 |
| models/props/wicker_basket_01/ | Wicker Basket 01 | Kuutti Siitonen | https://polyhaven.com/a/wicker_basket_01 |
| models/props/wicker_basket_02/ | Wicker Basket 02 | Kuutti Siitonen | https://polyhaven.com/a/wicker_basket_02 |
| models/props/wine_bottles_01/ | Wine Bottles 01 | Rico Cilliers, Jurita Burger | https://polyhaven.com/a/wine_bottles_01 |
| models/props/wooden_axe/ | Wooden Axe | Ulan Cabanilla | https://polyhaven.com/a/wooden_axe |
| models/props/wooden_barrels_01/ | Wooden Barrels 01 | James Ray Cock | https://polyhaven.com/a/wooden_barrels_01 |
| models/props/wooden_bookshelf_worn/ | Wooden Bookshelf Worn | Ulan Cabanilla | https://polyhaven.com/a/wooden_bookshelf_worn |
| models/props/wooden_bowl_01/ | Wooden Bowl 01 | Oliver Harries | https://polyhaven.com/a/wooden_bowl_01 |
| models/props/wooden_bucket_01/ | Wooden Bucket 01 | James Ray Cock | https://polyhaven.com/a/wooden_bucket_01 |
| models/props/wooden_candlestick/ | Wooden Candlestick | Josh Dean | https://polyhaven.com/a/wooden_candlestick |
| models/props/wooden_crate_01/ | Wooden Crate 01 | James Ray Cock | https://polyhaven.com/a/wooden_crate_01 |
| models/props/wooden_cutting_board/ | Wooden Cutting Board | Kuutti Siitonen | https://polyhaven.com/a/wooden_cutting_board |
| models/props/wooden_ladder/ | Wooden Ladder | Miroslav Turura | https://polyhaven.com/a/wooden_ladder |
| models/props/wooden_picnic_table/ | Wooden Picnic Table | Ulan Cabanilla | https://polyhaven.com/a/wooden_picnic_table |
| models/props/wooden_spoon/ | Wooden Spoon | Ronnie Barter | https://polyhaven.com/a/wooden_spoon |
| models/props/wooden_stool_01/ | Wooden Stool 01 | Kuutti Siitonen | https://polyhaven.com/a/wooden_stool_01 |
| models/props/wooden_table_02/ | Wooden Table 02 | Serhii Khromov | https://polyhaven.com/a/wooden_table_02 |
| models/props/worn_metal_rack/ | Worn Metal Rack | Luca B | https://polyhaven.com/a/worn_metal_rack |
| textures/plaster.jpg, textures/plaster_normal.jpg | Beige Wall 001 | Dimitrios Savva, Rico Cilliers | https://polyhaven.com/a/beige_wall_001 |
| textures/plaster_b.jpg, textures/plaster_b_normal.jpg | Painted Plaster Wall | Amal Kumar | https://polyhaven.com/a/painted_plaster_wall |
| textures/oakfloor.jpg, textures/oakfloor_normal.jpg | Wood Floor Worn | Dimitrios Savva | https://polyhaven.com/a/wood_floor_worn |
| textures/laminate.jpg, textures/laminate_normal.jpg | Laminate Floor 02 | Dario Barresi, Charlotte Baglioni | https://polyhaven.com/a/laminate_floor_02 |
| textures/bathtile.jpg, textures/bathtile_normal.jpg | Interior Tiles | Charlotte Baglioni | https://polyhaven.com/a/interior_tiles |
| textures/tile.jpg, textures/tile_normal.jpg | Floor Tiles 06 | Rob Tuytel | https://polyhaven.com/a/floor_tiles_06 |
| textures/garagefloor.jpg, textures/garagefloor_normal.jpg | Garage Floor | Jenelle van Heerden | https://polyhaven.com/a/garage_floor |
| textures/forest.jpg, textures/forest_normal.jpg | Forest Leaves 02 | Rob Tuytel | https://polyhaven.com/a/forest_leaves_02 |
| textures/pinebark.jpg, textures/pinebark_normal.jpg | Pine Bark | Dimitrios Savva | https://polyhaven.com/a/pine_bark |
| textures/planks.jpg, textures/planks_normal.jpg | Raw Plank Wall | Dimitrios Savva | https://polyhaven.com/a/raw_plank_wall |
| textures/clapboard.jpg, textures/clapboard_normal.jpg | Weathered Plank Siding | Dimitrios Savva | https://polyhaven.com/a/weathered_plank_siding |
| textures/basement.jpg, textures/basement_normal.jpg | Concrete Floor Worn 001 | Dimitrios Savva, Rico Cilliers | https://polyhaven.com/a/concrete_floor_worn_001 |
| textures/cinder.jpg, textures/cinder_normal.jpg | Brick Wall 006 | Jan Burghardt | https://polyhaven.com/a/brick_wall_006 |
| textures/counter.jpg, textures/counter_normal.jpg | Kitchen Wood | Rob Tuytel | https://polyhaven.com/a/kitchen_wood |
| textures/darkwood.jpg, textures/darkwood_normal.jpg | Dark Wooden Planks | Amal Kumar | https://polyhaven.com/a/dark_wooden_planks |
| textures/ceiling.jpg, textures/ceiling_normal.jpg | Ceiling Interior | Dimitrios Savva | https://polyhaven.com/a/ceiling_interior |
| textures/shingle.jpg, textures/shingle_normal.jpg | Roof Slates 02 | Rob Tuytel | https://polyhaven.com/a/roof_slates_02 |
| textures/gravel.jpg, textures/gravel_normal.jpg | Gravel Road | Amal Kumar | https://polyhaven.com/a/gravel_road |
| textures/carpet.jpg, textures/carpet_normal.jpg | Dirty Carpet | Rohit Seervi | https://polyhaven.com/a/dirty_carpet |
| textures/wood.jpg, textures/wood_normal.jpg | Wood Table Worn | Dimitrios Savva, Rico Cilliers | https://polyhaven.com/a/wood_table_worn |
| textures/metal.jpg, textures/metal_normal.jpg | Rusty Metal 02 | Rob Tuytel | https://polyhaven.com/a/rusty_metal_02 |
| textures/peeling.jpg, textures/peeling_normal.jpg | Peeling Painted Wall | Dimitrios Savva | https://polyhaven.com/a/peeling_painted_wall |
| textures/linoleum.jpg, textures/linoleum_normal.jpg | Old Linoleum Flooring 01 | Charlotte Baglioni | https://polyhaven.com/a/old_linoleum_flooring_01 |
| textures/dirtytile.jpg, textures/dirtytile_normal.jpg | Dirty Tiles | Matterfield, Jenelle van Heerden | https://polyhaven.com/a/dirty_tiles |
| textures/whitetile.jpg, textures/whitetile_normal.jpg | Long White Tiles | Jenelle van Heerden, Sergej Majboroda | https://polyhaven.com/a/long_white_tiles |
| textures/cracked.jpg, textures/cracked_normal.jpg | Worn Cracked Plaster | Amal Kumar | https://polyhaven.com/a/worn_cracked_plaster |
| textures/terrazzo.jpg, textures/terrazzo_normal.jpg | Terrazzo Tiles | Amal Kumar | https://polyhaven.com/a/terrazzo_tiles |
| textures/wetconcrete.jpg, textures/wetconcrete_normal.jpg | Dirty Concrete | Rob Tuytel | https://polyhaven.com/a/dirty_concrete |
| textures/oldbrick.jpg, textures/oldbrick_normal.jpg | Slumped Mortar Brick | Dimitrios Savva | https://polyhaven.com/a/slumped_mortar_brick |
| textures/hospbrick.jpg, textures/hospbrick_normal.jpg | Red Brick 03 | Rob Tuytel | https://polyhaven.com/a/red_brick_03 |
| textures/grass.jpg, textures/grass_normal.jpg | Sparse Grass | Amal Kumar | https://polyhaven.com/a/sparse_grass |
| textures/mud.jpg, textures/mud_normal.jpg | Muddy Tracks | Amal Kumar | https://polyhaven.com/a/muddy_tracks |
| textures/padded.jpg, textures/padded_normal.jpg | Leather White | Rob Tuytel | https://polyhaven.com/a/leather_white |
| textures/paleplaster.jpg, textures/paleplaster_normal.jpg | Blue Plaster Weathered | Amal Kumar | https://polyhaven.com/a/blue_plaster_weathered |
| textures/decrepit.jpg, textures/decrepit_normal.jpg | Decrepit Wallpaper | Rob Tuytel | https://polyhaven.com/a/decrepit_wallpaper |
| textures/wardfloor.jpg, textures/wardfloor_normal.jpg | Worn Tile Floor | Dimitrios Savva | https://polyhaven.com/a/worn_tile_floor |

<!-- polyhaven-props:end -->

<!-- freesound-ep2:start -->

## Sounds - Freesound, Episode 2 (freesound.org) - CC0

Fetched by tools/fetch_freesound.py (each sound's page was checked for the CC0 licence), processed by tools/import_assets.py.

| Game sound | Original title | Author | Source | File | License |
|---|---|---|---|---|---|
| amb_rain | SuburbRain_OutdoorLoop.wav | PhilllChabbb | https://freesound.org/people/PhilllChabbb/sounds/238431/ | 238431_4205952-hq.ogg | CC0 |
| amb_rain_in | Rain from Indoors - Perfect loop | samesamesame | https://freesound.org/people/samesamesame/sounds/242889/ | 242889_4047489-hq.ogg | CC0 |
| thunder | high thunder suburb 08.wav | klankbeeld | https://freesound.org/people/klankbeeld/sounds/169534/ | 169534_1648170-hq.ogg | CC0 |
| hale_keys | Keys Jangle (Close) | dslrguide | https://freesound.org/people/dslrguide/sounds/321476/ | 321476_5485024-hq.ogg | CC0 |
| keys_close | Keys Jangle (Far) | dslrguide | https://freesound.org/people/dslrguide/sounds/321483/ | 321483_5485024-hq.ogg | CC0 |
| hale_lock | door wood int bathroom open close lock turn nice with old key clicks.wav | kyles | https://freesound.org/people/kyles/sounds/407310/ | 407310_612689-hq.ogg | CC0 |
| fluoro_hum | Fluorescent lightbulb hum buzz (Extended) | Developer_Jake | https://freesound.org/people/Developer_Jake/sounds/638895/ | 638895_11418394-hq.ogg | CC0 |
| generator_run | gen_loop.wav | simplen00b | https://freesound.org/people/simplen00b/sounds/182329/ | 182329_3348293-hq.ogg | CC0 |
| generator_pull | snowmobile lawnmower generator cord pull start | kyles | https://freesound.org/people/kyles/sounds/450929/ | 450929_612689-hq.ogg | CC0 |
| camera_shutter | Camera Shutter Click | Kodack | https://freesound.org/people/Kodack/sounds/271010/ | 271010_2276808-hq.ogg | CC0 |
| dart_shot | Air Rifle | Fission9 | https://freesound.org/people/Fission9/sounds/466310/ | 466310_9395330-hq.ogg | CC0 |
| pipe_hit | metal pipe or sign sheet hit thud soft resonate.flac | kyles | https://freesound.org/people/kyles/sounds/455808/ | 455808_612689-hq.ogg | CC0 |
| chain_rattle | Chain rattling | georgesavic | https://freesound.org/people/georgesavic/sounds/593458/ | 593458_11182796-hq.ogg | CC0 |
| bulldozer_far | Excavator in operation | itinerantmonk108 | https://freesound.org/people/itinerantmonk108/sounds/737208/ | 737208_2397507-hq.ogg | CC0 |
| radio_static | AM radio static | RobertMThomas | https://freesound.org/people/RobertMThomas/sounds/476694/ | 476694_901927-hq.ogg | CC0 |
| piano_note | Upright Piano Remeau up close XY - G4 | Sadiquecat | https://freesound.org/people/Sadiquecat/sounds/794463/ | 794463_5287430-hq.ogg | CC0 |
| wheelchair_roll | Squeaky Wheels.wav | Shamewap | https://freesound.org/people/Shamewap/sounds/389687/ | 389687_6861640-hq.ogg | CC0 |
| amb_tunnel | Water Dripping in Cave.wav | Sclolex | https://freesound.org/people/Sclolex/sounds/177958/ | 177958_985466-hq.ogg | CC0 |
| wind | wind howl.mp3 | swiftoid | https://freesound.org/people/swiftoid/sounds/84914/ | 84914_854782-hq.ogg | CC0 |
| collapse | building collapse / demolition | greyfeather | https://freesound.org/people/greyfeather/sounds/712918/ | 712918_15139380-hq.ogg | CC0 |
| hale_breath | Heavy breath male.WAV | AdrianoAnjos | https://freesound.org/people/AdrianoAnjos/sounds/538870/ | 538870_6801313-hq.ogg | CC0 |
| hale_hum | male_hum.wav | mahakush | https://freesound.org/people/mahakush/sounds/368817/ | 368817_6397583-hq.ogg | CC0 |
| gate_open | gate big rusty metal door garage open heavy creak rattle.flac | kyles | https://freesound.org/people/kyles/sounds/637583/ | 637583_612689-hq.ogg | CC0 |

<!-- freesound-ep2:end -->

<!-- freesound-gallery:start -->

## Sounds - Freesound, LAST ROUND arcade (assets/sounds/minigame/) (freesound.org) - CC0

Fetched by tools/fetch_freesound.py (each sound's page was checked for the CC0 licence), processed by tools/import_assets.py.

| Game sound | Original title | Author | Source | File | License |
|---|---|---|---|---|---|
| gal_slide_forward | Taurus G2c Slide Racking | NoonerBear | https://freesound.org/people/NoonerBear/sounds/589849/ | 589849_3670066-hq.ogg | CC0 |
| gal_mag_in | Airsoft 1911 Mag Insert | loganzsound | https://freesound.org/people/loganzsound/sounds/880839/ | 880839_16682330-hq.ogg | CC0 |
| gal_mag_out | Handgun clip change | CoalescenceGames | https://freesound.org/people/CoalescenceGames/sounds/812532/ | 812532_15622542-hq.ogg | CC0 |
| gal_level_fail | 8-Bit Game Over | Qvantor | https://freesound.org/people/Qvantor/sounds/878327/ | 878327_19512113-hq.ogg | CC0 |
| gal_level_complete | success.wav | Kenneth_Cooney | https://freesound.org/people/Kenneth_Cooney/sounds/457547/ | 457547_2770604-hq.ogg | CC0 |
| gal_amb_forest | night_forest_owl.WAV | thom_cookes | https://freesound.org/people/thom_cookes/sounds/475376/ | 475376_9749402-hq.ogg | CC0 |
| gal_shot | 9mm pistol shot | michorvath | https://freesound.org/people/michorvath/sounds/427592/ | 427592_3094998-hq.ogg | CC0 |
| gal_miss_ricochet | pistol_riccochet.ogg | Diboz | https://freesound.org/people/Diboz/sounds/213925/ | 213925_3930831-hq.ogg | CC0 |
| gal_casing | Brass bullet shell casing drop onto concrete, multiple takes | GrayJoy | https://freesound.org/people/GrayJoy/sounds/210102/ | 210102_3278936-hq.ogg | CC0 |
| gal_hit_metal | S31-15 Shooting gallery; hitting metal targets.wav | craigsmith | https://freesound.org/people/craigsmith/sounds/675951/ | 675951_2524442-hq.ogg | CC0 |
| gal_dryfire | Empty Weapon Dry Fire | Qvantor | https://freesound.org/people/Qvantor/sounds/881271/ | 881271_19512113-hq.ogg | CC0 |

<!-- freesound-gallery:end -->

<!-- freesound-ep1week:start -->

## Sounds - Freesound, Episode 1, the seven-night week (freesound.org) - CC0

Fetched by tools/fetch_freesound.py (each sound's page was checked for the CC0 licence), processed by tools/import_assets.py.

| Game sound | Original title | Author | Source | File | License |
|---|---|---|---|---|---|
| meow | cat meow | tuberatanka | https://freesound.org/people/tuberatanka/sounds/110011/ | 110011_1537422-hq.ogg | CC0 |
| purr | SND_CatPurring_Loop_01.wav | megrez7274 | https://freesound.org/people/megrez7274/sounds/508688/ | 508688_10953321-hq.ogg | CC0 |
| hiss | catHisses1.wav | Zabuhailo | https://freesound.org/people/Zabuhailo/sounds/146963/ | 146963_2580450-hq.ogg | CC0 |
| drip | Water Dripping.wav | Vittogram | https://freesound.org/people/Vittogram/sounds/568057/ | 568057_12456089-hq.ogg | CC0 |
| scratch | Scratching02.wav | nickyg11p | https://freesound.org/people/nickyg11p/sounds/390869/ | 390869_5956166-hq.ogg | CC0 |
| vent_breath | heavy breathing.wav | BehanSean | https://freesound.org/people/BehanSean/sounds/422342/ | 422342_6613494-hq.ogg | CC0 |
| creak | Wooden floor creak | TheBuilder15 | https://freesound.org/people/TheBuilder15/sounds/367053/ | 367053_6090639-hq.ogg | CC0 |
| latch | WoodDoorCloseLatch.wav | chewiesmissus | https://freesound.org/people/chewiesmissus/sounds/213404/ | 213404_3156517-hq.ogg | CC0 |
| dog_bark | Dogs Barking in Distance_Rural.wav | rvandemark | https://freesound.org/people/rvandemark/sounds/581478/ | 581478_11015511-hq.ogg | CC0 |
| camera_beep | Beep Short | florianreichelt | https://freesound.org/people/florianreichelt/sounds/459992/ | 459992_6253486-hq.ogg | CC0 |
| phone_ring | Phone Old Landline Ringing | robotjay | https://freesound.org/people/robotjay/sounds/275163/ | 275163_476277-hq.ogg | CC0 |
| rain_roof | January rain on a roof.aif | mmorgaine | https://freesound.org/people/mmorgaine/sounds/333509/ | 333509_5887515-hq.ogg | CC0 |
| hide_amb | Very Quiet Indoor Roomtone | IENBA | https://freesound.org/people/IENBA/sounds/761024/ | 761024_9616576-hq.ogg | CC0 |
| boarder_hum | man humming.wav | tadiyan | https://freesound.org/people/tadiyan/sounds/693937/ | 693937_7369543-hq.ogg | CC0 |
| night_amb | cherping summer night crickets.wav | Dashman71 | https://freesound.org/people/Dashman71/sounds/477863/ | 477863_10100504-hq.ogg | CC0 |
| phone_buzz | Good Phone Notification Sound | qubodup | https://freesound.org/people/qubodup/sounds/782969/ | 782969_71257-hq.ogg | CC0 |
| switch | Light Switch on | Philip_Berger | https://freesound.org/people/Philip_Berger/sounds/788643/ | 788643_11135759-hq.ogg | CC0 |
| breaker | Kill Switch (Large Breaker Switch) .WAV | EchoCinematics | https://freesound.org/people/EchoCinematics/sounds/131599/ | 131599_823769-hq.ogg | CC0 |
| tv_static | Static TV Sound | synth2 | https://freesound.org/people/synth2/sounds/721495/ | 721495_2381713-hq.ogg | CC0 |
| microwave | Microwave Cooking Running | deleted_user_7146007 | https://freesound.org/people/deleted_user_7146007/sounds/383791/ | 383791_7146007-hq.ogg | CC0 |
| fridge_hum | Refrigerator Hum | aunrea | https://freesound.org/people/aunrea/sounds/485953/ | 485953_7932944-hq.ogg | CC0 |
| ding | Microwave Ding | wormer2 | https://freesound.org/people/wormer2/sounds/699188/ | 699188_2383863-hq.ogg | CC0 |
| power_down | power cut | ninjatrappeur | https://freesound.org/people/ninjatrappeur/sounds/400194/ | 400194_6392380-hq.ogg | CC0 |
| door_slam | Door slamming hard | NachtmahrTV | https://freesound.org/people/NachtmahrTV/sounds/571797/ | 571797_5620304-hq.ogg | CC0 |
| far_steps | Footsteps_Upstairs.WAV | pkri | https://freesound.org/people/pkri/sounds/475339/ | 475339_2798390-hq.ogg | CC0 |
| step_stairs | footsteps - wood stairs 02.wav | Anthousai | https://freesound.org/people/Anthousai/sounds/398784/ | 398784_5923045-hq.ogg | CC0 |
| step_tile | footstops - stone tile floor.wav | soundmary | https://freesound.org/people/soundmary/sounds/117631/ | 117631_1160789-hq.ogg | CC0 |
| thump | big thud3.wav | Reitanna | https://freesound.org/people/Reitanna/sounds/332667/ | 332667_950925-hq.ogg | CC0 |
| whisper | Whispers | Nicolas4677 | https://freesound.org/people/Nicolas4677/sounds/446580/ | 446580_9134393-hq.ogg | CC0 |

<!-- freesound-ep1week:end -->

## Characters - Episode 3: Omar (2026-12-08) - NOT CC0, licence confirmed by the owner (2026-12-08)

Downloaded by the project owner and handed over in `omar_animations/` (now
`assets/_incoming/characters/omar/`). Converted with `py -I tools/import_fbx_character.py omar` into
`assets/models/characters/omar/` (omar.glb, omar.jpg at 2048 px, omar.json).

- **Body:** "rp_nathan_animated_003" by Renderpeople (https://renderpeople.com/free-3d-people/), free sample
  model, Renderpeople free-model licence (use in projects allowed, no redistribution of the model files on
  their own). File: `55-rp_nathan_animated_003_walking_fbx.zip` (checked with tools/check_zip.py: jpg, fbx,
  pdf only; only `tex/rp_nathan_animated_003_dif.jpg` is used).
- **Animations:** Adobe Mixamo (https://www.mixamo.com), retargeted onto the Renderpeople rig by Mixamo,
  Mixamo terms of use (royalty-free use in projects; raw files not to be redistributed on their own).
  Files: `Idle.fbx`, `Walking.fbx`, `Running.fbx`, `Crouched Walking.fbx`, `Crouch Idle.fbx`,
  `Sitting Idle.fbx`, `Looking Around.fbx`, `Terrified.fbx`, `Hit Reaction.fbx`,
  `Standing React Death Backward.fbx`, `Pointing.fbx`, `Lifting.fbx`.
- The brief allows Mixamo "only after I confirm the licence", and Renderpeople is not on the approved
  list: the project owner confirmed both licences on 2026-12-08. Without them (or with FORGOTTEN_NO_MODELS=1) Omar falls
  back to the mannequin.

## Characters - Episode 3: Tessa and Pryce (2026-12-08) - NOT CC0, licence confirmed by the owner

Downloaded by the project owner and handed over in `tessa_animations/`, `Pryce_animations/` and
`idle for tessa and pryce/` (now `assets/_incoming/characters/tessa/` and `.../pryce/`). Converted with
`py -I tools/import_fbx_character.py tessa pryce` into `assets/models/characters/<name>/` (glb, jpg at
2048 px, json). Same licences as Omar's (Renderpeople free-model licence; Mixamo terms of use), which the
owner confirmed on 2026-12-08.

- **Tessa - body:** "rp_sophia_animated_003_idling" by Renderpeople (https://renderpeople.com/free-3d-people/),
  free sample model. File: `35-rp_sophia_animated_003_idling_fbx (1).zip` (checked with tools/check_zip.py:
  jpg, fbx, pdf only); used: `rp_sophia_animated_003_idling.fbx` (mesh + skeleton) and
  `tex/rp_sophia_animated_003_dif.jpg`.
- **Pryce - body:** "rp_eric_rigged_001" by Renderpeople (https://renderpeople.com/free-3d-people/), free
  sample model. File: `37-rp_eric_rigged_001_fbx.zip` (checked: jpg, fbx, pdf only); used:
  `rp_eric_rigged_001_yup_t.fbx` and `tex/rp_eric_rigged_001_dif.jpg`.
- **Animations:** Adobe Mixamo (https://www.mixamo.com). `Standing W_Briefcase Idle.fbx` (both idles),
  `Rifle Aiming Idle.fbx`, `Walk With Rifle.fbx`, `Standing Melee Attack Downward.fbx` (Pryce's own skeleton),
  `Crying.fbx` (Mixamo skeleton), and the same 12 clip files as Omar's (`Walking.fbx` etc.). Clips made for
  another skeleton are retargeted by the import tool.

## Textures - Poly Haven, Episode 3 forest pass (2026-12-08) - CC0

Ground layers of THE LAST CAMPFIRE. Downloaded by `tools/fetch_polyhaven.py` (md5-checked, 1K jpg colour +
OpenGL normal), re-encoded to `assets/textures/ep3_<layer>.jpg` / `ep3_<layer>_normal.jpg` by
`tools/import_ep3_ground.py`. Poly Haven's own tree models (fir_tree_01, pine_tree_01) were looked at and not
downloaded: 7.8 M and 17 M triangles. The trees are procedural (`game/campfire/terrain.py`).

| Game layer | Poly Haven asset | Author(s) | Source page | License |
|---|---|---|---|---|
| ep3_grass | Forest Ground 01 (`forrest_ground_01`) | Rob Tuytel | https://polyhaven.com/a/forrest_ground_01 | CC0 |
| ep3_needles | Forest Leaves 04 (`forest_leaves_04`) | Rob Tuytel | https://polyhaven.com/a/forest_leaves_04 | CC0 |
| ep3_mud | Mud Forest (`mud_forest`) | eye-candy.xyz | https://polyhaven.com/a/mud_forest | CC0 |
| ep3_rock | Mossy Rock (`mossy_rock`) | Rob Tuytel | https://polyhaven.com/a/mossy_rock | CC0 |
| ep3_gravel | Rocky Trail (`rocky_trail`) | Amal Kumar | https://polyhaven.com/a/rocky_trail | CC0 |
| ep3_dirt | Forest Ground 04 (`forest_ground_04`) | Rob Tuytel, Rico Cilliers | https://polyhaven.com/a/forest_ground_04 | CC0 |

Asset pass (2026-12-08), same tool, 1K, desaturated 20% to the episode's palette (raw downloads in
`assets/_incoming/polyhaven/textures/<id>/` and `assets/_incoming/polyhaven/hdris/<id>/`):

| File | Asset | Author | URL | Licence |
|------|-------|--------|-----|---------|
| ep3_ash | Burned Ground 01 (`burned_ground_01`) - ash round the fire pit | Rob Tuytel | https://polyhaven.com/a/burned_ground_01 | CC0 |
| ep3_sand | Damp Beach Sand (`damp_beach_sand`) - the lake shore | Dimitrios Savva | https://polyhaven.com/a/damp_beach_sand | CC0 |
| ep3_logwall | Wood Trunk Wall (`wood_trunk_wall`) - the cabin's board siding | Amal Kumar | https://polyhaven.com/a/wood_trunk_wall | CC0 |
| ep3_stars | Rogland Clear Night (`rogland_clear_night`, the tonemapped jpg, upper half, 2048x1024, 35% desaturated) - the night sky | Greg Zaal | https://polyhaven.com/a/rogland_clear_night | CC0 |

<!-- freesound-ep3:start -->

## Sounds - Freesound, Episode 3, THE LAST CAMPFIRE (freesound.org) - CC0

Fetched by tools/fetch_freesound.py (each sound's page was checked for the CC0 licence), processed by tools/import_assets.py.

| Game sound | Original title | Author | Source | File | License |
|---|---|---|---|---|---|
| fire_crackle | Crackling Fire | Sauron974 | https://freesound.org/people/Sauron974/sounds/204348/ | 204348_152878-hq.ogg | CC0 |
| fire_big | fire ambience, flames, crackles, pops, burning | ahriik | https://freesound.org/people/ahriik/sounds/508110/ | 508110_6657854-hq.ogg | CC0 |
| fire_ignite | Bonfire Being Lit | samararaine | https://freesound.org/people/samararaine/sounds/186374/ | 186374_2421128-hq.ogg | CC0 |
| match_strike | Match - Strike and Light 01.wav | JarredGibb | https://freesound.org/people/JarredGibb/sounds/248237/ | 248237_4056007-hq.ogg | CC0 |
| zipper | Zipper for a tent or large bag | vintage2005 | https://freesound.org/people/vintage2005/sounds/438985/ | 438985_4807538-hq.ogg | CC0 |
| tent_rustle | Tent Frabic Moved by Hands.wav | bmacphail | https://freesound.org/people/bmacphail/sounds/569536/ | 569536_12816528-hq.ogg | CC0 |
| twig_snap | branch breaking forest twig snap crunch.wav | kyles | https://freesound.org/people/kyles/sounds/452570/ | 452570_612689-hq.ogg | CC0 |
| owl | Owl Hoot | Breviceps | https://freesound.org/people/Breviceps/sounds/465697/ | 465697_9159316-hq.ogg | CC0 |
| lake_lap | Gentle waves on a lake | TheFlyFishingFilmmaker | https://freesound.org/people/TheFlyFishingFilmmaker/sounds/614299/ | 614299_6501596-hq.ogg | CC0 |
| step_leaves | 01-20 Footsteps, sneakers on dry leaves.wav | SpliceSound | https://freesound.org/people/SpliceSound/sounds/218305/ | 218305_1480854-hq.ogg | CC0 |
| step_gravel | Gravel road walk, .wav | rempen | https://freesound.org/people/rempen/sounds/274832/ | 274832_5239381-hq.ogg | CC0 |
| step_grass | footsteps grass.wav | Yuval | https://freesound.org/people/Yuval/sounds/206030/ | 206030_770707-hq.ogg | CC0 |
| step_mud | Footsteps-Mud&Grass | jonccox | https://freesound.org/people/jonccox/sounds/231317/ | 231317_3261532-hq.ogg | CC0 |
| step_needles | Walking_In_The_Forest | nathanaelsams | https://freesound.org/people/nathanaelsams/sounds/162620/ | 162620_2111976-hq.ogg | CC0 |
| wood_drop | wooden log drop | ventousawins | https://freesound.org/people/ventousawins/sounds/681416/ | 681416_14819331-hq.ogg | CC0 |
| pen_scratch | Writing On Paper.wav | rivernile7 | https://freesound.org/people/rivernile7/sounds/234016/ | 234016_3735801-hq.ogg | CC0 |
| camp_amb | Night Woods | widgetstudios | https://freesound.org/people/widgetstudios/sounds/532301/ | 532301_2669618-hq.ogg | CC0 |
| dusk_amb | birds singing in the evening forest | titi2 | https://freesound.org/people/titi2/sounds/509937/ | 509937_311479-hq.ogg | CC0 |
| lantern_creak | Lantern swinging.wav | happy_boozer | https://freesound.org/people/happy_boozer/sounds/411530/ | 411530_7117788-hq.ogg | CC0 |
| stinger_low | Dramatic Hit | qubodup | https://freesound.org/people/qubodup/sounds/222517/ | 222517_71257-hq.ogg | CC0 |
| tent_flap | Tent Fabric Flapping in Wind Ambient.wav | bmacphail | https://freesound.org/people/bmacphail/sounds/569537/ | 569537_12816528-hq.ogg | CC0 |
| tent_flap_light | Tent Fabric Blow in Light Wind.wav | bmacphail | https://freesound.org/people/bmacphail/sounds/569538/ | 569538_12816528-hq.ogg | CC0 |
| insects_night | Crickets chirping in the Night at the Forest 001 | Borgory | https://freesound.org/people/Borgory/sounds/751465/ | 751465_801011-hq.ogg | CC0 |
| lantern_hiss | Propane Lantern | clairinski | https://freesound.org/people/clairinski/sounds/159386/ | 159386_2379373-hq.ogg | CC0 |
| bag_rustle | Rustle of rough fabric | dynamique | https://freesound.org/people/dynamique/sounds/617019/ | 617019_456862-hq.ogg | CC0 |
| splash | jump-into-water-02.flac | yurkobb | https://freesound.org/people/yurkobb/sounds/280220/ | 280220_2023784-hq.ogg | CC0 |
| splash_small | Splash | swordofkings128 | https://freesound.org/people/swordofkings128/sounds/398032/ | 398032_7586736-hq.ogg | CC0 |
| paddle | Water Paddle Splashing rowing in a canoe | egeexyz | https://freesound.org/people/egeexyz/sounds/702386/ | 702386_12034339-hq.ogg | CC0 |
| wood_chop | Chop.ogg | egomassive | https://freesound.org/people/egomassive/sounds/536736/ | 536736_1415754-hq.ogg | CC0 |
| tape_click | Tape Deck Buttons and Switches | Nekkowe | https://freesound.org/people/Nekkowe/sounds/403247/ | 403247_4497285-hq.ogg | CC0 |
| rope_creak | rope leathery creaking.wav | vestibule-door | https://freesound.org/people/vestibule-door/sounds/664929/ | 664929_14100561-hq.ogg | CC0 |
| hand_slap | Wet Splat 1.mp3 | nebulasnails | https://freesound.org/people/nebulasnails/sounds/495118/ | 495118_2723982-hq.ogg | CC0 |
| flare | S31-28 Flares gun fires; shells fall to floor.wav | craigsmith | https://freesound.org/people/craigsmith/sounds/675636/ | 675636_2524442-hq.ogg | CC0 |
| birds_day | Spring Birds & Woodpeckers (Loop) | Resaural | https://freesound.org/people/Resaural/sounds/634511/ | 634511_9662992-hq.ogg | CC0 |
| underwater | Underwater Ambience | Fission9 | https://freesound.org/people/Fission9/sounds/504641/ | 504641_9395330-hq.ogg | CC0 |
| mus_cozy | mus_AccousticCalm.wav | haniebal | https://freesound.org/people/haniebal/sounds/421737/ | 421737_1871454-hq.ogg | CC0 |
| mus_unease | Lake Night.wav | ChristmasKrumble666 | https://freesound.org/people/ChristmasKrumble666/sounds/744098/ | 744098_5820974-hq.ogg | CC0 |
| mus_dawn | PNO Loop.wav | furbyguy | https://freesound.org/people/furbyguy/sounds/331873/ | 331873_5829171-hq.ogg | CC0 |
| step_dock | Walking On Wood Dock (rainforest, Hawaii) | coalcon | https://freesound.org/people/coalcon/sounds/636080/ | 636080_3320549-hq.ogg | CC0 |

<!-- freesound-ep3:end -->

## Episode 1 asset pass - fabrics and tiles (2026-12-10), tools/import_ep1_textures.py

| File | Asset | Author | URL | Licence |
|------|-------|--------|-----|---------|
| textures/wallflower.jpg, textures/wallflower_normal.jpg | Floral Jacquard (`floral_jacquard`) | colormass, Rico Cilliers | https://polyhaven.com/a/floral_jacquard | CC0 |
| textures/drape.jpg, textures/drape_normal.jpg | Quatrefoil Jacquard Fabric (`quatrefoil_jacquard_fabric`) | colormass, Rico Cilliers | https://polyhaven.com/a/quatrefoil_jacquard_fabric | CC0 |
| textures/towel.jpg, textures/towel_normal.jpg | Terry Cloth (`terry_cloth`) | colormass, Rico Cilliers | https://polyhaven.com/a/terry_cloth | CC0 |
| textures/linen.jpg, textures/linen_normal.jpg | Rough Linen (`rough_linen`) | colormass, Rico Cilliers | https://polyhaven.com/a/rough_linen | CC0 |
| textures/quilt.jpg, textures/quilt_normal.jpg | Gingham Check (`gingham_check`) | colormass, Rico Cilliers | https://polyhaven.com/a/gingham_check | CC0 |
| textures/velvet.jpg, textures/velvet_normal.jpg | Velour Velvet (`velour_velvet`) | colormass, Rico Cilliers | https://polyhaven.com/a/velour_velvet | CC0 |
| textures/marble.jpg, textures/marble_normal.jpg | Marble 01 (`marble_01`) | Rob Tuytel | https://polyhaven.com/a/marble_01 | CC0 |
| textures/splash.jpg, textures/splash_normal.jpg | Rounded Square Tiled Wall (`rounded_square_tiled_wall`) | Charlotte Baglioni | https://polyhaven.com/a/rounded_square_tiled_wall | CC0 |
