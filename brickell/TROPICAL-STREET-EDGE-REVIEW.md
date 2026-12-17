# Partial tropical street-edge review

One visual frontage and two adjacent decorative planted groups. The silver returns, bronze framing and glazed display recess have physical visual depth instead of a flat tint; they are sealed fictional displays, not an access plan. Three varied palm crown heights and lower foliage share two asymmetrical beds on the existing apron. The housing is limited to four rectangular pieces of exterior cladding in the separate paired-façade preview. All other parts of that visual shell, the colored stripe meshes, all physics/collision objects, and every other original scene object stay in place.

Stage the existing mapped canopy and the **paired exterior façades** review first. The optional foreground-corner, diagonal-frame and far-context drafts are compatible: none of them writes this art shell. This script aborts on a missing or changed paired shell/ground surface. No generator, engine pin, lighting, route or gameplay behavior is changed.

    blender --background "$PAIRED_PREVIEW" --python-exit-code 1 \
      --python brickell/art/test_tropical_street_edge_review.py
    blender --background "$PAIRED_PREVIEW" --python-exit-code 1 \
      --python brickell/art/tropical_street_edge_review.py -- \
      --apply --save-preview /tmp/tropical-street-edge.blend

For visual review, add **--capture /tmp/unused.png --view anchor --treatment shaded**, once without **--apply** and once with it or with the saved preview. The **oblique** crop shows the recess depth. A third non-editing **reverse** camera and the central band of the anchored view are checked with actual scene ray hits. Review-only sky and lens settings are applied after saving any preview scene and are identical on both sides of each pair. This is not a native or district-wide validation.
