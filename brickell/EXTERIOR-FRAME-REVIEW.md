# Opt-in exterior form review

This is an architectural silhouette study, not an interior/access plan or a route. It represents one missing visible cue: a pale diagonal frame below an independently modeled glass-and-textile canopy. It does not build a deck or walkable bridge. One 80-face decorative mesh is attached to opposing visual podium faces. No existing geometry, transport, physics, gameplay, cameras, lighting, VICE pins or default generator code changes.

Two distinct fixed review angles matter: the canopy-facing view should show the pale open diagonals below the existing roof and preserve the lower street opening; the other view should keep the opposing striped podiums and sky corridor uncluttered. The fixture checks actual first-hit geometry, not just an object's bounds in the view frustum.

Start with an existing mapped scene. The commands leave the source untouched. The optic settings for review images are not saved to the preview scene.

    blender --background "$MAPPED_BLEND" --python-exit-code 1 \
      --python brickell/art/test_exterior_frame_review.py
    blender --background "$MAPPED_BLEND" --python-exit-code 1 \
      --python brickell/art/exterior_frame_review.py -- \
      --apply --save-preview /tmp/exterior-frame-review.blend

For the two paired images, run the script with these additions once with and once without **--apply**. Use unused paths each time:

    --capture /tmp/canopy-comparison.png --view canopy
    --capture /tmp/striped-comparison.png --view striped

This verifies a deliberately isolated exterior form in Blender. Materials, night captures, native VICE and the wider layout remain separate checks.
