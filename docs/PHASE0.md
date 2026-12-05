# Phase 0: First Believable Shot

## Product decisions

Hialeah is a contemporary military FPS, accessible without sacrificing physical credibility. Use real armed-service names and accurate equipment representation where legally cleared. U.S. Air Force Security Forces are the primary playable force; Luftwaffe airfield protection is the proposed second force. A fictional exercise is a development premise, not a final campaign story. No implication of endorsement. MP7A1, HK433 and M18 are the initial weapon asset and gameplay test roster. Use internal IDs independent of the commercial display name. No fictional G39 designation for the HK433 unless explicitly approved following naming review.

Redland is a fictional South Miami-Dade-inspired 1 km² target with subtropical vegetation, agricultural buildings, concrete/stucco, canals and weather. Start with one small authored portion at full quality, rather than populating the entire map with low-detail proxies. Hialeah Lab is an isolated engineering/art test environment.

## Acceptance

1. One polished environment section in native runtime: purposeful geometry, consistent texel density and physically based materials, believable daylight and interior lighting, stable contact shadows, correct reflections and material response.
2. One high-quality first-person character and equipment set, coherent first-/third-person presentation, convincing motion and optional reduced camera effects.
3. Three independently authored weapon assets, distinct presentation, persistent in-game equipment/ammunition state, event-driven visual and acoustic feedback and bounded gameplay collision/impact simulation. Gameplay abstractions remain configurable and separate from visual asset geometry.
4. Acoustics respond to indoor/outdoor environments, material occlusion and changing scene state. Safe headphone playback; no forced excessive loudness.
5. Native macOS and Windows evidence, stable frame pacing, hardware/configuration reported, keyboard/mouse and controller behavior verified. Target 60 FPS baseline and scalable 120 FPS performance path; not a promise.
6. A two-client network prototype with authoritative game state and reproducible events before broad multiplayer production.

No visual acceptance from headless tests alone. No forced film grain, vignette or motion blur. No release-quality claim from triangle count alone. Scope expansion requires actual native capture and review.

## Current milestone

Keep map expansion and new gameplay on hold until both environment reviews pass. The existing engineering fixture can support validation.

1. **Art.** Build one self-contained section and judge its Cycles render against relevant location photography. Review vegetation identity and layering, construction details, terrain transitions, water and shore contact, material scale, and composition at the intended camera distance. The shot must plausibly read as a photograph to pass this review.
2. **Rendering.** After the art review passes, freeze the scene and reproduce its assets, camera, materials, lighting, exposure, and display transform in VICE. Measure differences in diffuse light, contact shadows, surface and water reflections, and atmospheric depth. Review a stationary hold and a camera move, then record platform and frame times. A match to an earlier rejected art revision does not meet the art criterion.

The [canal art review](../redland/art_review/README.md) contains the first offline revision. Generic renderer improvements go to VICE once the comparison identifies a reproducible engine difference.

## Implementation order

- Pin VICE and stand up isolated game project; keep CRASHOUT content out of Hialeah.
- Production asset import/material test with approved art before map expansion; report unsupported features, not silent degradation.
- Native first-person controller, camera and input test; controller support and networking design in parallel.
- Generic in-game equipment state and presentation contract, reusable impact events, spatial audio and material feedback.
- Integrate accepted USAF character, three weapon models and first Redland environment section.
- Native visual and gameplay review, performance profiling and regression coverage.
- Expand toward the full map only after quality acceptance.

VICE owns generic runtime, rendering, simulation, material, audio and network capabilities. Hialeah owns game rules, assets, balancing and faction data. Engine changes should be reusable, tested and separately reviewed. Existing VICE rigid bodies, joints, material identity, World rules and spatial audio are foundations, not proof that Hialeah's dedicated features exist.
