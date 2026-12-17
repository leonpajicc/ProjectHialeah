# Brickell Arcade

See the [georeferenced City Centre exterior study](CENTRE.md) for the new export path, survey sources and limits.

A playable architectural study for Project Hialeah. The slice follows a street approach into a two-level open arcade, across a stair and pedestrian bridge, and into Caliza, an original furnished café. The taller skyline, elevated viaduct and uppermost galleries establish the surroundings. The public Brickell references informed the canopy, podium, street relationships and planting. The playable footprint and interior are original and use local metre coordinates.

The gameplay review revision adds storefront gaskets and sill hardware, more varied
display uses, paver drains and access covers, and lower daylight levels. It keeps
the existing local reflection volumes and uses VICE's architectural glass shader.
`brickell/art/gameplay_detail.py` reproduces this revision from the preceding
arcade source. The neutral bundle can be opened with CRASHOUT's third-person
gameplay module using its `--brickell-bundle` argument.

The threshold revision adds a fitted bakery display, hand-shaped pastries,
a recessed entrance mat with bronze edging, door pull hardware, an enamel
menu, and maintenance seams at the concourse and stair bases. Reproduce the
geometry with `brickell/art/threshold_detail.py` from the preceding arcade file.

The west concourse has a transit and tenant directory with a service desk,
route diagram, brochure slots and a dedicated light. Reproduce it with
`brickell/art/concourse_directory.py` from the threshold revision.
CRASHOUT places the attendant and visitors in its gameplay integration.

The East Promenade extends the public pavement east of the arcade. It contains
a street shelter, planted court, the Side A record shop and Verde plant shop.
Both shops have open entrances, shallow display glazing and collidable
furnishings. Reproduce this revision with `brickell/art/east_promenade.py`
on the concourse source.

The Eighth Street block adds 36 metres of public frontage east of the promenade,
with an elevated guideway, a marked crossing, planted seat walls and residential
balconies. Use `brickell/art/transit_block.py` with the preceding East Promenade
.blend to regenerate the layer. Named after-dark fixtures dim in daylight and
turn up in the night profile. Cook the same district for both CRASHOUT looks.

The street realism revision fits out the market and residence lobby, adds
recessed rooms and individually shaded windows in both transit towers, and
reworks existing sidewalks, street hardware and coastal planting. Its CC0 scans
and exact checksums are recorded in `brickell/realism-textures.json`. Run
`brickell/art/realism.py` against the preceding arcade source with `--scans`
pointing to a directory containing the locked downloads. Then refresh the local
radiance volumes before packaging. The runtime composes directional and spot
lights, night-only window materials and sky-specific reflections into one scene.

