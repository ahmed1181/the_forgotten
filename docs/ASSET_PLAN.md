# THE LAST CAMPFIRE - asset source plan (asset pass, 2026-12-08)

From `docs/ASSET_INVENTORY.md`. Approved sources only. Poly Haven IDs and authors were checked against Poly
Haven's live catalogue (`api.polyhaven.com/assets`, metadata only) on 2026-12-08. Freesound IDs come from
freesound.org searches with the **CC0 filter**; each licence is checked again on the sound's own page at
download time (`tools/fetch_freesound.py` does this). **Status (2026-12-08): the user said "go"; all 22 were downloaded, checked (CC0, md5) and integrated** -
see `docs/ASSET_INVENTORY.md` (DONE rows) and `docs/asset_pass/after/`. Not used: `weathered_plank_siding`
for the outhouse (row 16, not done this pass); `roof_slates_02` was already in as Ep1 `shingle`.

## 1. Tents: built, not bought (done in this pass, no download)
Searched for a free tent that passes the brief's bar (real shape, door as a separate mesh, interior):
- **Poly Haven**: no tent in the 522 models (checked the catalogue for "tent", "camp", "canvas").
- **Kenney** (Survival Kit) and **Quaternius** (survival/camping packs): tents exist but are flat-shaded,
  low-poly, single-mesh: exactly the "coloured box / flat triangle" look the brief rejects. Not downloaded
  (rejected from their preview images and pack contents; nothing to inspect locally).
- **OpenGameArt**: blocks automated fetches (403, noted in CLAUDE.md section 18).
- **Sketchfab** CC0/CC-BY: possible, but only you can download (login). Not needed now: see below.

