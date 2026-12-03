#!/usr/bin/env python3
"""Build and exercise Hialeah's staged engineering fixture through the VICE CLI."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
PROJECT = "hialeah.viceproj"
FIXTURE_ENTITIES = {
    "a9ea1ea0-4b51-4dbd-91c8-000000000002",  # Ground
    "a9ea1ea0-4b51-4dbd-91c8-000000000003",  # Character
    "a9ea1ea0-4b51-4dbd-91c8-000000000004",  # Camera
}
STEPS = 120


def run(vice, *args):
    command = [str(vice), *map(str, args)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=300)
    if result.returncode:
        raise RuntimeError(f"{command} exited {result.returncode}\n{result.stdout}\n{result.stderr}")
    return json.loads(result.stdout)["data"]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check(vice, work):
    project = work / "project"
    worlds = project / "assets" / "worlds"
    worlds.mkdir(parents=True)
    (project / "game").mkdir()
    shutil.copyfile(ROOT / PROJECT, project / PROJECT)
    shutil.copyfile(ROOT / "game" / "game.cpp", project / "game" / "game.cpp")
    shutil.copyfile(ROOT / "assets" / "worlds" / "engineering.vworld", worlds / "engineering.vworld")
    exe = run(vice, "project", "build", project / PROJECT)["game_executable"]

    first = work / "first.vworldc"
    repeated = work / "repeated.vworldc"
    resumed = work / "resumed.vworldc"
    initial = run(vice, "runtime", "simulate", exe, STEPS, first)
    repeat = run(vice, "runtime", "simulate", exe, STEPS, repeated)
    restart = run(vice, "runtime", "simulate", exe, STEPS, resumed, "--restore", first)
    for result in (initial, repeat, restart):
        require(result["physics"] and not result["rendered"] and not result["audio_output"],
                f"Expected headless authored physics: {result}")

    first_world = run(vice, "world", "inspect", first)
    repeated_world = run(vice, "world", "inspect", repeated)
    resumed_world = run(vice, "world", "inspect", resumed)
    for world in (first_world, repeated_world, resumed_world):
        ids = {entity["id"] for entity in world["entities"]}
        require(FIXTURE_ENTITIES <= ids, f"Checkpoint is missing fixture entities: {FIXTURE_ENTITIES - ids}")
    require(first_world["entities"] == repeated_world["entities"], "Cold runs diverged in entity state")
    require(first_world["world_clock"] == repeated_world["world_clock"], "Cold runs diverged in World time")
    first_ticks = int(initial["world_ticks"])
    resumed_ticks = int(restart["world_ticks"])
    require(abs(first_ticks - 1_000_000) <= 1 and abs(resumed_ticks - 2_000_000) <= 1,
            f"Expected fixed-step checkpoints at 1 s and 2 s, got {first_ticks} and {resumed_ticks}")
    require(int(resumed_world["world_clock"]["ticks"]) == resumed_ticks,
            "Checkpoint time differs from the simulation result")
    print(f"Fixture passed: authored physics, deterministic playback, checkpoint resume to {resumed_ticks} ticks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vice", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="hialeah-fixture-") as directory:
        check(args.vice.resolve(strict=True), Path(directory))
