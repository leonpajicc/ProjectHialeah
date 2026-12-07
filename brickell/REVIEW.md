# Brickell rendering review

## Cause and measurement

The prior arrival view showed broad moving blotches across both rough opaque stone and glossy surfaces. The same cooked geometry, material inputs, camera and exposure were captured at 1280×720 with each effect isolated. Values below are the mean per-pixel temporal standard deviation in 8-bit display-luma levels across a 90 × 57 pixel soffit patch, over 12 held frames after 48 warmup frames. [Original native capture](evidence/published-arrival.jpg).

| Original art and camera | Soffit temporal deviation |
| --- | ---: |
| Published runtime | 8.09 |
| Ray diffuse GI disabled | 0.04 |
| Ray reflections disabled | 7.80 |
| Ray AO disabled | 8.06 |
| Blended surfaces removed | 8.22 |
| Raster cascades substituted | 8.04 |
| Runtime fix with ray GI active and original art | 1.53 |

Diffuse GI produced most of the moving noise. The opaque depth prepass and the motion replay use separate vertex programs. Near-equal depth rounding rejected the motion replay over virtually the entire offending soffit, even though the same pixels had a valid surface guide and roughness. GI retained a single sample where the motion buffer was invalid. Two single-precision depth steps of tolerance on the read-only motion replay restored coverage. Clip positions used for motion are unchanged. The same patch then contained approximately 32 effective GI samples at its median. [Runtime-only native capture](evidence/runtime-only-arrival.jpg), [complete isolation measurements](evidence/render-isolation.json).

The diffuse pass now uses a scrambled low-discrepancy sequence and a bounded history keyed to the previous view distance of the reprojected surface. A newly visible surface starts with prefiltered diffuse irradiance and AO while its ray estimate converges. This preserves detail and avoids using a one-sample bounce as the entire indirect contribution on a turn or weather cut. AO continues to attenuate the fallback only. The effect runner can still isolate GI, AO, reflections, histories, blending, shadow path and TAA separately.

## Other observed artifacts

- **Glass and reflections.** The previous forward blend was alpha-based. Removing it left the opaque noise essentially intact. The architectural pane shader now uses angle-dependent Fresnel reflectance, low extinction and prefiltered reflections. Opaque ray reflections fade to the roughness-prefiltered environment before broad lobes would read as broken mirrors. Refraction, independently reprojected transparent layers and local dynamic glass reflections are still open.
- **Lighting and anti-aliasing.** Removing TAA increased the original soffit deviation to 14.72 levels. Removing GI history produced 15.27 levels. Temporal reconstruction was active but lacked valid motion over much of the architecture. Shadow-path and AO isolation changed contact details and brightness without reproducing the original opaque blotches. Thin canopy and plant edges still shimmer, and lighting halos remain visible near newly revealed edges during camera movement.
- **Materials and sampling.** The albedo, signed-normal and ORM inspections let the original repeated material detail be seen separately from irradiance. The engine kept the same original textures when disabling GI removed the changing noise. The art revision replaces prominent procedural finishes with calibrated photographic PBR sources, keeps UV scale in metres, and carries scanned roughness and OpenGL tangent normals through the matching VICE conversion. That establishes the sampled materials and path. A calibrated cross-platform mip and anisotropy comparison remains open.
- **Resolution and color.** The hardware reference target runs at the requested full resolution. Opaque depth is 32-bit float. Motion, ray lighting and the octahedral-normal and material guide use 16-bit float per component. The before/after tests kept exposure fixed and disabled bloom and vignette. The architectural fixture reproduces the tone-map output to within one 8-bit level. The blue cast was addressed with daylight and material changes.
- **Vegetation.** The palms use the licensed Innerscene modeled leaflets, broadened and instance-reused in Blender. Their leaves do not depend on an alpha mask. The canopy and narrow frond edges still stress the temporal resolve. This pass does not establish alpha-masked foliage parity across renderers.

## Matched reference and playable validation

The neutral portico uses the same concrete, steel, closed glazing, geometry, HDR sky, sun and camera in VICE and Blender. The fixture was captured on Metal at 960×540. Cycles used 96 samples. The reference preserves the residual engine differences in indirect illumination and glass instead of adjusting exposure separately. [VICE portico](evidence/porch-native.jpg), [Cycles portico](evidence/porch-cycles.jpg), [portico metrics](evidence/porch-reference.json).

The playable scene uses the same packed photographic sky and directional light authored in Blender. The new assembly adds modeled glazing reveals and thresholds in the existing café. Native validation includes an arrival hold, a 24-frame translating camera, player movement up the stairs and into the café, and the rain-to-clear replay. The final arrival soffit measured 1.32 levels in the fixed-camera test. The native gameplay capture recorded 71.38 ms median render time and 75.21 ms at the 95th percentile at 1280×720 on an Apple M2 Pro. [Native arrival](evidence/fixed-arrival.jpg), [moving camera frame](evidence/native-camera-motion.jpg), [native benchmark and replay](evidence/native-report.json). The launch remains a playable slice. The broad city façades, outdoor context, material variety, glass fidelity and frame-time targets still require production work.

Asset rights and original input checksums are recorded in the [reference register](sources.json) and [production input lock](review-art-sources.json).
