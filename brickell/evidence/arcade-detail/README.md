# Brickell arcade detail pass

[Native first-person walkthrough](walkthrough.mp4) at 1280 × 720. The game module replay advances the same capsule, physics and World clock as the playable build. [Clear arrival](arrival.jpg), [overcast arrival](overcast.jpg), [bridge at sunset](sunset.jpg), [palm close-up](palm.jpg), [escalator landing](escalator.jpg), [Lumen at night](lumen.jpg) and [Caliza at night](caliza.jpg).

The palm pass uses original geometry for leaning trunks, leaf scars, crownshafts and individually folded leaflets. The plants retain the authored planter placements and use three shared models. The Lumen display has original pendant and table lamp collections with small local light sources. Caliza has café service objects on existing furniture. Rounded handrail returns follow the paired escalators, with comb plates, cover seams, brush strips and fasteners visible at the landings. The clear-day reflection volumes were rebaked with the new geometry. [Design and botanical references](../../sources.json).

The Blender-to-GLB audit counted 767,657 placed triangles, down from 1,201,781 in the previous arcade package. This is an interchange count for the full authored package. [Interchange audit](interchange.json).

## Diffuse GI on the frozen arcade

[Matched native motion, full rate on the left and interleaved on the right](diffuse-gi-motion.mp4). Each side is native 1280 × 720. Both use the same frozen map build, new packaged shaders, exposure of 1.0, camera, and 48 warmup frames. The motion sequence translates the camera 0.025 m per capture. Both versions were timed as separate, uninstrumented runs in full-rate, interleaved, interleaved, full-rate order on an Apple M2 Pro. The reported stage timings come from a separate GPU-counter run. [Full measurements](diffuse-gi.json).

| Measurement | Full rate | Interleaved |
| --- | ---: | ---: |
| Median frame time | 107.63 ms | 81.40 ms |
| 95th-percentile frame time | 124.99 ms | 99.42 ms |
| Median instrumented raw GI stage | 59.11 ms | 31.51 ms |
| Shaded column temporal luma SD | 0.54 | 0.71 |

The resolved motion sequences differed by 1.55 levels per color channel on average on the 8-bit display. The unprobed 641 × 361 GI view remained finite, with mean linear radiance of 0.131 at full rate and 0.127 with interleaving. The shaded column gained visible grain with interleaving, so the arcade still uses full-rate GI. Set `VICE_REFERENCE_GI_INTERLEAVE=1` in a separate capture process to exercise the optional mode with the same cooked content.

## Full-rate arcade review

The clear-day [Blender Cycles frame](cycles-arrival.jpg) uses the same authored camera, geometry, daylight panorama and sun. Cycles and VICE use different light transport and display mapping. The native captures show stronger fill in the shaded walkways, grain across the paving shadows, and shimmer along the rails and foliage. The night views reveal residual mottling around lit storefronts. Glass uses prefiltered reflection probes. The foliage geometry uses the standard opaque material response and still needs a dedicated leaf-transmission treatment. Full-gallery and district material fidelity remain below the photo-real target.

In the held arrival shot, the shaded concrete column averaged 132 on the 8-bit luma scale. Disabling diffuse GI reduced its temporal deviation from 0.54 to 0.02 levels and increased mean luma to 218 as the raster lighting fallback took over. Disabling local probes alone moved mean luma to 133 and left the grain close to the original measurement. These measurements apply to the sampled column under clear daylight. [Lighting isolation data](lighting-isolation.json).

The final full-rate arrival measured **114.53 ms median and 122.98 ms p95** across 90 frames at native 1280 × 720 on an Apple M2 Pro. The café and bridge routes passed, the rain replay restored a brighter clear sky, and both escalators carried the player at 0.50 m/s after input release. [Arrival timings](arrival-timings.csv), [arcade replay](native-traversal.json) and [escalator replays](escalator-replays.json).
