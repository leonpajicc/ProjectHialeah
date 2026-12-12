"""Board each escalator with ordinary input and verify unattended travel to its landing."""
import argparse
import json
from math import hypot
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from .package import hialeah_world
from .verify import W, capture, controls, metrics, view


def verify(binary, cooker, build, district, output, frames_per_second):
    relative = Path(build["project_id"]) / "worlds" / "brickell.vworldc"
    with TemporaryDirectory(prefix="escalator-review-", dir=output) as folder:
        root = Path(folder)
        cooked_content = root / "content"
        # Copy only the selected World. All other reads use the staged assets.
        source = Path(build["runtime_content_root"])
        for file in source.rglob("*"):
            if file.is_file() and file.relative_to(source) != relative:
                target = cooked_content / file.relative_to(source)
                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    os.link(file, target)
                except OSError:
                    shutil.copy2(file, target)
        (cooked_content / relative).parent.mkdir(parents=True, exist_ok=True)
        variant = {**build, "runtime_content_root": cooked_content}
        tape = root / "step-on.input"
        tape.write_text(controls([(8,57,W)]), encoding="utf-8")
        report = {}
        routes = (
            ("Escalator ascent", "Gallery up", "up", 5.85, -18.19),
            ("Escalator descent", "Gallery down", "down", 1.60, -7.36),
        )
        for camera, track, key, elevation, south in routes:
            hialeah_world(district, root, camera, "clear")
            subprocess.run([cooker, "--input", root/"worlds/brickell.vworld",
                            "--output", cooked_content/relative], check=True)
            folder = root / key
            fps = frames_per_second or 1
            rows = capture(binary, variant, folder, 30*fps, tape=tape, ticks_per_frame=120//fps,
                           timing=not frames_per_second)
            position = [float(rows[-1][f"camera_{axis}"]) for axis in "xyz"]
            start = [float(rows[0][f"camera_{axis}"]) for axis in "xyz"]
            if abs(position[1]-elevation) > .10 or abs(position[2]-south) > .14:
                raise RuntimeError(f"{camera} stopped before its landing at {position}")
            mid_a, mid_b = rows[8*fps], rows[14*fps]
            speed = hypot(*(float(mid_b[f"camera_{axis}"]) - float(mid_a[f"camera_{axis}"])
                            for axis in "yz")) / 6
            if abs(speed-.50) > .025:
                raise RuntimeError(f"{camera} rider did not keep pace with the belt at {speed:.3f} m/s")
            shutil.copyfile(folder/"frames.csv", output/f"{key}-frames.csv")
            if frames_per_second:
                view(folder, len(rows)//3, output/f"{key}.jpg")
                destination = output/f"{key}-native-frames"
                shutil.move(folder, destination)
            report[key] = {"track": track, "end_camera_m": position, "start_camera_m": start,
                           "hand_off_at_tick": 57, "ride_speed_mps": speed, "metrics": metrics(rows)}
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("build", "capture", "world-cooker", "bundle", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--native-frames-per-second", type=int, choices=(6, 12, 24))
    args = parser.parse_args()
    build = json.loads(args.build.read_text())
    if not build.get("ok") or build["data"]["game_target"] != "hialeah-brickell":
        parser.error("Use the successful native Brickell build")
    district = json.loads((args.bundle/"district.json").read_text())
    args.output.mkdir()
    report = verify(args.capture, args.world_cooker, build["data"], district, args.output,
                    args.native_frames_per_second)
    (args.output/"report.json").write_text(json.dumps(report,indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
