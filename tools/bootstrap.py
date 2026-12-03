#!/usr/bin/env python3
"""Build a pinned VICE dependency in a separate directory."""
import argparse
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]

def run(*args):
    subprocess.run([str(x) for x in args], check=True)

def output(*args):
    return subprocess.check_output([str(x) for x in args], text=True).strip()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--dxc", type=Path)
    parser.add_argument("--metal-shader-converter", type=Path)
    args = parser.parse_args()
    directory = args.directory.resolve()
    if directory == ROOT or ROOT in directory.parents:
        parser.error("Use a dependency directory outside ProjectHialeah")
    lock = json.loads((ROOT / "vice.lock.json").read_text())
    directory.mkdir(parents=True, exist_ok=True)
    source = directory / "VICE"
    build = directory / "build"
    if not source.exists():
        run("git", "clone", "--no-checkout", lock["repository"], source)
    else:
        if output("git", "-C", source, "status", "--porcelain"):
            raise RuntimeError("Dependency checkout has local edits")
        if output("git", "-C", source, "remote", "get-url", "origin") != lock["repository"]:
            raise RuntimeError("Dependency origin mismatch")
    run("git", "-C", source, "fetch", "origin", lock["revision"])
    run("git", "-C", source, "checkout", "--detach", lock["revision"])
    if output("git", "-C", source, "rev-parse", "HEAD") != lock["revision"]:
        raise RuntimeError("Engine revision mismatch")
    flags = []
    if args.dxc:
        flags.append("-DVICE_DXC_EXECUTABLE=" + str(args.dxc.resolve()))
    if args.metal_shader_converter:
        flags.append("-DVICE_METAL_SHADER_CONVERTER_EXECUTABLE=" + str(args.metal_shader_converter.resolve()))
    run("cmake", "-S", source, "-B", build, "-DCMAKE_BUILD_TYPE=Release",
        "-DVICE_BUILD_TESTS=OFF", "-DVICE_BUILD_EDITOR=OFF", "-DVICE_BUILD_LAB=OFF",
        "-DVICE_BUILD_TOOLS=ON", "-DVICE_BUILD_PLAYER=ON", *flags)
    run("cmake", "--build", build, "--config", "Release", "--parallel", max(1,args.jobs))
    exe = "vice.exe" if os.name == "nt" else "vice"
    for candidate in (build / "tools/vice_cli/Release" / exe, build / "tools/vice_cli" / exe):
        if candidate.is_file():
            print(candidate)
            return
    raise RuntimeError("VICE CLI not found after build")

if __name__ == "__main__":
    main()
