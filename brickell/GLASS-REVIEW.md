# Brickell glass review slice

This opt-in artwork pass addresses two different distances. The fictional
mapped west tower uses 16 stable room IDs and seeds on single-sided
full-pane UVs. The matched day/night materials share mapping geometry and
vary interior radiance rather than swapping to flat colored rectangles.
Side A stays on the existing architectural glass path with an intact door
opening, actual interior, a single optical layer and several depths of real
display fixtures. There is no collision, door layout, game, or scene-default
change. Distant survey envelopes retain their existing schematic textures.

Use the exact LFS Brickell editable scene, then [build the mapped Centre scene](CENTRE.md)
first. The glass pass expects that version, not the older compressed tower in
the archive. Use a VICE build that supports the experimental
`window_room` material. The isolated VICE QA revision is
`2e4c78a61fb61e791f6bd514d299dd9b63a72c34`, not a released engine pin. Start with
a separate bundle and output Blender file:

```sh
blender -b /scratch/centre.blend --python-exit-code 1 \
  --python brickell/art/glass_review.py -- --output /scratch/brickell-glass-review.blend
python -m brickell.package --bundle-only --window-rooms \
  --blend /scratch/brickell-glass-review.blend --blender /path/to/Blender \
  --engine-source /path/to/VICE --bundle /scratch/brickell-glass-bundle
```

The pass refuses unexpected original geometry or an existing output file.
If a newer source pass rebatches or moves these authored meshes, explicitly
reverify the source match instead of loosening the deletion check. The
package refuses unsupported VICE source and does not opt in silently.
The output preserves `district.json.review_cameras` and adds
`glass_review.rooms` with the authored room IDs, seeds, dimensions and
resolved mesh entity IDs. The exported camera poses are district-local.

Use matching clear/night runs of the unchanged and candidate bundles at:

- `Glass tower frontal` and `Glass tower grazing`
- `Side A glass frontal` and `Side A glass grazing`

Keep VICE build/settings, display exposure, pose and output size fixed
within each baseline/candidate pair, and record exact revisions and bundle
hashes. Evaluate reflection orientation, pane-edge continuity, parallax
and interior contrast separately from street-light/exposure changes.
Hold a second shallow-angle camera without changing the exposure to
check for edge leaks or glass that simply becomes an opaque overlay.
The source fixtures do not establish rendered image quality, continuity,
or performance. The first meaningful check is the matched production game
capture on a graphics-capable machine.

Source checks:

```sh
python -m unittest brickell.test_window_rooms
blender -b --factory-startup --python-exit-code 1 \
  --python brickell/art/test_glass_review_blender.py
```


## Separate tower reflection probe variant

The room-mapped facade is a useful second control, not proof of surrounding
building reflections. The existing gallery and street probes top out below
the pilot wall. Keep the room-only capture and, separately, bake this
optional clear/night reflection pair using the exact room-only saved scene
and bundle:

```sh
blender -b /scratch/brickell-glass-review.blend --python-exit-code 1 \
  --python brickell/art/bake_tower_probe.py -- \
  --room-bundle /scratch/brickell-glass-bundle --engine-source /path/to/QA/VICE \
  --output /scratch/tower-probe-bake
python -m brickell.tower_probe --room-bundle /scratch/brickell-glass-bundle \
  --baked /scratch/tower-probe-bake --output /scratch/brickell-glass-with-probe
```

The baker verifies the Blender source hash and uses the exact room-only
bundle's clear/night HDRs, sky IDs and intensities. It uses VICE's existing
Cycles cube baker and a small, bounded wall-local projection; it does not
save the .blend or change any global exposure or source light. The new bundle
copies the original runtime assets untouched and adds only two hashed
linear HDRs, environment definitions, sky-qualified probe entities and
their provenance. There are no new files to commit from either scratch
output. Keep the same VICE QA build for the capture.

Compare three states at the same poses: **original**, **room mapping only**,
then **room mapping plus tower probe**. Approve reflection improvements
from the second-versus-third pair only, with clear and night considered
separately. This tests geometry baked into the probe projection, not live
ray-traced window reflections, and does not change the street lighting.
Before visual approval, verify that opposite-building features move in the
expected direction in the frontal and grazing views and do not jump at
pane borders.


## Refined art preset

This optional review revision preserves the exact 16 pane IDs and the
existing `window_room` shader. It keeps the legacy facade's neighboring
blue, smoke, and silver tint families, substitutes four small
geometry-authored furnishing panoramas for empty interiors, and uses
bounded fictional occupied/unoccupied night levels rather than flat
white-room illumination. Each pane uses its same geometry and panorama in
day and night. Changes do not alter any original art file or default map.

Side A retains its existing mullions, real fixtures, and door opening.
The two additional full-height display uprights are gone; displays stay
behind one low-extinction optical plane. Internal practicals run at a
lower day level. The frontal tower review now uses the elevated,
unoccluded native control instead of aiming through the podium.

The separate tower-probe variant now retains some sky signal by fading
the local probe within a wider inward blend band; do not reuse v1 HDR
receipts with a v2 bundle. Bake at the default 128-pixel cube face size
for this comparison. Keep the original locked renderer, capture settings,
and old panes as controls. Automated source fixtures are not evidence of
appearance, optical clarity, or frame time on native hardware.
