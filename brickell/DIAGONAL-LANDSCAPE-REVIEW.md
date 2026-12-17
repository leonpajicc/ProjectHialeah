# Diagonal exterior landscape review

In the diagonal-facing reference the pale frame sits above two street-edge
planting clusters, foliage behind the clear rail, a separate upper-right ledge
band, and two slim screen-left poles. In the opposite view the paired striped
façades already have their own layered crowns and planter treatments. This optional
layer addresses only the diagonal view. It doesn't add flags in the stripe view.

The placement is relative to approved visual compositions, not a survey. Ground
beds and both pole bases are checked against the actual art apron outside mapped
asphalt. Two narrow beds use the existing elevated visual slab behind the rail;
the upper-right bed uses an existing visible podium ledge. If a pole site lacks
support, that prop is omitted. Decorative cloth is original mesh geometry; the
farther banner is intentionally plain. The model does not change architecture,
street or rail surfaces, collision, navigation, cameras, or gameplay.

Landscape references: [ArquitectonicaGEO's public Brickell City Centre project](https://arquitectonicageo.com/project/brickell-city-centre/), including their
[planted-deck photo](https://arquitectonicageo.com/wp-content/uploads/sites/3/2017/01/Brickell-City-Centre-Retail.jpg).
[Swire's retail overview](https://swirepropertiesusa.com/developments/retail-1/)
also shows the contrast between fuller palm crowns, low greenery, and the pale
ribbon. Public reference images are not copied into the review.

Stage the mapped exterior and optional pale decorative frame first. The
separate side planting and visual curb revisions may be added as usual. This
review neither restores old curb clutter nor edits existing scenery. Load the
assembled offline file and create a separately named copy:

    blender -b mapped-exterior.blend --python-exit-code 7 --python brickell/art/diagonal_landscape_review.py -- --output /tmp/diagonal-art-review.blend

To verify on the version with the two agreed exterior review cameras
(`Exterior QA canopy-facing` and `Exterior QA open-sky`):

    blender -b staged-exterior-with-cameras.blend --python-exit-code 7 --python brickell/art/test_diagonal_landscape_review.py

Checks include deterministic materials and geometry, upward support, triangle
budget, independent visibility of each feature in the diagonal view, unchanged
central foreground and complete opposite-view ray identity. Keep matching camera,
shading and exposure for the visual review. The standalone material/mesh export
can be admitted by the normal VICE tools, but offline appearance is not native
runtime evidence.
