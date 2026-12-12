# Brickell survey, escalators and diffuse GI

[Same arcade path in VICE, before on the left and after on the right](diffuse-gi-before-left-after-right.mp4). Each side is an unscaled 1280 × 720 native capture. The engine-only comparison uses identical art, sky, exposure, 48 warmup frames and 48 camera samples over 1.175 m. The player eye height is 1.6 m. Bloom and vignette are disabled. There is no screenshot smoothing, grading or upscaling.

The old diffuse GI resolver rounded reprojection to a single history texel and repeatedly removed a fraction of each pixel's history during continuous movement. The updated resolver weights four subpixel taps, tests previous depth against the reprojected surface depth in metres, and rejects unsupported footprints. Motion limits the history budget. In steady views, the maximum accumulation rises from 40 to 64 effective samples. Direct illumination, materials, sky and exposure were held constant. The underlying GI still reconstructs one stochastic ray per pixel per frame. Remaining rail/foliage aliasing, material noise and specular instability are visible in the captures.

| Still-camera native patch | Before temporal luma SD | After temporal luma SD | Change in mean luma |
| --- | ---: | ---: | ---: |
| Shaded concrete column | 1.342 | 0.533 | −2.04% |
| Concrete soffit | 1.391 | 0.998 | +0.48% |
| Sunlit paving | 0.334 | 0.174 | −0.11% |
| Distant glazing | 1.279 | 0.943 | +0.32% |

Luma values use 8-bit display levels across twelve frames after warmup. Still-camera samples support the grain comparison. Fixed screen patches during movement include edges moving across the sampled rectangle. The synchronized clips show motion visually. [Baseline statistics](gi-before-metrics.json), [updated statistics](gi-after-metrics.json), [baseline frame timings](gi-motion-baseline.csv) and [updated frame timings](gi-motion-reprojected.csv).

[Native escalator replay, ascending on the left and descending on the right](escalator-replay-up-left-down-right.mp4). Each side is unscaled 1280 × 720. The video plays at twice the simulated speed. In each run a first-person key press boards the bank and releases at tick 57 of a 120 Hz simulation. The rider travels between approximately 1.61 m and 5.86 m camera elevations at 0.50 m/s along the incline. The travel video precedes the outside bare-earth mesh. The final cooked build passed the same replay, including the landing and speed checks. [Final replay telemetry](escalator-replay.json), [ascent recording positions](ride-up-frames.csv) and [descent recording positions](ride-down-frames.csv).

The [survey overview](district-native.jpg) shows data-backed building silhouettes and roads placed from county geometry and 2021 classified LiDAR. A separate playable [arcade view](arcade-native.jpg) shows the new banks from the normal approach. [Blender Cycles](escalators-cycles.jpg) and [VICE](escalators-native.jpg) use the same model and authored camera, with each renderer's own shading and tone mapping. The Blender comparison exposes remaining differences in glass and metallic reflection response. The geographic context is a massing model. Façade materials, road widths, ground segmentation and exact escalator installation details remain approximations. The source register records which material and architectural details the public references support. [Source register](../../sources.json).

[Interchange report](interchange-audit.json) records staged mesh and material parity. [Arcade traversal](arcade-traversal.json) covers bridge and café access plus clearing the in-game storm. The video and frame timings are visual and diagnostic evidence, with concurrent render jobs during some timings.

The final native arrival took 114.3 ms median and 129.1 ms p95 per frame on an Apple M2 Pro at 1280 × 720. This remains below a playable frame-rate target on that machine. The final native bridge, café and weather routes passed.
