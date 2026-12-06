# Redland production-art revision

Redland's existing World is the engineering blockout. The production-art branch uses a separate source directory and cook. Keep the locked `06333d2` World and the engineering tape, cameras and frame settings available for controlled rendering comparisons.

## Landscape and west service access

The work here extends visible terrain beyond all four edges while preserving the original 200 × 200 m playable boundary and its existing colliders. The adjoining orthophoto and elevation are real public survey data from the agricultural district west of Homestead. The in-game site is fictional. The composited apron preserves the local grass scan at foot level. Beyond it, field rows, canals, shade structures and property patterns come from the aerial photo. The production camera uses a 440 m far plane. This change neither adds playable land nor changes the frozen benchmark lens.

The western service access continues into a narrowing maintenance track with separate shoulders. Three original tree locations beyond the collision perimeter are grounded on the same terrain sampler used to write the mesh. Twelve authored middle-distance placements form an irregular west-side grove using the current tree library. Repetition and sparse canopy remain visible because the stock is limited.

The south bridge landing has a separate authored placement for the existing royal palm. Blender moves the complete assembly 5.6 m east, then samples the bank height at the new location. The isolated canal overlay installs the palm's leaflets, trunk, rings, rachises and crownshaft together and rejects exports that move additional palms.

Generate the immutable World with the existing Redland preparation workflow. From this branch, populate a fresh production source using the generated `world-assets` directory from that separate checkout.

```sh
python3 -m unittest redland.production_art.test_landscape
python3 -m redland.production_art.landscape /path/to/frozen/redland/world-assets redland/world-assets
vice project build redland/redland.viceproj > production-build.json
python3 -m redland.production_art.review --build production-build.json \
  --world-cooker /path/to/vice_world_cooker --capture /path/to/vice_render_reference \
  --output production-review --walk
```

To include the palm move when preparing source from Blender, use `redland.prepare_world --production-layout` with the usual asset and engine arguments in a source checkout. Then pass that generated source through the landscape command above. To apply only the palm change to an already verified frozen cook source, pass `--canal-export /path/to/canal/assets` to the landscape command. This takes the VICE canal asset export generated from `redland/art_review/build.py --canal-site --production-layout`, through `redland/art_review/export_vice.py --canal-site`.

Keep the frozen source available while cooking. Assets are hard-linked where the filesystem permits and copied otherwise. The tool explicitly rejects reusing an already prepared production source or an existing output. To edit inherited art after forking, replace each file or copy it off the link first. The script builds the production output in a temporary directory and only publishes it after terrain, textures and World placement edits succeed.

## Source and provenance

Both raster exports use EPSG:26917 with the same metre extent, `546350,2820650,548750,2823050`. Game X is eastward, game Z southward. Relief is relative to the sampled center and ties to the inherited grade near the play boundary. The orthophoto is mixed with the existing scan near the boundary. It is not used as a source for copied residences, facades or individual vegetation assets.

