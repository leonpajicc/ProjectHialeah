# Far skyline context review

The far shoulder behind the paired signature façades reads like one generic
vertical block. This art-only overlay proposes a single, subordinate tall form:
a narrow cool shaft, offset terrace shoulders, separately grouped balcony bands
and two restrained zinc mullions. It stays inside the old proxy's exterior
bounds and does not close the center of the sky gap. It is not a proposal to
rebuild an entire district or identify the replaced envelope as a real tower.

Exterior inspiration: [Revuelta on Brickell's balcony rhythm][revuelta] and
[Arquitectonica's mixed-height Brickell City Centre context][aq]. Geometry and
materials are original. This does not contain reference imagery, interior or route
data; it does not alter the site plan, collision, gameplay, or engine pin.

Review only: start with the hydrated source and run the ordinary exterior
assembly, optionally with the ribbon review. Apply any paired façade and
ground-edge overlays, then this layer before setting preview cameras. The
overlays have distinct targets and can be applied in either order after the
exterior assembly. The skyline code hides just its existing named art proxy in
the review copy; no tracked scene or exporter is changed.

    blender -b assembled-context.blend --python brickell/art/skyline_context_review.py -- --output /tmp/context-review.blend
    python -m unittest -v brickell.test_skyline_context_review

For a matched render use identical camera, frame, lighting and other overlays.
Check both a south-facing skyline view and an opposite close view: the near
paired façades and canopy must remain fixed. This is an offline structural look
test, not native runtime or final lighting evidence.

[revuelta]: https://revuelta.com/shaping-miamis-skyline-with-ugo-colombo-luis-revuelta/
[aq]: https://arquitectonica.com/architecture/project/brickell-city-centre/
