# Redland canal art review

A Blender Cycles study of the existing canal crossing and pump house. The view looks downstream from the service path at walking height. It uses scanned ground cover, branches and shoreline rocks, a layered terrain surface, cast-concrete bridge construction, and a closed dielectric water volume. The area is an art review scene. The existing playable Redland World remains the engineering fixture.

## Reviews

| Review | Evidence and acceptance |
| --- | --- |
| Art | Review the full frame and close crops against South Florida canal photography. Check canopy and palm silhouettes, layers of ground and shore vegetation, irregular grading and surface transitions, buildable structures, material scale and microdetail, believable shore contact and water color, and background depth. The frame must plausibly read as a photograph. |
| Rendering | Once art passes, use the same scene, materials, lighting, camera, exposure, display transform, and output resolution in Cycles and VICE. Compare linear buffers where practical, and review shadow, reflection, foliage, and atmospheric stability during a native camera move. Report hardware and frame times. Document any material feature mapped approximately. |

Art acceptance remains open. The palm crowns and some repeating embankment details still read as authored models. The path margins and distant planted edge need more variation and integration. The scene is available for art review in Cycles. Native renderer comparison starts with an accepted art revision. The Blender terrain blend and foliage opacity must then be mapped to equivalent VICE material inputs, and the water volume and atmospheric extinction must be included in the technical comparison.

## Reproduce

Run these commands from the Hialeah repository root with Blender 4.5 LTS. The cache uses verified source checksums and can live outside the checkout. The render uses Metal where available. Add `--cpu` to use the CPU.

```sh
python -m redland.art_review.fetch_assets --output /path/to/cache
blender -b --factory-startup --python-exit-code 1 --python redland/art_review/build.py -- \
  --assets /path/to/cache --output /path/to/redland-art-review.png --size 1600 --samples 128
```

Add `--blend /path/to/redland-art-review.blend` for an editable scene with packed source images. The build uses one metric coordinate system and a fixed seed for the art layout. The Cycles review uses AgX at +0.27 stops. These are art review settings and are recorded for any later matched rendering comparison.

## Sources

- The canal photography reference is Figure 5 of the [Caloosahatchee East and Clewiston Watershed Master Plan](https://portal.floridadisaster.org/mitigation/MitigateFL/External/Watershed%20Planning%20Program/2022%20Cycle%20Documents/Phase%20I%20Watershed%20Master%20Plans/Caloosahatchee%20East%20-%20Clewiston%20WMP%20-%20June%202021.pdf#page=17). The scene is original, with the reference used for the mix of open banks, rock and mature vegetation.
- Poly Haven asset sources include [Grass Bermuda 01](https://polyhaven.com/a/grass_bermuda_01), [Grass Medium 02](https://polyhaven.com/a/grass_medium_02), [Fern 02](https://polyhaven.com/a/fern_02), [Jacaranda Tree](https://polyhaven.com/a/jacaranda_tree), [Coast Rocks 05](https://polyhaven.com/a/coast_rocks_05), [Root Cluster 01](https://polyhaven.com/a/root_cluster_01), and [Dry Branches Medium 01](https://polyhaven.com/a/dry_branches_medium_01).
- Surface sources are [Grass Ground](https://polyhaven.com/a/grass_ground), [Brown Mud Rocks 01](https://polyhaven.com/a/brown_mud_rocks_01), [Grass Path 3](https://polyhaven.com/a/grass_path_3), and [Dirty Concrete](https://polyhaven.com/a/dirty_concrete). Lighting uses [Kloofendal 48d Partly Cloudy Pure Sky](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky). The Poly Haven sources use [CC0](https://polyhaven.com/license).
- The mid-distance study uses Mint's [Sabal Palmetto Tree](https://mint.gg/free-3d-models/sabal-palmetto-tree), released under CC0. It was adjusted for scale and trunk proportions and still needs an art replacement before acceptance.
