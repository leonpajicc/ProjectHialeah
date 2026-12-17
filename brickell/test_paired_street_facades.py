from collections import Counter
import copy
import json
import math
import unittest

from brickell.art.paired_street_facades import (
    BAND_COUNTS, COOL, HEIGHT_ADJUST, LIMITS, PALETTE, PLAN_PATH, PODIUMS, TOWERS,
    center, clip_run, geometry, material_rgb, ring_for, street_edges, stripe_lanes,
)


class PairedFacades(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
        cls.parts = {p["name"]:p for p in cls.plan["parts"] if p["name"] in PODIUMS|TOWERS}
        cls.hero = geometry(cls.plan)
        cls.district = geometry(cls.plan,"district")

    def test_exact_plan_is_not_mutated_and_pair_sides_remain_distinct(self):
        plan = copy.deepcopy(self.plan)
        self.assertEqual(geometry(plan),self.hero)
        self.assertEqual(plan,self.plan)
        lux = center(ring_for(self.parts["SLS Lux podium"]))
        heights = center(ring_for(self.parts["Brickell Heights podium"]))
        self.assertGreater(lux[0],heights[0])
        self.assertEqual({b.part for b in self.hero}, PODIUMS|TOWERS)
        self.assertEqual(len(self.hero),7)

    def test_asymmetric_silhouette_and_bands_not_generic_twins(self):
        towers = {b.part:b for b in self.hero if b.part in TOWERS}
        high = {name:max(z for _,_,z in batch.positions) for name,batch in towers.items()}
        self.assertGreater(high["SLS Lux"],high["Brickell Heights east"])
        self.assertGreater(high["Brickell Heights east"],high["Brickell Heights west"])
        for name,batch in towers.items():
            source=self.parts[name]
            self.assertEqual(high[name],source["roof"]+HEIGHT_ADJUST.get(name,0))
            self.assertEqual(min(p[2] for p in batch.positions),source["base"])
            self.assertTrue(any(m in {"ivory","porcelain"} for m in batch.materials))
            self.assertIn("smoked-blue",batch.materials)
        self.assertEqual(len(set(BAND_COUNTS.values())),3)

    def test_original_palette_has_angular_slate_void_and_cool_majority(self):
        totals={}
        for side in (True,False):
            by_material=Counter()
            for row in range(46):
                lanes=list(stripe_lanes(side,row,46))
                self.assertTrue(lanes)
                coverage=sum(b-a for a,b,_ in lanes)
                self.assertLess(coverage,.88)
                for a,b,material in lanes:
                    self.assertTrue(0<=a<b<=1)
                    by_material[material]+=b-a
            totals[side]=sum(by_material.values())
            self.assertGreater(sum(by_material[c] for c in COOL),.60*totals[side])
            self.assertTrue({"coral","ocher","rose","cream"}<=set(by_material))
        self.assertGreater(totals[True],totals[False]*1.05)
        self.assertEqual(material_rgb((0,255,0)),(0,1,0,1))

    def test_runs_clip_to_exterior_edges_without_mirroring(self):
        for name in PODIUMS:
            peer = next(p for p in PODIUMS if p!=name)
            sides=street_edges(ring_for(self.parts[name]),center(ring_for(self.parts[peer])))
            self.assertTrue(sides)
            self.assertTrue(all(0<=u<=1 and 0<=v<=1 for _,_,u,v in sides))
        self.assertEqual(clip_run((0,0),(10,0),1,0,.2,.6),((4,0),(8,0)))
        self.assertIsNone(clip_run((0,0),(10,0),.2,.2,.1,.3))

    def test_hero_is_limited_to_limited_facades_and_district_is_cheaper(self):
        counts={}
        for detail,batches in (("hero",self.hero),("district",self.district)):
            counts[detail]=sum(b.triangles for b in batches)
            self.assertLessEqual(counts[detail],LIMITS[detail])
            for batch in batches:
                self.assertTrue(batch.faces)
                self.assertEqual(len(batch.faces),len(batch.materials))
                self.assertTrue(set(batch.materials)<=PALETTE.keys())
                self.assertTrue(all(math.isfinite(x) for p in batch.positions for x in p))
                for face in batch.faces:
                    self.assertGreaterEqual(len(face),3)
                    self.assertEqual(len(face),len(set(face)))
        self.assertLess(counts["district"],counts["hero"]*.70)
        with self.assertRaises(ValueError): geometry(self.plan,"ultra")


if __name__=="__main__":
    unittest.main()
