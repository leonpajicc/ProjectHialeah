# Isolated exterior sidewalk overlay review

This opt-in Blender pass removes a legacy paving **render** overlap from one fixed exterior comparison. It does not edit the mapped asphalt, paint, curb, other sidewalk or apron meshes, or any collision marker. It does not change the default authoring/export workflow. The result is not a playable build.

The broad foreground strip was the top of one old sidewalk slab, not another planter. The script uses that slab's exact unchanged authoring marker to identify a single upward visual face, subtracts the union of existing asphalt surfaces within it, and interpolates every retained UV. The experiment that subtracted the top alone exposed a thin side of the same box. The final comparison also removes only the two same-owner side fragments where their original visual concrete was above and directly over the existing asphalt. All below-asphalt and off-asphalt original side material is retained, with the authored UV. Nothing is repainted or filled with new street geometry.

Verified on the mapped fictional scene with the #44 and #46 static art reviews already applied:

- 151.83032 of 167.30000 m² of the old sidewalk top retained (90.75%).
- 0.70982 m² of above-asphalt side removed; 26.99218 m² of the two original sides retained.
- Independent XY samples agree with the exact subtractive mask. The fixed eye view correctly hits existing asphalt/paint through the reviewed strip and preserves the nearest sidewalk. No native renderer proof.
- All 168 original collision markers are unchanged. The larger legacy floor box remains and remains outside this visual review. The separate scenery-collider fixture is not included.

```sh
blender -b mapped-review.blend --python-exit-code 5 \
  --python brickell/art/test_sidewalk_overlap_clip_review.py
blender -b mapped-review.blend --python-exit-code 5 \
  --python brickell/art/sidewalk_overlap_clip_review.py -- --output sidewalk-review.blend
```
