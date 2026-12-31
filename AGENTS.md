# Agent instructions: Project Hialeah

## Before starting work

Read the game README and applicable directory instructions. In the game worktree and the separate engine checkout, check the remote URL, current branch, HEAD, and `git status --short --branch --untracked-files=normal`. Note any unpublished commits, local assets, or edits before switching branches or generating outputs. Leave those in place; use a clean, isolated checkout or worktree instead. Never use a reset, clean, bulk copy or unrequested stash to make the workspace match GitHub.

The engine source of truth is [Pajic-LLC/VICE](https://github.com/Pajic-LLC/VICE). Verify the engine remote points there before fetching its `main`. Read the ownership and promotion rules from the fetched revision, **without checking it out over local work**. For example, from a verified engine clone:

```sh
git fetch origin refs/heads/main:refs/remotes/origin/main
git rev-parse refs/remotes/origin/main
git show refs/remotes/origin/main:docs/engine-sync.md
git show refs/remotes/origin/main:release/validated-engine.json
```

Read this branch’s [vice.lock.json](vice.lock.json). Confirm the canonical repository URL and full 40-character revision; distinguish (1) the game lock, (2) the VICE main head, (3) the published validated target and (4) the engine actually used to build. Check the pin is reachable from fetched main with `git merge-base --is-ancestor <full-pin> refs/remotes/origin/main` in a clone with sufficient history.

This is a global rule for every VICE game. While a game is unreleased, it always tracks the latest Pajic-LLC/VICE `main` by exact immutable SHA and bumps that pin promptly as `main` moves. Only a released game uses validated-release pinning. Project Hialeah is unreleased, so its lock uses `"channel": "main"` and must equal the fetched VICE `main` SHA. A newer `main` head is the pin target for an unreleased game. An empty validated target does not freeze an unreleased pin. If a ref, CI receipt or local-work check cannot be verified, report what is missing; do not substitute a fork, stale executable, old app bundle or cached build.


Before resuming game or level work, run `python tools/vice_release_guard.py` from the project root. The same read-only guard runs in CI on every push and pull request. While Hialeah is unreleased, stop if the lock is behind latest VICE `main`; in a clean dedicated worktree update `vice.lock.json` to that exact SHA, review the lock diff, then run the full native macOS ARM64 and Windows x64 fixture gates before merging the pin change. After Hialeah is released, switch the lock to validated-release pinning: if VICE has published a newer validated target, stop on the stale pin; in a clean dedicated worktree run `python tools/vice_release_guard.py --apply`, review the exact `vice.lock.json` diff, then run the same native fixture gates before merging.

## Where changes belong

Keep reusable runtime, rendering, shader, SDK, tooling and shared-format changes in VICE, with a focused regression and a reviewed upstream PR. Keep game scenes, authored assets, controls, tuning and acceptance fixtures here. When an engine fix originates locally or in a game experiment, preserve its provenance, port the minimal reusable change against current VICE and test it there. Never copy a legacy engine into this repository, merge one repository wholesale into another, or publish private assets or private consumer evidence.

For a shared change, coordinate a separate pin PR and compatibility evidence on **every maintained VICE consumer**, not just the game that exposed it. Unreleased consumers bump to the latest VICE `main` SHA. Released consumers follow [VICE’s release procedure](https://github.com/Pajic-LLC/VICE/blob/main/docs/engine-sync.md): test candidates on their exact SHAs, publish the validated target with evidence, then promote each eligible consumer through normal review. Build outside the source tree; verify the checkout used for the CLI equals the proposed pin. Record the old/new engine SHA, exact game SHA, tests, and any blocked consumer. Keep that consumer’s known-good pin in place if its checks fail. After a merge, read back its target branch’s actual lock; a green candidate does not prove the stable pin moved.

## Project Hialeah acceptance

Follow [the development instructions](README.md) and [foundation CI](.github/workflows/foundation.yml). After verifying main ancestry separately, use `tools/bootstrap.py --directory <dedicated-external-dir>` to build the exact lock. Run the asset inventory and the existing native fixture using that CLI on macOS ARM64 and Windows x64. Preserve Git LFS assets, redistribution limits and active authoring branches. If a change affects an authored scene or presentation, test that specific scene and record native visual evidence separately; a passing foundation fixture is not art or performance acceptance.
