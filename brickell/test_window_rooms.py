"""Source-only deterministic fixtures for the Brickell glass review."""

import unittest

from brickell.window_rooms import (FACADE, PANE_UV, ROOM_COUNT, match_quad, read_plan, review_cameras,
                                   tower_rooms, validate_review, validate_room_fields)


class BrickellGlassSourceTests(unittest.TestCase):
    def setUp(self):
        self.plan = read_plan()
        self.rooms = tuple(tower_rooms(self.plan))

    def test_fixed_building_and_pane_identity(self):
        rooms = self.rooms
        self.assertEqual(rooms, tuple(tower_rooms(self.plan)))
        self.assertEqual(len(rooms), ROOM_COUNT)
        self.assertEqual(len({room.id for room in rooms}), ROOM_COUNT)
        self.assertEqual(len({room.seed for room in rooms}), ROOM_COUNT)
        self.assertEqual({room.metadata()["facade"] for room in rooms}, {FACADE})
        self.assertGreater(len({room.material(True)["emissive_intensity"] for room in rooms}), 5)
        self.assertGreaterEqual(len({room.image_name for room in rooms}), 3)
        lit = [r for r in rooms if r.material(True)["emissive_intensity"] > .2]
        self.assertGreater(len(lit), 0)
        self.assertLess(len(lit), len(rooms))
        self.assertTrue(all(r.material(True)["emissive_intensity"] < .46 for r in rooms))
        self.assertEqual(PANE_UV, ((0, 0), (1, 0), (1, 1), (0, 1)))
        self.assertEqual(rooms[0].id, "5240180e-f81a-5d35-98ad-dc2bdae9abf1")

    def test_replaces_only_matching_old_quads(self):
        for room in self.rooms:
            self.assertTrue(match_quad(room, room.opening_vertices()[::-1]))
        sample = self.rooms[0]
        outside = tuple((x, y+.20, z) for x, y, z in sample.opening_vertices())
        self.assertFalse(match_quad(sample, outside))
        self.assertFalse(match_quad(sample, sample.opening_vertices()[:3]))
        backing = tuple((x+(1 if i in (1,2) else -1), y, z) for i, (x,y,z) in enumerate(sample.opening_vertices()))
        self.assertFalse(match_quad(sample, backing))
        self.assertFalse(match_quad(sample, self.rooms[1].opening_vertices()))

    def test_rejects_invalid_material_fields(self):
        for depth, seed in ((0, 7), (4.1, 7), (float("nan"), 7), (1, True), (1, 65536)):
            with self.subTest(depth=depth, seed=seed), self.assertRaises(ValueError):
                validate_room_fields(depth, seed)

    def test_day_night_share_mapping_but_not_radiance(self):
        rooms, mapping = {}, {}
        for room in self.rooms:
            day, night = (room.material_name(mode) for mode in (False, True))
            rooms[room.name] = room.metadata()
            channels = {"emissive": {"image": room.image_name}}
            mapping[day] = {**room.material(False), "id": day, "channels": channels}
            mapping[night] = {**room.material(True), "id": night, "daytime_fallback": day,
                              "channels": channels}
            self.assertEqual(mapping[day]["room_seed"], mapping[night]["room_seed"])
            self.assertNotEqual(mapping[day]["emissive_intensity"], mapping[night]["emissive_intensity"])
        self.assertTrue(validate_review(rooms, mapping, review_cameras(self.plan), self.plan))
        with self.assertRaisesRegex(ValueError, "review cameras"):
            validate_review(rooms, mapping, {}, self.plan)
        first_night = self.rooms[0].material_name(True)
        mapping[first_night]["room_seed"] ^= 1
        with self.assertRaisesRegex(ValueError, "mapping differs"):
            validate_review(rooms, mapping, review_cameras(self.plan), self.plan)
        mapping[first_night]["room_seed"] ^= 1
        mapping[first_night]["metallic"] = 0
        with self.assertRaisesRegex(ValueError, "mapping differs"):
            validate_review(rooms, mapping, review_cameras(self.plan), self.plan)


if __name__ == "__main__":
    unittest.main()
