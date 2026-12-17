import json
from pathlib import Path
import unittest
from math import isclose


class Centre(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(
            (Path(__file__).parent / "art" / "centre-plan.json").read_text()
        )

    def test_site_frame(self):
        a, b, c, d, x, y = self.plan["utm_offset_to_site"]
        self.assertAlmostEqual(a * d - b * c, 1)
        self.assertAlmostEqual(a * b + c * d, 0)
        self.assertTrue(-18 < c * 26.15 + d * (-107.4) + y < -12)
        self.assertIn("OpenStreetMap", self.plan["attribution"])

    def test_projected_area(self):
        def area(ring):
            return (
                sum(x * v - y * u for (x, y), (u, v) in zip(ring, ring[1:] + ring[:1]))
                / 2
            )

        for part in self.plan["parts"]:
            self.assertGreater(part["roof"], part["base"])
            area_foot = sum(map(area, part["rings"]))
            self.assertGreater(area_foot, 0)
            area_top = sum(abs(area(f)) for f in part["roof_faces"])
            self.assertTrue(isclose(area_top, area_foot, abs_tol=0.01), part["name"])

    def test_podiums_and_towers(self):
        self.assertEqual(len({p["way"] for p in self.plan["parts"]}), 21)
        self.assertTrue(
            {
                "Rise",
                "Reach",
                "EAST Miami",
                "West office",
                "East office",
                "Climate Ribbon",
                "North podium",
                "West podium",
                "East podium",
                "830 Brickell",
                "SLS Lux",
                "Solitair",
            }
            <= {p["name"] for p in self.plan["parts"]}
        )

    def test_transport(self):
        paths = self.plan["paths"]
        self.assertEqual(len(paths), 55)
        self.assertEqual(sum(p["rail"] for p in paths), 6)
        for p in paths:
            self.assertGreaterEqual(len(p["path"]), 2)
            self.assertGreater(p["way"], 0)
            self.assertTrue(p["version"])
