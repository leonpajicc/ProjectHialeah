# Verify the current validated VICE version

The immutable 40-character engine revision remains the build identity. The v1 game lock accepts the channel's plain canonical `engine_version` (X.Y.Z) in addition to this exact revision when a versioned target is approved. Development candidates and existing legacy locks stay usable for compatibility tests; no stable target is inferred from main or from an empty channel.

For an independently approved exact candidate use:
```sh
python tools/vice_pin.py --expect FULL_SHA --expect-engine-version X.Y.Z
```
The optional foundation workflow-dispatch inputs check the same pair.

Before publishing a stable game pin, confirm the actual clean engine checkout and the latest official validated-channel version:
```sh
python tools/vice_pin.py --source /path/to/dedicated-engine/VICE --verify-validated
```
The command fetches canonical VICE main, checks the locked revision is published in its history, reads the validated channel at that fetched immutable main commit, and refuses a null/malformed target, SHA drift, or version drift. It never checks out over local work. This is an extra stable-promotion check; the native Mac and Windows Foundation fixture obligations remain unchanged. The central VICE validated-channel audit independently verifies all consumers. Production visual or map approval is not implied by these checks.
