"""Capture fixed native review views of the standalone production terrain."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

# Metres, +Y up. The lane runs along -Z, with the swale on the +X side.
VIEWS = (
    ("road", (.23, 1.67, -3.4), (-1.58, .52, -26), 1, 0),
    ("wheel-track", (-1.45, .46, -9.1), (-1.35, .06, -13.0), 1, 0),
    ("verge", (1.84, .59, -13.4), (4.10, -.02, -15.64), 1, 0),
    ("lateral-crossing", (.32, 1.65, -13.35), (3.45, -.02, -20.5), 48, .035),
)
PRIMARY_CAMERA = re.compile(
    r"^(entity \S+) spatial .*?( camera perspective [^\n]*\bprimary\b[^\n]*)$", re.MULTILINE
)


def pose_camera(world, position, target):
    x, y, z = position
    dx, dy, dz = (end - start for end, start in zip(target, position))
    yaw = math.atan2(-dx, -dz)
    pitch = math.atan2(dy, math.hypot(dx, dz))
    sy, cy = math.sin(yaw / 2), math.cos(yaw / 2)
    sp, cp = math.sin(pitch / 2), math.cos(pitch / 2)
    matches = list(PRIMARY_CAMERA.finditer(world))
    if len(matches) != 1:
        raise ValueError("Expected one primary perspective camera in the terrain World")
    camera = matches[0]
    pose = (f"{camera[1]} spatial {x} {y} {z} 1 transform "
            f"{cy*sp:.10g} {sy*cp:.10g} {-sy*sp:.10g} {cy*cp:.10g} 1 1 1{camera[2]}")
    return world[:camera.start()] + pose + world[camera.end():]


def capture(build_report, tools, output, views=VIEWS, heights=(720, 1080), warmup=32):
    report = json.loads(build_report.read_text())
    if report.get("command") != "project.build" or report.get("ok") is not True:
        raise ValueError("Use a successful VICE project.build report")
    stage = report["data"]
    if stage["game_target"] != "redland-production-terrain":
        raise ValueError("Use the standalone redland-production-terrain project")
    source_path = Path(stage["startup_world"])
    authored = source_path.read_text()
    output = output.resolve()
    staged = Path(stage["runtime_content_root"]).resolve()
    if output.is_relative_to(staged.parent):
        raise ValueError("Write review evidence outside the staged build")
    output.mkdir(parents=True)
    with TemporaryDirectory(prefix="terrain-capture-", dir=output.parent) as temp:
        scratch = Path(temp)
        content = scratch / "content"
        shutil.copytree(staged, content, copy_function=os.link,
                        ignore=shutil.ignore_patterns("*.vice-lock"))
        world = (content / stage["project_id"] / "worlds" /
                 Path(stage["cooked_startup_world"]).name)
        # Unlink the copy before replacing it so the staged World stays untouched.
        world.unlink()
        source = scratch / source_path.name
        for name, position, target, frames, step in views:
            source.write_text(pose_camera(authored, position, target))
            subprocess.run([tools / "world_cooker/vice_world_cooker", "--input",
                            source, "--output", world], check=True, stdout=subprocess.DEVNULL)
            for height in heights:
                width = height * 16 // 9
                dest = output / f"{name}-{height}p"
                dest.mkdir()
                subprocess.run([tools / "render_reference/vice_render_reference",
                                stage["runtime_manifest"], content, dest, str(width), str(height),
                                str(warmup), str(frames), str(step), "1", "0"], check=True)
                setup = {"position": position, "target": target, "frames": frames, "x_step_m": step,
                         "width": width, "height": height, "warmup_frames": warmup, "exposure": 1}
                (dest / "camera.json").write_text(json.dumps(setup, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for path in ("build_report", "tools", "output"):
        parser.add_argument(path, type=Path)
    parser.add_argument('--view', action='append', choices=[view[0] for view in VIEWS])
    parser.add_argument('--height', type=int, choices=(720, 1080), action='append')
    parser.add_argument('--warmup', type=int, default=32)
    args = parser.parse_args()
    views = [view for view in VIEWS if args.view is None or view[0] in args.view]
    capture(args.build_report, args.tools.resolve(), args.output,
            views, args.height or (720, 1080), args.warmup)


if __name__ == "__main__":
    main()
