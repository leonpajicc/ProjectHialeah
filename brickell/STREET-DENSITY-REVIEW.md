# Coordinated sidewalk-density art review

One reference-facing exterior block on the existing integrated Blender stage. Uneven mature and smaller tropical crowns, darker broadleaf/low planting, different stone bed sizes, and two integrated slat seat details work together on both edges. On the left, the display rhythm continues in actual visual recesses, rather than pasted-on window color. The original facade shape, colorful stripe meshes, wide street opening and distant sightline stay in place. No interiors, access, street surface/traffic, camera, physical/collision/navigation or gameplay are built or moved. The palms are linked from the existing authored repository scene; procedural finishes need no new photographs or external textures.

Stage the **paired exterior façades** and the **tropical street edge** first. This optional layer works atop the separate existing frame, foreground-corner and far-context reviews. The script only releases the next two selected bits of an existing visual shell to add recessed sealed exhibits and cannot apply against a different footprint. The rest of the authored world is unchanged. No production pin change.

    blender --background "$COMBINED_TROPICAL" --python-exit-code 1 \
      --python brickell/art/test_street_density_review.py
    blender --background "$COMBINED_TROPICAL" --python-exit-code 1 \
      --python brickell/art/street_density_review.py -- \
      --apply --save-preview /tmp/street-density.blend

To compare, place the exact preceding tropical edge review script beside this script for its matched capture-only light settings. Render the prior and candidate with the same **--view anchor** or **--view eye** and **--capture /tmp/new-output.png**. These are offline Blender comparisons, not VICE captures or evidence of live gameplay. Matching on-screen central-opening and opposite-view first hits are tested separately; the existing empty travel surface is deliberately not prettified into a different road.
