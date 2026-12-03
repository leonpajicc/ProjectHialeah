"""Run the staged Redland native module and authored physics without a window."""
import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.check_fixture import require, run

from .build_nursery import CAMERA, PLAYER


def player_pose(world, entity_id):
    entity = next(entity for entity in world['entities'] if entity['id'] == entity_id)
    return entity['spatial']['global_position']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vice', type=Path, required=True)
    parser.add_argument('--build', type=Path, required=True,
                        help='JSON output from vice project build or run')
    args = parser.parse_args()
    vice = args.vice.resolve(strict=True)
    build = json.loads(args.build.read_text())
    require(build['ok'], 'Redland project did not build')
    project = build['data']
    counts = project['counts']
    require(project['game_module']['source_present'], 'The first-person module was not staged')
    require(counts['environments'] == 1 and counts['materials'] >= 20 and counts['meshes'] >= 20,
            f'Redland build did not stage the nursery scene: {counts}')
    with TemporaryDirectory(prefix='hialeah-redland-check-') as temp:
        first = Path(temp) / 'first.vworldc'
        second = Path(temp) / 'second.vworldc'
        boot = run(vice, 'runtime', 'simulate', project['game_executable'], 120, first)
        resume = run(vice, 'runtime', 'simulate', project['game_executable'], 120, second, '--restore', first)
        require(boot['physics'] and resume['physics'], 'Authored native physics failed to start')
        require(abs(int(resume['world_ticks']) - 2_000_000) <= 1, 'Redland checkpoint lost time')
        world = run(vice, 'world', 'inspect', second)
        player, camera = player_pose(world, PLAYER), player_pose(world, CAMERA)
        require(math.isclose(camera[1] - player[1], 1.6, abs_tol=.01),
                'The started game module did not maintain the first-person camera')
        require(math.isclose(camera[0], player[0], abs_tol=.01) and
                math.isclose(camera[2], player[2], abs_tol=.01),
                'The first-person camera lost the player after restart')
    print('Redland passed native module, authored physics, first-person camera, and checkpoint restart checks.')


if __name__ == '__main__':
    main()
