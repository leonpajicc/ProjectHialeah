# Brickell Arcade

A playable architectural study for Project Hialeah. The slice follows a street approach into a two-level open arcade, across a stair and pedestrian bridge, and into Caliza, an original furnished café. The taller skyline, elevated viaduct and uppermost galleries establish the surroundings. The public Brickell references informed the canopy, podium, street relationships and planting. The playable footprint and interior are original and use local metre coordinates.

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

The packager creates an ignored `brickell/assets` directory. Move that generated directory aside before composing a different preset. Use `--prepared --bundle /path/to/brickell-bundle` to reuse the verified interchange and mesh sources. Project cooks write to the ignored `brickell/.vice` directory. Keep the bundle and render scratch outside the checkout.

## Blender authoring

The compact [arcade.blend](art/arcade.blend) is the editable source. Named collections separate site paving, envelope, canopy, planting, fixtures, lighting, collision and review cameras. The Python scene author builds an original faceted glass skin with distinct textile foils, steel members and struts. The café includes tables, cane-backed chairs, a fluted service counter, banquette, bar equipment, wall art and lighting. The renderer uses linked mesh placements for repeated furniture and planting. Material tiles include original albedo and normal maps plus explicit roughness and metallic parameters.

```sh
/path/to/Blender -b --factory-startup --python-exit-code 1 \
  --python brickell/art/author.py -- --output /path/to/new/arcade.blend
/path/to/Blender -b --factory-startup brickell/art/arcade.blend --python-exit-code 1 \
  --python brickell/art/review.py -- --output /path/to/blender-review
```

For manually refined art, save the updated .blend and pass it to the packager with `--blend`. Keep mesh and collider names stable for persistent instance identities. Preserve the `vice_box` property on collision empties and `vice_intensity` on exported lights. Publish a reviewed source revision before downstream consumers update.

[Source register](sources.json) records developer and architect documentation, observed aerial imagery, dated imagery and published measurements. Outside imagery is used as reference. The cooked art contains original geometry, texture tiles, lighting and fictional signage. The design still needs a measured district blockout, detailed surrounding façades and additional fit-outs before it can represent the full mixed-use development.

## Shared world and engine audit

On the tested Hialeah pin, VICE exposes the production Blender exporter, static GLB staging, PBR material cooks, spatial World regions, stable entity IDs, Jolt collision and capsule controllers, imported animation, rigid vehicles and spatial audio. The rendering path has tiled and meshlet culling, geometry residency, texture streaming infrastructure, probes, ray GI and reflections, temporal filtering and shadow telemetry. This slice uses the existing project cooker, triangle and material parity checks, dense indexed PBR, blended glazing, light components, separate colliders and the native environment cooker. Dense geometry and stable resident byte counts in this small scene cannot establish seamless streaming across a district.

The external bundle holds `scene.glb`, `scene.vice.json`, original material maps, the versioned `district.json` and `runtime-assets/`. The asset sources in `runtime-assets/` have no game module, player spawn or Hialeah bounds. `district_rows` emits VICE World records into a consumer's region and applies an origin translation in metres. Consumer-owned camera, World region, directional light and outdoor sky can remain in place. Choose a region and origin that fit the larger map, then include those rows and stage the referenced assets through the consuming project. Keep source geometry, materials, IDs, placement and collision in this package. A floorplan, portals, multilevel navmesh and streaming-cell splits still need authoring before open-world integration.

CRASHOUT's main branch uses a separate first-block world, a different VICE revision, an explicit build-input list and its own character, vehicle and persistence logic. It will need a compatible VICE pin and a district placement in its authored region layout. A temporary composition of its first-block World and the translated district rows cooked successfully under Hialeah’s VICE revision. CRASHOUT’s own executable and its current engine pin remain unverified for this package.

## Native review

Build VICE targets `vice_cli`, `vice_render_reference` and `vice_world_cooker` at the Hialeah pin. The replay drives the native game module through ordinary keyboard and mouse events at 120 Hz, then checks that the first-person camera reached the café and elevated bridge.

```sh
python -m brickell.verify --build /path/to/brickell-build.json \
  --capture /path/to/vice_render_reference --world-cooker /path/to/vice_world_cooker \
  --bundle /path/to/brickell-bundle --output /path/to/new/native-review
```

[Native evidence](evidence/) records captures and a measured baseline. [Art and engine review](REVIEW.md) records the scope, evidence and gaps.
