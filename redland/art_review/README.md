# Redland canal art review

A Blender Cycles study of the existing canal crossing and pump house. The view looks downstream from the service path at walking height. It uses scanned ground cover, branches and shoreline rocks, layered wheel tracks, cast-concrete bridge construction, and a closed dielectric water volume. The path has leaf litter and live ground cover between the worn wheel lines. Meadow and canopy geometry behind the bridge sit inside the established Redland footprint. The [playable Redland World](../README.md) imports the bridge, pump house, canal bed, water and planting from this recipe. The standalone export provides a controlled reference for renderer and artwork comparison.

## Reviews

| Review | Evidence and acceptance |
| --- | --- |
| Art | Review the full frame and close crops against South Florida canal photography. Check canopy and palm silhouettes, layers of ground and shore vegetation, irregular grading and surface transitions, buildable structures, material scale and microdetail, believable shore contact and water color, and background depth. The frame must plausibly read as a photograph. |
| Rendering | Once art passes, use the same scene, materials, lighting, camera, exposure, display transform, and output resolution in Cycles and VICE. Compare linear buffers where practical, and review shadow, reflection, foliage, and atmospheric stability during a native camera move. Report hardware and frame times. Document any material feature mapped approximately. |

Art acceptance remains open. Review the revised royal palm crowns, ground cover and background tree line at both cameras. Repeated rock shelf shapes and the cleanliness of the pump-house materials and hardware still pull the view away from the location photography. The scene is available for art review in Cycles. The standalone native preview gives reviewers an earlier look inside VICE. The technical acceptance comparison still needs equivalent foliage opacity, water transport, atmospheric extinction, and display transforms.

## Reproduce

Run these commands from the Hialeah repository root with Blender 4.5 LTS. The cache uses verified source checksums and can live outside the checkout. The render uses Metal where available. Add `--cpu` to use the CPU.

```sh
python -m redland.art_review.fetch_assets --output /path/to/cache
blender -b --factory-startup --python-exit-code 1 --python redland/art_review/build.py -- \
  --assets /path/to/cache --output /path/to/redland-art-review.png --size 1600 --samples 128
```

Add `--view towpath` for the second review camera. Add `--blend /path/to/redland-art-review.blend` for an editable scene with both cameras and packed source images. The build uses one metric coordinate system and a fixed seed for the art layout. The Cycles review uses AgX at +0.27 stops. The HDR environment supplies sky and direct sunlight from the solar disk. It is sampled from the world ray direction and rotated 1.58 radians about the vertical axis. A low-density scattering volume gives distance separation. These are art review settings and are recorded for any later matched rendering comparison.

## Playable canal export

The shared Redland World uses `--canal-site`. The production exporter retains
the Blender placements, the authored texture alpha, and the geometry of the
bridge, pump house, terrain, palms, and smaller scans. Exceptionally dense scans
use shared Blender Collapse derivatives with explicit triangle targets. The
export records the input and output placement counts and material treatment in
`geometry-audit.json`. The Redland cook rejects stripped placements and
triangle-based opacity approximations. The packed Blender scene remains the
art reference. The map uses the packed study HDR and its calibrated sun
orientation as the clear-weather starting condition.

`review-cameras.json` records both authoring cameras in Redland coordinates,
including their lenses. Use those poses for matched coverage and material
reviews. Native water and aerial perspective still approximate the Cycles
transport. The art and frame-time gates remain open.

## Native preview

The standalone preview uses the packed scene, the two authored camera positions,
and the existing first-person controller. Build into a new directory outside the
checkout. The terrain export samples the source masks and packed maps into a
runtime atlas. The dense tree and rock scans use preview meshes, foliage masks
become approximate cutout geometry, and ground vegetation is thinned with
distance. Water uses the pinned VICE shader and a local HDR probe captured from
the study. The preview has simple walkable colliders and uses the VICE display
transform. The Cycles volume and foliage transmission remain reference features.

Use Pillow built for Blender's Python version. Set `PILLOW_DIR` to a Python
package directory containing Pillow, `BLEND` to the packed scene, `PREVIEW_DIR` to
a temporary build directory, `VICE_SRC` to the checkout pinned in
`vice.lock.json`, and `VICE_BIN` to the CLI built from that checkout.

