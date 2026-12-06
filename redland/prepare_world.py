"""Prepare the single playable Redland World from its locked art sources."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from .art_review.fetch_assets import fetch_assets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender', type=Path, required=True)
    parser.add_argument('--blender-python', type=Path, required=True,
                        help="Directory containing Pillow for Blender's Python")
    parser.add_argument('--engine-source', type=Path, required=True)
    parser.add_argument('--source-dir', type=Path, required=True,
                        help='Content cache for the nursery and canal source downloads')
    parser.add_argument('--production-layout', action='store_true',
                        help='Prepare the production-art canal layout in this checkout')
    args = parser.parse_args()
    blender, engine = args.blender.resolve(), args.engine_source.resolve()
    source = args.source_dir.resolve()
    root = Path(__file__).resolve().parents[1]
    process_env = {**os.environ, 'PYTHONPATH': str(args.blender_python.resolve())}
    fetch_assets(source / 'canal')

    def run(*argv, env=None):
        subprocess.run(argv, cwd=root, env=env, check=True)

    with TemporaryDirectory(prefix='redland-cook-') as temporary:
        work = Path(temporary)
        blend, probe = work/'canal.blend', work/'canal-probe.hdr'
        script = root/'redland'/'art_review'
        layout = ['--production-layout'] if args.production_layout else []
        run(blender, '-b', '--factory-startup', '--python-exit-code', '1',
            '--python', script/'build.py', '--', '--canal-site', '--cpu',
            '--assets', source/'canal', '--blend', blend, *layout)
        run(blender, '-b', '--factory-startup', blend, '--python-exit-code', '1',
            '--python', script/'bake_preview_probe.py', '--', '--output', probe)
        run(blender, '-b', '--factory-startup', blend, '--python-use-system-env',
            '--python-exit-code', '1', '--python', script/'export_vice.py', '--',
            '--canal-site', '--vice', engine, '--output', work/'canal', '--probe', probe, env=process_env)
        run(sys.executable, '-m', 'redland.build_nursery', '--engine-source', engine,
            '--source-dir', source/'nursery', '--canal-export', work/'canal'/'assets')


if __name__ == '__main__':
    main()
