"""Capture the cooked Redland camera using VICE's rendering reference tools."""

import argparse
import importlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-source", type=Path, required=True)
    parser.add_argument("--capture", type=Path, required=True, help="Pinned vice_render_reference executable")
    parser.add_argument("--build", type=Path, required=True, help="JSON output from vice project build")
    parser.add_argument("--reference", type=Path, required=True, help="Matched Redland Cycles EXR")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--size", nargs=2, type=int, default=(1280, 720))
    parser.add_argument("--warmup", type=int, default=32)
    args = parser.parse_args()
    if min(*args.size, args.warmup) < 1:
        parser.error("Resolution and warmup must be positive")

    expected = json.loads((ROOT / "vice.lock.json").read_text())["revision"]
    source = args.engine_source.resolve(strict=True)
    revision = subprocess.check_output(["git", "-C", source, "rev-parse", "HEAD"], text=True).strip()
    if revision != expected:
        parser.error("Use the VICE checkout and executable from vice.lock.json")
    sys.path.insert(0, str(source / "tools/render_reference"))
    metrics = importlib.import_module("metrics")
    runner = importlib.import_module("run")
    import numpy as np
    from PIL import Image

    build = json.loads(args.build.read_text())
    if build.get("command") != "project.build" or not build.get("ok"):
        parser.error("Pass a successful vice project build JSON result")
    project = build["data"]
    if project["counts"]["environments"] != 2 or project["counts"]["materials"] < 20:
        parser.error("The build does not contain the Redland scene")

    reference = metrics.hdr(args.reference, *args.size, channel="ViewLayer.Combined")
    output = args.output.resolve()
    output.mkdir(parents=True)
    manifest, content = Path(project["runtime_manifest"]), Path(project["runtime_content_root"])
    binary = args.capture.resolve(strict=True)
    frames = 8
    runner.capture(binary, manifest, content, output / "native", args.size, args.warmup, frames, 0, 1)
    runner.capture(binary, manifest, content, output / "benchmark", args.size, args.warmup,
                   runner.TIMING_FRAMES, 0, 1, timing_only=True)
    native = np.stack([metrics.hdr(output / f"native/{i}-resolved.rgba16f", *args.size)
                       for i in range(frames)])
    raw = metrics.hdr(output / f"native/{frames - 1}-raw.rgba16f", *args.size)
    report = {
        "engine_revision": revision,
        "project_revision": subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip(),
        "world": project["startup_world"],
        "size": args.size,
        "warmup": args.warmup,
        "capture_frames": frames,
        "exposure": 1,
        "raw": metrics.color_error(reference, raw),
        "resolved": metrics.color_error(reference, native[-1]),
        "stationary": metrics.temporal(np.broadcast_to(reference, native.shape), native),
        "steady_state": metrics.telemetry(output / "benchmark", runner.TIMING_FRAMES),
    }
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    Image.fromarray(np.rint(metrics.display(reference, 1) * 255).astype("u1")).save(output / "cycles.png")
    with Image.open(output / f"native/{frames - 1}-display.ppm") as image:
        image.save(output / "native.png")
    print(output / "report.json")


if __name__ == "__main__":
    main()
