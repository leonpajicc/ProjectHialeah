# Brickell slice review

## Architecture and rendering

Public street approaches, open retail terraces, curved shading foils and the faceted glass skin informed the Blender study. The road approach, bridge and café are original designs. The café is the furnished, walkable interior. The higher galleries, office fronts, towers and elevated transit provide architectural context.

An early Blender review caught coplanar glazing that went black at grazing incidence. The export now uses glass with thickness. Native review then found that the café floor reflected ceiling lights too strongly and the interior was darker than the Blender reference. Increased terrazzo roughness and authored fill lighting reduced both discrepancies. The stair replay reached the landing but initially turned before clearing its rail. The revised replay now continues across the bridge. See the [native café](evidence/native-cafe.jpg), [native bridge](evidence/native-bridge.jpg), and [Blender café review](evidence/blender-cafe.jpg).

Native glass uses VICE's blend approximation. It does not reproduce the refraction in the Blender reference. Speckling and view-dependent reflections remain apparent on the pavement, soffits and shaded tower panels. The prototype uses original 512-pixel surface maps. The atrium also exposes façade repetition, sparse distant context and limited planting variation. The visual and texture targets in the [project asset standard](../docs/ASSET_STANDARD.md) remain open.

## Native validation

Release VICE revision `3a28809e30c8c61b864e7cab9bc0eb6df60bda87` on an Apple M2 Pro with 16 GiB unified memory. The Metal reference player rendered at 1280×720 at fixed exposure after 24 warmup frames. The arrival measured 90 additional frames without image readback. Traversal sampled once per simulated second and recorded 15 frames for the bridge and eight for the café. Their frame-time sample sizes are too small for performance gates.

| View | Median render | p95 render | Median GPU |
| --- | ---: | ---: | ---: |
| Arrival | 73.69 ms | 77.84 ms | 69.43 ms |
| Stair to bridge | 67.54 ms | 76.70 ms | 63.48 ms |
| Walk into café | 69.15 ms | 76.41 ms | 64.60 ms |

At the clear arrival, the renderer reported 11.5 MiB of resident geometry and 24.0 MiB of resident textures. Metal allocation was about 337.7 MiB and peak process RSS was about 109.8 MiB. These counters can overlap on unified memory. VICE reported a median of five legacy color draws and 2,973 GPU cluster candidates. The legacy counter excludes the indexed PBR path, so these figures do not give a total draw-call count. Resident geometry and texture bytes stayed flat in the sampled route. The scene uses one region and does not establish district streaming, culling efficiency against larger inputs or an optimization win.

The audited GLB contains 115,080 unique triangles and 232,846 placed triangles including repeated meshes. Evaluated Blender triangle counts and material assignments matched the GLB. The cooked map traversed the café entrance and the bridge with live Jolt collision. See the [native report](evidence/native-report.json) and CSVs. Held-camera native captures cover [clear daylight](evidence/native-arrival.jpg), [sunrise](evidence/native-sunrise.jpg), [sunset](evidence/native-sunset.jpg), [overcast](evidence/native-overcast.jpg) and [night](evidence/native-night.jpg).

## Remaining project gates

The full district, broader interiors and higher floors require further art and level design. Validate the rest of the skyline against qualified dated references and a geospatial blockout. Material work needs higher-resolution surfaces, better foliage and real-time glass with controlled comparison against Blender. These lighting presets do not validate rainfall, wet transitions, exposure adaptation or temporal stability.

Remaining simulation work includes circulation equipment, doors, navigation meshes, pedestrians, traffic, environmental audio and persistence. Open-world work includes region and streaming-cell authoring, interior visibility and a CRASHOUT integration build. Performance work needs total draw and streaming attribution and paired measurements against this baseline. The full district target and AAA visual acceptance remain open.
