"""Stage a tower-only reflection probe variant from an unchanged room-only bundle."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shlex
import shutil
from tempfile import TemporaryDirectory
from uuid import UUID, uuid5

from .window_rooms import ROOM_COUNT, read_plan, tower_rooms


LOOKS = ("clear", "night")
SCHEMA = "vice.brickell.tower-probe"
QA_ENGINE = "2e4c78a61fb61e791f6bd514d299dd9b63a72c34"


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def tower_placement(plan):
    # Blender (x, y, z) exports as (x, z, -y). Face normals from the
    # clockwise same authoring chart point outwards, approximately +VICE Z.
    positions = [(x,z,-y) for room in tower_rooms(plan) for x,y,z in room.corners]
    lows = [min(point[axis] for point in positions) for axis in range(3)]
    highs = [max(point[axis] for point in positions) for axis in range(3)]
    center = [(minimum + maximum) / 2 for minimum, maximum in zip(lows, highs, strict=True)]
    center[2] += 1.4
    # Keep this probe away from grade/retail and adjacent facade bands, but
    # give box projection depth in the outward reflected direction.
    extents = [(highs[0] - lows[0]) / 2 + 2.4, (highs[1] - lows[1]) / 2 + 2.0, 13.0]
    return {"position": center, "rotation": [0,0,0,1], "scale": [1,1,1],
            "half_extents": extents, "blend": 11.0, "priority": 0}


def matches_room_stage(data, plan):
    glass = data.get("glass_review") or {}
    expected = {room.name: room.id for room in tower_rooms(plan)}
    rooms = glass.get("rooms", {})
    return ((data.get("schema"), data.get("version")) == ("vice.district", 1)
            and glass.get("version") == 1 and len(rooms) == ROOM_COUNT
            and {name: item.get("id") for name, item in rooms.items()} == expected
            and "tower_probe_review" not in data and data.get("asset_root") == "runtime-assets")


def sky_header(text, look, expected_id):
    records = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        key, *fields = shlex.split(line)
        if key in records:
            raise ValueError(f"Repeated {look} sky field: {key}")
        records[key] = fields
    if any(records.get(key) != value for key, value in {
            "vice-environment": ["1"], "id": [expected_id], "image": [f"environment/{look}.hdr"],
            "color_space": ["linear"], "scope": ["global"]}.items()):
        raise ValueError(f"Unexpected {look} sky definition")
    if float(records["rotation_degrees"][0]) != 0:
        raise ValueError(f"Unexpected {look} sky rotation")
    strength = float(records["intensity"][0])
    if not math.isfinite(strength) or not 0 < strength <= 16:
        raise ValueError(f"Invalid {look} sky intensity")
    return strength


def room_bundle(bundle, plan=None):
    plan = read_plan() if plan is None else plan
    manifest = bundle / "district.json"
    data = read_json(manifest)
    if not matches_room_stage(data, plan):
        raise ValueError("Expected the exact room-only Brickell bundle, without the probe variant")
    namespace = UUID(data["id"])
    skies = {}
    for look in LOOKS:
        expected = str(uuid5(namespace, f"sky/{look}"))
        if data["sky_profiles"].get(look) != expected:
            raise ValueError(f"Unexpected {look} sky resource ID")
        hdr = bundle / "runtime-assets" / "environment" / f"{look}.hdr"
        definition = hdr.with_suffix(".venv")
        skies[look] = {
            "id": expected,
            "definition_sha256": digest(definition),
            "hdr_sha256": digest(hdr),
            "intensity": sky_header(definition.read_text(encoding="utf-8"), look, expected),
        }
    source_sha = data.get("source", {}).get("sha256")
    if not isinstance(source_sha, str) or re.fullmatch(r"[0-9a-f]{64}", source_sha) is None:
        raise ValueError("Expected the exact source .blend digest in the room-only manifest")
    return data, {
        "room_district_sha256": digest(manifest),
        "source_blend_sha256": source_sha,
        "placement": tower_placement(plan),
        "skies": skies,
    }


def additions(data, placement):
    """New probe IDs and records for the two non-overlapping sky phases."""
    namespace = UUID(data["id"])
    extents = " ".join(f"{value:.9g}" for value in placement["half_extents"])
    for look in LOOKS:
        resource = str(uuid5(namespace, f"glass-review/tower-probe/radiance/{look}"))
        entity = str(uuid5(namespace, f"glass-review/tower-probe/entity/{look}"))
        yield look, resource, {
            "id": entity,
            "kind": "reflection_probe",
            "pose": {field: placement[field] for field in ("position", "rotation", "scale")},
            "components": (f"reflection_probe {extents} {placement['blend']:.9g} "
                           f"{placement['priority']} enabled resource reflection_environment {resource} "
                           f"resource sky_environment {data['sky_profiles'][look]}"),
        }


def validate_receipt(receipt, source):
    if ((receipt.get("schema"), receipt.get("version")) != (SCHEMA, 1)
            or receipt.get("source") != source or set(receipt.get("images", {})) != set(LOOKS)
            or not re.fullmatch(r"[0-9a-f]{40}", receipt.get("engine", ""))):
        raise ValueError("Probe provenance does not match the room-only room geometry and skies")
    if receipt.get("cube_face_pixels") not in (72, 96, 128, 192):
        raise ValueError("Unexpected probe image sampling size")


def stage(bundle, baked, output):
    if output.exists() or not output.parent.is_dir() or bundle in output.parents or baked in output.parents:
        raise ValueError("Use a new sibling output directory, not an existing or nested stage")
    data, source = room_bundle(bundle)
    receipt = read_json(baked / "tower-probe.json")
    validate_receipt(receipt, source)
    for look in LOOKS:
        path = baked / f"{look}.hdr"
        with path.open("rb") as stream:
            if not stream.readline(32).startswith(b"#?RADIANCE"):
                raise ValueError(f"Expected linear Radiance RGBE file: {path.name}")
        if digest(path) != receipt["images"][look]:
            raise ValueError(f"Baked {look} probe hash does not match its receipt")

    assets = bundle / "runtime-assets"
    with TemporaryDirectory(prefix=".tower-probe-", dir=output.parent) as directory:
        target = Path(directory) / "candidate"
        shutil.copytree(assets, target / "runtime-assets")
        env = target / "runtime-assets" / "environment"
        resources = set(data["resources"])
        entities = {item["id"] for item in data["entities"]}
        for look, resource, entity in additions(data, source["placement"]):
            hdr = env / f"{resource}.hdr"
            definition = hdr.with_suffix(".venv")
            if resource in resources or entity["id"] in entities or hdr.exists() or definition.exists():
                raise ValueError(f"Tower probe resource already exists for {look}")
            shutil.copyfile(baked / f"{look}.hdr", hdr)
            definition.write_text(
                f'vice-environment 1\nid {resource}\nimage "environment/{resource}.hdr"\n'
                "color_space linear\nscope local\nintensity 1\nrotation_degrees 0\n"
                "irradiance_size 32 16\nspecular_size 512 256\nspecular_mips 9\n"
                "brdf_lut_size 96\nsamples 96\n", encoding="utf-8",
            )
            resources.add(resource)
            data["entities"].append(entity)
        data["resources"] = sorted(resources)
        data["tower_probe_review"] = receipt
        (target / "district.json").write_text(
            json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
        target.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("room-bundle", "baked", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    stage(args.room_bundle.resolve(), args.baked.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