```sh
blender -b --factory-startup "$BLEND" --python-exit-code 1 \
  --python redland/art_review/bake_preview_probe.py -- --output "$PREVIEW_DIR/canal-probe.hdr"
PYTHONPATH="$PILLOW_DIR" blender -b --factory-startup --python-use-system-env \
  "$BLEND" --python-exit-code 1 --python redland/art_review/export_vice.py -- \
  --vice "$VICE_SRC" --output "$PREVIEW_DIR/site" --probe "$PREVIEW_DIR/canal-probe.hdr"
"$VICE_BIN" project run "$PREVIEW_DIR/site/site.viceproj"
```

Use W, A, S, D and the mouse to inspect the crossing. Pass `--view towpath` to
start at the second review camera. The native preview is limited to the canal
study, and the Cycles art review and native technical acceptance remain open.

## Matched renderer review

Render the same exported mesh, Material and World sources in Cycles to isolate
renderer differences from the geometry conversion. Pass the global environment
and the native capture World explicitly.

```sh
blender -b --factory-startup --python-exit-code 1 \
  --python redland/render_cycles_reference.py -- \
  --assets "$PREVIEW_DIR/site/assets" \
  --world "$PREVIEW_DIR/site/assets/worlds/site.vworld" \
  --environment "$PREVIEW_DIR/site/assets/environment/sky.venv" \
  --output "$PREVIEW_DIR/matched-cycles.exr" --samples 96
```

When reviewing a walking controller capture, use a World source with its recorded
camera pose. Compare the linear EXR first, then apply VICE's display curve
with the native exposure. The matched export uses the preview geometry in both
renderers. The original Blender scene remains the fidelity target. Cutout
coverage, native canopy density, water transport, and atmospheric scattering
still need an equivalent full-scene comparison.

## Source geometry and GLB audit

The packed Blender scene is the visual reference. Run the preview exporter with
`--geometry source` for a held-camera audit that keeps the evaluated triangles
and every foliage placement. The source mode skips the preview's triangle
sampling, scan clustering, opacity tessellation and random placement thinning.
The camera remains fixed without a first-person module.

Source meshes are split by material and cook size. Identical vertex records
share indices within a chunk, while position, normal, UV and color seams retain
separate records. VICE stores one UV set and derives its tangent frame. The
source-mode exporter carries the applicable UV set and packs foliage color and
coverage into RGBA at the source color resolution. It uses the current VICE
straight-alpha material for these surfaces. Its sorting, shadow and transmission
behavior differs from the Blender foliage graph. Water remains the VICE surface
approximation, and the Blender atmosphere volume stays in the offline reference.
The full geometry and transparency load is intended for a visual audit.

```sh
blender -b --factory-startup "$BLEND" --python-exit-code 1 \
  --python redland/art_review/audit_blender.py -- "$PREVIEW_DIR" glb
blender -b --factory-startup --python-exit-code 1 \
  --python redland/art_review/audit_blender.py -- "$PREVIEW_DIR" reimport
python -m redland.art_review.audit_gltf "$PREVIEW_DIR/crossing.glb" \
  --report "$PREVIEW_DIR/gltf-materials.json" \
  --opacity-source "$PREVIEW_DIR/opacity-source.json" \
  --output-glb "$PREVIEW_DIR/crossing-materials.glb"
blender -b --factory-startup --python-exit-code 1 \
  --python redland/art_review/audit_blender.py -- "$PREVIEW_DIR" reimport \
  --glb "$PREVIEW_DIR/crossing-materials.glb" --label reimport-materials
```

The clean Blender reimport restores the recorded camera, HDR environment and
atmosphere separately. The material repair restores the exported foliage
coverage and leaves the existing geometry accessors intact. Add
`--terrain-maps "$PREVIEW_DIR/site/assets/textures"` to carry the existing
crossing terrain bake as glTF PBR texture inputs. This adds an atlas UV set
without altering the existing geometry streams.

Package the production scene with the pinned VICE exporter. This adds the source
material and scene contract, original images, and optional Cycles bakes to the
glTF interchange. Keep the Redland terrain atlas, camera and native World
mapping in this project.

```sh
blender -b --factory-startup "$BLEND" --python-exit-code 1 \
  --python "$VICE_SRC/tools/blender_export/export.py" -- --output "$PREVIEW_DIR/production"
python "$VICE_SRC/tools/blender_export/package_audit.py" "$PREVIEW_DIR/production" \
  --require-triangle-parity
```

