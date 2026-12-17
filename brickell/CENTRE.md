# Brickell City Centre exterior study

Run from the repository root with the LFS copy of `brickell/art/arcade.blend`, Blender 4.5, Python 3.11, NumPy and Pillow. Use a new scratch directory and VICE 46cb7df7e32890e40bc144a86ad96d7310d65fb9. The linked arcade file remains intact so the historic benchmark can still run.

```sh
"$BLENDER" -b --factory-startup brickell/art/arcade.blend --python-exit-code 1 -P brickell/art/city_centre.py -- "$SCRATCH/centre.blend"
python -m brickell.package --engine-source "$VICE" --blender "$BLENDER" --bundle-only --blend "$SCRATCH/centre.blend" --bundle "$SCRATCH/bundle"
python -m unittest brickell.test_centre brickell.test_mesh_sharing
```

## Map sources and precision

The new plan uses [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The complete derived plan is in [centre-plan.json](art/centre-plan.json) under the same terms. It includes source way IDs, versions, original projected outlines, clipped construction rings and roof triangles. To refresh with Shapely 2.1+ and pyproj installed, download the XML extract from the source URL in that file and run `python brickell/centre_plan.py extract.osm`. Inspect any changed ways before accepting the new geometry.

The county layer retains 74 envelope parts from [Miami-Dade](https://www.arcgis.com/home/item.html?id=d511e9ebc5aa4f49a23ff5fa2fb99786) and [NOAA LiDAR](https://www.fisheries.noaa.gov/inport/item/76028). New geometry replaces coarse envelopes 862242, 862246, 862249 and 862250. Site XY uses the EPSG 6346 coordinates relative to the existing county anchor. Apply the plan's six numbers as (ax + by + tx, cx + dy + ty). The rotation follows SW 8th. North is approximately Blender +Y and VICE −Z.

The 21 mapped ways include the five primary towers, three podiums, the upper gallery crossing, Solitair, Brickell Heights, SLS Lux and 830 Brickell. Rise, Reach, EAST and the offices use rounded nearby roof returns. Some surrounding heights use mapped values, some use the former county envelope heights and some are design estimates. The gallery follows the T-shaped plan. The suspended glass, fabric blades and crossings follow [Hugh Dutton Associés](https://www.hda-paris.com/project/climate-ribbon-tm-miami-usa/) and [Swire's site overview](https://ir.swireproperties.com/en/ir/presentations/annual_pre16.pdf#page=21).

The new transport layer follows 49 clipped road traces and six Metromover traces. Lane widths, viaduct heights, pier spacing and roof equipment are estimates. Street furniture, the storefront designs, night window patterns, floor spacing, balcony depths and podium levels are interpretive. The original playable gallery, fictional retail interiors, probes and collision boundary remain. Podium cutouts accommodate that route. Detailed roofs, blocked sightlines, the far terrain, grade transitions and all interiors still need field verification. The wider site is scenery. Do not use it as a navigation survey.

The native preview exported 1,699,498 placed triangles and retained 765,490 unique triangles after mesh sharing. Source and GLB triangle counts agree. Strict geometry admission remains open with 180 degenerate triangles, 12 degenerate UV triangles, 285 tangent corners over 15 degrees, 588 handedness mismatches and 460 triangles without verified tangents.
