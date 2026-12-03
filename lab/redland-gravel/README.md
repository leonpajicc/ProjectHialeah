# Redland gravel material swatch

Hialeah Lab uses this fixed-camera scene to inspect the 4K gravel albedo,
tangent-space normal, and packed occlusion–roughness–metalness textures under
directional light. The 10 m swatch repeats the scan every 2 m. The stock VICE v4
PBR shader binds the albedo as sRGB and both data maps as linear. The material
has zero emissive intensity.

Build the pinned VICE revision with DXC and, on macOS, Metal Shader Converter.
The material requires the [VICE PNG texture cooker](https://github.com/Pajic-LLC/VICE/pull/437).
From the repository root, prepare the sources and launch the Lab project.

```sh
python tools/prepare_gravel.py --engine-source /path/to/dependency/VICE
/path/to/vice project run lab/redland-gravel/gravel.viceproj
```

Preparation downloads about 236 MiB of original 16-bit PNGs from Poly Haven on
the first run and checks their SHA-256 hashes on subsequent runs. It extracts the
stock shader from the committed engine revision in `vice.lock.json`. Source maps
and generated VICE output stay outside ordinary Git history. See [asset provenance](sources.json).

## Native capture

The [Metal frame](evidence/metal-gravel.jpg) was rendered at 1280 × 720 on an Apple
M2 Pro using the Lab scene in `dd0ac251aa1593f1ada448ff788b66c845dd6f5a` and the
VICE Release build at `9dfd92380b1ae51111deab916e1c0e9a35350d3b`, with a temporary
drawable readback hook for capture. The matching stock build measured 7.26 ms
median and 8.34 ms p95 frame time over 120 frames. The flat swatch makes texture
tiling visible and measures a single material under one light.