For a paired native audit, export both projects with `--geometry source
--foliage coverage`. Keep the default `--mesh-path dense` for the control
and use `--mesh-path streamed-opaque` for the candidate. Both retain the same
source placement and triangle data. The candidate enables streaming for
moderately sized static opaque chunks. Foliage and water retain the same cook
path in both captures. Preserve the authored camera and compare the same frame
numbers at 1280 × 720. The coverage shader is an opt-in experiment. Keep the
default blend path for the prior audit control.

Build each project with the pinned CLI, then audit the binary assets with
Pillow and NumPy. Set `COOKED_CONTENT` to the staged content
directory inside the project ID folder.

```sh
python "$VICE_SRC/tools/blender_export/cooked_audit.py" --assets "$PREVIEW_DIR/site/assets" \
  --world "$PREVIEW_DIR/site/assets/worlds/site.vworld" \
  --cooked "$COOKED_CONTENT" --report "$PREVIEW_DIR/cooked-assets.json"
```

For the independent Cycles control, pass
`--vice "$VICE_SRC" --cooked-meshes "$COOKED_CONTENT/meshes"` to the matched renderer review
command above. This loads the staged binary position, normal, UV and triangle
streams. The prior audit verifies the staged texture base layers and
material bindings before the control loads the corresponding sources.

## Sources

- The canal photography reference is Figure 5 of the [Caloosahatchee East and Clewiston Watershed Master Plan](https://portal.floridadisaster.org/mitigation/MitigateFL/External/Watershed%20Planning%20Program/2022%20Cycle%20Documents/Phase%20I%20Watershed%20Master%20Plans/Caloosahatchee%20East%20-%20Clewiston%20WMP%20-%20June%202021.pdf#page=17). The scene is original, with the reference used for the mix of open banks, rock and mature vegetation.
- Poly Haven asset sources include [Grass Bermuda 01](https://polyhaven.com/a/grass_bermuda_01), [Grass Medium 02](https://polyhaven.com/a/grass_medium_02), [Fern 02](https://polyhaven.com/a/fern_02), [Jacaranda Tree](https://polyhaven.com/a/jacaranda_tree), [Coast Rocks 05](https://polyhaven.com/a/coast_rocks_05), [Root Cluster 01](https://polyhaven.com/a/root_cluster_01), and [Dry Branches Medium 01](https://polyhaven.com/a/dry_branches_medium_01).
- Surface sources are [Grass Ground](https://polyhaven.com/a/grass_ground), [Brown Mud Rocks 01](https://polyhaven.com/a/brown_mud_rocks_01), [Grass Path 3](https://polyhaven.com/a/grass_path_3), and [Dirty Concrete](https://polyhaven.com/a/dirty_concrete). Lighting uses [Kloofendal 48d Partly Cloudy Pure Sky](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky). The Poly Haven sources use [CC0](https://polyhaven.com/license).
- Added Poly Haven sources are [Shrub 04](https://polyhaven.com/a/shrub_04), [Weed Plant 02](https://polyhaven.com/a/weed_plant_02), [Tree Small 02](https://polyhaven.com/a/tree_small_02) and [Leafy Grass](https://polyhaven.com/a/leafy_grass). Tree Small 02 supplies secondary canopy shape in the art study.
- The palm uses Innerscene's [Royal palm, 20 m](https://www.innerscene.com/tools/library/3d-parts/royal-palm-20-m-aa0dd74b) under CC0. Crownshaft, rachises and leaflets remain separate parts. See the [UF/IFAS palm morphology guide](https://edis.ifas.ufl.edu/publication/EP473).
- [Cypress Tree](https://opengameart.org/content/cypress-tree) by David W CG is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The cypress was imported, scaled, rotated and placed at the wetter edge behind the crossing.

## Fixed-scene lighting review

Use the same packed Blender file for the original and the native export.
Choose source geometry, the same foliage mode, and the same local probe in
both native runs. Record hashes of the mesh, World and texture inputs.
Capture the authored crossing pose with its original clipping planes.

Pass `--lighting-passes` to `audit_blender.py` for the original or
interchange Cycles render and to `render_cycles_reference.py` for the
cooked-mesh control. The layered EXRs carry diffuse and glossy direct
and indirect passes, transmission, ambient occlusion, normals, and
Principled base color, roughness and metallic inputs. The Principled
values represent the visible input where the material has a single such
node, including layered materials that combine that closure with others.
Inspect them separately from the diffuse and glossy color passes.

The artistic reference includes the original volume and world shader.
The cooked control uses the native HDR and direct-light split. Treat the
runtime water and thin-leaf closure as approximations when interpreting
differences between the controls.
