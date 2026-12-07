"""Regression checks for the production asset conversion and terrain tie-ins."""
import json
from math import isclose
from pathlib import Path
from types import SimpleNamespace
import unittest

from . import reconstruct_terrain as reconstruction
from .vegetation import fit_leaf


class TerrainTest(unittest.TestCase):
    def setUp(self):
        survey = SimpleNamespace(elevation=lambda x, z: 1.0,
                                 height=lambda x, z: reconstruction.STITCH_Y)
        plan = json.loads(Path(reconstruction.HERE / 'master-site.json').read_text())
        self.grade = reconstruction.Grade(survey, None, plan['crop_blocks'])

    def test_boundaries_and_foundations_keep_their_tie_in(self):
        for x, z in [(-100, 0), (-69, 40), (0, -160), (100, -100),
                     (18, -9), (45, -120), (-1, -93), (2, -104)]:
            self.assertEqual(self.grade.sample(x, z), reconstruction.STITCH_Y)

    def test_road_and_drainage_have_a_physical_cross_section(self):
        z = 10
        center, width = reconstruction.road_section(z)
        crown = self.grade.sample(center, z)
        rut = self.grade.sample(center + 1, z)
        swale = self.grade.sample(center + width + 2, z)
        self.assertGreater(crown, rut + 0.04)
        self.assertGreater(crown, swale + 0.2)
        self.assertGreater(self.grade.weights(center, z)[2], 0.9)
        self.assertLess(self.grade.weights(center + width + 2, z)[2], 0.1)

    def test_quad_fit_keeps_leaf_orientation(self):
        rows = [((u * 2, v, u + v), (u, v))
                for u, v in [(0.1, 0.1), (0.8, 0.1), (0.8, 0.7), (0.1, 0.7), (0.3, 0.5)]]
        _, points, uv = fit_leaf(rows, (0, 3, 1))
        self.assertLess(uv[1][1], uv[0][1] + 1.e-7)
        for (x, y, z), (u, v) in zip(points, uv):
            self.assertTrue(isclose(x, 2 * u) and isclose(y, v) and isclose(z, u + v))


if __name__ == '__main__':
    unittest.main()
