# Isolated authored scenery collision review

This is a separate opt-in scratch fixture, **not included in the playable/native preview**. Run it only after the exact legacy curb visual review, which already hides the two old planter decorations and shortens the three isolated decorative rails. The scene must match the five original authored markers and the exact visible rail stubs; any missing or changed visual ownership fails before mutation.

The two independently owned hidden planter markers are removed. Each of the three retained rails keeps its name, stable World identity, axis, width and height, and is shortened only to the matching off-asphalt art interval. The remaining sidewalk planter, all floors, untouched rail tie-ins, road, art meshes, lighting and cameras remain unchanged. The large foreground sidewalk floor volume is **not** one of the five markers and remains unchanged.

The local test uses the actual emitted VICE static box transforms from `handoff.pose` and `package.boxes`, then independently builds CPU box-query fixtures. Two exact IDs are absent, three exact IDs are shortened, and 163 other rows remain identical. Of 38 probes into the former baselines, 37 are clear after the adjustment and one hits the intentionally untouched, visibly matching limestone podium pier. All six authored visible pier faces are checked. Twenty-seven retained rail, planter and floor tests preserve the first-hit ID and distance. The tool also rejects the wrong original marker or an unreviewed visible planter. This is box-geometry proof, not an engine-cooked Jolt/capsule playtest.

```sh
blender -b legacy-curb-visual-only.blend --python-exit-code 5 \
  --python brickell/art/test_legacy_scenery_collision_review.py
blender -b legacy-curb-visual-only.blend --python-exit-code 5 \
  --python brickell/art/legacy_scenery_collision_review.py -- --output isolated-scenery-review.blend
```

No game launch, default changes, live assets, native signoff or production integration. Do not treat the optional five-marker repair as reconciled broader roadway collision.
