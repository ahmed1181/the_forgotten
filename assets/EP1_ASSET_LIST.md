# Episode 1 "THE HOUSE-SITTER": asset list

Read-only audit, 2026-12-10, judged against section 13 of `EPISODE3_STORY_BIBLE.md`.

How it was judged: from the code, the layout data and the files on disk. The game was not run, no screenshots were
taken and no sound was listened to. So "good" means "a real model, photo texture or recording is wired up"; it still
needs the four-light screenshot test (13.1). One row = one item, or one group of items in the same state.

States: **missing** (nothing there), **placeholder** (plain boxes / flat colour / wrong stand-in), **weak** (has
something, below the bar), **good**.

Planned sources: **on disk** = already in `assets/models/props/` (Poly Haven, CC0) and only needs wiring. Any other
asset named is a search suggestion, not checked online. Nothing has been downloaded.

Short names: `layout` = `game/episodes/house_sitter_layout.py`, `hs` = `game/episodes/house_sitter.py`,
`week` = `game/episodes/house_sitter_week.py`, `gs` = `game/gas_station.py`, `station` = `game/station.py`.

## 1. Used in every room

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Door leaves (all house doors) | world.py:160, layout:383-423 | one flat slab with the procedural `door` texture (no photo); no handle, hinge or bevel | placeholder | procedural: panelled mesh + handle, wood texture from Poly Haven |
| Door sides / edges | world.py:169 | the same door picture stretched on a 5 cm edge | weak | part of the new door mesh |
| Door frames | world.py:761 | boxes, `wood.jpg` | weak | procedural: moulded trim |
| Windows (24) | world.py:718, layout:434 | box frame with real wood texture; plain see-through pane | weak | procedural: bevelled frame, dirty-glass texture |
| Curtains | house.py:224, layout:462 | flat boxes, procedural `cloth` | placeholder | procedural: pleated mesh + fabric photo (ambientCG / Poly Haven) |
| Rugs | house.py:138, layout:38, 53, 67, 91, 140, 226, 236, 258, 283 | 12 mm boxes, tinted `carpet.jpg`, no pattern or border | weak | procedural: rug textures with border and fringe |
| Light switches (17) | house.py:131, layout:24 | two boxes, ceiling texture | placeholder | procedural: bevelled plate + rocker that moves |
| Stairs (3 flights) | world.py:793 | box steps and solid box parapets, wood texture, no balusters | weak | procedural: nosings, balusters, handrail |
| Skirting boards | world.py:679 | flat strip, `darkwood.jpg` | good | - |
| Walls, floors, ceilings | layout ROOMS | photo textures + normals (plaster, oakfloor, tile, cinder, planks, laminate, bathtile) | good | - |
| Window view of far rooms | world.py:754 | flat glowing or black panel | weak | procedural: parallax room card |
| Dust, light shafts, mist, rain | atmosphere.py:28-164 | shader effects | good | - |

## 2. House rooms

### FOYER (`entrance`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Console, bowl, mirror, side table, lantern, clock, picture, plant | layout:39-47 | Poly Haven models (`ClassicConsole_01`, `ornate_mirror_01`, `wall_clock`, ...) | good | - |
| Shoes by the door | layout:43, furniture.py:562 | boxes | placeholder | Poly Haven `rubber_boots` (on disk) + shoe model |
| Mirror glass | layout:41 | model texture only, no reflection | weak | shader: cheap low-res reflection or blurred fake |
| Ceiling lamp (dome, all rooms that use it) | house.py:121 | `modern_ceiling_lamp_01` | good | - |

### HALLWAY (`mainhall`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Grandfather clock, side table, mantel clock, bookshelf, pictures | layout:54-61 | Poly Haven models | good | - |
| House phone (911 call) | layout:58 | `vintage_telephone_wall_clock` model | good | - |
| Wet footprints | week:1176 | 9 dark boxes on the floor | placeholder | procedural: footprint decal |

