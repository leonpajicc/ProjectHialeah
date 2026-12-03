#!/usr/bin/env python3
"""Fail closed on missing production asset records, files and minimum metadata."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {"mp7a1","hk433","m18","usaf_security_forces","luftwaffe_airfield_protection","redland_hero_structure","redland_hero_vegetation"}

def checked_path(record):
    path = (ROOT / record["path"]).resolve()
    if ROOT not in path.parents or not path.is_file():
        raise ValueError("missing or out-of-root file")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest() if hasattr(hashlib,"file_digest") else None
    if digest is None:
        hasher = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024*1024),b""):
                hasher.update(chunk)
        digest = hasher.hexdigest()
    if digest != record["sha256"].lower():
        raise ValueError("SHA-256 mismatch")
    return path

def triangles(path):
    with path.open("rb") as stream:
        magic, version, total = struct.unpack("<4sII",stream.read(12))
        size, kind = struct.unpack("<I4s",stream.read(8))
        if magic != b"glTF" or version != 2 or total != path.stat().st_size or kind != b"JSON" or size > min(total-20,32*1024*1024):
            raise ValueError("invalid GLB header")
        doc = json.loads(stream.read(size))
    count = 0
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            if primitive.get("mode",4) != 4:
                raise ValueError("expected triangle list")
            accessor = primitive.get("indices",primitive["attributes"]["POSITION"])
            n = doc["accessors"][accessor]["count"]
            if not isinstance(n,int) or n <= 0 or n % 3:
                raise ValueError("invalid triangle accessor")
            count += n // 3
    return count

def png_dimensions(path):
    with path.open("rb") as stream:
        header = stream.read(24)
    if len(header)!=24 or header[:8]!=b"\x89PNG\r\n\x1a\n" or header[8:16]!=b"\x00\x00\x00\x0dIHDR":
        raise ValueError("invalid PNG header")
    return struct.unpack(">II",header[16:24])

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory",action="store_true",help="Report missing assets without accepting them")
    args = parser.parse_args()
    data = json.loads((ROOT/"content/asset-inventory.json").read_text())
    assets = data["assets"]
    ids = [a["id"] for a in assets]
    failures = []
    if data["version"] != 1 or len(ids)!=len(set(ids)) or not REQUIRED.issubset(ids):
        failures.append("Invalid inventory schema or missing required IDs")
    for asset in assets:
        name = asset["id"]
        try:
            if asset["status"] != "accepted":
                raise ValueError("production asset not accepted")
            if not asset["license_review"] or not asset["art_review"] or not asset["source"]:
                raise ValueError("missing provenance or review")
            count = triangles(checked_path(asset["mesh"]))
            if count < asset["min_triangles"]:
                raise ValueError("source mesh below triangle target")
            for channel in ("albedo","normal","orm"):
                dimensions = png_dimensions(checked_path(asset["textures"][channel]))
                if min(dimensions) < asset["min_texture_dimension"]:
                    raise ValueError(channel+" below resolution target")
            print(name+": metadata checks passed")
        except (KeyError,TypeError,ValueError,IndexError,struct.error,OSError) as error:
            failures.append(name+": "+str(error))
    for failure in failures:
        print(failure,file=sys.stderr)
    print(f"{len(assets)} inventory records; {len(failures)} failures. No native visual acceptance implied.")
    return 0 if args.inventory or not failures else 1

if __name__ == "__main__":
    sys.exit(main())
