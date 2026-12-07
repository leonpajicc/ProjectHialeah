import struct
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from terrain import BERMUDA, mask_grass


class GrassOpacityTests(unittest.TestCase):
    def test_atlas_uses_full_16_bit_range_and_masked_material(self):
        with TemporaryDirectory() as scratch:
            root = Path(scratch) / 'assets'
            cache = Path(scratch) / 'cache'
            for path in (root / 'materials', root / 'textures', cache / 'textures'):
                path.mkdir(parents=True)
            base = root / 'textures' / f'{BERMUDA}-base.png'
            Image.new('RGB', (3, 1), (82, 97, 32)).save(base)
            orm = root / 'textures' / f'{BERMUDA}-orm.png'
            Image.new('RGB', (3, 1), (180, 150, 0)).save(orm)
            alpha = Image.frombytes('I;16', (3, 1), struct.pack('<3H', 0, 32768, 65535))
            alpha.save(cache / 'textures' / f'{BERMUDA}_alpha_1k.png')

            mask_grass(root, cache, BERMUDA)

            with Image.open(base) as result:
                self.assertEqual(list(result.getchannel('A').getdata()), [0, 128, 255])
                self.assertEqual(result.getpixel((1, 0))[:3], (82, 97, 32))
            with Image.open(orm) as result:
                self.assertEqual(result.getpixel((1, 0)), (180, 150, 190))
            texture = root / 'textures' / f'{BERMUDA}-base.vtex'
            material = root / 'materials' / f'{BERMUDA}.vmat'
            self.assertIn('alpha_coverage 0.5', texture.read_text())
            self.assertIn('fragment vice_masked_foliage_fs', material.read_text())


if __name__ == '__main__':
    unittest.main()
