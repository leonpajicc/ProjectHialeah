# Standalone exterior canopy art study

This creates a **fresh, deliberately non-playable Blender scene**. It does not
replace the existing crossing, floor solids, art, materials, collision, cameras,
paths or routes in the district. Only coarse original exterior artwork exists
in this scene: a freestanding glass-and-beam canopy silhouette, one unified
truss-edged scenic crossing, simple closed glazing, foliage, and backdrop
towers. No interior, routing or gameplay nodes are included.

The study addresses the order of the exterior shapes: pale, broad bowed ribs
and a thinner dark grid against visible sky; genuine space below that roof and
above one pale diagonal assembly; one continuous dark underside with a separated,
transparent guard. The deeper single shell has a finished graphite chamfer,
broad pale diagonal sections in front of a shallow, closed fictional glazing
backdrop, a thin clear upper band and a few localized recessed lamps. The
artwork behind the diagonals is not a usable room or real site layout. A new
near-grade bed detail does not turn into a road or foreground rail. Light
treatment in the standalone view is illustrative.

Primary references for the general visual vocabulary: [project architect](https://arquitectonica.com/architecture/project/brickell-city-centre/),
[canopy fabricator](https://www.permasteelisagroup.com/project/climate-ribbon-at-brickell-city-centre/),
and [public owner street view](https://swirepropertiesusa.com/wp-content/uploads/2024/02/2024-New-Tenant-Announcement-HM-Final-1.pdf#page=1).
All curves and materials here are original; no reference photographs or specific
retail signage are reused. This is not an as-built model or survey.

    blender -b --factory-startup --python-exit-code 7 --python brickell/art/exterior_canopy_art_bay.py -- --view wide --treatment day --output /tmp/canopy-art-study.blend --capture /tmp/canopy-art-wide.png
    blender -b --factory-startup --python-exit-code 7 --python brickell/art/exterior_canopy_art_bay.py -- --view close --treatment blue --capture /tmp/canopy-art-close-blue.png
    blender -b --factory-startup --python-exit-code 7 --python brickell/art/test_exterior_canopy_art_bay.py

Check both street-facing angles from identical optics in related work.
Tests require open sky rays in the gap, match Blender and ordinary VICE
architectural glass alpha, limit triangles and ensure no game objects or
existing scene changes. The runtime tool can verify this static mesh/material
handoff independently without treating it as a playable package. Approving
the isolated scene does not justify hiding the real supporting deck solids in
the existing art.
