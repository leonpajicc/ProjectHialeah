# Legacy curb seam: visual review only

In the old authoring scene, low rails and planted boxes were put along an illustrative sidewalk edge. After the mapped street art was added, some of those old props overlapped the visible asphalt. They were not on an upper mall terrace and were present before the paired sidewalk pass.

This opt-in Blender preview uses the mapped asphalt polygons as the overlap mask. It clips only the exact original authored rail boxes that enter that mask, keeps the asphalt-free parts and genuine sidewalk anchors, and hides the two existing road-overlapping visual planters and their own authored foliage. All other original faces, curb and pavement remain. The newer recessed shop and landscape drafts are unchanged.

**The legacy collision boxes are intentionally not altered.** The review logs their existing owners separately. Therefore this is not an in-game traversal fix and must not replace the native/gameplay scene. No routes, buildings, gameplay, transport layout, engine pin or default export are changed.

    blender --background "$EXACT_SIDEWALK_PREVIEW" --python-exit-code 1 \
      --python brickell/art/test_legacy_curb_reconciliation.py
    blender --background "$EXACT_SIDEWALK_PREVIEW" --python-exit-code 1 \
      --python brickell/art/legacy_curb_reconciliation.py -- \
      --apply --save-preview /tmp/curb-seam-visual-only.blend

For a paired eye-level comparison, stage the preceding exact street-density and tropical-edge review scripts beside this one, then use **--capture /tmp/unused.png** with the same input cameras, once without **--apply**, once with. Playback and physics are out of scope.
