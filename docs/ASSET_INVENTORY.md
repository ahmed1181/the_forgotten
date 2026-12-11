# THE LAST CAMPFIRE - asset inventory (asset pass, 2026-12-08)

Every visible object, surface and sound in the episode as it is built today (the Phase 1 vertical slice:
the road, the lot, the host cabin, sites 3 and 4, the lake edge, the forest). Things the brief plans for
later phases (boathouse, fire tower, canoe, ranger cabin, dock...) are listed at the end as "not built yet".

Columns: **currently** = procedural / model (source) / missing. **Now** and **need** are quality 1-5.
**Prio**: A = fix in this pass, B = next pass, C = later phase. Screenshots: `docs/asset_pass/before/`
(baseline from `backup_before_assets`, `py tools/campfire_shot.py shots <out>` and `py tools/tent_shot.py <out>`),
`docs/asset_pass/after/`, side by side in `docs/asset_pass/tents_before_after.png`.

Status after this pass is in the last column: **DONE** (replaced and checked in the real game), **plan**
(in `docs/ASSET_PLAN.md`, waiting for the download "go"), **ok** (good enough, keep), **user** (needs you).

## Camping

| name | where used | currently | now | need | prio | status |
|---|---|---|---|---|---|---|
| dome tent (Omar, orange) | site 4 | procedural A-frame box (`terrain.tent_mesh`) | 1 (`before/tent_2_dome_3m.png`) | 4 | A | **DONE**: `tents.py` dome, poles, fly, vestibule, inner tent, zip door, guy lines (`after/tent_2_dome_3m.png`) |
| ridge tent (Tessa, green) | site 4 | same box, green | 1 (`before/tent_3_ridge_3m.png`) | 4 | A | **DONE**: canvas ridge tent, sagging panels, two poles, door halves (`after/tent_3_ridge_3m.png`) |
| your tent (blue dome) | pitched in the story | same box, squashed while pitching | 1 | 4 | A | **DONE**: blue dome; pitching still grows it in 3 steps (see "still weak") |
| tent door / zipper | going to bed, the scare | none (closed triangles) | 0 | 4 | A | **DONE**: separate mesh, 9 states (zipped, slit, rolled aside), animated by the story |
| tent interior | inside your tent | groundsheet only (`before/tent_6_inside.png`) | 1 | 4 | A | **DONE**: inner tent, floor, mat, quilted bag, pack, hanging lantern, rolled jacket, bottle |
| hide-in-tent slit view | the tent scene | none | 0 | 4 | A | **DONE** (first version): your door is left open a slit; the zip opens from outside at the scare |
| lantern glow in a tent | friends at bedtime | none | 0 | 4 | A | **DONE**: they read by lantern for ~40 s, the fabric glows (`after/tent_5_lantern_night.png`) |
| wind sway, wet, dew/frost on fabric | all tents | none | 0 | 3 | A | **DONE** in the shaders (sway weight per vertex; wetness/frost uniforms) |
| sleeping bags, mats | tents | none | 0 | 3 | A | **DONE** (procedural, inside tents) |
| backpacks | tents | none | 0 | 3 | A | **DONE** (procedural, simple) |
| camp chairs / stool | site 4 | missing | 0 | 3 | B | **DONE**: `folding_wooden_stool` beside Tessa's tent (`after/a3_stool_hatchet.png`) |
| folding table | site 4 | Poly Haven `wooden_picnic_table` | 4 | 4 | - | ok |
| cooler | site 4 | Poly Haven `plastic_crate_01` stands in | 3 | 3 | C | ok |
| stove, kettle | site 4 | missing (the pot is Poly Haven `pot_enamel_01`) | 3 | 3 | C | ok for now |
| mugs | site 4 | missing | 0 | 2 | C | later |
| firewood pile, bundle, logs | cabin, site 4 | procedural logs (bark texture, sawn ends) | 3 | 3 | - | ok |
| log seats | site 4 | procedural logs | 3 | 3 | - | ok |
| axe / hatchet | woodpile | Poly Haven `wooden_axe` | 4 | 4 | B | **DONE**: `hatchet` lying by the kindling bundle (`after/a3_stool_hatchet.png`) |
| tarp, rope | - | missing | 0 | 2 | C | later |
| stakes, guy lines | tents | missing | 0 | 3 | A | **DONE** (part of tents.py) |
| hanging lantern (porch, Pryce) | cabin, Pryce | Poly Haven `Lantern_01` | 4 | 4 | - | ok |
| thermos | Pryce's gift | Poly Haven `modified_thermos` | 4 | 4 | - | ok |
| matches / lighter | lighting the fire | missing (only a sound) | 0 | 3 | B | **DONE** (on the table, `after/a2_table_kit.png`); no hand pose yet: still a sound when you light the fire |
| first-aid kit | - | missing | 0 | 2 | B | **DONE**: `medical_box` on the picnic table (`after/a2_table_kit.png`) |
| water bucket by the fire | - | missing | 0 | 3 | B | **DONE**: `wooden_bucket_01` by the pit (`after/a1_fire_ash_bucket.png`) |
| jerrycan, boots, LPG tank, trash can, crate | site 4, cabin, lot | Poly Haven models | 4 | 4 | - | ok |

