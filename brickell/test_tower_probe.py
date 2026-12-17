"""Read-only math checks and isolated derivative-bundle staging fixture."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import UUID, uuid5

from brickell.tower_probe import (LOOKS, QA_ENGINE, SCHEMA, additions, digest, room_bundle, sky_header,
                                  stage, tower_placement, validate_receipt)
from brickell.window_rooms import NAMESPACE, read_plan, tower_rooms


def sample():
    plan = read_plan()
    namespace = NAMESPACE
    return plan, {
        "schema": "vice.district", "version": 1, "id": str(namespace), "asset_root": "runtime-assets",
        "source": {"sha256": "d" * 64},
        "sky_profiles": {look: str(uuid5(namespace, f"sky/{look}")) for look in LOOKS},
        "glass_review": {"version": 1, "rooms": {room.name: room.metadata() for room in tower_rooms(plan)}},
        "entities": [], "resources": [],
    }


def sky_text(look, sky_id, intensity):
    return (f"vice-environment 1\nid {sky_id}\n"
            f'image "environment/{look}.hdr"\ncolor_space linear\nscope global\n'
            f"rotation_degrees 0\nintensity {intensity}\n")


class TowerProbeFixtures(unittest.TestCase):
    def test_box_covers_pilot_only_above_ground(self):
        plan, _ = sample()
        placement = tower_placement(plan)
        pos = placement["position"]
        bounds = placement["half_extents"]
        self.assertGreater(pos[1] - bounds[1], 30)
        self.assertLess(bounds[0], 10)
        self.assertGreater(pos[2], 0)
        weights = []
        for room in tower_rooms(plan):
            for x, y, z in room.corners:
                self.assertTrue(all(abs(p-c) < b for p,c,b in zip((x,z,-y), pos, bounds, strict=True)))
            center = [sum(p[i] for p in room.corners) / 4 for i in range(3)]
            x,y,z = center
            edge = min(e-abs(a-b) for a,b,e in zip((x,z,-y), pos, bounds, strict=True))
            weights.append(edge / placement["blend"])
        self.assertGreater(min(weights), .25)
        self.assertLess(max(weights), .70)

    def test_distinct_probe_ids_and_sky_conditions(self):
        plan, data = sample()
        first = tuple(additions(data, tower_placement(plan)))
        self.assertEqual(first, tuple(additions(data, tower_placement(plan))))
        self.assertEqual(len({resource for _, resource, _ in first}), 2)
        self.assertEqual(len({record["id"] for _, _, record in first}), 2)
        for look, resource, record in first:
            UUID(resource)
            UUID(record["id"])
            self.assertTrue(record["components"].endswith(f"resource sky_environment {data['sky_profiles'][look]}"))
            self.assertEqual(record["kind"], "reflection_probe")

    def test_sky_identity_requires_exact_id_orientation_and_intensity(self):
        _, data = sample()
        sky = data["sky_profiles"]["clear"]
        valid = sky_text("clear", sky, .72)
        self.assertEqual(sky_header(valid, "clear", sky), .72)
        for bad in (valid.replace(sky, str(NAMESPACE)),
                    valid.replace("rotation_degrees 0", "rotation_degrees 5"),
                    valid.replace("intensity 0.72", "intensity nan"),
                    valid + "intensity 1\n"):
            with self.assertRaises(ValueError):
                sky_header(bad, "clear", sky)

    def test_receipt_rejects_different_source_or_sky(self):
        source = {"room_district_sha256": "a"*64, "skies": {"clear": "b"*64, "night": "c"*64}}
        receipt = {"schema": SCHEMA, "version": 1, "engine": QA_ENGINE, "source": deepcopy(source),
                   "cube_face_pixels": 128, "images": {"clear": "a"*64, "night": "f"*64}}
        validate_receipt(receipt, source)
        diverged = deepcopy(receipt)
        diverged["source"]["skies"]["night"] = "d"*64
        with self.assertRaisesRegex(ValueError, "provenance"):
            validate_receipt(diverged, source)

    def test_stage_preserves_baseline_and_all_existing_assets(self):
        _, data = sample()
        with TemporaryDirectory() as directory:
            path = Path(directory)
            baseline, baked, output = (path / label for label in ("room-only", "baked", "room-probe"))
            env = baseline / "runtime-assets" / "environment"
            env.mkdir(parents=True)
            (baseline / "runtime-assets" / "unchanged.mesh").write_bytes(b"fixed-sample")
            baked.mkdir()
            manifest = baseline / "district.json"
            base_bytes = json.dumps(data).encode()
            manifest.write_bytes(base_bytes)
            for look in LOOKS:
                (env / f"{look}.hdr").write_bytes((f"#?RADIANCE\nsource-{look}\n").encode())
                (env / f"{look}.venv").write_text(sky_text(look, data["sky_profiles"][look], 1), encoding="utf-8")
                (baked / f"{look}.hdr").write_bytes((f"#?RADIANCE\nprobe-{look}\n").encode())
            _, source = room_bundle(baseline)
            receipt = {"schema": SCHEMA, "version": 1, "engine": QA_ENGINE, "source": source,
                       "cube_face_pixels": 128, "images": {look: digest(baked / f"{look}.hdr") for look in LOOKS}}
            (baked / "tower-probe.json").write_text(json.dumps(receipt), encoding="utf-8")
            stage(baseline, baked, output)
            self.assertEqual(manifest.read_bytes(), base_bytes)
            for file in (baseline / "runtime-assets").rglob("*"):
                if file.is_file():
                    self.assertEqual(digest(file), digest(output / file.relative_to(baseline)))
            result = json.loads((output / "district.json").read_text())
            self.assertEqual(result["glass_review"], data["glass_review"])
            self.assertEqual(len(result["entities"]), 2)
            self.assertEqual(result["tower_probe_review"], receipt)
            (baked / "night.hdr").write_bytes(b"#?RADIANCE\nwrong-night")
            with self.assertRaisesRegex(ValueError, "hash"):
                stage(baseline, baked, path / "bad-variant")


if __name__ == "__main__":
    unittest.main()
