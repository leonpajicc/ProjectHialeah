# Project Hialeah

Development codename for Pajić Studios' modern military FPS, powered by VICE Engine. First commercial game priority ahead of CRASHOUT. The target is premium presentation from the first public-facing playable, not a blockout marketed as a game.

## Status

Phase 0 foundation. The native movement fixture is deliberately invisible and is only for engineering verification. No production models or textures have been acquired or accepted yet. No claim of a playable combat build or visual fidelity is made.

- First playable forces: U.S. Air Force Security Forces; Luftwaffe airfield protection personnel (proposed opposing exercise force).
- First map: Redland, an original South Florida-inspired environment, not a real-world installation or replica.
- Initial visual/gameplay weapon roster: MP7A1, HK433 (development name), M18. Final commercial naming and likeness require review.
- Quality gate: First Believable Shot. See [Phase 0](docs/PHASE0.md) and [asset standards](docs/ASSET_STANDARD.md).

## Development

macOS ARM64 and Windows x64; Python 3, Git, CMake 3.28+, C++23. The engine is external and pinned by `vice.lock.json`.

```
python tools/bootstrap.py --directory /absolute/path/outside/ProjectHialeah/vice-dependency
python tools/check_assets.py --inventory
python tools/check_assets.py
```

Bootstrap prints the native VICE CLI path. Run `python tools/check_fixture.py --vice <path-to-vice>` to build the engineering fixture, execute its staged module with authored physics, and verify deterministic playback and checkpoint restart. The native CI matrix runs this check on macOS ARM64 and Windows x64. Desktop input, audio, and rendering require separate validation. The production asset gate rejects incomplete inventories.

The [Redland nursery scene](redland/README.md) has a first-person route through the packing yard, shade nursery, irrigation canal, and farm service loop. It runs in separate midday and rain builds. The [gravel material swatch](lab/redland-gravel/README.md) is available separately in Hialeah Lab.

This repository is public. Do not commit private references, restricted material or assets without redistribution rights. Store large approved source assets with an appropriate LFS workflow before committing them; do not publish third-party source files without permission.
