#!/usr/bin/env python3
"""Prepare the Redland gravel material swatch from its approved sources."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab" / "redland-gravel"
SHADER = "assets/shaders/vice_gpu_pbr_surface.hlsl"


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def acquire(record, directory):
    target = directory / record["name"]
    if target.exists():
        if digest(target) != record["sha256"]:
            raise RuntimeError(f"Source checksum mismatch: {target}")
        return

    stream = tempfile.NamedTemporaryFile(dir=directory, suffix=".download", delete=False)
    temporary = Path(stream.name)
    try:
        request = Request(record["url"], headers={
            "User-Agent": "ProjectHialeah/1.0 (+https://github.com/leonpajicc/ProjectHialeah)",
        })
        with stream, urlopen(request, timeout=60) as response:
            shutil.copyfileobj(response, stream, length=1024 * 1024)
        if digest(temporary) != record["sha256"]:
            raise RuntimeError(f"Download checksum mismatch: {record['name']}")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-source", type=Path, required=True, help="VICE Git checkout")
    args = parser.parse_args()
    lock = json.loads((ROOT / "vice.lock.json").read_text())
    shader_source = subprocess.check_output([
        "git", "-C", str(args.engine_source.resolve(strict=True)), "show", f"{lock['revision']}:{SHADER}",
    ])
    manifest = json.loads((LAB / "sources.json").read_text())
    for record in manifest["files"]:
        acquire(record, LAB / "assets" / "textures")
    destination = LAB / SHADER
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(shader_source)
    print(LAB / "gravel.viceproj")


if __name__ == "__main__":
    main()