## Fire
| name | where used | currently | now | need | prio | status |
|---|---|---|---|---|---|---|
| fire pit stones | site 4 | Poly Haven `stone_fire_pit` (procedural ring fallback) | 4 | 4 | - | ok |
| site 3 fire ring | site 3 | procedural stone ring | 3 | 3 | - | ok |
| flames, embers, sparks, smoke | fire | procedural particles (shader) | 4 | 4 | - | ok (`before/fire_talk_high.png`) |
| ash / burned ground round the pit | site 4 | missing | 0 | 3 | B | **DONE**: ash + charcoal decal r 2.5 m, ragged edge (prop kind 27, `after/a1_fire_ash_bucket.png`) |

## Nature
| name | where used | currently | now | need | prio | status |
|---|---|---|---|---|---|---|
| pines/firs (4 variants, LODs, dead) | everywhere | procedural (forest pass) + impostors | 4 | 4 | - | ok (forest pass, `docs/FOREST_PASS.md`) |
| saplings, ferns, grass cards | forest floor | procedural cards | 3 | 4 | B | **DONE**: 7 `fern_02` + 3 crossed `shrub_03` round the camp edge (`after/a4_camp_edge.png`); procedural cards elsewhere |
| birch | - | missing | 0 | 2 | C | later |
| rocks / boulders | scattered | procedural rock mesh | 3 | 4 | B | **DONE**: one `rock_moss_set_01` cluster with colliders (`after/a5_rocks_flash.png`); procedural rocks elsewhere |
| fallen logs, stumps | scattered | procedural logs; Poly Haven `tree_stump_01` | 3 | 4 | B | **DONE**: `dead_tree_trunk` by the path from the road, `tree_stump_02` at site 3 (`after/a6_fallen_log.png`, `a10_stump_site3.png`); the log reads dark at night |
| roots, moss | - | missing | 0 | 2 | C | later |
| pebbles, twigs near your feet | forest floor | procedural near-detail | 3 | 3 | - | ok |
| needle litter / leaves | ground | splat layers (Poly Haven textures) | 4 | 4 | - | ok |
| mushrooms | - | missing | 0 | 2 | C | later |
| creek | - | not built | - | - | C | later phase |

## Terrain and ground textures
| name | currently | now | need | prio | status |
|---|---|---|---|---|---|
| grass, needles, mud, rock, gravel, dirt | Poly Haven CC0 1K + normals (`assets/textures/ep3_*.jpg`), splat | 4 | 4 | - | ok |
| road strip / ruts | analytic in the terrain shader | 4 | 4 | - | ok |
| frost / wet | shader (uniforms), no texture | 3 | 3 | - | ok |
| sand / lake edge | gravel + mud layers | 3 | 4 | B | **DONE**: damp sand strip along gentle shores, darker at the waterline, none on steep rocky banks (kind 28, `after/a11_lake_shore.png`) |

## Water and sky
| name | currently | now | need | prio | status |
|---|---|---|---|---|---|
| lake | shader (reflection, procedural normals) | 4 | 4 | - | ok |
| night sky, moon, stars | procedural sky shader | 3 | 4 | B | **DONE**: real star photo on the sky (`ep3_stars`, `after/a7_night_sky.png`); procedural stars if it is missing |
| dusk gradient, fog, mist | shader + particles | 4 | 4 | - | ok |

