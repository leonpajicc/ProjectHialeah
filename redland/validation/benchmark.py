"""Benchmark the same cooked Redland World with two VICE renderers."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
from tempfile import TemporaryDirectory

from .check_walk import validate as validate_walk

SIZE = (1280, 720)
WARMUP = 24
VIEWS = ("crossing", "towpath")
CAMERA = re.compile(
    r"^entity ([\w-]+) .*? camera perspective .*? primary(?= |$)"
)
METRICS = (
    "render_ms", "gpu_ms", "encode_ms", "prepare_ms", "residency_ms", "submit_ms",
    "geometry_bytes", "texture_bytes", "metal_allocated_bytes", "ray_scene_bytes",
    "resident_instances", "cluster_candidates", "legacy_color_draws", "frustum_survivors",
    "hiz_survivors", "resident_objects", "frustum_objects", "hiz_objects", "blas_builds", "blas_refits",
    "tlas_builds", "tlas_refits", "tlas_reuses", "shadow_cascades_rendered", "shadow_cascades_reused",
)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def content_hash(content):
    digest = hashlib.sha256()
    for path in sorted(content.rglob("*")):
        if path.is_file() and path.suffix != ".vice-lock":
            digest.update(f"{sha256(path)}  {path.relative_to(content).as_posix()}\n".encode())
    return digest.hexdigest()


def hold_camera(source, line):
    authored = CAMERA.match(line)
    if not authored or authored.end() != len(line):
        raise ValueError("Expected a complete authored primary perspective camera")
    matches = [row for row in source.splitlines() if CAMERA.match(row)]
    if len(matches) != 1 or CAMERA.match(matches[0]).group(1) != authored.group(1):
        raise ValueError("The authored camera does not match the unified World's primary camera")
    current = matches[0]
    # Keep the World camera's live weather and environment resource references.
    suffix = current[CAMERA.match(current).end():]
    return "\n".join(line + suffix if row == current else row for row in source.splitlines()) + "\n"


def summarize(path, frames):
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != frames:
        raise ValueError(f"{path} contains {len(rows)} frames, expected {frames}")
    summary = {}
    for metric in METRICS:
        values = sorted(float(row[metric]) for row in rows if row.get(metric))
        if values:
            summary[metric] = {
                "median": statistics.median(values),
                "p95": values[(95 * len(values) + 99) // 100 - 1],
            }
    return summary, rows


def capture(binary, manifest, content, destination, frames, *, tape=None, ticks_per_frame=30,
            detail=False, images=False, legacy_forward=False):
    destination.mkdir()
    env = os.environ.copy()
    env.pop("VICE_METAL_PASS_PROFILE", None)
    env.pop("VICE_LEGACY_FORWARD_PROFILE", None)
    if detail:
        env["VICE_METAL_PASS_PROFILE"] = "1"
    if legacy_forward:
        env["VICE_LEGACY_FORWARD_PROFILE"] = "1"
    command = [binary, manifest, content, destination, *map(str, SIZE), str(WARMUP), str(frames), "0", "1", "0"]
    if tape:
        command += ["--gameplay", tape, str(ticks_per_frame)]
    if not images:
        command.append("--timing-only")
    with (destination.parent / f"{destination.name}.log").open("w") as log:
        subprocess.run(command, check=True, env=env, stderr=log)
    return summarize(destination / "frames.csv", frames)


def validate_legacy_forward(path, frames):
    expected_counts = {int(row["frame"]): int(row["legacy_color_draws"]) for row in frames}
    counts = Counter()
    masked_draws = masked_triangles = masked_runs = total_triangles = 0
    masked_materials = set()
    masked_meshes = set()
    with path.open(newline="") as stream:
        previous = None
        for row in csv.DictReader(stream):
            frame = int(row["frame"])
            index_count = int(row["index_count"])
            masked = int(row["masked"])
            starts_run = int(row["starts_masked_run"])
            key = (frame, row["mesh"], row["material"])
            if frame not in expected_counts or index_count < 3 or index_count % 3:
                raise ValueError(f"Invalid legacy forward submission in frame {frame}")
            if (masked, starts_run) not in ((0, 0), (1, 0), (1, 1)):
                raise ValueError(f"Invalid masked foliage run in frame {frame}")
            if masked and (int(row["material_version"]) != 5 or (not starts_run and previous != key)):
                raise ValueError(f"Invalid masked foliage material or run boundary in frame {frame}")
            previous = key if masked else None
            counts[frame] += 1
            total_triangles += index_count // 3
            if masked:
                masked_draws += 1
                masked_triangles += index_count // 3
                masked_runs += starts_run
                masked_meshes.add(row["mesh"])
                masked_materials.add(row["material"])
    if any(counts[frame] != expected for frame, expected in expected_counts.items()):
        raise ValueError("Legacy attribution does not account for every submitted direct draw")
    if not masked_draws:
        raise ValueError("The fixed production workload did not exercise legacy masked foliage")
    return {
        "draws": sum(counts.values()), "triangles": total_triangles, "masked_draws": masked_draws,
        "masked_triangles": masked_triangles, "masked_runs": masked_runs,
        "masked_materials": len(masked_materials), "masked_meshes": len(masked_meshes),
    }


def compare_image(first, second):
    def pixels(path):
        magic, size, depth, payload = path.read_bytes().split(b"\n", 3)
        if magic != b"P6" or size != b"1280 720" or depth != b"255" or len(payload) != 1280 * 720 * 3:
            raise ValueError(f"Unexpected display capture format in {path}")
        return payload

    a, b = pixels(first), pixels(second)
    errors = [abs(x - y) for x, y in zip(a, b)]
    return {"mae_8bit": sum(errors) / len(errors), "max_8bit": max(errors),
            "changed_channels": sum(error != 0 for error in errors)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("build", "world-cooker", "baseline", "candidate", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--cameras", type=Path, default=Path(__file__).with_name("canal-cameras.json"))
    parser.add_argument("--frames", type=int, default=60)
    parser.add_argument("--tape", type=Path, help="Run both renderers with the full Redland walk input tape")
    parser.add_argument("--replay-frames", type=int, default=196)
    parser.add_argument("--replay-ticks-per-frame", type=int, default=30)
    parser.add_argument("--detail", action="store_true", help="Also collect separate instrumented pass samples")
    parser.add_argument("--screenshots", action="store_true",
                        help="Save one matched 1280 × 720 PNG per renderer and held view")
    parser.add_argument("--max-regression", type=float, help="Maximum fractional increase in held-view p95")
    parser.add_argument("--max-replay-p95-regression", type=float,
                        help="Maximum fractional increase in native traversal render p95")
    parser.add_argument("--max-display-mae", type=float, help="Maximum mean absolute 8-bit channel difference")
    parser.add_argument("--require-shadow-reuse", action="store_true",
                        help="Require every warmed candidate hold to reuse its raster shadow cascades")
    parser.add_argument("--verify-legacy-forward", action="store_true",
                        help="Run separate candidate attribution captures and validate the masked foliage path")
    args = parser.parse_args()
    if args.frames < 5:
        parser.error("Use at least five measured frames")
    if args.replay_frames < 2 or not 1 <= args.replay_ticks_per_frame <= 120:
        parser.error("Use at least two replay frames and 1 to 120 ticks per frame")
    if any(limit is not None and limit < 0 for limit in
           (args.max_regression, args.max_display_mae, args.max_replay_p95_regression)):
        parser.error("Regression limits must be non-negative")
    if args.max_replay_p95_regression is not None and not args.tape:
        parser.error("--max-replay-p95-regression requires --tape")
    build = json.loads(args.build.read_text())
    if build.get("command") != "project.build" or not build.get("ok"):
        parser.error("Pass a successful unified Redland project build JSON")
    project = build["data"]
    if project["game_target"] != "hialeah-redland-world":
        parser.error("Expected the unified Redland runtime stage")
    manifest = Path(project["runtime_manifest"]).resolve(strict=True)
    content = Path(project["runtime_content_root"]).resolve(strict=True)
    world = Path(project["startup_world"]).read_text()
    world_path = content / project["project_id"] / "worlds/redland.vworldc"
    cameras = json.loads(args.cameras.read_text())
    args.output.mkdir(parents=True)
    binaries = {name: getattr(args, name).resolve(strict=True) for name in ("baseline", "candidate")}
    report = {
        "settings": {"resolution": SIZE, "warmup": WARMUP, "frames": args.frames, "exposure": 1,
                     "vignette": 0, "bloom_strength": 0, "camera_step": 0},
        "build_counts": project["counts"],
        "manifest_sha256": sha256(manifest),
        "content_sha256": content_hash(content),
        "capture_sha256": {name: sha256(path) for name, path in binaries.items()},
        "views": {},
    }
    failures = []
    for view in VIEWS:
        with TemporaryDirectory(prefix="redland-held-", dir=args.output) as directory:
            scratch = Path(directory)
            # Link immutable cooked assets. Real directories keep the VICE content discovery unchanged.
            for path in content.rglob("*"):
                if path == world_path or path.suffix == ".vice-lock":
                    continue
                target = scratch / "content" / path.relative_to(content)
                if path.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                elif path.is_file():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    os.link(path, target)
            source = scratch / "view.vworld"
            source.write_text(hold_camera(world, cameras[view]))
            cooked = scratch / "content" / world_path.relative_to(content)
            cooked.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([args.world_cooker.resolve(strict=True), "--input", source, "--output", cooked],
                           check=True, stdout=subprocess.DEVNULL)

            result = {"world_sha256": sha256(cooked), "camera": cameras[view]}
            for name, binary in binaries.items():
                out = args.output / f"{view}-{name}"
                result[name], rows = capture(binary, manifest, scratch / "content", out, args.frames)
                if name == "candidate" and args.require_shadow_reuse and any(
                        int(row.get("shadow_cascades_reused", 0)) == 0 or
                        int(row.get("shadow_cascades_rendered", 0)) != 0 for row in rows):
                    failures.append(f"{view}: candidate did not reuse all cascades throughout the warmed hold")
                quality = scratch / f"quality-{name}"
                capture(binary, manifest, scratch / "content", quality, 3, images=True)
                if args.screenshots:
                    from PIL import Image

                    png = args.output / f"{view}-{name}.png"
                    with Image.open(quality / "2-display.ppm") as display:
                        display.save(png)
                    result.setdefault("screenshots", {})[name] = png.name
                if args.detail:
                    result[f"{name}_detail"], _ = capture(
                        binary, manifest, scratch / "content", args.output / f"{view}-{name}-detail", 5, detail=True)
            if args.verify_legacy_forward:
                path = args.output / f"{view}-candidate-attribution"
                _, rows = capture(binaries["candidate"], manifest, scratch / "content", path, 3, legacy_forward=True)
                result["legacy_forward"] = validate_legacy_forward(path / "legacy-forward.csv", rows)
            result["display"] = [compare_image(scratch / f"quality-baseline/{frame}-display.ppm",
                                               scratch / f"quality-candidate/{frame}-display.ppm")
                                 for frame in range(3)]
            p95 = result["candidate"]["render_ms"]["p95"]
            result["candidate_p95_fps"] = 1000 / p95
            result["candidate_p95_targets"] = {str(fps): p95 <= 1000 / fps for fps in (15, 30, 60)}
            if args.max_regression is not None and p95 > result["baseline"]["render_ms"]["p95"] * (1 + args.max_regression):
                failures.append(f"{view}: p95 exceeded the baseline by more than the allowed fraction")
            if args.max_display_mae is not None and any(
                    row["mae_8bit"] > args.max_display_mae for row in result["display"]):
                failures.append(f"{view}: display mean absolute error exceeded the allowed bound")
            report["views"][view] = result

    if args.tape:
        tape = args.tape.resolve(strict=True)
        report["tape_sha256"] = sha256(tape)
        report["settings"]["replay_frames"] = args.replay_frames
        report["settings"]["replay_ticks_per_frame"] = args.replay_ticks_per_frame
        report["traversal"] = {}
        poses = {}
        for name, binary in binaries.items():
            output = args.output / f"traversal-{name}"
            summary, rows = capture(binary, manifest, content, output, args.replay_frames,
                                    tape=tape, ticks_per_frame=args.replay_ticks_per_frame)
            try:
                validate_walk(output / "frames.csv")
            except ValueError as error:
                failures.append(f"{name} traversal: {error}")
            poses[name] = [(row["world_ticks"], row["camera_x"], row["camera_y"], row["camera_z"]) for row in rows]
            update = sorted(float(row["game_update_ms"]) for row in rows)
            summary["game_update_median_ms"] = statistics.median(update)
            report["traversal"][name] = summary
        if poses["baseline"] != poses["candidate"]:
            failures.append("The input tape did not advance the same fixed-tick trajectory in both captures")
        p95 = report["traversal"]["candidate"]["render_ms"]["p95"]
        baseline_p95 = report["traversal"]["baseline"]["render_ms"]["p95"]
        report["traversal"]["candidate"]["p95_targets"] = {str(fps): p95 <= 1000 / fps for fps in (15, 30, 60)}
        if args.max_replay_p95_regression is not None and p95 > baseline_p95 * (1 + args.max_replay_p95_regression):
            failures.append("Traversal: render p95 exceeded the allowed regression")
        if args.verify_legacy_forward:
            path = args.output / "traversal-candidate-attribution"
            _, rows = capture(binaries["candidate"], manifest, content, path, args.replay_frames,
                              tape=tape, ticks_per_frame=args.replay_ticks_per_frame, legacy_forward=True)
            measured_poses = [(row["world_ticks"], row["camera_x"], row["camera_y"], row["camera_z"]) for row in rows]
            if measured_poses != poses["candidate"]:
                failures.append("Legacy attribution did not follow the measured candidate trajectory")
            report["traversal"]["legacy_forward"] = validate_legacy_forward(path / "legacy-forward.csv", rows)
    if any(sha256(path) != report["capture_sha256"][name] for name, path in binaries.items()):
        failures.append("A capture executable changed during the run")
    report["failures"] = failures
    (args.output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    if failures:
        raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    main()