### LIVING ROOM (`living`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Sofa, pillows, armchair, ottoman, tables, TV, shelf, boombox, plants, clock, pictures | layout:68-85 | Poly Haven models | good | - |
| TV picture | hs:1109 | one flat flickering rectangle | placeholder | procedural: static / news / film texture in the shader |
| Storm shutters (also kitchen, dining) | week:1169 | one flat brown box each | placeholder | procedural: slatted shutter, planks texture |

### DINING ROOM (`dining`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Table, chairs, candleholders, cabinet, console, wine, picture, chandelier, tea set | layout:92-101 | Poly Haven models | good | - |
| Guest book | layout:515, items.py:72 | the same white paper box as every note | placeholder | `binder_notebook` (on disk) |

### KITCHEN (`kitchen`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Fridge | layout:110, house.py:174 | 4 boxes, metal texture | placeholder | Poly Haven / Kenney: check; else procedural rounded |
| Base cabinets + worktop | layout:106, 109, house.py:142 | boxes with painted-on seams, `counter.jpg` | placeholder | `painted_wooden_cabinet` (on disk) or procedural panelled doors |
| Wall cabinets | layout:111, house.py:155 | boxes | placeholder | same |
| Sink + tap | layout:108, house.py:166 | boxes, no basin hole | placeholder | procedural: basin + curved tap |
| Kitchen table | layout:117 | Kenney `table.obj` stretched, wood texture | weak | `WoodenTable_02` / `wooden_table_02` (on disk) |
| Oven, microwave, kettle, pot, chopping board, spoon, jug, fruit, shelf, chair, stool, clock, dustpan, broom, cleaner | layout:107-134 | Poly Haven models | good | - |
| Biscuit's bowls | layout:119 | `wooden_bowl_01` | good | - |
| Food in the bowls, running water, microwave door / light | hs:713, 859, week:400 | nothing to see (sound only) | missing | procedural: kibble, water stream, lit door |
| Trash bag, casserole dish | layout:491, 503 | `trashbag`, `pot_enamel_01` | good | - |

### OFFICE (`study`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Desk, chair, laptop, lamp, binder, shelves, books, cabinet, cassette player, plant, basket | layout:141-158 | Poly Haven models | good | - |
| Laptop screen | layout:143 | dark model texture, nothing on it | weak | procedural: login-screen texture |

### LAUNDRY (`pantry`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Shelf, tins, bottles, cleaner, bucket, broom, mousetrap | layout:164-172 | Poly Haven models | good | - |
| Washing machine + dryer | layout:161-174 | none: a laundry with no washer | missing | Kenney Furniture Kit `washer` / `dryer`, or procedural |
| Bare bulb (laundry, sunroom, shed, storage, attic, basement) | house.py:94 | `lightbulb_01` on a box cord | good | - |

### SUNROOM (`sunroom`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Planters, plants, rocking chair, watering can | layout:178-184, 489 | Poly Haven models | good | - |
| Water pouring from the can | hs:713 | nothing to see (sound only) | missing | procedural: particles + wet soil |

### GARAGE (`garage`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Big garage door | layout:406 | a 3.2 m copy of the room-door slab that swings on a hinge | placeholder | `rollershutter_door` (on disk) |
| Workbench (also shed, utility room) | layout:190, 211, 371, furniture.py:211 | boxes; a grey block for the vice | placeholder | `bench_vice_01` (on disk) + procedural planks |
| Tool chest, shelves, boxes, crate, ladder, generator, tyres, jerrycan, cart, toolbox, gloves, compost, lamp | layout:191-206 | Poly Haven models | good | - |
| Padlock | layout:513, items.py:152 | 4 boxes | placeholder | procedural: curved shackle + brass texture |

### TOOL SHED (`shed`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Spade, gas bottle, barrel, crate, watering can, axe, bucket, lantern | layout:212-219 | Poly Haven models | good | - |
| Shed latch | layout:547 | invisible hotspot, no latch model | missing | procedural: hasp + staple |

