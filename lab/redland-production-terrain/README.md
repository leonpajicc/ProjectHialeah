# Redland production terrain benchmark

The previous quality lab failed artistic acceptance. This standalone service lane gives the terrain art a new native review scene. Its gate remains open pending the camera review, vegetation stability and the performance budget.

## Scene and reference

The original 32 × 48 m South Florida agricultural service lane has dry
higher ground, a damp rutted road and a shallow vegetated swale. It uses metres
and +Y up, with the lane running from Z=0 to −48 and the swale to the east
(+X). The road bends through a wooded horizon. Its driving surface has
variable rut depth, a crown and uneven washed-out edges.

- Use Long Pine Key for weathered exposed limestone, irregular shallow depressions and the way vegetation meets wet and dry ground. Reference the terrain characteristics in the photographs while making an original agricultural site. [NPS trail photograph](https://home.nps.gov/places/long-pine-key-trail.htm) · [NPS limestone and marl reference](https://www.nps.gov/ever/learn/nature/evergeology.htm)
- Use contemporary gameplay in motion to judge how verges hold together at distance, how gravel grades into vegetation and how ground and shadows behave as the camera translates. [Forza Horizon 6 in-engine gameplay walkthrough](https://news.xbox.com/en-us/2026/01/22/forza-horizon-6-developer-direct-breakdown-interview/) · [Forza Horizon 5 playable dirt-track views](https://www.playstation.com/en-us/games/forza-horizon-5/)

## Asset acquisition

| Priority | Source | Intended use and approval |
| --- | --- | --- |
| Inspect first | [Quixel Limestone Rubble](https://www.fab.com/listings/6a6bfa70-8307-4b76-b55f-7fad9cbfcdea) and [Limestone Rocks](https://www.fab.com/listings/3174558d-c46d-4556-9728-958364fe4a9b) | Open rubble patch and separately placed rocks. Rubble advertises FBX/glTF, roughly 5,600 px/m and a free listing. Confirm the actual account entitlement includes source exports for a custom engine under the [Fab Standard License](https://www.fab.com/eula). |
| Purchase pending | [Wild Grass Pack](https://superhivemarket.com/products/wild-grass-pack) | $12.99 list price for individually modeled blades in close views. Inspect the source meshes for several short, irregular growth silhouettes and validate Blender export and commercial terms at checkout. Use [Poly Haven Bermuda](https://polyhaven.com/a/grass_bermuda_01) as a color and growth reference for the short verge. |
| Purchase pending | [Gravel 299](https://www.artstation.com/marketplace/p/Gk32P/gravel-299-photogrammetry-based-environment-material) | $4.99 advertised extended commercial tier, 4K photogrammetry PBR maps and float EXR height. Use as the road fines and gravel material sample alongside scanned mesh aggregate. |
| Reserve | [ScansLibrary](https://www.scanslibrary.com/library) | 4K–8K surface scans, 3D rock/pebble scans and vegetation or debris sources. Select exact scans and confirm an eligible [4K/8K commercial tier](https://www.scanslibrary.com/pricing) and [terms](https://www.scanslibrary.com/content/terms) before approving a subscription. |

Test dry and damp soil, leaf litter and grass undertones with CC0 sources such
as [Leaf Scattered Gravel](https://polyhaven.com/a/leaf_scattered_gravel) and
[Brown Mud Leaves 01](https://polyhaven.com/a/brown_mud_leaves_01). Use actual
three-dimensional roots, loose leaves and gravel in the foreground.
[Tree Stump 01](https://polyhaven.com/a/tree_stump_01) is a CC0 source for an exposed root system. Record
vendor, source ID, acquired tier, dimensions, map conventions and source hashes.
Keep vendor source files in an authorized private asset store. The three
Poly Haven sources above have a local 4K cache with verified vendor checksums.

This scene uses [Coast Rocks 05](https://polyhaven.com/a/coast_rocks_05)
for the exposed limestone and for gravel fragments cut from the source mesh.
The free [Suzanne Studio grass](https://www.blendkit.com/asset-gallery-detail/917e8591-0ced-4992-83a2-43aa14dae935/)
provides nine meshes from three atlases. Their thin modeled surfaces still use
authored opacity for fine silhouettes. Use the 4K Blender master through
Blendkit. The vendor GLB contains its scatter plane. Keep the Royalty Free
master and exports in the local asset cache.

## Authoring and capture

Use a surveyed or artist-sculpted road with uneven wheel-track depth, a
crown, erosion breaks and a drainage bank. Match the static collision to the
authored road. Layer calibrated dry fines, compacted soil, mud and vegetated
soil through physical transition masks. Retain wetness, contact-scale
roughness and normal detail at grazing angles. Preserve stone silhouettes
and contact shadows, grass height variation, exposed roots, weeds and
debris collected along natural boundaries.

Author the scatter in nested spatial cells with shared mesh/material
instances. Keep high-detail geometric blades and scanned split stones around
the camera. Select coarser variants by projected size with hysteresis and
preserved coverage. Stream cell geometry and introduce far representations
before evicting nearer data. Inspect density and shadow continuity during
the crossing, including during geometry residency changes.

Export the grass and decimated limestone with Blender 4.5, then author and
build the lane. Python requires Pillow and NumPy. Point `SCAN_CACHE` at the
local asset root used above, with the source subdirectories matching vendor
IDs and the grass master at `suzanne-grass/grass-4k.blend`. Set `SOIL_CACHE`
to the working-landscape scan cache containing the existing `farm_soil`
maps, the shrub and the dry branch scans. The turf uses [Leafy Grass](https://polyhaven.com/a/leafy_grass)
and the road uses [Gravel Ground 01](https://polyhaven.com/a/gravel_ground_01).
Set `DAYLIGHT` to the existing quality lab environment directory and
`TREE_ASSETS` to the quality lab tree asset root. `ENGINE` and `TOOLS`
are the pinned VICE checkout and its native Release tools directory.
Use a fresh generated project directory under `local-assets`.

```sh
blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
  --python lab/redland-production-terrain/export_scans.py -- "$SCAN_CACHE" "$INTERCHANGE"
python3 lab/redland-production-terrain/build.py "$SCAN_CACHE" "$INTERCHANGE" \
  "$SOIL_CACHE" "$DAYLIGHT" "$TREE_ASSETS" "$ENGINE" "$LANE"
"$TOOLS/vice_cli/vice" project build "$LANE/lane.viceproj" > terrain-build.json
python3 lab/redland-production-terrain/capture.py terrain-build.json "$TOOLS" terrain-review
```

For placement-only edits, rerun `build.py` with `--layout-only` against the
existing lane directory. The capture script recooks each camera from the
updated source World with the already staged meshes and materials.

The terrain uses shared elevation samples and gutters at tile boundaries,
with matching static colliders. It keeps the near tiles dense and streams the
far row. The near tile maps use 1,536 pixels per axis and the outer tiles use
768. Rock and root maps are cooked at 2K from their 4K sources. The first
native pass exceeded the renderer’s 1 GiB texture residency budget and
displayed white fallback surfaces. The revised authored map sizes fit within
that budget before visibility selection.

Scanned limestone fragments, roots and grass colonies reuse source meshes across placements.
The immediate foliage render path still uses opacity coverage. The published
scene specifies one direct-light setup. Separate overcast and low sun reviews
are still open.

The capture generates a road-level view, wheel-track and verge close-ups,
and a 48-frame lateral crossing at native 720p and 1080p. Retain the display,
raw HDR and resolved HDR files. Compare standing and close views with the
photo references, then review motion against the gameplay reference.
Require credible stone shapes, dense layered vegetation, irregular
transitions, coherent indirect light and contact shadows, and stable
coverage and shadows during motion. A visible failure in any view keeps
the art gate open. Keep collision results, residency and frame-time
measurements alongside the visual review as engineering evidence.

## Native review

The revised lane rendered at native 1080p in VICE, with the material fallback
observed in the first draft absent from the road and verge views. A 48-frame
lateral capture used about 678 MiB of resident material textures throughout
the route. Median offscreen render time was 99.0 ms. The clip is a camera
review and its playback rate is independent of render time. Foliage still
loses crispness in motion, and the close-range grass, canopy density and
background terrain still need a production art pass.

A native physics run hit all 625 terrain samples. The maximum difference
from the matching authored triangle elevation was 0.0026 mm.
