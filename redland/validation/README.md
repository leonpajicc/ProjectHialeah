# Unified Redland renderer benchmark

Use one successful `vice project build redland/redland.viceproj` JSON result from the unified production World. Stage the artwork once and keep the stage and World source fixed while comparing the two VICE binaries. The default hold cameras record the crossing and towpath poses and lenses from the authored canal candidate in PR #21. To reproduce that workload, use its stage or another stage with the same cooked content and camera hashes.

```sh
python3 -m redland.validation.benchmark \
  --build redland-build.json \
  --world-cooker /path/to/vice_world_cooker \
  --baseline /path/to/baseline/vice_render_reference \
  --candidate /path/to/candidate/vice_render_reference \
  --output redland-benchmark
```

The runner fixes the pose and holds the clock, exposure, resolution, bloom and vignette at the reference capture settings. It uses separate processes for warm-frame timing and display comparison. The report records cooked content, world and executable hashes, median and p95 times, and the three FPS budgets. Each fixed pose also keeps a CSV. Temporary image buffers feed the pixel comparisons. Add `--screenshots` to retain one matched PNG from each build at each held pose. This option uses Pillow from `redland/requirements.txt`.

Add `--max-regression 0.05` to allow at most 5% p95 regression, or `--max-display-mae 0.02` to require an 8-bit channel mean absolute error below 0.02. Set these bounds explicitly for the change under review. `--detail` adds separate instrumented captures for VICE builds with pass telemetry. Use the regular timing samples for acceptance.

Use `--require-shadow-reuse` when testing VICE's directional shadow cache against the fixed canal poses. The candidate must report cascade reuse with zero redraws throughout both warmed holds. Replay telemetry keeps the redraw and reuse counts so camera and light changes can be checked separately.

To test the native module, generate the normal input tape with `python3 redland/validation/walk_route.py walk.input` and add `--tape walk.input`. Both binaries must support combined `--gameplay` and `--timing-only`. The default replay takes 196 samples at 30 simulation ticks per frame on the 120 Hz World clock. It verifies the bridge crossing, field-road arrival, continuous movement, texture budget and matching camera and clock samples. Use `--replay-frames` and `--replay-ticks-per-frame` to vary the sampling while preserving the full traversal.

With a candidate that exports `VICE_LEGACY_FORWARD_PROFILE`, use `--verify-legacy-forward` while changing the direct masked foliage path. It checks that material and mesh attribution accounts for every direct submission, that the frozen scene exercises V5 masked foliage, and that runs preserve consecutive mesh and material order. These separate captures keep attribution and CSV writing out of the headline timings. `--max-replay-p95-regression 0.05` permits at most a 5% increase in production replay render p95. The 15, 30 and 60 FPS budgets are reported for the replay as well as the fixed views.
