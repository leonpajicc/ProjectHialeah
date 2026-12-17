# Isolated pavement appearance review

This optional Blender-only authoring pass targets the narrow black stripe in the fixed exterior eye-level review. It is not a change to a street layout, lane placement, walkable surface, or collision. It does not adjust the camera, exposure, daylight, roads, sidewalk objects, road-paint mesh, or the default district build.

The affected mapped asphalt panel has equal-height overlaps with both neighbors (3.381 and 3.288 m² in the audited scene). The script locates exactly those three original art faces by geometry signature, refuses unmapped or moved source meshes, verifies the overlaps and adjacent paint/curb clearance, and adds two surface-only caps with copied asphalt UVs. Both caps stay inside the audited middle panel and only 3 mm above it. The extra 25 mm at each overlap boundary protects the cap edge; the original road stays intact underneath. No material is reassigned globally.

Run only against a separate output, with Blender 4.3.2 verified locally:

```sh
blender -b mapped-review.blend --python-exit-code 5 \
  --python brickell/art/test_pavement_overlap_review.py
blender -b mapped-review.blend --python-exit-code 5 \
  --python brickell/art/pavement_overlap_review.py -- --output asphalt-review.blend
```

The foreground elevated legacy sidewalk band is a separate issue. Its broad visual slab has the same ownership as an existing static sidewalk volume, and only a minority of its footprint overlaps new mapped asphalt. Hiding the slab or repainting lanes across it would remove or conceal valid sidewalk. The original mapped roadway uses independent nominal-width strips and separate dash phases, not a continuous, physically reconciled road surface. The exact #44 fixture still has its old static scenery volumes; this preview does not repair street layout or make that fixture playable. Neither a cooked game run nor native appearance is established here.
