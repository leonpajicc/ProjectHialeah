# VICE engine pin and Redland validation

Keep `vice.lock.json` pinned to an exact, reviewed VICE commit. Do not use a
branch, a tag, or the newest commit on `main` just because it exists.
To audit the pin against an approved engine revision:

```sh
python tools/vice_pin.py --expect <full-approved-vice-sha>
```

The same comparison is available as the optional `expected_vice_sha`
input to a manual Hialeah foundation CI run. The bootstrap prints and
checks the clean engine commit and tree before building. CI checks out
that same pin and runs the staged engineering fixture on macOS ARM64 and
Windows x64. A passing engineering fixture does not validate production
Redland assets, native motion, material appearance, or frame time.

## Production check for an engine bump

1. Build the old locked revision and the proposed approved revision in
   separate dependency directories. Keep both exact commit/tree identities.
   Use DXC and the Metal Shader Converter for a macOS renderer check.
2. Re-use the licensed source asset cache and prepare the actual unified
   Redland stage with the candidate VICE checkout and CLI, following the
   [production Redland guide](../redland/README.md). Shader sources are taken
   from the pinned commit; do not copy them from a different VICE checkout.
3. On the same reference Mac, use matched staged content and the
   [crossing/towpath plus native walk benchmark](../redland/validation/README.md).
   Retain executable and content hashes, exact engine SHAs, both views,
   frame-time summaries, and the recorded route. Leave experimental VICE
   environment overrides unset. Treat differing cooked content or a native
   module that cannot load in the comparison build as a separate compatibility
   problem, not a performance delta.
4. Confirm both previously used native camera modes, terrain and masked
   foliage, and clear/rain appearance. Confirm the replay and compare
   image quality and timing before marking this exact engine pin validated
   for production Redland. Do not use an offscreen-only timing result as a
   claim about the live native window.

Pull requests may stage an agreed VICE candidate for CI. Before merging a
game pin update, confirm that the exact SHA is the published approved
engine anchor; don't promote an experimental branch or private art branch
as a side effect of checking its lock. Keep earlier working game pins
available until the new stage and evidence exist.
