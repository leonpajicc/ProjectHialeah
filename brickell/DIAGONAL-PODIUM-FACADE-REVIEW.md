# Diagonal podium façade review

The nearest glazed podium wings used a large beige foreground band and many
small, randomly colored narrow window bays on every level. This optional art
variant replaces only the proven repeated vertical skins on the two existing
exterior faces. They read as grouped dark reflective glazing, shallow recessed
returns and narrow satin-silver rainscreen strips with real segmented seams.
The dark backing is closed scenery, not an interior.

Architectural appearance references: [the architect's Brickell City Centre
gallery](https://arquitectonica.com/architecture/project/brickell-city-centre/),
especially their photographed pale seams, dark storefronts and depth at glazing
edges, and [the developer's oblique exterior](https://swirepropertiesusa.com/wp-content/uploads/2024/02/2024-New-Tenant-Announcement-HM-Final-1.pdf#page=1).
No photography, wayfinding, or measured site data is incorporated.

The two original bridge deck solids are not touched. Part of the discrepancy
with the photograph is the two deep original slabs viewed from below, not the
front cladding. Deleting them would remove original structural surfaces and an
existing planter support; the facade pass does not attempt to restore that
missing sky. Roof, crossing, fascia supports, steps, physical geometry, street
and shaders are unchanged. Existing planting remains in place.

Run against a copy of the rebuilt exterior. A mismatched repeated mesh is
rejected instead of being partially edited:

    blender -b staged-exterior.blend --python-exit-code 7 --python brickell/art/diagonal_podium_facade_review.py -- --output /tmp/diagonal-podium-review.blend

Test on the same stage when it has the two approved fixed exterior review
cameras (the room/nav systems are not involved):

    blender -b staged-exterior-with-cameras.blend --python-exit-code 7 --python brickell/art/test_diagonal_podium_facade_review.py

Checks compare the exact surviving positions, polygon winding and UVs,
unchanged object/collision identity, same-view bridge and street sample hits,
and pixel comparison framing in the opposite view. Compare both shaded render
and geometry view before deciding if it fits. This is a local composition
review, not runtime performance or a site survey.
