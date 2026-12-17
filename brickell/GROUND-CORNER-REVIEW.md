# Opt-in ground-level corner review

In the wide view towards the opposing towers, the large close blank wall on the right comes from the small standalone foreground **South restaurant** art mesh, not the podium behind it. This bounded study replaces two exterior faces with shallow lit-looking display bays, pale corner returns, dark metal frames, and recessed planting varied in height. The custom cladding and planters do not project past the original block outline. The displays are fictional, sealed scenery and have no modeled access.

The source mesh's roof, its other sides, and the rest of the mapped scene are preserved. No buildings, roads, gameplay camera, walkable spaces, physics, collision, navigation or engine lock changed. This does not modify the other independent art drafts.

Test and stage on a current mapped Blender copy:

    blender --background "$MAPPED_BLEND" --python-exit-code 1 \
      --python brickell/art/test_ground_corner_review.py
    blender --background "$MAPPED_BLEND" --python-exit-code 1 \
      --python brickell/art/ground_corner_review.py -- \
      --apply --save-preview /tmp/ground-corner-review.blend

For paired Blender checks, use clean previews and the same **--view wide** or **--view near** on both sides, with **--apply** only for the candidate. The **reverse** viewpoint does not pick up the added mesh. Each use of **--capture** needs a new **.png** path. This is an offline art comparison, not a native visual, lighting, or route validation.
