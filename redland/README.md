# Redland

The playable 200 × 200 m map starts at the nursery. The service road leads to the concrete canal bridge and pump house. Across the bridge, the gravel road reaches the farm shelters, houses and windbreaks. The canal terrain and architecture come from the editable canal study. Both sides use the nursery's metre coordinates, player and World clock.

Use **WASD** and the mouse. Press **1** for clear weather or **2** for rain. The storm changes direct sunlight, the sky, the service road surface, the water, and spatial audio within the same World. The loading awning and warehouse ceiling shelter the player from rain. Sun direction advances with World time. The HDR conditions and wet materials switch at the midpoint of a three-second transition.

## Build the playable world

Use the VICE checkout at `vice.lock.json` and its Release CLI. Install Pillow from `redland/requirements.txt` in the Python that runs Hialeah. Install the same Pillow version for Blender 4.5.2's bundled Python into a separate directory. The cooker checks downloads against `redland/sources.json` and `redland/art_review/sources.json`. Give `--source-dir` an external cache. Its `nursery` and `canal` subdirectories can be reused across builds.

```sh
python -m redland.prepare_world --blender /path/to/Blender \
  --blender-python /path/to/blender-pillow --engine-source /path/to/VICE \
  --source-dir /path/to/source-cache
/path/to/vice project build redland/redland.viceproj > redland-build.json
/path/to/vice project run redland/redland.viceproj
```

