import unittest
from collections import Counter

from brickell.art.skyline_context_review import (
    BAND_GROUPS,
    CORE,
    LIMIT,
    PALETTE,
    build_meshes,
    loop,
)


class SkylineContextReviewTests(unittest.TestCase):
    lower = (0, 0, 0)
    upper = (28.8, 24.5, 209.34)

    def test_single_step_volume_keeps_the_full_art_inside_old_envelope(self):
        batches = build_meshes(self.lower, self.upper)
        self.assertEqual(len(batches), 3)
        for batch in batches:
            for vertex in batch.vertices:
                for v, lo, hi in zip(vertex, self.lower, self.upper):
                    self.assertLessEqual(lo, v)
                    self.assertLessEqual(v, hi)
        self.assertEqual(min(v[2] for v in batches[0].vertices), self.lower[2])
        self.assertGreater(max(v[2] for v in batches[0].vertices), self.upper[2]*.95)

    def test_real_setbacks_and_intentional_rhythm_breaks(self):
        crown = [section for section in CORE if section[0] > .7]
        self.assertGreaterEqual(len(set(s[1] for s in crown)), 5)
        self.assertGreater(crown[0][1], crown[-1][1])
        self.assertGreater(crown[-1][3], crown[0][3])
        self.assertTrue(all(b[0]-a[1] >= .01 for a,b in zip(BAND_GROUPS, BAND_GROUPS[1:])))

    def test_face_validity_closed_solids_palette_and_triangle_budget(self):
        self.assertLess(sum(b.triangles for b in build_meshes(self.lower, self.upper)),
                        LIMIT)
        for batch in build_meshes(self.lower, self.upper):
            self.assertEqual(len(batch.faces), len(batch.slots))
            self.assertTrue(set(batch.slots) <= set(PALETTE))
            self.assertTrue(all(len(face) == len(set(face)) for face in batch.faces))
            edges = Counter((a,b) for f in batch.faces for a,b in zip(f, f[1:]+f[:1]))
            self.assertTrue(all(n == 1 and edges[(b,a)] == 1
                                for (a,b),n in edges.items()))

    def test_output_is_deterministic_and_invariant_to_site_translation(self):
        a = build_meshes(self.lower, self.upper)
        self.assertEqual(a, build_meshes(self.lower, self.upper))
        delta = (96.1, -224.4, 11.2)
        b = build_meshes(delta, tuple(v+d for v,d in zip(self.upper,delta)))
        for batch_a,batch_b in zip(a,b,strict=True):
            self.assertEqual(batch_a.faces, batch_b.faces)
            self.assertEqual(batch_a.slots, batch_b.slots)
            for p,q in zip(batch_a.vertices,batch_b.vertices,strict=True):
                self.assertTrue(all(abs(v-d-u) < 1e-10 for u,v,d in zip(p,q,delta)))

    def test_different_size_requires_explicit_reauthoring(self):
        with self.assertRaisesRegex(ValueError, "expected envelope"):
            build_meshes((0,0,0), (75,90,80))

    def test_gap_and_corner_profile_are_not_axis_boxes(self):
        points = loop(0,0,0,.5,.5,.23)
        self.assertEqual(len(set(points)), 12)
        self.assertNotIn((.5,.5,0), points)


if __name__ == "__main__":
    unittest.main()
