"""Ground contact and benchmark isolation regressions for the production fork."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from .landscape import CAMERA, STITCH_Y, BOUNDS, COAST_PARTS, Survey, identity, outside, place, prepare


class LandscapeTests(unittest.TestCase):
    def test_all_footprint_edges_stitch_to_the_existing_grade(self):
        survey = Survey(Image.new('F',(9,9),2.0))
        west,south,east,north = BOUNDS
        for x,z in ((west,0),(east,0),(0,south),(0,north),(west,south),(east,north)):
            self.assertEqual(outside(x,z),0)
            self.assertEqual(survey.height(x,z),STITCH_Y)
            self.assertEqual(survey.normal(x,z),(0.,1.,0.))

    def test_an_existing_tree_outside_the_boundary_gets_a_grounded_root(self):
        part = next(iter(COAST_PARTS))
        model = str(identity(f'mesh:coast_{part}_distant'))
        source = ('vice-world-source 1\n'
                  f'entity {CAMERA} spatial 0 1.6 0 1 transform 0 0 0 1 1 1 1 camera perspective 47 0.05 205 primary\n'
                  f'entity {identity("outside")} spatial -109 0 -74 1 transform 0 0 0 1 1 1 1 resource render_mesh {model}\n'
                  f'entity {identity("inside")} spatial -92 0 -74 1 transform 0 0 0 1 1 1 1 resource render_mesh {model}\n')
        art,count = place(source,Survey(Image.new('F',(9,9),1.5)))
        self.assertEqual(count,1)
        self.assertIn('47 0.05 440 primary',art)
        self.assertIn('spatial -109 -0.02 -74 ',art)
        self.assertIn('spatial -92 0 -74 ',art)
        self.assertIn('47 0.05 205 primary',source)

    def test_existing_art_assets_cannot_be_used_as_a_source(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root/'input'
            (source/'worlds').mkdir(parents=True)
            (source/'meshes').mkdir()
            (source/'worlds/redland.vworld').write_text('unchanged')
            (source/'meshes/field-apron.vmesh').write_text('existing art')
            with self.assertRaises(ValueError):
                prepare(source,root/'output')
            self.assertFalse((root/'output').exists())
            self.assertEqual((source/'meshes/field-apron.vmesh').read_text(),'existing art')


if __name__ == '__main__':
    unittest.main()
