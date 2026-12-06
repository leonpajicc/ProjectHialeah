"""Verify the west frontage consumes only its own art and preserves gameplay edges."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from .landscape import Survey
from .service_entrance import FENCE_LINE, SITE_PARTS, build_world, cut_existing_west_road
from ..build_nursery import identity


class FrontageTests(unittest.TestCase):
    def test_west_road_keeps_other_road_triangles(self):
        vertices = ('vertex -72 0 -114', 'vertex -66 0 -114', 'vertex -72 0 14',
                    'vertex -66 0 14', 'vertex 4 0 -115', 'vertex 5 0 -115',
                    'vertex 5 0 -119')
        with TemporaryDirectory() as t:
            across = Path(t)
            source,dest = across/'source.vmesh',across/'output.vmesh'
            original = '\n'.join((*vertices,'triangle 0 1 2','triangle 2 1 3','triangle 4 5 6'))+'\n'
            source.write_text(original)
            dest.write_text(original)
            cut_existing_west_road(source,dest)
            self.assertEqual(source.read_text(),original)
            self.assertIn('triangle 4 5 6',dest.read_text())
            self.assertNotIn('triangle 0 1 2',dest.read_text())

    def test_composition_preserves_camera_and_boundary_collider(self):
        old_mesh = identity('mesh:west-service-connection')
        collider = 'entity north-collider spatial 0 1.7 40 1 transform 0 0 0 1 200 3.4 .4 rigid_body static'
        source = ('vice-world-source 1\n'
                  f'resource {old_mesh}\n'
                  f'entity old-track spatial 0 0 0 resource render_mesh {old_mesh} resource render_material gravel\n'
                  f'{collider}\n'
                  'entity camera spatial -70 1.6 34 camera perspective 47 0.05 440 primary\n')
        target=build_world(source,Survey(Image.new('F',(7,7),1.5)))
        self.assertNotIn('old-track',target)
        self.assertIn(collider,target)
        self.assertIn('camera perspective 47 0.05 440 primary',target)
        self.assertAlmostEqual(FENCE_LINE,40.0-.2)
        for surface in SITE_PARTS:
            self.assertIn(f'resource {identity("mesh:"+surface)}',target)


if __name__=='__main__':
    unittest.main()