So the tents were built in code, to the brief's spec: `game/campfire/tents.py` (dome with crossing bent
poles over the fly, panels pulled in between the poles, tension wrinkles, rainfly with a vestibule, pale
inner tent, D-shaped zip door as a separate mesh in 9 open states, zipper tape, guy lines and stakes;
canvas ridge tent with sagging roof panels, sidewalls, two poles, two door halves; inside: groundsheet,
foam mat, quilted bag, pack, hanging lantern). Shaders: ripstop/canvas patterns, seams, hem dirt, micro
wrinkles, light through the cloth (fire, a lantern inside, a figure's shadow), wind sway, wet and dew.
Cost: dome 10,038 triangles, ridge 4,640 (hero budget 5-20k), one instanced draw per tent type + doors.

## 2. Download manifest (ONE approval for all of it)

All CC0 (public domain): no attribution required, credited anyway in `assets/CREDITS.md`.
Sizes: textures 1K (2K only where marked hero), models with Poly Haven's 1K texture set; heavy scans are
auto-simplified by `game/props.py` on import. File types: gltf/bin/jpg (Poly Haven), ogg preview (Freesound).

### Poly Haven models (https://polyhaven.com/a/<id>) - CC0
| # | id | for | author | tris (source) | fits because | fallback |
|---|---|---|---|---|---|---|
| 1 | `folding_wooden_stool` | camp stool at Tessa's tent | Ulan Cabanilla | 6,324 | weathered wood, matches the picnic table | `wooden_stool_02` |
| 2 | `hatchet` | fire-side hatchet (kindling task) | James Ray Cock, Ulan Cabanilla | 5,250 | worn, real scale | keep `wooden_axe` |
| 3 | `vintage_lighter` | lighting the fire (hand) | Slinc | 3,366 | small, readable at 30 cm | matches stay a sound |
| 4 | `medical_box` | first-aid kit on the table | Ulan Cabanilla | 3,718 | plain, desaturated | none |
| 5 | `wooden_bucket_01` | fire bucket at site 4 | James Ray Cock | 5,116 | campgrounds always have one | `wooden_bucket_02` |
| 6 | `fern_02` | ferns at the camp edge | Rob Tuytel, Rico Cilliers | 6,232 | forest-floor scan | procedural cards stay |
| 7 | `shrub_03` | bushes at the camp edge | Rico Cilliers | 16,955 (simplified ~3k) | dark green, fits the palette | `shrub_04` |
| 8 | `rock_moss_set_01` | mossy rocks round the camp | Kless Gyzen | 63,127 (simplified ~4k each) | moss + lichen, cold grey | `rock_moss_set_02` |
| 9 | `dead_tree_trunk` | hero fallen log by the road | Rob Tuytel | 101,802 (simplified ~5k) | real bark and broken ends | `dead_tree_trunk_02` |
| 10 | `tree_stump_02` | stumps (2nd variant) | Rob Tuytel | 62,345 (simplified ~4k) | pairs with `tree_stump_01` already in | none |
| 11 | `small_plastic_torch` | flashlight viewmodel | Abiyyu Panggalih | 13,252 (simplified ~3k) | plain camping torch | `signal_flashlight` |

### Poly Haven textures (1K jpg: diffuse + normal) - CC0
| # | id | for | author | fallback |
|---|---|---|---|---|
| 12 | `burned_ground_01` | ash ring round the fire pit (decal) | Rob Tuytel | `dirt_floor` |
| 13 | `damp_beach_sand` | lake edge layer | Dimitrios Savva | `mud_forest` |
| 14 | `wood_trunk_wall` (2K, hero) | host cabin log walls | Amal Kumar | `weathered_plank_siding` |
| 15 | `roof_slates_02` | cabin roof | Rob Tuytel | keep Ep1 `shingle` |
| 16 | `weathered_plank_siding` | outhouse, register, sign posts | Dimitrios Savva | keep Ep1 `planks` |

### Poly Haven HDRI - CC0
| # | id | for | author | note |
|---|---|---|---|---|
| 17 | `rogland_clear_night` (2K tonemapped jpg) | star field / night sky | Greg Zaal | needs an HDRI path in the sky shader (new code); procedural sky stays as fallback |

### Freesound sounds (previews, ogg) - CC0 filter, licence re-checked on download
| # | id | name in game | for | uploader |
|---|---|---|---|---|
| 18 | 569537 "Tent Fabric Flapping in Wind Ambient" | `tent_flap` loop | inside your tent | bmacphail |
| 19 | 569538 "Tent Fabric Blow in Light Wind" | `tent_flap_light` | gusts outside the tent | bmacphail |
| 20 | 751465 "Crickets chirping in the Night at the Forest 001" | `insects_night` loop | night ambience | Borgory |
| 21 | 159386 "Propane Lantern" | `lantern_hiss` loop | Pryce's lantern close by | clairinski |
| 22 | 617019 "Rustle of rough fabric" | `bag_rustle` | turning in your sleeping bag | dynamique |

Fallbacks for sounds: the existing procedural sounds in `game/audio.py` (the game runs without any of them).

## 3. Needs you (login or a manual click)
1. **Licence OK for Omar** (Renderpeople free model + Mixamo animations): neither source is on the
   approved list, and the brief says Mixamo only after you confirm. Both allow use in a project; neither
   allows sharing the raw files on their own. Say yes and they stay; say no and Omar goes back to the
   mannequin (delete `assets/models/characters/omar/`).
2. **Tessa and Pryce**: hand over their character files the same way (`assets/_incoming/characters/<name>/`,
   rigged FBX + the same Mixamo clips). The Sophia files in your Downloads look like Tessa material
   (`35-rp_sophia_animated_003_idling_fbx (1).zip`, `Crying.fbx`): copy them in if that is the plan.
   Pryce needs an older man (60s, heavy coat). `py tools/import_fbx_character.py <name>` converts them.
3. Optional, only if you want an even better tent close-up: a CC0 nylon/ripstop **fabric texture** from
   Sketchfab or ambientCG (ambientCG "Fabric" sets are CC0 but come as zips: allowed after `check_zip`).

## 4. After "go"
`fetch_polyhaven.py` (md5-checked, gltf/bin/jpg only) and `fetch_freesound.py` (CC0 re-check) into
`assets/_incoming/`; `import_polyhaven.py` / `import_assets.py` (simplify, colour-match to the palette,
trim/normalise/loop); place and register in `level.py` / the sound tables with procedural fallbacks;
after-screenshots in firelight, moonlight, flashlight; FPS per tier; tests; credits.
