# Matched foreground edge review

This optional static art pass is for the fixed exterior proof after the existing visual curb, asphalt and sidewalk overlap reviews. It is not part of the default build and does not change a street, road width, physical elevation, original sidewalk geometry, camera or gameplay.

The two remaining rails are not equivalent. The left is an existing visual guard over the fictional model's depression: some surrounding finished surfaces are 25–37 cm above its bare ground. The rightmost terminal steel had pavement support on both sides around a 4 cm step. The scene's nearest continuous center concrete is a retained sidewalk, not a leftover planter or road blocker.

The left guard and existing grade remain intact. An original pale planted edge occupies only the proven lowered **off-asphalt** visual ground. The right receives one modest planted pocket on existing limestone support, and only the two exact decorative bar ends and one matching terminal visual post are trimmed. All surrounding rail art, 168 collision markers, asphalt, road paint, both original sidewalk surfaces, and structural pieces stay unchanged. The remaining collider for the right rail is still present even where this opt-in art removes its end; **do not treat this result as playable**.

The preflight samples both sides of the right rail and 143 support points under each decorative pocket. The conservative footprints must not overlap any mapped or older asphalt. The fixture compares the exact remaining original faces/UVs and unrelated objects. In the frozen full frame, the two old sides are now visually distinct, and center ray ownership is unchanged. This is not photo registration or evidence from VICE/native.

```sh
blender -b static-foreground-review.blend --python-exit-code 5 \
  --python brickell/art/test_foreground_edge_review.py
blender -b static-foreground-review.blend --python-exit-code 5 \
  --python brickell/art/foreground_edge_review.py -- --output foreground-edge-review.blend
```
