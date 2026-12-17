# Fictional gallery bridge art review

This is a bounded art-only option for one atrium vignette. It is not a real floor plan, access survey, or gameplay change. It is independent of the separate ribbon, glass and skyline drafts. You can use an existing mapped Blender copy with or without the draft canopy; nothing applies during ordinary builds.

- One low-profile folded fascia with bronze joints, a shaded honey-oak underside and a restrained warm-colored reveal, following the existing fictional bridge.
- Three defined understory groups stay inside one existing soil bed. No new floor obstacles, changes to old geometry, colliders, lighting objects or engine pin.
- A fixed eye-level camera compares both versions under the same lighting and lens. The neutral view uses Blender Workbench for shapes; the shaded view uses Blender CPU Cycles with identical review-only lights/settings. This preview is not proof of VICE shading, performance or playability.

Use an existing mapped source blend. The generator refuses moved/missing art anchors, duplicate application and pre-existing output files. All capture settings are temporary and are applied after any requested preview blend is saved.

    blender --background "$MAPPED_BLEND" --python-exit-code 1 \
      --python brickell/art/test_gallery_bridge_review.py
    blender --background "$MAPPED_BLEND" --python-exit-code 1 \
      --python brickell/art/gallery_bridge_review.py -- \
      --apply --save-preview /tmp/gallery-preview.blend
    blender --background "$MAPPED_BLEND" --python-exit-code 1 \
      --python brickell/art/gallery_bridge_review.py -- \
      --capture /tmp/gallery-before-neutral.png --treatment neutral
    blender --background "$MAPPED_BLEND" --python-exit-code 1 \
      --python brickell/art/gallery_bridge_review.py -- \
      --apply --capture /tmp/gallery-after-neutral.png --treatment neutral

Repeat the last two commands with new paths and **shaded** for the matched material/lighting pair. Review renders are not part of the game package.
