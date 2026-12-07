# Redland native quality benchmarks

Use this lab with the reconstructed production asset cook and the VICE revision
pinned in [production art](../../redland/production_art/vice.lock.json).
The frozen engineering replay uses its own root engine pin, existing cook,
input tape, and camera. All benchmark worlds and experiments are generated
outside the source asset root.

## Reproduce

Use the tool executables from a native VICE Release build. Set `TOOLS` to its
`build/tools` directory, `ENGINE` to its checkout, `ASSETS` to the reconstructed
`redland/world-assets` directory, and `PRODUCTION_BUILD` to its successful
`vice project build` JSON report. Install Pillow from
[`redland/requirements.txt`](../../redland/requirements.txt).

```sh
python lab/redland-quality/capture.py "$PRODUCTION_BUILD" "$TOOLS" baseline --keep-hdr

python lab/redland-quality/terrain.py "$ASSETS" "$ENGINE" section
"$TOOLS/vice_cli/vice" project build section/section.viceproj > section-build.json
python lab/redland-quality/capture.py section-build.json "$TOOLS" terrain-candidate \
  --subjects terrain --terrain-parts section/parts.json

python lab/redland-quality/tree.py "$ASSETS" tree
"$TOOLS/vice_cli/vice" project build tree/tree.viceproj > tree-build.json
python lab/redland-quality/capture.py tree-build.json "$TOOLS" tree-candidate \
  --subjects tree receiver --tree-label candidate --diagnostics

blender -b /path/to/island_tree_02.blend --python-exit-code 1 \
  --python lab/redland-quality/blender_reference.py -- blender-reference
```

Keep the original Blender download and its matching 1K texture dependencies
together. The original tree is Poly Haven's Island Tree 02 under CC0. Blender
uses its original LOD0 artwork and a 47° vertical lens. The studio light and
transparent background differ from the native Redland daylight, so compare
silhouette, canopy structure and visibility. [Island Tree 02](https://polyhaven.com/a/island_tree_02)

## A · Production tree

The camera starts at 1.65 m eye height, with horizontal distances of 2, 10,
25, 50 and 100 m from the trunk pivot. The 2 m view looks into the crown. The
matched native series holds the near geometry constant. The separate 50 and
100 m shots exercise the reduced crown used by distant world placements.
The asset has no runtime switch between these two meshes. The near crown has
59,562 triangles and the distant crown has 31,044.

The same nine texture resources occupied 37,748,724 bytes across both shader
variants and all five distances on Metal. The RGBA atlas preserves roughly 25%
coverage at the 0.5 threshold through the 2 × 2 cooked level. Its 1 × 1 level has
alpha 65 and cannot represent nonzero thresholded coverage. Those atlas-wide counts describe the stored texels. Coverage also depends
on interpolation across mips and on the position of each leaf UV island. The material requests linear mip filtering and 6× anisotropy.

The baseline soft cutout effectively re-thresholds minified alpha. The lab
candidate progressively uses the filtered alpha over a screen-pixel footprint
of approximately 12 to 32 source texels. It restores much of the native crown
at 50 and 100 m while leaving the 2 and 10 m views nearly unchanged. The crown
still falls short of the Blender original at distance.

VICE flips foliage shading normals on back faces and uses the thin-leaf
transmission model. Its directional shadow pass applies a separate mask.
The candidate uses the same directional shadow mask. Blended foliage still leaves opaque
camera depth and motion in the temporal history. The 12-frame lateral sample
exercises subpixel motion. The front and reverse native views also expose
world normals, direct light, and directional shadow visibility. In the
separate neutral receiver shot the trunk and crown both cast shadows. Full
canopy continuity, independently matched lighting, shadow coverage in
motion, and an animated foliage motion check remain open.

## B · Production terrain

The isolated section is X −80 to −60 and Z 0 to 20. It uses the surveyed
relative grade, road crown, ruts and drainage from the production source.
The 0.125 m lattice contains 51,200 render/collision triangles. Its sampled
elevation ranges from −0.650 to +0.242 m. The terrain layers use separate
4,096² base-color, tangent-space normal and ORM maps with periodic scan
prefiltering. The isolation cook uses 256 MiB of resident terrain textures at
this resolution. Small stones, exposed roots and grouped weeds sit on the
same triangulated grade. This section is a separate project.

The optional `check_collision.cpp` probe loads the cooked standalone stage
with VICE's authored physics, then exports 625 downward ray hits. Build it
against the same VICE runtime, authored rigid body and jobs libraries as
`vice_render_reference`. Supply the staged runtime manifest and content root
from the section build report. The largest observed difference from the
authored triangle interpolation was 0.0064 mm. Loose scatter is decorative.

The dense section restores surface and grade definition and reduces dark
blade speckles in its isolated test. Native albedo and world-normal captures
show texture detail and the change in shading across the swale. The section still needs a
production art pass for ground-cover transitions and close-range root,
aggregate and grass detail.

## C · Native image quality

The 720p and 1080p runs use the same world, lens, exposure 1, 12 warmup frames,
and disabled bloom and vignette. The raw and resolved HDR targets match the
display size at both resolutions. The capture uses zero post-process sharpening. Diagnose the post-process using the raw and resolved outputs, then
review the display frame. Additional passes such as ray effects can have
independent internal resolutions.

The 768² baseline road tile spends roughly 38 baked texels per meter before
projection and texture minification. The close road sample used three
nonvirtual PBR maps with sampler anisotropy enabled. Discrete vegetation
triangles and subpixel canopy thresholding create high-frequency contrast
even on the coarse baked surfaces. In a foreground road patch, the mean
horizontal luma difference between adjacent pixels fell about 30% from raw
to resolved at 720p and 31% at 1080p. That metric includes the effect of jitter
and estimates local contrast loss. The 1080p frame has more source samples
but still shows both problems. Exact per-fragment mip selection and visual
parity with the Blender reference remain open.

Propagate changes through Redland only after all three benchmarks pass.

## Frozen performance replay

The performance comparison uses the existing frozen 720p gameplay replay on
Apple M2 Pro. Both the cooked World and input tape hashes were verified.
Each version ran twice, with 24 warmup frames and 98 measured frames per run.
World ticks, camera positions, and legacy beauty draw counts matched across
versions. The two shadow variants apply VICE PR #458 on top of PR #459.

| Shadow selection | Median render | p95 render | Median GPU |
| --- | ---: | ---: | ---: |
| PR #459 baseline | 225.81 ms | 311.20 ms | 179.32 ms |
| PR #458 at 1.25 texels | 204.58 ms | 290.88 ms | 156.13 ms |
| Trial at 0.90 texels | 211.37 ms | 296.39 ms | 163.51 ms |

The narrower threshold saves 6.4% of baseline median render time. Across
49 matched visual samples, p95 per-frame mean absolute channel error drops
from 0.175 to 0.058 of one 8-bit level. The draft retains the 0.90-texel setting
for further shadow validation. [VICE PR #458](https://github.com/Pajic-LLC/VICE/pull/458)
