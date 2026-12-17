# Paired Brickell façade review

This is an opt-in Blender exterior study, not a game build. It leaves the mapped plan, footprint placements, existing gameplay and camera data, shop layouts, glass work and the VICE lock untouched. It hides only the five original exterior visual assemblies inside the review copy and supplies separate rounded tower shells and two painted podiums. Do not commit the generated Blend or images.

[Arquitectonica's SLS Lux project](https://arquitectonica.com/architecture/project/sls-lux/) describes one tower on the east block across from the two [Brickell Heights towers](https://arquitectonica.com/architecture/project/brickell-heights/). [Builder Moss](https://moss.com/projects/brickell-heights/) documents the unequal Heights towers. The mapped source had given the Heights twins one flat top and used the same shallow balcony treatment on all three shafts. This pass gives the towers different visual band counts, distinct rounded pale slab noses over smoked-blue recesses, and a bounded twin-height difference. It is an architectural interpretation, not a height survey or subdivision plan.

[Related Group](https://relatedgroup.com/art-collection/) credits Fabián Burgos with the original real-world façade commission. The scene instead uses a new color-band composition on slate, with horizontal unequal runs, angled negative space, cool cyan/teal/pale blue families and smaller warm accents. The two faces are deliberately asymmetric. No photograph, map image, copied mural, logo or projected source art is included.

```sh
blender -b --factory-startup brickell/art/arcade.blend \
  --python-exit-code 1 -P brickell/art/paired_street_facades.py -- \
  --output /tmp/brickell-facades.blend --report /tmp/brickell-facades.json
python -m unittest brickell.test_centre brickell.test_paired_street_facades
```

With `--use-rebuilt`, open a separately generated mapped study instead of the original `arcade.blend`. `--detail hero` reserves rounded trim at lower visible tower levels and fine slats on the facing elevation; `--detail district` uses simpler balcony profiles and fewer panel rows. Neither is a runtime LOD switch. Compare the review and baseline with the same private composition and lighting. An offline preview is not an in-game rendering or FPS measurement.