## Buildings and landmarks
| name | where used | currently | now | need | prio | status |
|---|---|---|---|---|---|---|
| host cabin exterior | cabin | procedural boxes, Ep1 siding + shingle textures (`before/cabin_porch_high.png`) | 3 | 4 | B | **DONE** (walls): `wood_trunk_wall` board siding (`after/a8_cabin.png`); roof keeps the Ep1 `shingle` (= `roof_slates_02`, already in) |
| cabin interior | - | not built (door closed) | - | - | C | later phase |
| outhouse | road | one box + door | 2 | 3 | B | **weak**: not done this pass (still one box + door) |
| gate, sign, register stand | road | procedural boxes | 3 | 3 | B | the sign has noise "letters"; a real painted sign board texture would help |
| woodpile lean-to | cabin | procedural | 3 | 3 | - | ok |
| the car | lot | PSX red sedan (Ep1) | 3 | 3 | - | ok |
| ranger cabin, shower block, boathouse, fire tower, generator shed, dock, bridge, burned car | - | not built | - | - | C | later phases |

## Characters (character pipeline, brief section 12)
| name | currently | now | need | status |
|---|---|---|---|---|
| Omar | **Renderpeople "rp_nathan_animated_003" + 12 Mixamo clips** (converted, `docs/characters/omar/`) | 4 | 4 | **DONE** (licence: you confirm) |
| Tessa | UAL mannequin (`before/site_dusk_high.png`) | 1 | 4 | **DONE**: Renderpeople Sophia + Mixamo clips, retargeted (`docs/characters/tessa/`) |
| Pryce | UAL mannequin + Poly Haven lantern (`before/pryce_visit_high.png`) | 1 | 4 | **DONE**: Renderpeople Eric + Mixamo clips (`docs/characters/pryce/`) |

## Handheld (first person)
| name | currently | now | need | prio | status |
|---|---|---|---|---|---|
| flashlight | light only, no model | 1 | 3 | B | **DONE**: `small_plastic_torch` in your right hand while the light is on, follows the beam (`after/a9_torch_in_hand.png`) |
| lighter / matches | none | 0 | 3 | B | **DONE** as a table prop; not held in the hand |
| firewood in arms | HUD text "carrying firewood" | 1 | 3 | B | reuse the log mesh as a viewmodel |
| phone, map, compass, radio, flare, paddle | not in the slice | - | - | C | later phases |

## UI / fonts
| name | currently | now | need | prio | status |
|---|---|---|---|---|---|
| font | 8x10 bitmap font with lowercase (`game/font.py`) | 3 | 4 | C | a TTF loader does not exist; an OFL font would need one |
| icons, map art | none | - | - | C | later |

## Audio
| name | currently | now | need | prio | status |
|---|---|---|---|---|---|
| ambience: camp, dusk, fire, lake lapping | Freesound CC0 files | 4 | 4 | - | ok |
| owl, twig snap, knock, creak, lantern creak | Freesound CC0 | 4 | 4 | - | ok |
| footsteps: leaves, gravel, dirt, wood | Freesound CC0, 3 variants each | 4 | 4 | - | ok |
| zipper, tent rustle, match strike, fire ignite, wood drop, paper, pen | Freesound CC0 | 4 | 4 | - | ok |
| stinger_low | Freesound CC0 | 4 | 4 | - | ok |
| jumpscare, notice_tick | procedural (designed in code) | 3 | 3 | - | ok |
| tent fabric flapping in wind (loop, for inside the tent) | missing | 0 | 4 | A | **DONE**: `tent_flap` inside, `tent_flap_light` near the tents |
| night insects (loop) | missing | 0 | 3 | B | **DONE**: `insects_night` loop |
| gas lantern hiss (Pryce's lantern) | missing | 0 | 3 | B | **DONE**: `lantern_hiss` near Pryce's lantern |
| fabric / sleeping-bag rustle | `tent_rustle` | 3 | 4 | B | **DONE**: `bag_rustle` when you turn in the bag |
| rain, thunder, wind | files exist (Ep1/2), unused in Ep3 | - | - | C | later (weather) |
| music bed / drone | procedural drone | 3 | 3 | C | later |

## Still weak after this pass (honest list)
- ~~Pryce and Tessa are mannequins.~~ Done 2026-12-08: both are real scanned models now.
- **Pitching your tent** still grows the finished tent in three vertical steps instead of showing poles and fabric going up.
- **The cabin** is clean boxes with tileable textures: believable at a distance, plain up close.
- **Handheld objects** are missing (flashlight, lighter): the flashlight is only a light.
- **Tent fabric** has no real cloth texture (the seams, ripstop grid, wrinkles and dirt are shader patterns). It reads well at 1-5 m; a fabric photo texture would add more at 1 m.
