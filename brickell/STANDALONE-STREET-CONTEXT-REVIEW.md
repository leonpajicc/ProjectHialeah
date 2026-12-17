# Optional street context for the standalone canopy study

A non-playable exterior art add-on, separate from the bridge/roof changes. Start with the standalone canopy .blend. The stage must provide the original ten simple display panels, known sidewalk supports and empty physics. Wrong/partially modified inputs are rejected.

The ten obvious monochrome orange cards are replaced with physical closed display recesses. Angled views expose real sill and lintel depth, narrow mullions and a backing plane, with an asymmetric mix of unbranded abstract objects, textile and ceramics. Small interior emissive fixtures give selected bays local dusk details without changing the original lighting rig or turning entire panes into light cards. Original palms are unchanged: the added plants are low leafy fills rooted only in the inherited soil beds. A timber bench, a contrasting stone seat, compact receptacles and a plain original decorative plaque are supported by the existing apron. No brands, imagery, people, vehicles, door layouts, functional storefronts or routes.

The optional pass changes exactly the 60 placeholder faces in the existing lower façade and adds four non-physical meshes. Existing road, paving, landscape base, roof, crossing, upper architecture, camera/world/light settings and all surviving façade geometry and UVs are unchanged.

- Actual Blender 4.3.2 tests 2/2 on the standalone v1 and v2 scenes. 210 exact unchanged road samples. Four new kits independently visible in the same frozen wide view, 162 rooted planting groups and 11 fixture support probes.
- Isolated normal VICE 46cb7df7 Blender exporter + material/strict mesh admission: 4/4 placements and 7,248/7,248 source/glTF triangles, 19 materials in 34 chunks, no strict geometry failures. The existing glTF tangent-stream handling warnings are expected. Not a native renderer or playable result.
- Wide and close daylight and wide blue-hour A/B use identical v1 cameras and lighting. These are component proofs only, not a completed city scene.

```sh
blender -b standalone-canopy.blend --python-exit-code 5 \
  --python brickell/art/test_standalone_street_context_review.py
blender -b standalone-canopy.blend --python-exit-code 5 \
  --python brickell/art/standalone_street_context_review.py -- --output standalone-street-preview.blend
```
