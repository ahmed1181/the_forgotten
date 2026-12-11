# Forest pass (Episode 3) - diagnosis, plan, results

Brief: `FOREST_GRAPHICS_PROMPT.md`. Backup: `Desktop\backup_before_forest_pass`.
Fixed views: `py tools/campfire_shot.py views OUT` (8 views x dusk/night x medium/high).
Before: `docs/forest_pass/before/`, sheet `docs/forest_pass/before_high.png`.

## 1. Diagnosis (before)

| # | Problem | Cause in code |
|---|---------|---------------|
| 1 | "Inside the forest" looks like an open meadow | `scatter_trees`: 2000 trees on 600 x 600 m = one per 180 m2 (13 m apart). Real dense spruce forest is 3-5 m apart. |
| 2 | Trees read as plastic cones | `pine_mesh`: 9 solid star-skirt cones, one flat green, no gaps, no needles, no silhouette breakup. Every tree is the same shape, only scaled. |
| 3 | The far forest is a wall of identical paper cut-outs | One impostor image per kind, baked without alpha detail from the cone mesh. |
| 4 | The ground is the same grey-lilac everywhere | `frost` (0.2 by default) mixes 75% of a pale grey into every flat surface, and the meadow grass texture is a dark, flat photo. |
| 5 | The "rock" ground layer is plaster | layer 3 = `worn_cracked_plaster`. |
| 6 | No road you can read | road blend = flat brown gravel with no ruts, no grass strip, no edges. |
| 7 | Nothing grows on the ground except sparse ferns | `scatter_ground` puts ferns only 1.2-9 m round trees; no grass, debris, saplings. |
| 8 | Footstep surface is a guess | `surface_weights` re-implements the shader's noise with `fbm` stand-ins: they do not match the texture noise. |
| 9 | Hard pop at LOD distances | `split_lods` hard-cuts lod0 -> lod1 -> impostor; ferns vanish at `fern_dist`. |

Not a problem: frame time. High 57 / Medium 100 FPS leaves room for ~1.4x / 1.6x more GPU work.
Poly Haven trees were checked and rejected: fir_tree_01 = 7.8 M triangles (467 MB .bin), pine_tree_01 = 17 M
triangles (927 MB). Unusable for a scene of thousands of instances on a UHD 630.

## 2. Plan (in order)

1. Density: ~4x the trees from a density field (dense stands, natural glades, forest edges), real age mix
   (saplings, young, mature, old, dead). Collision/sight stay vectorised.
2. Procedural conifers: 4 live variants + dead; trunk + branch whorls of alpha-tested needle cards + a dark
   inner core; foliage normals from the crown shape; translucency; per-tree hue; wind.
3. LOD: lod0 cards, lod1 fewer/larger cards, impostors baked per variant with alpha; dithered cross-fades.
4. Ground: real CC0 materials, a splat map baked at load from rules, `surface_at` reads the same splat.
5. Ground cover: grass tufts, ferns, saplings, debris; kept off road/paths/pads/spots; fade instead of pop.
6. Light/fog: remove the frost wash, keep dusk/night separation.

## 3. Results

Side by side: `docs/forest_pass/before_after_high.png` (8 views, dusk, High). All views at every tier:
`docs/forest_pass/after/<view>_<dusk|night>_<tier>.png`; retro: `docs/forest_pass/after_retro/`.

| # | Problem | Now |
|---|---|---|
| 1 | Sparse park | ~11 700 live conifers + ~700 dead from a density field (stands, glades, edges); age mix sapling / young / mature / old / dead. |
| 2 | Cone trees | 4 procedural conifer variants (young spruce, spruce, fir, old pine): trunk + root flare, dark inner core, whorls of crossed alpha needle-spray cards (3 sub-sprays per branch near you), hue per tree, translucency from moon and fire, wind. |
| 3 | Identical impostors | 5 impostor layers (4 variants + dead) baked from the real LOD0 meshes at load. |
| 4 | Grey frost wash | frost x0.3 and none under the canopy; ground gains tuned per layer. |
| 5 | Plaster "rock" | 6 Poly Haven CC0 layers (grass, needles, mud, mossy rock, gravel, dirt), 1K, height-blended. |
| 6 | Unreadable road | gravel road with a patchy grass crown strip and two wheel ruts; verge pebbles. |
| 7 | Bare ground | 60 000 ground cards (tufts, dry tufts, ferns, dark ferns, bracken, bushes, reeds) + 14 000 flat debris cards + 1 800 fallen branches + 2 100 pebbles, placed by the splat rules. |
| 8 | Footsteps a guess | one splat map (1 m cells) feeds both the shader (two RGBA8 textures) and `surface_at`; the road detail uses the same noise texture on the CPU. Tested at 30 points (`tests/test_forest.py`). |
| 9 | LOD pop | dithered cross-fade bands at both LOD distances and for impostors; ground cards shrink out instead of vanishing. |

### Frame rate (UHD 630, 1280x720, `py tools/campfire_shot.py fps`, 400-frame walk)

| Tier | Budget | Before pass | After | Render scale |
|---|---|---|---|---|
| Low | >= 120 | 196 | **127** | 0.52 |
| Medium | >= 60 | 102 | **64** | 0.64 |
| Medium + retro | - | - | 119 | - |
| High | >= 40 | 57 | **41** | 0.76 |
| Ultra | >= 30 | 45 | **32** | 0.80 |

Canary 20/20. World build 2.3-2.5 s (budget 3 s). Python `update()` 0.31 ms (budget 1 ms).

How the budget was met (the first full forest ran Low 78 / Medium 39 / High 21 / Ultra 18):
- **Depth pre-pass for the vegetation** (trees, cards, impostors, debris): a cheap alpha/dither-only pass writes
  depth, then the shading pass shades each visible pixel about once. The ground is left out of the pre-pass
  (180k triangles, no cut-outs) and drawn once between them. Intel gives two programs slightly different depth,
  so the shading pass uses LEQUAL against a pre-pass pushed back one depth unit (EQUAL left black dots).
- Impostors drawn with back-face culling (the mesh holds both windings: they were shaded twice).
- Terrain shader: blends only the two strongest layers (6 texture reads, not up to 24), and no array indexed by a
  run-time value (Intel spills those to slow memory: that alone cost Low 50 FPS).
- Pebbles and fallen branches drawn only near you (they were 4 300 instances drawn everywhere, in the prop pass).
- Shadow map draws trees within 1.15x the shadow range (was 1.45x).
- CPU: tree bounding spheres precomputed, distance test before the frustum test, variant column precomputed.
- Tiers: lower render scales (the forest is fill-rate bound), High LOD (30, 80) m, Ultra LOD (40, 110) m and
  shadow range 70 m, fewer SSAO samples.

### Honest limits

- The budgets are met with lower internal render scales than Phase 1 used, so High and Ultra are a little
  softer than before the pass. On a stronger GPU the scales can go back up (one number per tier in
  `render.TIERS`).
- Close up, needle cards are still cards: from below or right next to a trunk you can see flat sprays.
- Medium/High/Ultra are only ~4-7% over budget: a busier scene (more characters, Phase 2 effects) will need
  some of that margin back.
- Impostors are single-angle cards (no octahedral views): far trees look the same from every side.
- The lake reflection skips the ground cover and the near-tree detail (cheap reflection).

