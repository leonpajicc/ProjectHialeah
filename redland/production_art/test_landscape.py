"""Ground contact and benchmark isolation regressions for the production fork."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from .landscape import (
    BOUNDS, CAMERA, COAST_PARTS, STITCH_Y, Survey, identity, outside, place, prepare, replace_canal_palms,
)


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

    def test_palm_overlay_moves_one_assembly_and_keeps_other_draws(self):
        leaf = '80743c19-19c6-50a5-b211-b943c78ea514'
        trunk = 'e82bb36c-44ee-5e9b-a388-c738894fd7bb'

        def draw(entity, x, mesh, material):
            return (f'entity {entity} spatial {x} 0 -81 1 transform 0 0 0 1 1 1 1 '
                    f'resource render_mesh {mesh} resource render_material {material}')

        original = '\n'.join((
            'vice-world-source 1', 'resource leaves', 'resource old-trunk',
            draw('palm',-.4,'leaves',leaf), draw('trunk',-28,'old-trunk',trunk),
            draw('unrelated',2,'street','different-material'),
        ))
        with TemporaryDirectory() as directory:
            base = Path(directory)
            source, output = base/'canal', base/'output'
            (source/'worlds').mkdir(parents=True)
            (source/'meshes').mkdir()
            (output/'meshes').mkdir(parents=True)
            variant = '\n'.join((draw('palm',5.2,'leaves',leaf),draw('trunk',-28,'new-trunk',trunk)))
            (source/'worlds/canal.vworld').write_text(variant)
            for part in ('leaves','new-trunk'):
                (source/'meshes'/f'{part}.vmesh').write_text(part)
            (output/'meshes/old-trunk.vmesh').write_text('old trunk')
            result,translated = replace_canal_palms(original,source,output)
            self.assertEqual(translated,{'before':(-.4,0.,-81.),'after':(5.2,0.,-81.)})
            self.assertIn(draw('unrelated',2,'street','different-material'),result)
            self.assertIn('resource new-trunk',result)
            self.assertNotIn('resource old-trunk',result)
            self.assertFalse((output/'meshes/old-trunk.vmesh').exists())


if __name__ == '__main__':
    unittest.main()
