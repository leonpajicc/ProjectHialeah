# Continuous Climate Ribbon review (opt-in)

The mapped draft's original canopy repeated short cloth tiles beneath a
flat cap. This review version uses continuous, bowed textile blades with
thin closed edge hems, gaps between airfoils, a raised faceted skylight,
and cool-gray separate structural ribs. The full-height ends and sagged
middle help the corridor read as a ribbon from the street and under the
galleries. This is a stylized architectural study, not a survey
or a reconstruction of real interiors. The existing close arcade,
walkable slabs, guard rails, columns, collisions, lighting and other
buildings remain as authored. Non-opt-in builds retain their original
mesh.

Build both scenes from the same exact source LFS asset on the mapped art
branch. Supply fresh output paths:

```sh
blender -b --factory-startup brickell/art/arcade.blend --python-exit-code 1 \
  -P brickell/art/city_centre.py -- /scratch/centre-original.blend
blender -b --factory-startup brickell/art/arcade.blend --python-exit-code 1 \
  -P brickell/art/city_centre.py -- --ribbon-review /scratch/centre-ribbon.blend
```

To evaluate silhouette in Blender independently of textures and lighting,
run `brickell/art/preview_ribbon.py` against each saved file with a different
`--output` directory. It renders matched **approach** and **under-canopy**
compositions from a neutral in-memory scene, without resaving art. These
are Blender geometry checks, not VICE gameplay captures. Exact pin,
native integration and clear/night performance and appearance still
need their own review before adopting the district variant.

```sh
python -m unittest brickell.test_ribbon_form
blender -b --factory-startup --python-exit-code 1 \
  -P brickell/art/test_ribbon_blender.py
```
