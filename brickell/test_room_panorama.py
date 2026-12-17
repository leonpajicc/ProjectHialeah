"""Small checks for the procedural room art; no renderer or image files required."""

import unittest

from brickell.room_panorama import STYLES, box_entry, panorama, shade_ray


class RoomPanoramaTests(unittest.TestCase):
    def test_closed_directional_radiance_and_variant_identity(self):
        previous = []
        for style in STYLES:
            result = panorama(style, 32, 16)
            self.assertEqual(result, panorama(style, 32, 16))
            self.assertEqual((len(result[0]), len(result)), (32, 16))
            self.assertGreater(len({rgb for row in result for rgb in row}), 48)
            self.assertTrue(all(.04 <= value <= .86 for row in result for rgb in row for value in rgb))
            self.assertNotIn(result, previous)
            previous.append(result)

    def test_render_contract_and_two_phase_art(self):
        with self.assertRaises(ValueError):
            panorama("study", 32, 15)
        with self.assertRaises(ValueError):
            panorama("unknown", 32, 16)
        self.assertNotEqual(shade_ray("study", (0, 1, 0)), shade_ray("study", (0, -1, 0)))
        self.assertNotEqual(shade_ray("living", (0, 0, 1)), shade_ray("curtained", (0, 0, 1)))

    def test_nearest_furniture_surface_and_parallel_axis(self):
        self.assertEqual(box_entry((0,0,1), (-.1,-.1,.4), (.2,.2,.8)), (.4, 2))
        self.assertIsNone(box_entry((0,0,1), (.3,-.1,.4), (.5,.2,.8)))


if __name__ == "__main__":
    unittest.main()
