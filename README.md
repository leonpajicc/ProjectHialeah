# Project Hialeah

Development codename for Pajić Studios' modern military FPS, powered by VICE Engine. First commercial game priority ahead of CRASHOUT. The target is premium presentation from the first public-facing playable, not a blockout marketed as a game.

## Status

Redland has a native first-person environment for world and rendering development. The separate Phase 0 fixture covers engine and gameplay integration. Redland's art and frame-time gates remain open.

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

Before resuming engine/game development, run `python tools/vice_release_guard.py`. CI also checks this on every push and pull request. Hialeah is unreleased, so `vice.lock.json` uses `"channel": "main"` and tracks the latest Pajic-LLC/VICE `main` by exact SHA. Bump that pin promptly when `main` moves, then rebuild and pass the native macOS ARM64 and Windows x64 fixture gates. After the game is released, switch to validated-release pinning: run `python tools/vice_release_guard.py --apply` in a dedicated branch/worktree; review the exact lock change, then rebuild and pass the same native fixture gates before merging the pin update.

Bootstrap prints the native VICE CLI path. Run `python tools/check_fixture.py --vice <path-to-vice>` to build the engineering fixture, execute its staged module with authored physics, and verify deterministic playback and checkpoint restart. The native CI matrix runs this check on macOS ARM64 and Windows x64. Desktop input, audio, and rendering require separate validation. The production asset gate rejects incomplete inventories.

The [unified Redland benchmark](redland/validation/README.md) validates the production rendering path with matched canal cameras and a timing-only native walk.

The [Redland World](redland/README.md) connects the packing yard, nursery, improved canal, and farm service roads in one playable map. Weather changes while the game runs. Hialeah Lab includes a [gravel material swatch](lab/redland-gravel/README.md).

This repository is public. Do not commit private references, restricted material or assets without redistribution rights. Store large approved source assets with an appropriate LFS workflow before committing them; do not publish third-party source files without permission.
