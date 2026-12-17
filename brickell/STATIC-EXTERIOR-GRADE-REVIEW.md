# Small non-playable exterior grade review

This is a distinct artist preview from the two-sided planted treatment. Start with the existing mapped static exterior and the #44/#46/#47 visual fixes, not #50. The old foreground model shows two short steel rail ends and an exposed low survey placeholder; the visible public-scene cue is a continuous paved approach with landscaping behind its edges.

The script adds a localized apron over the confirmed original faux low ground, at the height of its surrounding art paving. It subtracts original asphalt, legacy paving, marks, curb support and neighboring finished surfaces from the exact footprint. It only clips the affected spans and one matching post per end from the two existing *visual* rails. It preserves the original center and opposite paving, original asphalt/marks, surrounding rail pieces, any structure and all 168 authored collision markers. The old collision no longer agrees with this art variant; this preview is non-playable and not a native or production configuration.

Verified with Blender 4.3.2 on the actual artist stage:

- 21.67153 m² supported new visual apron with 51 probes on the exact old low survey surface, and zero positive-area overlap with protective masks.
- The matched full-width eye camera no longer sees either old rail end. Low survey coverage in the near-left band falls from 288 sampled hits to zero; the four middle bands retain their original owner counts.
- The other low survey areas farther up the block stay unchanged. This is not survey alignment, a representation of real access, or a district-wide grade change. Any separately labeled illustrative street-height view is not the matched before/after.

```sh
blender -b static-foreground-review.blend --python-exit-code 5 \
  --python brickell/art/test_static_grade_bay_review.py
blender -b static-foreground-review.blend --python-exit-code 5 \
  --python brickell/art/static_grade_bay_review.py -- --output static-grade-review.blend
```
