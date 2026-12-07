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
    ("road", (0, 1.65, -3), (.15, .60, -29), 1, 0),
    ("wheel-track", (-.85, .42, -10), (-.85, .05, -12), 1, 0),
    ("verge", (2.25, .48, -14), (3.6, -.13, -15), 1, 0),
    ("lateral-crossing", (1.6, 1.65, -18), (3.5, -.1, -22), 48, .025),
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


def capture(build_report, tools, output):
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
        for name, position, target, frames, step in VIEWS:
            source.write_text(pose_camera(authored, position, target))
            subprocess.run([tools / "world_cooker/vice_world_cooker", "--input",
                            source, "--output", world], check=True, stdout=subprocess.DEVNULL)
            for width, height in ((1280, 720), (1920, 1080)):
                dest = output / f"{name}-{height}p"
                dest.mkdir()
                subprocess.run([tools / "render_reference/vice_render_reference",
                                stage["runtime_manifest"], content, dest, str(width), str(height),
                                "32", str(frames), str(step), "1", "0"], check=True)
                setup = {"position": position, "target": target, "frames": frames, "x_step_m": step,
                         "width": width, "height": height, "warmup_frames": 32, "exposure": 1}
                (dest / "camera.json").write_text(json.dumps(setup, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for path in ("build_report", "tools", "output"):
        parser.add_argument(path, type=Path)
    args = parser.parse_args()
    capture(args.build_report, args.tools.resolve(), args.output)


if __name__ == "__main__":
    main()
