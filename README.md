# World Turtle (three.js)

The complete source for a 50-second, 1080p60 looping single-shot flight across a world carried on a giant turtle's back — jungle, gorge waterfall, sandstone desert arch, autumn forest, snow peaks and aurora, an erupting volcano, and a turquoise lagoon — over the rim into space, past her eye, and into a black hole before a new dawn loops back into frame 0, rendered in real time with three.js (WebGL2).

**It is not generated video.** There is no video model, image model, footage, or texture pack here. Every frame is drawn by a GPU from the code in `web/`: the terrain is hydraulically eroded on a domed shell, 220,000+ plants and rocks are instanced across six biomes, the turtle's head and neck are marched from a signed distance field, the clouds and haze are ray-marched over the shell, and the black hole is ray-traced per pixel. The page is a pure function from frame number to picture, so you can open any moment, scrub it, and inspect every shader and number that drew it.

This repo is the picture only. It renders a silent video.

## Watch it live

```
pip install -r requirements.txt
python -I tools/gen_noise.py       # noise volumes -> assets/n2.bin, n3.bin
python -I tools/terrain.py         # eroded 6-biome heightfield, masks & baked lighting -> assets/terrain_*.bin
python -I tools/timeline.py        # the clock: flight path, camera, events -> web/beats.json
python -I tools/scatter.py         # 220k+ trees, plants and rocks -> assets/scatter.bin/.json
python -I tools/turtle_mesh.py     # sculpted head & neck SDF mesh -> assets/turtle.bin/.json
python -I tools/serve.py 8000
```

Open `http://127.0.0.1:8000/?play=1` in Chrome or Edge to play it in real time. Other parameters:

| Parameter | Effect |
|---|---|
| `?t=30.1` | hold one moment (seconds), drawn with the full-quality accumulation |
| `?play=1&from=26` | play from 26 s |
| `?w=1280` | render width in pixels (height follows at 16:9) |
| `?spp=8` | sub-frames per frame for motion blur and anti-aliasing (default 4) |

A recent GPU with WebGL2 is needed. Reversed depth (`2 m` to `220 km`) is used so close foliage and distant space geometry sit in the same pass.

## Render the film

```
python -I tools/stills.py 0,6.2,9.35,20.7,30.1,37 --w 1920 --spp 4 --sheet look.jpg   # chosen frames -> work/look/
python -I tools/render.py work/final --w 1920 --spp 4 --workers 2 --crf 12            # all 3,000 frames -> work/final/video.mp4
python -I tools/flashscan.py work/final/video.mp4                                     # photosensitivity check
```

`render.py` drives headless Chrome or Edge through Playwright, one browser per worker, piping raw frames into ffmpeg (which must be on your PATH). It works in 2-second chunks and skips chunks that are already finished, so an interrupted render resumes cleanly.

Browser choices, if the defaults don't suit your machine:

- `FILM_BROWSER=chrome` (or `msedge`, `chromium`): which browser to start. By default it tries Edge, then Chrome, then Playwright's own Chromium (`playwright install chromium`).
- `FILM_ANGLE=default`: the tools ask for the Vulkan ANGLE backend by default. Use `d3d11`, `metal`, `gl`, or `default` if Vulkan is not available.

## Shot list

| Time | Beat |
|---|---|
| 0.0 – 6.2 s | Lush jungle canopy, river, gorge waterfall; the turtle's head and black hole ahead |
| 6.2 – 11.6 s | Desert plateau, dunes, flight through a sandstone arch |
| 11.6 – 15.2 s | Autumn forest valley and river |
| 15.2 – 19.9 s | Snow peaks, aurora, punch through clouds over the pass |
| 19.9 – 23.4 s | Erupting volcano, lava rivers, ash and embers |
| 23.4 – 26.5 s | Turquoise lagoon and karst stacks, over the rim with waterfalls pouring into space |
| 26.5 – 31.5 s | Sweep past the giant eye as it blinks |
| 31.5 – 36.0 s | Pull back to reveal the whole turtle swimming through space |
| 36.0 – 46.25 s | The black hole takes hold, debris peels away, spaghettification and fall |
| 46.25 – 47.75 s | Event horizon blackout |
| 47.75 – 50.0 s | New dawn flash running directly into frame 0 |

## How it works

| File | What it does |
|---|---|
| `tools/worlddef.py` | Shared world geometry (`3.0 × 4.2 km` shell half-axes, `950 m` dome), biome boundaries, river curves, and landmarks. |
| `tools/gen_noise.py` | Tiling 2D (`1024²`) and 3D (`128³`) Perlin/Worley noise volumes for clouds, terrain, and materials. |
| `tools/terrain.py` | Generates the 6-biome relief over the dome, runs 1.5M-droplet hydraulic erosion, carves rivers/crater/lava/rim spillways, and bakes sun shadow and AO. |
| `tools/timeline.py` | The only clock. Solves the flight curve, ground clearance, camera aim/roll/FOV, black hole approach, and event scalars into `web/beats.json`. |
| `tools/scatter.py` | Places 220k+ biome-specific trees, palms, ferns, cacti, shrubs, boulders, and snags while keeping the flight corridor clear. |
| `tools/turtle_mesh.py` | Marches a high-resolution signed distance field for the turtle's sculpted head, beak, eye sockets, and creased neck into `assets/turtle.bin`. |
| `tools/noise.py`, `tools/project.py` | Numba gradient/ridged noise helpers and a CLI helper to project world coordinates into screen space. |
| `web/main.js` | Builds the scene, cascaded shadow maps, and shutter-accumulated multi-sample render loop as a pure function of frame number. |
| `web/terrain.js` | Instanced terrain grid over the shell dome with procedural multi-biome shading, rivers, sea, and flowing lava. |
| `web/veg.js` | Three-LOD instanced vegetation and rock system with procedurally painted foliage sheets. |
| `web/turtle.js` | Head/neck mesh, horn shell rim, plastron belly, animated flippers, and reflective blinking eye. |
| `web/water.js` | Layered jungle and space-rim waterfalls plus the procedural sandstone desert arch. |
| `web/sky.js` | Deep-space nebula, starfield, and per-pixel geodesic black hole with accretion disk. |
| `web/air.js` | Volumetric haze, valley mist, clouds, and volcanic smoke composited with the solid scene. |
| `web/fx.js` | Birds, snow, autumn leaves, blowing sand, spray, embers, aurora curtains, and tidal debris torn from the shell. |
| `web/post.js` | Bloom, anamorphic streaks, gravitational smear, chromatic aberration, color grade, grain, and the dawn loop flash. |
| `web/clock.js`, `web/common.js`, `web/lib.js` | Clock interpolation, shared GLSL lighting/spaghettification/shadow helpers, and render-target utilities. |
| `web/vendor/` | [three.js](https://threejs.org) r180 (MIT). |

## Seamless loop

Film time `>= 47.75 s` evaluates world time `t - 50`, so the closing dawn is the continuous lead-in to frame 0 without a cut.

## License

MIT, see `LICENSE`.
