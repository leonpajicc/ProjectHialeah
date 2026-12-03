# Redland Nursery

A fictional South Miami-Dade nursery and packing yard developed at first-person scale. The arrival follows a damp service lane past the plant display, shade house, and open loading bay. WASD moves the character and mouse motion changes the view. The camera starts at 1.6 m and reads the camera's saved heading and pitch at startup.

## Build

Use the VICE revision in `vice.lock.json` with DXC and, on macOS, Metal Shader Converter. Create a Python environment with `redland/requirements.txt`, then run these commands from the Hialeah repository root.

```sh
python -m redland.build_nursery --engine-source /path/to/pinned/VICE
/path/to/vice project build redland/nursery.viceproj > nursery-build.json
python -m redland.check_nursery --vice /path/to/vice --build nursery-build.json
/path/to/vice project run /absolute/path/to/ProjectHialeah/redland/nursery.viceproj
```

The first preparation downloads the checksum-pinned sources in `sources.json`. Use `--source-dir` to reuse an existing download cache. The generator writes VICE mesh, World, material, and texture source files to the ignored `redland/assets` directory. The engine cooks the original PBR maps and HDR source. Compact nursery geometry is authored for dense rendering. Palm and potted plant sources remain editable in their original formats.

## Asset provenance

| Asset | Author and source | License |
| --- | --- | --- |
| Asphalt 02 | Rob Tuytel, [Poly Haven](https://polyhaven.com/a/asphalt_02) | CC0 |
| Concrete Wall 001 | Dimitrios Savva and Rico Cilliers, [Poly Haven](https://polyhaven.com/a/concrete_wall_001) | CC0 |
| Concrete Floor Worn 001 | Dimitrios Savva and Rico Cilliers, [Poly Haven](https://polyhaven.com/a/concrete_floor_worn_001) | CC0 |
| Grass Ground | Charlotte Baglioni, [Poly Haven](https://polyhaven.com/a/grass_ground) | CC0 |
| Weathered Planks | Dimitrios Savva and Dario Barresi, [Poly Haven](https://polyhaven.com/a/weathered_planks) | CC0 |
| Palm Tree Bark | Dimitrios Savva and Rico Cilliers, [Poly Haven](https://polyhaven.com/a/palm_tree_bark) | CC0 |
| Potted Plant 02 | Rico Cilliers, [Poly Haven](https://polyhaven.com/a/potted_plant_02) | CC0 |
| Detailed Palm | [Innerscene](https://www.innerscene.com/tools/library/3d-parts/palm-detailed-a8777b8c) | CC0 |
| Shrub 01 | Rico Cilliers, [Poly Haven](https://polyhaven.com/a/shrub_01) | CC0 |
| Hand Truck | Mutanzom3D, [Poly Haven](https://polyhaven.com/a/hand_truck) | CC0 |
| Mounted Fluorescent Lights | Ulan Cabanilla, [Poly Haven](https://polyhaven.com/a/mounted_fluorescent_lights) | CC0 |
| Citrus Orchard Road (Pure Sky) | Dimitrios Savva and Jarod Guest, [Poly Haven](https://polyhaven.com/a/citrus_orchard_road_puresky) | CC0 |
| Barlow Condensed | The Barlow Project Authors, [Google Fonts](https://fonts.google.com/specimen/Barlow+Condensed) | [OFL 1.1](barlow-OFL.txt) |

Poly Haven and Innerscene permit commercial use and redistribution under CC0. The nursery and receiving signs, packing-house geometry, street layout, wooden crates, cartons, and planting arrangement are original to this project. The scene contains fictional branding.

The committed shrub mesh is a compact derivative of the checksum-pinned glTF source. Blender 4.5.2 applied a triangulated Collapse decimation pass at a ratio of 0.0275 with UVs preserved, then exported embedded GLB geometry. The art generator arranges three branches per shrub and trims their silhouettes against the original opacity map for both visible geometry and shadows.

## Native evidence

The [dawn capture](evidence/nursery-dawn.jpg) shows the default spawn at scene revision `ae65f180d670f3e74f482d69463a8154a918b7a4` on VICE `6f05e7255e5bd9059f9cfa50ffb89f58955a3c11`. A temporary drawable readback captured the Metal frame at 1280 × 720. The stock Release player on Apple M2 Pro reported 47.87 ms median and 51.20 ms p95 frame time over 120 frames, with ray-traced directional shadows active. Before indexing identical full vertex records, the same scene measured 58.84 ms median. The 60 FPS target remains open.
