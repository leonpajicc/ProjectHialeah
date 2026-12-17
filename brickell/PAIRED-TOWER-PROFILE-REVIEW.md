# Paired tower profiles review

Optional independent refinement after the paired façade art study. The three
visible bodies keep their pre-existing positions, base and top elevations and
visual band counts. Continuous curved upper plates, distinct taper schedules
and individual rail projections make the crowns legibly different at distance.
Only the already applied thin silver cap of the near SLS Lux podium corner
changes; the original colored slat meshes, display modifications, physical
geometry, and landscape are retained.

References: [Arquitectonica's Brickell Heights photographs](https://arquitectonica.com/architecture/project/brickell-heights/) and
[their SLS Lux exterior](https://arquitectonica.com/architecture/project/sls-lux/).
Dimensions and exact storeys aren't represented as surveyed. The new models
use the existing plan and art height assumptions.

On a copy after the paired exterior facade review, with its exact plan:

    blender -b paired-exterior.blend --python-exit-code 7 --python brickell/art/paired_tower_profile_review.py -- --plan brickell/art/centre-plan.json --output /tmp/paired-profiles.blend

The Blender test compares preserved decorative surfaces, scene identity, all
three crown silhouettes in an oblique camera, the street anchor and complete
unchanged opposite camera ray samples. It requires the normal two exact exterior
review cameras in the scratch file. Only exterior art is emitted, with no change
to runtime settings, pins, actual access or collisions.

    blender -b paired-exterior-with-optics.blend --python-exit-code 7 --python brickell/art/test_paired_tower_profile_review.py -- brickell/art/centre-plan.json
