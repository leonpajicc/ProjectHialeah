"""Source checks for shared geometry, seams, clearance and modest mesh cost."""
from collections import Counter
from math import isfinite, dist
import unittest

from brickell.ribbon_form import (CHORD_SECTIONS, SPAN_SECTIONS, SPANS, blade_mesh, divisions,
                                   roof_height, station_centers)


class RibbonFormTests(unittest.TestCase):
    def test_each_blade_is_one_closed_connected_skin(self):
        for span in SPANS:
            center = station_centers(span)[4]
            vertices, faces = blade_mesh(span,center)
            self.assertEqual((vertices,faces),blade_mesh(span,center))
            self.assertEqual(len(vertices),2*(SPAN_SECTIONS+1)*(CHORD_SECTIONS+1))
            self.assertTrue(all(isfinite(value) for p in vertices for value in p))
            counts = Counter()
            for face in faces:
                self.assertEqual(len(set(face)),4)
                for a,b in zip(face,face[1:]+face[:1]):
                    self.assertGreater(dist(vertices[a],vertices[b]), .005)
                    counts[a,b] += 1
            # Opposing half-edges, including the outer hems; no overlaps
            # or holes at subdivision boundaries.
            self.assertTrue(all(n==1 and counts[b,a]==1 for (a,b),n in counts.items()))

    def test_neighboring_blades_have_air_gaps_and_headroom(self):
        row = CHORD_SECTIONS+1
        for span in SPANS:
            ax = 1 if span.vertical else 0
            meshes = [blade_mesh(span,p)[0] for p in station_centers(span)]
            self.assertTrue(all(15 < vertex[2] < 22 for mesh in meshes for vertex in mesh))
            for previous,current in zip(meshes,meshes[1:]):
                for i in range(SPAN_SECTIONS+1):
                    lo,hi=i*row,(i+1)*row
                    gap=min(p[ax] for p in current[lo:hi])-max(p[ax] for p in previous[lo:hi])
                    self.assertGreater(gap,.35)
            for vertices in meshes:
                for p in vertices:
                    across = (span.centre-p[0] if span.vertical else p[1]-span.centre)/(span.width/2)
                    self.assertLess(p[2]+.10, roof_height(span,p[ax],across))

    def test_support_and_sculptural_crest_budgets(self):
        count = sum(2*len(blade_mesh(span,p)[1]) for span in SPANS for p in station_centers(span))
        self.assertLess(count, 3140*12, "continuous textile replaces rather than adds to tiled patches")
        for span in SPANS:
            rail = divisions(span, 4.4)
            self.assertEqual((rail[0],rail[-1]),(span.start,span.end))
            heights = [roof_height(span,t,-1) for t in rail]
            self.assertGreater(max(heights)-min(heights),1.1)


if __name__ == "__main__":
    unittest.main()