The generated production inputs live in `redland/world-assets`. The standalone canal and Phase 0 maps remain diagnostic scenes. See the [canal sources and credits](art_review/README.md#sources) and the nursery sources below. Cypress Tree by David W CG uses CC BY 4.0. The runtime derivative crops and adapts the original geometry and materials for the canal. [Original asset](https://opengameart.org/content/cypress-tree), [license](https://creativecommons.org/licenses/by/4.0/).

## Native traversal validation

Run the VICE reference capture against the staged manifest, content and game module paths returned by `project build`. The input tape drives the standard first-person controller and physics at 120 Hz, including the in-game rain and clear keys. Ten 1280 × 720 rendered frames per simulated second are enough to inspect continuity through the crossing.

```sh
python redland/validation/walk_route.py redland-walk.input
mkdir redland-walk
/path/to/vice_render_reference /path/to/staged/vice.runtime.viceproj \
  /path/to/staged/content redland-walk 1280 720 24 490 0 1 0 \
  --gameplay redland-walk.input 12
```

Read `frames.csv` for camera coordinates, World ticks, CPU times, completed Metal GPU time, geometry and texture residency, acceleration-structure memory and process RSS. The capture disables bloom and vignette for consistency with reference runs.

## Legacy fixed-condition nursery fixtures

A fictional South Miami-Dade nursery and packing yard developed at first-person scale. The arrival follows a damp service lane past the plant display, shade house, and open loading bay. WASD moves the character and mouse motion changes the view. The camera starts at 1.6 m and reads the camera's saved heading and pitch at startup. Follow the service lane north to the vehicular crossing. Across the canal, the gravel track west leads to a second foot crossing and back to the nursery side. The irrigated field, intake headwall, banks, crossings, and service roads sit inside the expanded 90 × 124 m gameplay bounds.

### Cook the fixed conditions

Use the VICE revision in `vice.lock.json` with DXC and, on macOS, Metal Shader Converter. Create a Python environment with `redland/requirements.txt`, then run these commands from the Hialeah repository root.

```sh
python -m redland.build_nursery --engine-source /path/to/pinned/VICE
/path/to/vice project build redland/nursery.viceproj > nursery-build.json
python -m redland.check_nursery --vice /path/to/vice --build nursery-build.json
/path/to/vice project run /absolute/path/to/ProjectHialeah/redland/nursery.viceproj
```

Cook the rain version with the same source cache. Use its manifest to launch it separately from the daytime build.

```sh
python -m redland.build_nursery --engine-source /path/to/pinned/VICE --weather rain
/path/to/vice project build redland/rain.viceproj > rain-build.json
python -m redland.check_nursery --vice /path/to/vice --build rain-build.json --weather rain
/path/to/vice project run /absolute/path/to/ProjectHialeah/redland/rain.viceproj
```

The first preparation downloads the checksum-pinned sources in `sources.json`. Use `--source-dir` to reuse an existing download cache. The generator writes VICE mesh, World, material, and texture source files to the ignored `redland/assets` and `redland/rain-assets` directories. The engine cooks the authored PBR maps and HDR source. Compact nursery geometry is authored for dense rendering. Palm and potted plant sources remain editable in their original formats.

## Asset provenance

| Asset | Author and source | License |
| --- | --- | --- |
| Gray Rocks | Dimitrios Savva, [Poly Haven](https://polyhaven.com/a/gray_rocks) | CC0 |
| Asphalt 02 | Rob Tuytel, [Poly Haven](https://polyhaven.com/a/asphalt_02) | CC0 |
| Concrete Wall 001 | Dimitrios Savva and Rico Cilliers, [Poly Haven](https://polyhaven.com/a/concrete_wall_001) | CC0 |
| Concrete Wall 005 | Dario Barresi and Dimitrios Savva, [Poly Haven](https://polyhaven.com/a/concrete_wall_005) | CC0 |
| Concrete Floor Worn 001 | Dimitrios Savva and Rico Cilliers, [Poly Haven](https://polyhaven.com/a/concrete_floor_worn_001) | CC0 |
| Grass Ground | Charlotte Baglioni, [Poly Haven](https://polyhaven.com/a/grass_ground) | CC0 |
| Leaf Scattered Gravel | Dimitrios Savva, [Poly Haven](https://polyhaven.com/a/leaf_scattered_gravel) | CC0 |
| Factory Wall | Rob Tuytel, [Poly Haven](https://polyhaven.com/a/factory_wall) | CC0 |
| Painted Metal Shutter | Charlotte Baglioni, Dario Barresi and Rico Cilliers, [Poly Haven](https://polyhaven.com/a/painted_metal_shutter) | CC0 |
| Weathered Planks | Dimitrios Savva and Dario Barresi, [Poly Haven](https://polyhaven.com/a/weathered_planks) | CC0 |
| Palm Tree Bark | Dimitrios Savva and Rico Cilliers, [Poly Haven](https://polyhaven.com/a/palm_tree_bark) | CC0 |
| Potted Plant 02 | Rico Cilliers, [Poly Haven](https://polyhaven.com/a/potted_plant_02) | CC0 |
| Detailed Palm | [Innerscene](https://www.innerscene.com/tools/library/3d-parts/palm-detailed-a8777b8c) | CC0 |
| Shrub 01 | Rico Cilliers, [Poly Haven](https://polyhaven.com/a/shrub_01) | CC0 |
| Island Tree 02 | Rico Cilliers and Rob Tuytel, [Poly Haven](https://polyhaven.com/a/island_tree_02) | CC0 |
| Fern 02 | Rico Cilliers and Rob Tuytel, [Poly Haven](https://polyhaven.com/a/fern_02) | CC0 |
| Hand Truck | Mutanzom3D, [Poly Haven](https://polyhaven.com/a/hand_truck) | CC0 |
| Mounted Fluorescent Lights | Ulan Cabanilla, [Poly Haven](https://polyhaven.com/a/mounted_fluorescent_lights) | CC0 |
| Plastic Crate 02 | Fabi_G, [Poly Haven](https://polyhaven.com/a/plastic_crate_02) | CC0 |
| Florida Mockingbird in my backyard | AnthonyChan0, [Freesound](https://freesound.org/people/AnthonyChan0/sounds/177956/) | CC0 |
| Faint Nighttime Crickets in Florida 2 | directorspence, [Freesound](https://freesound.org/people/directorspence/sounds/840933/) | CC0 |
| Citrus Orchard Road (Pure Sky) | Dimitrios Savva and Jarod Guest, [Poly Haven](https://polyhaven.com/a/citrus_orchard_road_puresky) | CC0 |
| Qwantani Morning (Pure Sky) | Jarod Guest, [Poly Haven](https://polyhaven.com/a/qwantani_morning_puresky) | CC0 |
| Kloppenheim 05 (Pure Sky) | Greg Zaal and Jarod Guest, [Poly Haven](https://polyhaven.com/a/kloppenheim_05_puresky) | CC0 |
| Mud Road (Pure Sky) | Sergey Rudavin and Jarod Guest, [Poly Haven](https://polyhaven.com/a/mud_road_puresky) | CC0 |
| Taylor, worker with clipboard | Innerscene, adapted from MakeHuman CC0 assets, [Innerscene](https://www.innerscene.com/tools/library/3d-parts/taylor-3d-person-worker-with-clipboard-4590fe0f) | CC0 |
| Rain.WAV | Cinemabursts, [Freesound](https://freesound.org/people/Cinemabursts/sounds/350628/) | CC0 |
| Barlow Condensed | The Barlow Project Authors, [Google Fonts](https://fonts.google.com/specimen/Barlow+Condensed) | [OFL 1.1](barlow-OFL.txt) |

Poly Haven and Innerscene permit commercial use and redistribution under CC0. The nursery and receiving signs, packing-house geometry, street layout, wooden crates, cartons, and planting arrangement are original to this project. The scene contains fictional branding.

The committed shrub mesh is a compact derivative of the checksum-pinned glTF source. Blender 4.5.2 applied a triangulated Collapse decimation pass at a ratio of 0.0275 with UVs preserved, then exported embedded GLB geometry. The art generator arranges three branches per shrub and trims their silhouettes against the original opacity map for both visible geometry and shadows.

The Island Tree 02 derivatives preserve the original UVs and separate bark, branches, and leaves. Blender 4.5.2 applied triangulated Collapse decimation. The planting-display tree targets 4,000, 8,000, and 27,000 triangles respectively. The trees beyond the display use 1,200, 1,600, and 5,000. The generator trims the tree and fern leaves using their original opacity maps and pads the edge colors before mipmap generation.

Potted-plant and shrub albedo is also padded before mip generation. The potted leaves preserve their scanned base color, normal map, and packed occlusion and metalness. The cook raises their minimum roughness to 0.43 to broaden overly concentrated direct highlights.

The arrival lane uses a continuous 1,280 × 4,096 set of albedo, normal, and packed material maps. The generator projects the asphalt scan at the same scale and orientation as the surrounding road, then blends authored wet areas into the same surface. This gives the puddle edges gradual changes in roughness and normal strength.

## Lighting calibration

The midday profile uses a 74.5° sun with measured panorama UV `(0.59978, 0.085945)`. The directional radiance comes from the 1.15° solid-angle integral of the panorama after subtracting the surrounding sky. The environment cook removes that disk from the indirect lighting maps. The rain profile uses an overcast HDR panorama for background and environment light, animated camera-local rain streaks, rain audio, and wet asphalt and puddle roughness. An upward physics query detects the authored loading awning and receiving-bay ceiling as shelter. The profiles use fixed HDR skies. The canal banks use a rock scan and individually modeled riprap. The windbreaks reuse the nursery’s textured trees, with denser canopy meshes on the near approaches. The propagation beds use the licensed fern mesh and contoured soil geometry.

The canal uses the VICE water material. Its surface depth rises from zero at the banks to 1.24 m in the center, with a separately authored bed visible through the shallows. A shorter scattering distance and rougher wave response distinguish the rain profile. The surface reflects a local HDR probe baked with Cycles from the authored geometry and its matching weather. The probe sits just east of the deck, 24 cm above the water, and blends with the global sky. A box projection adjusts the reflected directions as the eye moves around the canal. Both stored profiles are 1,024 × 512 linear panoramas, captured with the water and falling rain hidden. The runtime cooks separate roughness levels from those panoramas.

Wind-driven wave slopes taper through the shallows. The rain profile adds independently timed impact rings whose smallest detail fades as it becomes subpixel. The canal verges use staggered clumps along both banks, reeds rooted into the slope, and a low shrub layer in front of the existing scan-based tree canopy. The canal grass keeps the clump placements and uses two connected faces per blade in place of separately modeled ribs. Continuous ground tint varies the field cover between the towpaths and the tree line. Gloss and color remain separate material inputs.

To rebake the probe after scene edits, generate the matching weather build and render the probe with Blender 4.5.

```sh
blender --background --factory-startup --python redland/bake_canal_probe.py -- \
  --assets redland/assets --output canal-probe-day.hdr --metal
gzip -n -c canal-probe-day.hdr > redland/art/canal-probe-day.hdr.gz
```

Use `redland/rain-assets` and the `canal-probe-rain` name for the rain capture. Omit `--metal` to use the CPU.

Taylor is a posed civilian nursery worker. The cook keeps the original 2K skin and hair maps, trims masked hair silhouettes, and shares the 512-pixel weave normal across both garments. The overhead fixtures use 1K runtime maps. The source cache retains the original maps. Redland's native check rejects a staged texture set above VICE's 1 GiB residency ceiling.

The rain loop uses the public preview of the original field recording. The committed mono derivative uses 48 kHz 16-bit PCM, seconds 28–51 of the recording, and a one-second loop crossfade.

The original scan data stays in the source cache. Lighting fixtures and the hand truck’s normal and packed material maps use 1K runtime derivatives. The hand truck’s color and the world’s landscape maps retain their authored sizes. The native fixture guards the 1 GiB texture residency budget. Redland limits the roughness of wet asphalt, cast concrete, and terracotta while preserving each scan's ambient occlusion and metalness channels. Background leaves use sampled coastal-leaf albedo and normals on the existing tree placements. The art gate remains open.

The planting display blends scanned leaf litter into the surrounding grass across the albedo, normal, and packed material maps. A localized occlusion mask grounds the existing tree. Chamfered paving edges, a slatted and braced workbench, sloped vent louvers, and bolted column plates add construction detail inside the original view.

The two ambiences use separate World emitters in the vegetation. The committed mono PCM derivatives use 48 kHz and 16 bits. The cricket bed uses seconds 13–74 of the recording with a 1.75-second loop crossfade. The mockingbird uses seconds 17.5–37.45, after the recorder beeps, with 0.8-second edge fades, 1.8 seconds of lead silence, and 13 seconds of tail silence. The respective high-pass cutoffs are 170 Hz and 210 Hz. The original public preview files have independent hashes in `sources.json`.

## Native evidence

The [arrival](evidence/nursery-dawn.jpg) shows the default spawn. The [receiving bay](evidence/nursery-receiving-bay.jpg) uses a temporary first-person spawn at the bay threshold. Both show scene revision `230951549cb76ff6849d4dd6b622f66198806ad4` with VICE `c9b49e3f3865339be5184b2827877a3c23db5bd0`. A temporary drawable readback captured the Metal frames at 1280 × 720.

The VICE Metal argument-buffer fix reduced the earlier indexed scene's median frame time from 47.73 ms to 34.84 ms in a controlled comparison on Apple M2 Pro. The receiving bay adds stock, two fluorescent lights and their associated lighting work. The expanded scene measured 40.28 ms median and 42.04 ms p95 over 120 frames from the arrival view in the stock Release player. Ray-traced directional shadows were active throughout. The 60 FPS target remains open.

The [planting-side arrival](evidence/nursery-planting.jpg) is the default spawn at scene revision `2af7349e99e4197d1f96fa0de0613277c8063f6c` with the same VICE pin. The stock Release player measured 60.03 ms median and 65.53 ms p95 over 120 frames at 1,280 × 720 on an Apple M2 Pro with ray-traced directional shadows active. The previous high-density test of this view measured 61.94 ms median. The earlier arrival screenshot shows a different viewpoint and scene configuration.

### Startup shadow regression

These are native frame-256 captures with [the missing shadows](evidence/nursery-shadow-before.jpg) and [the residency fix](evidence/nursery-shadow-after.jpg). Both use the same scene (`bee91e68beac920233922e6bd8dbea9ef2371569`) and spawn camera. The Metal readback sampled frames 1, 2, 4, 8, 16, 32, 64, 128, and 256 at 1,280 × 720 on Apple M2 Pro. HDR scene color, TAA output, bloom output, motion vectors, directional visibility, and the presented framebuffer were read from the command buffer. Camera input was blocked for the stationary runs. A separate scripted turn and return preserved the directional shadows.

The faulty run recorded 301,251 shadowed pixels at frame 8 and 6,801 at frame 16. The repaired run recorded 301,251 at both sample points and at frame 256. Exposure stayed at 1.0. The texture set, mip-chain signature and resource generation, 53 resident geometry resources, and 119 ray instances were constant across the sampled frames. Separate runs bypassed TAA blending, GI accumulation, GI hit-radiance history, AO temporal accumulation, reflection history, and Hi-Z. Another run held virtual geometry to startup selection. The loss still occurred in linear HDR. Declaring the primitive acceleration structures to Metal restored the directional visibility while retaining TLAS reuse and the normal temporal settings.

Two follow-up runs sampled directional visibility on every frame through frame 32. Both first lost shadows at frame 10. In one run the collapse completed at frame 10, and in the other it completed at frame 11. The corrected run stayed above 300,000 shadowed pixels throughout this interval.

Recomputing the active exposure and tone mapping from the pre-tonemap HDR buffers reproduced the presented pixels within one 8-bit level in all 18 captures. On the corrected ray path, GPU command-buffer time was 94.84 ms median in 12 separately instrumented steady frames. Four unused directional cascade draws were removed for the indexed-PBR ray path. Paired Release measurements over 120 frames per launch gave 105.85 and 106.79 ms median with the residency correction alone, and 103.21 and 104.85 ms with the redundant passes removed. The 60 FPS target and the art gate remain open.

## Blender Cycles lighting reference

Generate the nursery assets using the pinned VICE source first. Run the scene importer in Blender 4.5 with a path for the reference EXR.

```sh
blender --background --factory-startup --python redland/render_cycles_reference.py -- \
  --assets redland/assets --output redland-reference.exr --samples 256
```

On an Apple GPU, add `--device METAL` to use the Cycles Metal backend. The importer reads the generated World, meshes, materials, and textures. It keeps the spawn camera, mesh instances, UVs, authored normals, vertex tints, and sRGB or linear texture interpretation from those sources. For the reference it renders at 1280 × 720 and saves linear HDR with diffuse, glossy, depth, and normal passes.

Pass `--world path/to/native-capture.vworld` to reuse a held-camera World source with the same generated assets. The canal review camera is at `(0.10, 1.60, -76.90)` in VICE metres with yaw `-2.12`, pitch `-0.175` radians, and a 47° vertical field of view. Compare each native weather build with the corresponding generated asset directory. Cycles traces local reflection and refraction through a static dielectric water surface. Its reference water uses the authored roughness and normal source, with no animated rain rings or VICE depth attenuation.

The HDR panorama uses its authored rotation and strength. The importer removes the solar disk for lighting and preserves it for the visible background. The sun uses the authored direction and strength. Point-light power is matched at one-quarter of the authored range because Cycles uses inverse-square falloff and VICE uses a smooth finite range. Cycles evaluates its own Principled BSDF and traces the scene's occlusion. The reference therefore omits VICE's screen-space effects and baked occlusion multiplier.

The 256-sample review retained the angular bench and paver silhouettes and the patchy ground cover. Its penumbrae were smoother, and about 31% of the diffuse illumination in the sampled awning crop came from surface bounces. Redland's art gate remains open.

The held-camera VICE captures at frame 256 used the same source assets and a fixed exposure. Mean scene-linear luminance in the awning crop rose from 0.0321 to 0.0417 with the lighting corrections. Cycles measured 0.0426. Mean luminance in a foreground leaf crop was 0.0506 on the baseline and 0.1982 after fixing the visible-side normal convention. Cycles measured 0.1744. Leaf transmission and temporal shadow reconstruction remain separate fidelity work.

For a comparison sheet, install the Python `OpenEXR` and `Pillow` packages and run the comparison tool with the two native captures and the Cycles EXR. It applies the VICE display curve at exposure 1.0 to the Cycles render.

```sh
python -m redland.review_cycles_reference --before before.png --after after.png \
  --reference redland-reference.exr --output redland-comparison.png
```

## VICE renderer regression run

Run the [VICE Rendering Reference and Validation Suite](https://github.com/Pajic-LLC/VICE/tree/main/tools/render_reference) at the revision in `vice.lock.json` before reviewing Redland. The standardized fixtures live in VICE. The nursery is the production integration test.

On macOS, build the `vice_render_reference` target in the pinned VICE build and install the suite's Python requirements. Run the capture against the staged nursery build and a Cycles EXR from the same generated assets and authored camera.

```sh
python -m redland.check_rendering --engine-source /path/to/pinned/VICE \
  --capture /path/to/build/tools/render_reference/vice_render_reference \
  --build nursery-build.json --reference redland-reference.exr --output redland-render-check
```

The report contains scene-linear error, camera-hold drift, frame times and memory measurements. The offscreen check holds the authored camera and scene clock fixed with exposure 1.0. It disables bloom and vignette for the display comparison. For the interactive game module and authored physics, also run `redland.check_nursery`. Use the original Blender artwork for final art review.