### UPSTAIRS (`uphall`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Console, picture frames, plant | layout:227-230 | Poly Haven models | good | - |
| Bucket under the leak | week:1174 | one brown box, although you carry the real bucket model | placeholder | `wooden_bucket_01` (on disk) |
| Leak: drip, stain, puddle | layout:551 | invisible hotspot (sound only) | missing | procedural: drop + wet decal + ceiling stain |

### THE HALLORANS' BEDROOM (`master`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Bed, nightstands, wardrobe, cabinet, drawers, mirror, vase, frames, plant, basket, clock | layout:237-252 | Poly Haven models | good | - |

### GUEST ROOM (`guest`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Your bedding (made / slept in) | hs:1075, house.py:297 | 5-6 flat boxes, procedural `cloth` | placeholder | procedural: soft quilt + pillow mesh, fabric photo |
| Mattress | layout:259, house.py:284 | 2 boxes | placeholder | same batch |
| Bed frame, nightstand, desk, cabinet, oil lamp, stool, pictures, plant, clock | layout:260-272 | Poly Haven models | good | - |

### BATHROOM (`bathroom`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Tub, toilet, sink | layout:278-280, furniture.py:228 | Kenney models stretched to a box, flat porcelain, no fine detail | weak | procedural or new CC0 set, porcelain texture |
| Shower | layout:286, house.py:252 | boxes | placeholder | procedural: curved pipe, rose, framed glass |
| Vanity + mirror cabinet | layout:287, house.py:237 | boxes; the mirror is a see-through pane | placeholder | procedural |
| Towel rails | layout:288, house.py:264 | boxes | placeholder | procedural: draped towel |
| Radiator | layout:290, house.py:274 | boxes | placeholder | procedural: rounded ribs |
| Mirror, plunger, bottles, shelves, baskets, vase, stool, plant, duck | layout:281-296 | Poly Haven models | good | - |
| Handprint on the window | stalker.py:855 | 6 glowing grey boxes | placeholder | procedural: handprint decal |

### STORAGE ROOM (`storage`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Boxes, suitcase, rocking chair | layout:302-307 | Poly Haven models | good | - |
| Trunk (also attic) | layout:304, 333, furniture.py:386 | 4 boxes | placeholder | `old_military_crate` (on disk) |
| Mannequin | layout:305, furniture.py:372 | low-poly person model, procedural skin | weak | reuse the mannequin body, fabric texture + stand |

### ATTIC (`attic`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| His sleeping bag | layout:315, house.py:185 | 2 boxes, procedural `fabric` | placeholder | Episode 3 sleeping bag (reuse), dirtied |
| Photos of you on the wall | layout:326, house.py:191 | 18 boxes: brown squares with no pictures | placeholder | procedural: polaroid textures made from game screenshots |
| Candle | layout:327, furniture.py:284 | boxes | placeholder | `brass_candleholders` / `wooden_candlestick` (on disk) + flame |
| Crib | layout:334, furniture.py:398 | boxes | placeholder | procedural: turned bars |
| Boarded-up wall | layout:421 | a hinged door slab with a planks texture | placeholder | procedural: separate planks + nails, `crowbar_01` (on disk) |
| Crate, video camera, binoculars, tins, bottles, cigarettes, bags, oil lamp, bucket, boxes, suitcase | layout:316-332 | Poly Haven models | good | - |
| Attic glow seen from outside | hs:1106 | flat glowing box | weak | procedural: light card with his outline |

### BEHIND THE BOARDS (`crawl`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Suitcase, chair, spectacles, watch, notepads, boots, lamp | layout:341-347 | Poly Haven models | good | - |

### BASEMENT and UTILITY ROOM (`basement`, `workshop`)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Boiler | layout:354, furniture.py:221 | 3 boxes | placeholder | `barrel_stove` (on disk) or procedural cylinder + pipes |
| Fuse box, shelves, barrels, crates, tool chest, tyre, jerrycan | layout:355-364, 372-375 | Poly Haven models | good | - |
| Spare fuse | layout:510, items.py:129 | 3 boxes | placeholder | procedural: cylinder |

