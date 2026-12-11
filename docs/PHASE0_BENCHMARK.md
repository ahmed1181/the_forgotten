# Phase 0 - Technology benchmark (THE LAST CAMPFIRE)

Measured 2026-12-08 on the target PC: Intel UHD Graphics 630, OpenGL 3.3 (driver 27.20.100.8729),
Python 3.14, PyOpenGL 3.1.10, NumPy 2.5. Laptop on mains power. Vsync off, window 1280x720,
900 frames per run along a fixed 12-point camera path (camp -> dense forest -> lake shore -> back),
GL error checking off. Raw data: `docs/phase0/bench_results.jsonl`. Re-run everything with
`py tools/bench/run_all.py` (about 10 minutes).

## The test scene (`tools/bench/`)

Everything the brief asked for, built in the new renderer path (Episodes 1 and 2 are untouched):

| Feature | How it is built |
|---|---|
| Terrain | 600 x 600 m height field (2 m cells, 180k triangles) + 3.2 km low-detail ring, 5 blended ground layers, road, shore, frost |
| 2,000 trees | instanced pines (3 levels of detail: 656 tris, 112 tris, baked impostor card) + 6% dead trees + 3,000 distant silhouettes; ferns and reeds |
| Fog | height fog with moon and fire glow scattered in it, flashlight beam visible in the fog |
| One shadowed light | the moon: 1024-4096 shadow map with soft edges (scales by tier) |
| Water | lake with ripples, real reflection of trees, sky and fire (High/Ultra), fresnel, shore foam |
| Particles | all on the GPU: flames, embers, smoke, rain, lake mist |
| Extras | campfire light, flashlight with lens pattern, skinned character, SSAO, bloom, god rays, tonemap, colour grade, film grain, FXAA, retro mode |

Screenshots (High): `docs/phase0/shots/` - `contact_sheet_high.png` shows all five.

## Results (1280x720 window)

| Tier | Renders at | Avg FPS | 1% low FPS | GPU ms | Target | |
|---|---|---|---|---|---|---|
| **Low** | 768x432, no shadows | **164** | 108 | 4.1 | 60 | PASS (2.7x) |
| **Medium** | 960x540, shadows 1024, SSAO, bloom, god rays | **111** | 68 | 8.2 | 40 | PASS (2.8x) |
| High | 1280x720, shadows 2048, reflections | 59 | 44 | 16.7 | - | |
| Ultra | 1280x720, shadows 4096, sharper reflections | 46 | 35 | 22.0 | - | |
| Low at 1080p | 1152x636 | 87 | 69 | 6.5 | 60 | PASS |
| Medium at 1080p | 1440x795 | 59 | 45 | 16.6 | 40 | PASS |

"1% low" is the frame rate of the slowest 1% of frames - what you feel as a stutter.
Low and Medium draw the 3D scene at a lower resolution and sharpen it up to the window size
(like "render scale" in big games); the menu text and HUD will stay at full resolution.

Every run also passes a built-in self-test (see "A driver bug" below): `vs_selftest 24/24`.

## Experiments: where does the time go?

All at Medium, 720p, unless noted.

| Change | Avg FPS | CPU ms | GPU ms | What it shows |
|---|---|---|---|---|
| Medium (baseline) | 111 | 8.5 | 8.2 | |
| Render scale 0.5 (640x360) | 139 | 7.0 | 5.3 | fewer pixels = big win -> **fill rate** matters |
| Render scale 1.0 (1280x720) | 80 | 9.6 | 12.5 | |
| All post effects off | 133 | 7.2 | 6.4 | SSAO + bloom + rays + FXAA cost ~1.9 ms |
| 8,000 trees instead of 2,000 | 103 | 9.4 | 8.9 | instancing scales: 4x trees = -7% FPS |
| Rain on | 117 | 8.0 | 8.0 | GPU particles are almost free |
| **One draw call per tree** (old engine style, 553 draws) | 89 | 10.8 | 8.4 | **+2.7 ms of Python** for ~520 extra draw calls |
| High, retro look (427x240) | 137 | 7.1 | 4.7 | the retro look is the cheapest option |

GPU time per pass, Medium: opaque scene 4.6 ms, SSAO 0.5, fog/sky 0.5, shadow 0.5, god rays 0.4,
bloom 0.4, composite 0.5, FXAA+upscale 0.5, water 0.3, particles 0.1. At High the lake reflection
adds 2.1 ms (4.0 at Ultra).

CPU micro-benchmark (`py tools/bench/microbench.py`, no GPU) - the same work in plain Python vs NumPy:

| Work per frame | Python loop | NumPy | |
|---|---|---|---|
| Frustum-cull 2,000 trees | 12.9 ms | 0.19 ms | 68x faster |
| Hunter checks 2,000 footprints | 2.8 ms | 0.03 ms | 100x faster |
| 500 terrain height lookups | 20.9 ms (one call each) | 0.02 ms (5,000 in 0.2 ms) | |

A 60 FPS frame is 16.7 ms, so one careless Python loop over every tree eats most of it.

## The bottlenecks, honestly