The Biscayne lobby uses six linked [lounge chairs](https://polyhaven.com/a/mid_century_lounge_chair)
and three linked [coffee tables](https://polyhaven.com/a/modern_coffee_table_01) from
Poly Haven under CC0. The district package records each placement's source,
license, source hash and staged triangle count. Blender imports the glTF
files and retains the original UVs, normals and packed roughness and metal
channels. The lobby's day and night radiance was rebaked after placement.

To reproduce the library layer from the preceding street source, run
`python -m brickell.fetch_review_art --lobby-library /path/to/source-cache`.
Open the preceding source in Blender and run `brickell/art/lobby_library.py`
with `--library /path/to/source-cache --output /path/to/new.blend` after
Blender's `--` separator. Refresh the lobby with
`brickell/art/refresh_probes.py -- --probe "Biscayne lobby radiance"` and its
required engine, night sky and output arguments.

## Build and play

Use Blender 4.5 LTS, Python 3.11+, Git LFS and the VICE revision in [vice.lock.json](../vice.lock.json). Fetch the editable art with `git lfs pull --include=brickell/art/arcade.blend`. Build VICE with the DXC and Metal Shader Converter requirements from the [project README](../README.md).

```sh
python -m pip install -r brickell/requirements.txt
python -m brickell.package --blender /path/to/Blender --engine-source /path/to/pinned/VICE \
  --bundle /path/to/new/brickell-bundle
/path/to/vice project build brickell/brickell.viceproj > /path/to/brickell-build.json
/path/to/vice project run brickell/brickell.viceproj
```

Use **WASD** and the mouse. The café entrance is on the right. Continue north to the left-hand stairs for the bridge. Brickell uses the existing native capsule controller and loads as its own map manifest. The first-person arrival starts in clear daylight. Press **6** to bring in rain and **1** to return to clear. The rain study reuses Redland’s camera-local rain mesh and reactively darkens exposed asphalt. Use `--look sunrise`, `sunset`, `overcast`, or `night` when composing a review build.

For new production geometry, pass `--strict-geometry` on a fresh export. VICE checks
authored and runtime tangent parity and rejects degenerate normal-map UVs and geometry.
The district manifest aggregates the import diagnostics on ordinary exports, and the
static bindings report identifies the affected primitives.

For CRASHOUT-only exports, add `--bundle-only` to skip composing standalone assets. The packager otherwise creates an ignored `brickell/assets` directory. Move that generated directory aside before composing a different preset. Use `--prepared --bundle /path/to/brickell-bundle` to reuse the verified interchange and mesh sources. Project cooks write to the ignored `brickell/.vice` directory. Keep the bundle and render scratch outside the checkout.

## Blender authoring

The compact [arcade.blend](art/arcade.blend) is the editable source. Named collections separate site paving, envelope, canopy, planting, fixtures, lighting, collision and review cameras. The Python scene author builds an original faceted glass skin with distinct textile foils, steel members and struts. The café includes tables, cane-backed chairs, a fluted service counter, banquette, bar equipment, wall art and lighting. The renderer uses linked mesh placements for repeated furniture and planting. Paving and plaster use authored color, roughness and normal tiles. Timber and palm bark use photo-based materials. The daylight capture, geometric palms and original authored details are packed into the editable scene. [Production input lock](review-art-sources.json).

```sh
/path/to/Blender -b --factory-startup --python-exit-code 1 \
  --python brickell/art/author.py -- --output /path/to/new/arcade.blend
/path/to/Blender -b --factory-startup brickell/art/arcade.blend --python-exit-code 1 \
  --python brickell/art/review.py -- --output /path/to/blender-review
```

To reproduce the visual revision from a fresh authoring build, fetch the verified external inputs, then run the refinement inside Blender against the .blend generated by `author.py`.

```sh
python -m brickell.fetch_review_art /path/to/source-cache
/path/to/Blender -b /path/to/new/arcade.blend --python-exit-code 1   --python brickell/art/refine.py -- --source-dir /path/to/source-cache --output /path/to/refined.blend
```

For manual edits to the packed source, save a new .blend and pass it directly to the packager with `--blend`. Keep mesh and collider names stable for persistent instance identities. Preserve the `vice_box` property on collision empties and `vice_intensity` on exported lights. Publish a reviewed source revision before downstream consumers update.

[Source register](sources.json) records developer and architect documentation, observed aerial imagery, dated imagery and published measurements. Outside imagery is used as reference. The cooked art contains original geometry, texture tiles, lighting and fictional signage. The measured context establishes the district massing. Detailed surrounding façades and additional fit-outs remain necessary to represent the full mixed-use development.

## Shared world and engine audit

On the tested Hialeah pin, VICE exposes the production Blender exporter, static GLB staging, PBR material cooks, spatial World regions, stable entity IDs, Jolt collision and capsule controllers, imported animation, rigid vehicles and spatial audio. The rendering path has tiled and meshlet culling, geometry residency, texture streaming infrastructure, probes, ray GI and reflections, temporal filtering and shadow telemetry. This slice uses the existing project cooker, triangle and material parity checks, dense indexed PBR, blended glazing, light components, separate colliders and the native environment cooker. Dense geometry and stable resident byte counts in this small scene cannot establish seamless streaming across a district.

The external bundle holds `scene.glb`, `scene.vice.json`, original material maps, the versioned `district.json` and `runtime-assets/`. The asset sources in `runtime-assets/` have no game module, player spawn or Hialeah bounds. `district_rows` emits VICE World records into a consumer's region and applies an origin translation in metres. Consumer-owned camera, World region, directional light and outdoor sky can remain in place. Choose a region and origin that fit the larger map, then include those rows and stage the referenced assets through the consuming project. Keep source geometry, materials, IDs, placement and collision in this package. A floorplan, portals, multilevel navmesh and streaming-cell splits still need authoring before open-world integration.

CRASHOUT's main branch uses a separate first-block world, a different VICE revision, an explicit build-input list and its own character, vehicle and persistence logic. It will need a compatible VICE pin and a district placement in its authored region layout. A temporary composition of its first-block World and the translated district rows cooked successfully under Hialeah’s VICE revision. CRASHOUT’s own executable and its current engine pin remain unverified for this package.

## Native review

Use the shared VICE presentation standard in `VICE/docs/presentation-standard.md`
for approvals. Hialeah's fixed architectural viewpoints establish authoring
evidence. Evaluate the composed CRASHOUT route with its native standard-profile
capture and per-tenant review before treating the district as presentation-ready.

The neutral bundle exports local reflection volumes keyed to the active sky.
`brickell/art/refresh_probes.py` refreshes clear and night radiance from the
same editable district and the generated night HDR. Rebake after changes to
the reflected architecture, lights or materials.

Build VICE targets `vice_cli`, `vice_render_reference` and `vice_world_cooker` at the Hialeah pin. The replay drives the native game module through ordinary keyboard and mouse events at 120 Hz, then checks that the first-person camera reached the café and elevated bridge.

```sh
python -m brickell.verify --build /path/to/brickell-build.json \
  --capture /path/to/vice_render_reference --world-cooker /path/to/vice_world_cooker \
  --bundle /path/to/brickell-bundle --output /path/to/new/native-review
```

For the lighting pass and motion isolation batch, use:

```sh
python -m brickell.inspect_render --build /path/to/brickell-build.json   --capture /path/to/vice_render_reference --output /path/to/new/render-review
```

[Native evidence](evidence/) records the captures and measured visual changes. [Rendering review](REVIEW.md) records the causes, isolation results and remaining gaps.

## Reference arcade revision

The playable source now includes the rebuilt Climate Ribbon study, retail frontage and sky-qualified local radiance. See [the architecture, photographic comparisons and limits](REFERENCE-ARCADE.md). The authoring script `brickell/art/reference_arcade.py` builds this art from the previous packed arcade and uses the engine's Cycles cube baker. The packed `arcade.blend` is the ordinary entry point for fresh cooks.

## Measured context and public escalators

The editable scene now carries a rideable up and down escalator between the public gallery and the bridge. Step onto either bank and release the movement keys to ride. The 30-degree incline, 1 m tread width and 0.50 m/s belt are commercial reference dimensions. The 4.25 m rise joins the authored gallery levels. The public references establish the side-by-side arrangement and clear sides. The installed make, exact construction and material products remain unverified. [Source register](sources.json).

The surrounding context covers a 420 m radius from the documented arcade anchor. It includes 82 rendered building envelopes, including six LiDAR-derived portions of the combined Brickell City Centre footprint, and 73 county street centerline segments over a bare-earth elevation mesh. The measured parts retain three-dimensional silhouettes and courtyard holes. The survey context has schematic façade materials and approximate street widths. The arcade and its original interiors remain the playable portion. The district package exports the location, track dimensions and stable tread entity IDs for use in another project.

The compact [geographic handoff](art/brickell-context.json) lists the nine NOAA tiles and both county sources. Recreate it from a local GeoJSON clip of the county layers and the NOAA 2021 geoid18 COPC tiles. Use an external work directory for these downloads.

```sh
python -m pip install -r brickell/requirements.txt 'laspy[lazrs]>=2.6' 'shapely>=2.1' pyproj
python -m brickell.measure_context /path/to/county-buildings.geojson /path/to/brickell-context.json \
  /path/to/tiles/*.copc.laz --streets /path/to/county-streets.geojson
/path/to/Blender -b /path/to/previous-reference-arcade.blend --python-exit-code 1 \
  --python brickell/art/escalators.py -- --engine-source /path/to/pinned/VICE \
  --context /path/to/brickell-context.json --output /path/to/arcade.blend
```

Run the native escalator validation after cooking. It boards each belt using standard input and checks that the rider reaches the new landing after releasing the movement key. Use a temporary output directory with `--native-frames-per-second 12` when recording video.

```sh
python -m brickell.verify_escalators --build /path/to/brickell-build.json \
  --capture /path/to/vice_render_reference --world-cooker /path/to/vice_world_cooker \
  --bundle /path/to/brickell-bundle --output /path/to/escalator-review
```

[Native motion, build evidence and measured lighting](evidence/escalators-and-survey/).

## Arcade detail pass

The arched crowns and folded leaflets use original geometry based on a published solitaire palm description. The placements use three related meshes with different trunk lean, frond length and leaflet angles. The Lumen window now displays a fictional collection of pendants and table lamps. Caliza has service pieces and place settings on existing furniture. The escalator approaches have service covers, fasteners, skirt brushes and rounded handrail returns modeled around the existing paths.

Reproduce this pass from the packed survey and escalator revision. The script rebakes the two clear-day lighting volumes after editing the geometry.

```sh
/path/to/Blender -b --factory-startup /path/to/previous-arcade.blend --python-exit-code 1 \
  --python brickell/art/detail_pass.py -- --engine-source /path/to/pinned/VICE \
  --output /path/to/arcade.blend
```

[Native views, matched camera motion and frame measurements](evidence/arcade-detail/). [Reference register](sources.json).

### Exact static mesh sharing

New district exports keep one VICE v2 mesh for each byte-identical stream,
including geometry policy, vertex attributes and triangle order. Each placement
retains its own entity, transform and material. The district manifest records
old-to-retained IDs in `mesh_sharing.aliases`. Its `triangle_counts.unique`
counts stored triangles once. The placed count still includes every instance.

For a previously staged bundle, run
`python3 -m brickell.mesh_sharing ORIGINAL NEW_DIRECTORY` at the repository root.
This creates a separate runtime bundle for `--prepared` or CRASHOUT's
`--brickell-bundle`. Keep the original for its Blender interchange files,
provenance evidence and rollback. Rebuild the consuming world and its assets
together because mesh IDs can change. Geometry admission still requires a
fresh export with `--strict-geometry`.

Run `python3 -m unittest brickell.test_mesh_sharing` for migration tests.
Source byte savings measure text files only. Profile the cooked game separately
for resident memory, draw count and frame time.
