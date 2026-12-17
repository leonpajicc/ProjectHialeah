# Brickell exterior silhouette review

This opt-in exterior variant adds three fictionalized tower crown profiles and deep horizontal shadow bands to the existing mapped retail podiums. It imports the unchanged [mapped rebuild](CENTRE.md) and adds an isolated visual-only collection. It does not rewrite the plan, linked arcade source, storefront glass, canopy, game data, collision, or VICE lock.

The intended visual cues are a lifted pale frame over a darker notched central crown, two distinct pale residential rooflines, and broad bands with warm overhangs and dark seams. The [architect's public exterior images](https://arquitectonica.com/architecture/project/brickell-city-centre/) informed the hierarchy, not specifications. Crown shapes and heights are invented. No source photos or logos are included. New colour uses the existing asset palette.

## Run

Use an LFS checkout with the exact editable arcade scene. Outputs must be new scratch paths.

```sh
blender -b --factory-startup brickell/art/arcade.blend \
  --python-exit-code 1 -P brickell/art/centre_silhouette.py -- \
  --output /tmp/brickell-silhouette.blend \
  --report /tmp/brickell-silhouette.json
python -m unittest brickell.test_centre brickell.test_centre_silhouette
```

To layer onto an already generated mapped variant, open that variant instead of `arcade.blend` and pass `--use-rebuilt`. The generator compares the existing instances and collision-marker transforms before saving. The optional JSON receipt records the plan hash, added geometry hash and actual triangle count. Pure tests cover silhouette bounds, negative space, edge selection and closed geometry. A green test run does not establish final appearance.

Review in an original public-facing skyline composition, first with neutral material colours and then under matched daylight/night. Use the same framing for the baseline and this variant. The three crown profiles should read without windows or signage, and the podium banding should follow the existing outer faces without covering the open void. This is Blender review art, not a new production build or a change to the game's runtime.
