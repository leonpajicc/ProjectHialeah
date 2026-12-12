# Brickell public gallery study

This section is modeled inside the existing playable arcade. The prior VICE pavilion is a separate renderer calibration scene. The Brickell study compresses the public gallery into the established game footprint and uses fictional tenants and interiors. The complete survey-based district, surrounding street network and mechanized circulation are outside this revision.

## Architectural controls

| Observed feature | Model and review decision |
| --- | --- |
| Broad curving fabric blades beneath a separate faceted glazed enclosure | Rebuilt the glass grid, steel supports and tensioned fabric as separate editable assemblies. The fabric has continuous curved topology across each blade. The public 340 m overall structure reference describes the whole development. The modeled section is 35.2 m long and retains the study's boundaries. [Canopy designer](https://www.hda-paris.com/project/climate-ribbon-tm-miami-usa/), [fabricator](https://www.permasteelisagroup.com/project/climate-ribbon-at-brickell-city-centre/) |
| Layered galleries with warm soffits, polished balustrades and retail reveal depth | Folded aluminum profiles, joints, oak soffits and light recesses wrap the original decks. Four fictional display bays use modeled jambs, glazed returns and objects behind clear panes. The existing stair, bridge and furnished café remain the traversal anchors. [Public gallery photography](https://www.mpkelley.com/commissions/brickell-city-centre2) |
| Layered tropical landscape and an urban view through the open galleries | Broad-leaf plantings fill the original planters underneath the existing detailed palms. Original modeled street elevations continue through the north opening behind the existing viaduct. The section uses the relationship of gallery, street, and elevated transit as reference. Current exterior parcel alignment still needs survey. [Landscape architect](https://www.archdaily.com/899814/brickell-city-centre-arquitectonicageo), [owner's context plan](https://ir.swireproperties.com/en/ir/reports/ar2023.pdf#page=75) |

## Lighting and portability

The same editable model drives VICE and Cycles. Clear exterior daylight is driven by a directional sun and a licensed HDR sky. Behind the glass and under the western balcony, two linear radiance volumes capture actual rays cast from fixed world locations in the authored geometry. They supply local diffuse bounce and box-projected architectural reflections. They cannot contain the current camera view and never draw as background plates. VICE selects the volumes only under the corresponding clear sky and chooses forward-glass probe weights at the draw's actual world bounds rather than at the Blender object origin.

The neutral district writes the probe entities, authored half extents, eligible sky resource and radiance textures alongside the geometry, materials and collision. A consumer can place the same composition with a translated origin. CRASHOUT still needs its own integration run with the updated VICE revision and an authored matching sky resource.

The exterior proportions and public character were reviewed against photographs. The native capture still shows a uniform distant skyline, coarse fine-edge coverage and incomplete dynamic reflection and bounce. The high-fidelity and exact geographic targets remain open. The photos are reference-only and [the reference register](sources.json) records acquisition and use.

## Measured native review

VICE captured the arrival, bridge, café, changing weather and camera translation at 1280×720 on an Apple M2 Pro. The café and bridge replays reached their destinations. The neutral package also cooked as 672 entities under a translated origin in a fresh World. Dense staging recorded 212,462 unique and 1,187,068 placed triangles. Median arrival render time was 73.74 ms.

The held-camera controls showed 1.34 display levels of temporal deviation in the shaded stone-column patch. Disabling diffuse rays reduced it to 0.02 levels and raised the same patch from 135 to 218 mean display levels. Changing the sun shadow path left that patch near 1.34 levels. This isolates residual shaded grain without treating unoccluded ambient fill as the final look. The local volume control changes color and localized reflectivity, while the moving camera still exposes thin-edge instability. The Cycles review uses Blender's AgX display and the native image uses VICE's display transfer.

[VICE arrival](evidence/reference-arcade/native-arrival.jpg), [same camera in Cycles](evidence/reference-arcade/cycles-arrival.jpg), [native camera translation](evidence/reference-arcade/native-motion.jpg), [native bridge](evidence/reference-arcade/native-bridge.jpg), [native café](evidence/reference-arcade/native-cafe.jpg), [measurements](evidence/reference-arcade/measurements.json).