## 3. Exterior and garden

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Pine trees (440 + edge) | house.py:55 | stacked cones, procedural `needles`, no branches | weak | Episode 3 procedural conifers (`campfire/terrain.py`), FPS check |
| Forest floor | house.py:334 | one tiled photo, dead flat, no grass or leaves | weak | Episode 3 ground layers + grass cards |
| Undergrowth | house.py:429 | 36 rocks / stumps / trunks from 3 models; no ferns or bushes | weak | `fern_02`, `shrub_03` (on disk) |
| Night sky | house.py:444 | 320 unlit little cubes on a flat colour | weak | `ep3_stars.jpg` (on disk) |
| Moon | house.py:456 | flat plain disc | placeholder | procedural or NASA-free CC0 moon texture |
| House walls | layout:591 | `clapboard.jpg` + normal | good | - |
| Roofs | house.py:464 | `shingle.jpg`, bare edges: no gutters or fascia | weak | procedural: gutters, fascia boards |
| Porch | layout:561, house.py:203 | boxes, planks / wood photo textures | weak | procedural: bevelled posts, railing |
| Mailbox (yours + 5 neighbours') | layout:566, house.py:218 | 3 boxes | placeholder | procedural: curved box, flag, number |
| Letter in the mailbox | layout:496 | white paper box | placeholder | procedural: envelope texture |
| Gnome, trash can, picnic table, fire pit, stumps, rocks, trunk, wall lamp, security light | layout:562-586 | Poly Haven models | good | - |
| Logs by the shed | layout:575, furniture.py:586 | boxes, bark texture | placeholder | procedural: round log |
| Fallen tree (night 6) | week:1183 | one 11 m square box, bark texture | placeholder | `dead_tree_trunk` (on disk) + Episode 3 conifer crown |
| Driveway gravel | house.py:338 | flat slab, `gravel.jpg` | weak | edge blend + ruts (Episode 3 road shader idea) |
| Lightning | week:1190 | a light flash, no bolt | weak | procedural: sky flash + bolt card |

## 4. Gas station (GAS-N-GO, nights 1-2)

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Fuel pumps | station `_pump_island` | boxes; hose is 7 boxes | placeholder | Poly Haven / OpenGameArt search; else procedural |
| You filling the car (nozzle in hand / in car) | hs:744-755 | nothing to see | missing | procedural: nozzle model + hose curve |
| Canopy + columns | station `_canopy` | boxes, metal / corrugated textures | weak | procedural: bevelled fascia |
| Glowing pixel signs (GAS, OPEN, prices, DAIRY...) | station `sign_text` | 3D pixel letters | weak | procedural: printed sign textures |
| Sign pole | station `_sign_pole` | boxes | placeholder | procedural |
| Shop walls, roof, windows | gs:186 | boxes, brick + concrete photo textures | weak | procedural: trim, real glass reflection |
| Shop entrance | gs:216 | a bare hole, no door (a bell still rings) | missing | procedural: glass door |
| Ice chest, propane cage | gs:234-240 | boxes | placeholder | `small_lpg_tank` (on disk) + procedural |
| Dumpster, air pump, tyres, crates behind | station `_yard` | boxes | placeholder | `old_tyre`, `wooden_crate_01` (on disk) + procedural |
| Payphone, trash can, extinguisher, wet-floor sign | gs:241, 320, 475 | Poly Haven models | good | - |
| Counter + panels | gs:302 | boxes | placeholder | procedural |
| Cash register | gs:306 | `CashRegister_01` | good | - |
| Card reader, battery rack | gs:307-313 | boxes | placeholder | procedural |
| Cigarette wall | gs:315 | 18 flat coloured boxes | placeholder | `cigarette_pack` (on disk), instanced |
| Coffee corner | gs:323-340 | Kenney machine + box carafes and cups | weak | procedural: round carafes |
| Store shelving | gs:247 | plain boxes | placeholder | `steel_frame_shelves_03` / `worn_metal_rack` (on disk) |
| Cereal / snack / cleaner boxes | gs:271 | plain coloured boxes, blank label | placeholder | procedural: label atlas (invented brands) |
| Bottles, bread, jars, bags, sweets, cartons | gs:261, 347-378 | Kenney Food Kit (low-poly, flat colours) | weak | keep the shapes, add label textures |
| Tins, bleach, cleaner, water, long-life food | gs:359-375 | Poly Haven models | good | - |
| Dairy case | gs:380 | boxes + lit panel | placeholder | procedural: rounded case |
| Egg cartons | items.py:88 | boxes | placeholder | procedural: carton mesh |
| Drink coolers | gs:425 | boxes, glass doors | weak | procedural + labels |
| Fruit + crates, bananas, cheese | gs:465, 422 | Poly Haven models | good | - |
| Fruit stand | gs:466 | one box | placeholder | `wooden_crate_01` (on disk) |
| Shop lights | gs:294 | glowing boxes | placeholder | `mounted_fluorescent_lights` (on disk) |
| Goods you buy: eggs, batteries | gs:38, items.py:84 | boxes | placeholder | procedural |
| Goods you buy: milk, bread, coffee | gs:47 | Kenney models | weak | labels |
| LAST ROUND cabinet | gs:479 | boxes, neon edges | weak | procedural: real cabinet outline + side art |
| Arcade screen + poster | gs:544 | pixel boxes (a deliberate arcade look) | good | - |
| Arcade token | gs:642 | one flat box | placeholder | procedural: coin |
| Camera 3-pack | layout:628, items.py:160 | boxes | placeholder | procedural: printed box + `security_camera_01` |

## 5. Road and car

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Your car, outside | vehicles.py:19 | low-poly PSX sedan, `car_paint.png`, no shine | weak | user chose it over the Corradon: keep, sharpen texture + reflection |
| Car interior while driving | furniture.py:452-479, episodes/drive.py | boxes: square steering wheel, blank dash and radio | placeholder | procedural: round wheel, lit gauges, mirror |
| Hands on the wheel | episodes/drive.py | none | missing | simple arms model |
| Headlight beams | episodes/drive.py | light + glow boxes | weak | procedural: beam cone + cookie |
| Road surface | house.py:340 | flat slab, `asphalt.jpg` | weak | edge lines, cracks, wet variant |
| Centre line | house.py:341 | one unbroken glowing strip | placeholder | procedural: worn dashed paint |
| ROAD CLOSED barriers | house.py:354 | boxes | placeholder | `concrete_road_barrier` (on disk) |
| Street lamps | layout:579 | `street_lamp_01` | good | - |
| Your suitcase, the groceries box | layout:485, 494 | `rolling_suitcase`, `cardboard_box_01` | good | - |
| Police car (police ending, deputy visit) | hs:1100, week:1164 | only a flashing light | missing | low-poly CC0 car, invented livery |

## 6. Neighbours

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Five houses | neighborhood.py:25 | one box each + gable, photo wall textures | weak | procedural: gutters, trim, corner boards, steps |
| Their windows | neighborhood.py:70 | flat glowing or black rectangles | placeholder | procedural: window cards with curtains and parallax |
| Their doors | neighborhood.py:50 | flat boxes, no handle (you knock on one) | placeholder | the new door mesh |
| Their parked cars (3) | neighborhood.py:90 | boxes with square wheels | placeholder | `covered_car` (on disk) or the sedan, recoloured |
| Porch lights | neighborhood.py:55 | glowing box | placeholder | `industrial_wall_sconce` (on disk) |
| Aircon units, garden table set | layout:583-585 | Poly Haven models | good | - |
| Pruitts' open doorway | week:1150 | one glowing slab | placeholder | procedural: hall card |

## 7. Characters and pet

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| The man in the attic (chase) | hs:52, characters.py:37 | animated mannequin body, painted per-vertex: no texture, hair is paint | weak | textured model through the Episode 3 character pipeline (user picks; licence check) |
| The man watching from cover / on camera | week:63 | same body, paler | weak | same model |
| His walk and attack moves | characters.py | motion-captured clips | good | - |
| Gas station clerk | hs:124 | same mannequin, painted red polo | weak | textured model |
| Mrs. Pruitt | week:75, 1154 | the generic "civilian" mannequin, shortened | placeholder | older-woman model |
| Deputy Ruiz | week:1160 | the very same "civilian" body as Mrs. Pruitt: no uniform | placeholder | uniform outfit, then a model |
| You on the cameras | week:1064 | painted mannequin | weak | textured model |
| You asleep (night-5 clip) | week:1098 | your standing idle pose tipped flat | placeholder | a lying-down clip |
| Biscuit the cat | pet.py:204 | about 15 flat coloured boxes, legs slide | placeholder | no CC0 cat found earlier; procedural smooth mesh + fur texture |
| Being-caught moment | hs:1038 | red text on black | weak | face close-up + grab |

## 8. Phone, cameras, held things, pages

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Phone in your hand | viewmodel.py:91 | 10 flat boxes, on screen nearly all the time | placeholder | procedural: rounded phone + lit screen texture |
| Your hand and sleeve | viewmodel.py:112-115 | 4 boxes, wall texture as skin | placeholder | simple arm model (Quaternius / OpenGameArt CC0) |
| Phone light on the world | game.py | spotlight in the shader | good | add a cookie texture |
| Phone menu (messages, to do) | hs:1241 | flat rectangles, pixel font | weak | procedural: rounded UI, icons, smooth font |
| Text pop-up | hs:1227 | flat rectangle | weak | same |
| Camera app + night vision feed | week:1323, cameras.py | live picture, IR look | good | - |
| Wall cameras | cameras.py:293 | `security_camera_01` | good | - |
| Note / letter reader | hud.py:233 | two flat beige rectangles, pixel font, same for every paper | placeholder | procedural: paper textures + handwriting fonts (CC0/OFL) |
| Notes lying around (journal, 12 collectibles) | items.py:72 | one white paper box for all, even the dead phone and the polaroid | placeholder | `office_notepads`, `postcard_set_01` (on disk) + textures |
| Photos you find (polaroids, old photo, drawing) | layout:499, 517, 522 | text only, no picture | missing | procedural: picture textures |
| Keys (spare key, car keys) | items.py:14 | 3 boxes each | placeholder | procedural: ring + cut blade |
| Carried things held in view | hs:803 | nothing in your hand | missing | reuse each item's model |
| Task list | hs:1209 | text + squares | weak | UI pass |
| Dialogue box | hud.py:213 | flat dark box | weak | UI pass |
| Noise and listening bars | week:1267, 1277 | flat bars | weak | UI pass |
| Night cards, endings, stats | hs:1200, 1332 | text on black | weak | UI pass: a picture per ending |
| Font | font.py | one 8x10 bitmap font | weak | OFL main + handwriting font |
| Episode menu | menu.py:229 | 3D scene + flat panel | good | - |

## 9. Sounds

"Recording" = a wav file in `assets/sounds/` (CC0 Freesound) overrides the built-in sound. "Procedural" = synthesised
in `game/audio.py`. No sound that Episode 1 plays crashes; names with neither file nor fallback are silently skipped.

### Ambience and music

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| House ambience | audio.py:1002 | recording `ambient_house.wav` | good | - |
| Night forest | audio.py:1004 | recording `ambient_forest.wav` | good | - |
| Rain outside / on the roof, thunder | week:1234, 656 | recordings `amb_rain`, `rain_roof`, `thunder` | good | - |
| Menu music (`menu_music`) | audio.py:988 | NO FILE AND NO FALLBACK: silent menu | missing | Freesound CC0 |
| Chase music (`chase_music`) | audio.py:1001 | procedural | weak | Freesound CC0 tension loop |
| Music while you play (cozy / uneasy nights) | - | none; `mus_cozy`, `mus_unease`, `mus_dawn` are on disk for Episode 3 | missing | reuse those files |
| Fridge / cooler hum | hs:1128 | recording `fridge_hum.wav` | good | - |
| TV, microwave, hiding-place tone | hs:1124, week:1240 | recordings | good | - |
| Ending music (`win`) | hs:1061 | procedural jingle | placeholder | Freesound CC0, or `mus_dawn.wav` |

### Footsteps

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Wood, tile, stone, stairs | world.py:1133 | 4 recordings each | good | - |
| Everything outdoors | world.py:1138 | always `step_dirt`: gravel drive, asphalt, porch boards, shop tiles, pine needles all sound the same | placeholder | `step_gravel`, `step_grass`, `step_needles`, `step_wood`, `step_tile` (on disk, not wired) |
| Carpet / rugs | layout ROOMS | sound like bare wood | missing | Freesound CC0 `step_carpet` |
| His footsteps | game.py:776 | 4 recordings `killer_step` | good | - |

### Interactions

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Doors: open, close, slam, locked, unlock, latch | game.py:1038-1057 | recordings | good | - |
| Big garage door | layout:406 | plays the room-door sound | placeholder | Freesound CC0 roller door |
| Fridge and cupboard | hs:717, 732 | plays `door_close` (a room door) | placeholder | Freesound CC0 fridge door |
| Switch, flashlight, breaker, power cut | hs:698, 737, week:627 | recordings | good | - |
| Phone buzz, house phone, camera beep | hs:399, week:1236, 375 | recordings | good | - |
| Pour (tap, watering, cat food all share it) | hs:713, week:402 | recording `pour.wav` | weak | Freesound CC0: tap, kibble |
| Pick up, paper, knock, microwave ding | hs:803, 726, week:407 | recordings | good | - |
| Closing shutters, mounting cameras | week:339-392 | recordings (latch, beep, slam) | good | - |
| Shop: bell, register, scanner, pump | hs:755-895 | recordings | good | - |
| Car: door, start, fail, idle, driving, gravel | drive.py:120-230 | recordings | good | - |
| Car hits something | drive.py:155 | `thump` (a house thump) | weak | Freesound CC0 car bump |
| Distant and close sirens | hs:922, 1137 | recordings | good | - |
| Cat: meow, purr, hiss | week:698 | recordings | good | - |
| Arcade click, coin, tube hum, music, menu jingles | hs:587, 793, 1135 | procedural | weak | Kenney Interface / Freesound CC0 coin; chiptune may stay |
| Text blip, notice tick | game.py:129, week:506 | procedural (no file) | weak | Kenney UI sounds |

### Scares

| Item | Used in | Now | State | Planned source |
|---|---|---|---|---|
| Jump scare sting (`jumpscare`) | hs:1000, 1038, game.py:767 | procedural | placeholder | Freesound CC0 stinger, or `stinger_low.wav` (on disk) |
| His growl (`killer_growl`) | game.py:785 | procedural | placeholder | Freesound CC0 male grunt |
| His breathing, your heartbeat, gasp | game.py:806-812, 967 | recordings | good | - |
| Steps above, creaks, vent, scratching, drip | week:45, hs:943 | recordings | good | - |
| Voices (Pruitt, deputy, clerk, him) | - | none, text only; the house style is silent text | missing | short CC0 vocal sounds (gasp, grunt) |
| Dog bark, whisper, his humming | - | recordings on disk; no Episode 1 code that plays them was found | missing | wire `dog_bark`, `whisper`, `boarder_hum` |

## 10. Cheapest wins (nothing to download)

1. Wire the outdoor footsteps that are already on disk.
2. Put the real bucket model under the leak.
3. Use `rollershutter_door`, `concrete_road_barrier`, `covered_car`, `mounted_fluorescent_lights`, `cigarette_pack`,
   `fern_02`, `shrub_03`, `old_military_crate`, `binder_notebook` and `ep3_stars.jpg`.
4. Reuse Episode 3 music, sleeping bag and conifers.