1. **Fill rate (GPU pixels) is the main limit.** The UHD 630 shares memory with the CPU and has
   little bandwidth. Halving the pixel count nearly halves GPU time; most of the frame is spent
   shading the ground and trees. This would be exactly the same in Godot or Unity: a different
   engine does not make this GPU faster. The tools against it are the ones already in the bench:
   render scale, cheap distant LODs, tiered effects.
2. **Python per-call overhead (CPU) is the second limit.** Every OpenGL call from Python costs a
   few microseconds (about 5 us per draw in the per-tree test). With instancing the whole forest is
   about 33 draw calls and ~4.5-6 ms of CPU. The rule: never draw or loop per object in Python;
   batch everything into NumPy arrays and instanced draws. Note: part of the measured "CPU" time is
   the driver waiting for the GPU (it grows with resolution while the draw count stays the same),
   so the real Python floor is about 4.5 ms per frame.
3. **Draw calls are not a problem any more** - as long as rule 2 is kept. 8,000 trees cost 7%.
4. **Game logic budget.** The bench has no AI, audio or physics. Episode 1's game logic takes
   ~1.5 ms; with ~4.5-6 ms of rendering CPU, Medium still has a large margin for the hunter AI,
   companions, audio and the canoe - if they are written with NumPy, not per-object Python loops.

## What this stack can do, and what it cannot

Can do (measured above):
- A dense night forest with fog, moon shadows, a reflective lake, fire and particles at 100+ FPS
  on Medium and 160 on Low, on this laptop.
- Several animated characters (skinning runs on the GPU).
- Every brief effect scaled by tier.

Cannot do, or would have to be hand-written (no engine does it for us):
- **Physics**: there is no physics engine. The canoe, falling trees, thrown objects and ragdolls
  must be simple custom maths (fine for a canoe and simple throws; no real ragdolls).
- **Animation tools**: blending between clips, foot IK and head look-at must be written by us
  (the loader is there). Godot has these built in.
- **No level editor**: places, props and paths are data in Python files plus screenshot tools.
- **Big-engine lighting** (global illumination, ray tracing, real volumetric clouds) - but the
  UHD 630 is too weak for those in any engine.
- **Audio**: pygame-ce mixes sounds well, but proper 3D sound (HRTF), reverb zones and occlusion
  would be our own simple versions.
- **Shipping**: players need Python installed (or a packaging step that makes an .exe).

## A driver bug found and fixed during the benchmark

On this Intel driver, after a certain sequence of draws into the lake-reflection image (heavy
geometry, then the skinned character), the **vertex shaders** of other programs read all zeros
from the shared uniform buffer - no GL error, the water and fire simply vanished. It took twelve
experiments to corner. Fix: vertex shaders never read uniform buffers (they get the same values as
plain uniforms; fragment shaders are unaffected). Because a silent bug like this can come back,
every benchmark run now ends with a **self-test at 24 points** of the path that checks a vertex
shader can read the frame data, and reports `valid: false` if not. Logged as BUG-001 in `BUGS.md`.

## The decision: (a) keep the stack, or (b) port to Godot 4

**(a) Keep Python + OpenGL, with NumPy and GPU instancing for heavy work** (what the bench already
does).
- + Measured: targets met with a large margin (Low 164 / Medium 111 vs 60 / 40).
- + One game: Episode 3 lives in the same menu, saves, settings, phone, dialogue and tests
  as Episodes 1 and 2. All tools and 300 tests keep working.
- + The course: the game is "Python + OpenGL"; a Godot port would change what the project is.
- - We write physics, animation blending, IK and audio effects ourselves (simpler versions).
- - No visual editor; more work per scene.

**(b) Port Episode 3 to Godot 4** (keeping all designs, text and data).
- + Editor, physics, animation trees, navigation, 3D audio and particles built in.
- - Same GPU, so the same frame-rate limits. On a low-end GPU like this one you would use Godot's
  lighter "Compatibility" renderer, which has fewer effects than its full renderer.
- - Episode 3 becomes a separate program: no shared menu, saves or settings with Episodes 1-2,
  unless we build a launcher.
- - You would have to install Godot, learn its editor and GDScript, and none of the Python tests or
  tools carry over. Weeks of porting before any new content.
- - You would need to check with your instructor that a Godot part is allowed in the course.

**Recommendation: (a) keep the stack.** The numbers say this laptop's GPU is the real limit, and
a port would not change that. The stack reaches the targets with room to spare, and keeping it
protects Episodes 1-2, the shared menu/saves, the tests, and the course requirement. The cost is
honest extra work on physics and animation, which the brief's needs (canoe, a few characters,
no ragdolls) keep manageable.

## How to reproduce

```
py tools/bench/bench.py --tier medium                    one run, JSON result on screen
py tools/bench/bench.py --tier high --shots DIR          also save screenshots along the path
py tools/bench/bench.py --tier high --look retro --portrait DIR   art-direction portraits
py tools/bench/run_all.py                                the whole table above (~10 min)
py tools/bench/microbench.py                             the Python vs NumPy table
```
Options: `--res 1920x1080`, `--trees 8000`, `--naive`, `--rain`, `--no-flash`,
`--override '{"scale": 0.5}'`, `--json FILE`. Set `BENCH_GL_DEBUG=1` for GL error checks
(halves the speed - never measure with it on).