- USDA National Agriculture Imagery Program RGB orthophoto, through [USGS National Map NAIP](https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer), downloaded as a 2048 × 2048 JPEG.
- USGS 3DEP bare-earth elevation, through [The National Map elevation service](https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer), downloaded as a 301 × 301 floating-point GeoTIFF.
- Miami-Dade County photography of nursery operations, rural roads, homes and waterways informs site composition. [Agriculture & Rural Area Study, photo sheets](https://www.miamidade.gov/planning/library/reports/charrette-report-agriculture-study.pdf#page=21)
- A working Redland nursery and the historic Caves Residence provide references for service circulation and residential scale. [Redland Farm Life](https://www.lawnandgardendirectory.org/redland-farm-life.aspx) · [Miami-Dade historic designation](https://www.miamidade.gov/govaction/legistarfiles/Matters/Y2025/250940.pdf#page=60)
- Select future species and planting structure from documented South Florida patterns. [UF/IFAS Florida windbreak species](https://edis.ifas.ufl.edu/publication/FR286/pdf#page=6) · [UF/IFAS South Florida tree tables](https://edis.ifas.ufl.edu/publication/FR164/pdf#page=66)

The ortho SHA-256 is `7cb8ad2e30fec4af307852305fe7ea9b8294585dfdafc6833171ae87267ed8fc`. The elevation SHA-256 is `8dab628f3ccdf53c86eefd2ba39e1570900dcd17181740e7d7db5a7d33502263`.

## Original modelling requirements

| Area | Required asset or authored work | Native acceptance view |
| --- | --- | --- |
| Packing and receiving | One complete CMU service building kit with slab and foundation, parapet and coping profiles, roll-up loading doors, dock edge, flashing, downspouts, conduits and exterior light fixtures. Author worn paint, dirt and repairs on physically meaningful surfaces. | Walk from the service road up to the door, into receiving, and around the rear elevation. Check collision, ceiling and loader clearance. |
| Shade house and propagation | A regionally plausible aluminum and galvanized steel frame with footings, tensioned shade fabric, irrigation runs, benches and commercial stock. Build a complete bay and an end bay with visible joining hardware. Author clean and weathered modules. | Walk beside and under the shade structure. Confirm stable shade fabric and foliage coverage in motion and a readable irrigation/service route. |
| Residential frontages | Two original single-story South Dade house models with different setbacks, entries, roof and eave construction, gutters, shaded porches, utilities, foundations and yard transitions. Provide complete elevations and at least one furnished accessible interior. | Approach each house from the service loop, walk around both side elevations, and enter the furnished interior from street height. |
| Interior stock | A receiving set with adjustable racking, pallet jack or dolly, stacked commercial horticultural containers, packing tables, wiring, emergency lighting, skirting, doors and frames. Supply model pivots and collision. | Walk at eye height from outside through receiving in daylight and rain. Check authoring detail at arms' length and the lighting transition at the threshold. |
| Vegetation | Commission regionally correct young and mature sabal palm and live oak variants, slash pine windbreak trees, and lower cover for wet swales versus dry road edges. Include full roots and trunk foot, bark and leaf PBR, scale reference and silhouette-preserving distance variants. | Review ground contact and shared silhouettes from all four boundaries, both canal banks and a moving route. Verify orchard spacing reads as managed land and edge plantings read as naturally grouped. |
| Road, canal and drainage | Author a continuous west-side service loop, roadway crown and shoulders, shallow swales, bridge abutments, culvert ends and transitions to the propagation rows. | Walk both bridge directions, the far field junction, and each connected side route. Review passable slopes, drainage and bridge clearance at foot level. |
| Working boundary | Model a 5–6 m double-leaf service gate and fence returns that make the retained collision boundary legible as a property edge. Build posts, hinges, latch and footing. The CC0 [Poly Haven chain-link kit](https://polyhaven.com/a/modular_chainlink_fence) supplies reference geometry and materials for the panels and posts. | Approach from the service road with a vehicle-width view and follow both fence returns. Confirm that visual circulation, collision and the land visible beyond agree. |

These items require licensed source assets or original modelling. Dimensions must come from site reference materials and circulation needs. Use editable source meshes, UVs and materials, documented license/provenance, collision and native LOD review. The terrain continuation does not accept the current buildings, interiors, foliage library or lighting as production quality.

Native review means walking the whole playable map in day and rain. Include both bridge directions, unload access, side and rear building elevations, interior thresholds, the full west service route, propagation, the residential approach and views outward at every boundary. Use offscreen native captures and repeatable input tapes for comparisons. Supporting photography and Blender work may explain asset intent.

## Northwest service entrance

The northbound west road terminates at a working nursery property line. The frontage uses the authored Poly Haven chain-link panels, posts and latch with their original PBR and wire coverage maps. A signed service gate, returning fence bays and grouped planting place it in the landscape. The visible gate sits on the front plane of the existing boundary collider. Its vehicle approach uses a compacted gravel scan with a pale aggregate grade, a low crown, a widened approach and blended shoulders. The old straight west gravel strip is removed independently of the east and south service roads.

Mature Jacaranda clusters sit on both sides of the approach. Ferns and nursery stock occupy the shaded shoulders and quiet gaps along the fence, clear of the vehicle approach. The Jacarandas' trunks and branches come from the authored Poly Haven model. The production recipe reuses the existing canal canopy mesh and material textures and instantiates the complete trees as aligned parts. To regenerate the compressed opaque mesh derivatives, run `export_windbreak.py` with Blender 4.5.2, the original 1K glTF package, and `--output redland/production_art/reference`. [Poly Haven Jacaranda Tree](https://polyhaven.com/a/jacaranda_tree)

Use a separate output directory for the frontage work. The command verifies the original model and texture downloads against `service-entrance-sources.json`. It takes the World produced by the previous landscape step.

```sh
python3 -m unittest redland.production_art.test_landscape redland.production_art.test_service_entrance
python3 -m redland.production_art.service_entrance \
  --source /path/to/production-landscape/world-assets \
  --output redland/world-assets --cache /path/to/art-source-cache
vice project build redland/redland.viceproj > production-build.json
python3 -m redland.production_art.review --build production-build.json \
  --world-cooker /path/to/vice_world_cooker --capture /path/to/vice_render_reference \
  --views redland/production_art/service-survey.json --output northwest-review --walk
```

Reference layout and operation came from documented South Dade wholesale nurseries. The fence and road surface are authored CC0 materials and geometry, and the site placement, grade and sign are specific to the fictional Redland facility. [Redland Nursery](https://www.redlandnursery.com/) · [Redland Farm Life](https://www.redlandfarmlife.com/) · [Poly Haven fence kit](https://polyhaven.com/a/modular_chainlink_fence) · [Poly Haven scanned gravel](https://polyhaven.com/a/gravel_ground_01)
