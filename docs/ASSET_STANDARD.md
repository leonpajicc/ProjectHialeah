# Production asset standard

The visible first playable must use accepted production art. Engineering-only collision shapes and invisible fixtures are allowed but do not count as content. Do not substitute primitive guns, flat colors, low-resolution filler textures or generated approximations and call them final.

## Source and runtime geometry

- Preserve editable high-poly source, baked normal detail, named parts, UVs, consistent scale, sensible topology, and independently reviewed runtime meshes.
- Initial hero source budgets are targets, not a substitute for silhouette or surface quality. Prefer meaningful geometry for close-ups and preserve fine detail with normal maps.
- Weapon hero source target: 150k+ triangles, character hero source target: 250k+ triangles, environment hero target: 50k+ triangles. Runtime meshes can be lower after baking; choose LODs by measured screen-space quality and profiling. The engine's supported import bounds must be tested; split assets where necessary.
- Native rendering acceptance includes close first-person inspection, silhouette, tangents, normals, material boundaries, stable motion, LOD transitions, and performance.
- Texture source: 4096x4096 minimum for primary hero material sets; 2048x2048 minimum for initial environment materials. Use proper albedo (sRGB), tangent-space normal and linear packed ORM (occlusion/roughness/metallic), plus optional emissive and other approved channels. No baked lighting in albedo. Do not upscale low-resolution art to meet a numeric gate.
- Preserve high-quality source masters; engine cooking may use compression/mips and lower runtime resolution under documented settings. No silent material feature loss. Measure VRAM and frame time before increasing budgets.
- Physical/collision geometry is separate from render geometry; art mesh detail is not a requirement for collision geometry.

## Provenance

For each asset, record origin, author, license/permission, redistribution and commercial-use review, SHA-256, source version and applicable marks. The repository is public: only redistribute assets with permission. Source files under private or commercial-only terms stay outside Git. Official service names and markings and manufacturer trade dress/names are subject to review. No invented license approvals.

The inventory gate checks local file integrity, GLB mesh triangle metadata and PNG header dimensions; it does not certify visual quality, legal rights, actual decoded texture quality, or the native VICE import. Human art review and native capture are separate acceptance requirements.
