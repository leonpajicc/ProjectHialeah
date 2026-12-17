from collections import Counter
import copy
from itertools import pairwise
import json
import math
import unittest

from brickell.art.centre_silhouette import (
    MAX_BAND_OFFSET, MAX_CROWN_RISE, MAX_PIECES, MAX_TRIANGLES, PLAN_PATH,
    crowns, exposed_runs, on_segment, pairs, pieces_for, roof_frame,
)


class SilhouetteGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
        cls.output = pieces_for(cls.plan)

    def test_repeatable_bounded_additive_geometry(self):
        independent = copy.deepcopy(self.plan)
        self.assertEqual(self.output, pieces_for(independent))
        self.assertEqual(independent, self.plan)
        self.assertLessEqual(len(self.output), MAX_PIECES)
        self.assertLessEqual(sum(p.triangles for p in self.output), MAX_TRIANGLES)
        self.assertEqual(len({item.batch for item in self.output}), 6)

    def test_three_distinct_crown_heights_remain_inside_mapped_footprint(self):
        rises = set()
        for part in self.plan["parts"]:
            if part["name"] not in {"Rise", "Reach", "EAST Miami"}:
                continue
            ring = part["rings"][0]
            points = [v for piece in crowns(part) for v in piece.vertices]
            top = max(v[2] for v in points)-part["roof"]
            self.assertGreater(top, 4)
            self.assertLessEqual(top, MAX_CROWN_RISE)
            rises.add(round(top, 2))
            for x, y, z in points:
                cross = [(b[0]-a[0])*(y-a[1]) - (b[1]-a[1])*(x-a[0]) for a, b in pairs(ring)]
                self.assertTrue(min(cross) >= -1e-8 or max(cross) <= 1e-8)
                self.assertGreaterEqual(z, part["roof"]-.021)
        self.assertEqual(len(rises), 3)

    def test_central_crown_leaves_visible_negative_space(self):
        part = next(part for part in self.plan["parts"] if part["name"] == "EAST Miami")
        point = roof_frame(part)
        # A sample in the front opening of the stylized crown should be below
        # the lifted frame, outside the solid high shoulder and away from legs.
        sample = .74
        a = point(0, .14, 0)
        b = point(1, .14, 0)
        dx, dy = b[0]-a[0], b[1]-a[1]
        norm = dx*dx + dy*dy
        for item in crowns(part):
            longitudinal = [((x-a[0])*dx+(y-a[1])*dy)/norm for x,y,_ in item.vertices]
            low, high = min(longitudinal), max(longitudinal)
            if not low <= sample <= high:
                continue
            self.assertEqual(item.label, "lifted open crown frame")
            self.assertGreater(min(v[2] for v in item.vertices), part["roof"]+5.5)

    def test_undercut_not_decorated(self):
        part = {"outline": [(0,0),(18,0),(18,18),(0,18)],
                "rings": [[(0,0),(18,0),(18,18),(10,18),(10,6),(0,6)]]}
        edges = [(a,b) for a,b,_ in exposed_runs(part)]
        self.assertIn(((0,0),(18,0)), edges)
        self.assertNotIn(((10,18),(10,6)), edges)
        self.assertNotIn(((10,6),(0,6)), edges)

    def test_bands_stay_at_original_outer_edges_and_offset_limit(self):
        for p in (item for item in self.output if "podium" in item.part):
            parts = [part for part in self.plan["parts"] if part["name"] == p.part]
            for x,y,z in p.vertices:
                self.assertTrue(any(part["roof"]-12.5 <= z <= part["roof"]-4
                                    and any(on_segment((x,y), a,b,MAX_BAND_OFFSET)
                                            for a,b,_ in exposed_runs(part)) for part in parts))

    def test_geometry_is_closed_and_every_coordinate_finite(self):
        for piece in self.output:
            edges = Counter()
            for face in piece.faces:
                self.assertGreaterEqual(len(face), 3)
                self.assertEqual(len(set(face)), len(face))
                for a,b in pairwise((*face,face[0])):
                    edges[tuple(sorted((a,b)))] += 1
                    self.assertFalse(math.isclose(math.dist(piece.vertices[a],piece.vertices[b]), 0))
            self.assertEqual(set(edges.values()), {2})
            self.assertTrue(all(math.isfinite(component) for v in piece.vertices for component in v))


if __name__ == "__main__":
    unittest.main()
