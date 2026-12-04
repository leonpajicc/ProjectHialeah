"""Run the staged Redland native module and authored physics without a window."""
import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.check_fixture import require, run

from .build_nursery import AMBIENCE, CAMERA, PLAYER, identity
from .canal import CROSSINGS, canal_colliders
from .weather import RAIN_BANDS


def player_pose(world, entity_id):
    entity = next(entity for entity in world['entities'] if entity['id'] == entity_id)
    return entity['spatial']['global_position']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vice', type=Path, required=True)
    parser.add_argument('--weather', choices=('day','rain'), default='day')
    parser.add_argument('--build', type=Path, required=True,
                        help='JSON output from vice project build or run')
    args = parser.parse_args()
    vice = args.vice.resolve(strict=True)
    build = json.loads(args.build.read_text())
    require(build['ok'], 'Redland project did not build')
    project = build['data']
    counts = project['counts']
    require(project['game_module']['source_present'], 'The first-person module was not staged')
    require(counts['environments'] == 2 and counts['materials'] >= 20 and counts['meshes'] >= 20,
            f'Redland build did not stage the nursery scene: {counts}')
    # The staged size includes the mip table and padding. It is a conservative
    # upper bound on the texture bytes charged to VICE's 1 GiB budget.
    textures = Path(project['runtime_content_root'])/project['project_id']/'textures'
    cooked = [path.stat().st_size for path in textures.glob('*.vtexc')]
    require(cooked and sum(cooked) < 1024**3,
            f'Redland exceeds its VICE texture residency budget ({sum(cooked)/1024**2:.1f} MiB staged)')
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
        entities = {entity['id']:entity for entity in world['entities']}
        for index in range(14):
            surface = f'worker_{index:02d}'
            part = entities.get(str(identity(surface)))
            expected = (('render_mesh','mesh'),('render_material','material'))
            require(part and {(ref['role'],ref['resource']) for ref in part['resource_references']}
                    == {(role,str(identity(f'{kind}:{surface}'))) for role,kind in expected},
                    f'The nursery worker lost surface {surface}')
        for name,position,_ in canal_colliders():
            body = entities.get(str(identity(name)))
            require(body and body['rigid_box'] and body['rigid_box']['motion']=='static' and
                    all(math.isclose(a,b,abs_tol=.001) for a,b in zip(
                        body['spatial']['global_position'],position)),
                    f'Missing or misplaced canal collider {name}')
        for element in ('canal_water','canal_bed'):
            surface = entities.get(str(identity(element)))
            expected = {('render_mesh',str(identity(f'mesh:{element}'))),
                        ('render_material',str(identity(f'material:{element}')))}
            require(surface and {(ref['role'],ref['resource']) for ref in surface['resource_references']}
                    == expected, f'Missing authored canal surface {element}')
        probe = entities.get(str(identity('canal-reflection')))
        require(probe and probe['reflection_probe'] and
                any(ref['role']=='reflection_environment' and ref['resource']==str(identity('canal-probe'))
                    for ref in probe['resource_references']), 'Missing authored canal reflection probe')
        require(len(CROSSINGS)==2,'Expected both crossings in the farm loop')
        for shelter in ('loading-awning','receiving-roof'):
            require(entities[str(identity(shelter))]['rigid_box'],
                    f'Missing weather shelter collider {shelter}')
        bands = [entity for entity in RAIN_BANDS if entity in entities]
        raining = args.weather == 'rain'
        require(len(bands)==(len(RAIN_BANDS) if raining else 0),'Incorrect rain geometry for this profile')
        require(bool(entities.get(str(identity('sun'))))!=raining,'Incorrect direct sun for this profile')
        if raining:
            positions = sorted(player_pose(world,entity)[1] for entity in bands)
            require(all(math.isclose(high-low,4,abs_tol=.01) for low,high in zip(positions,positions[1:])),
                    'Rain bands drifted apart after restart')
        emitters = {entity['id']: entity['audio_emitter'] for entity in world['entities']
                    if entity.get('audio_emitter')}
        sounds = (*AMBIENCE,'rain-concrete') if raining else AMBIENCE
        for name in sounds:
            emitter = emitters.get(str(identity(name)))
            require(emitter and emitter['sound'] == str(identity('sound:'+name)) and
                    emitter['playing'] and emitter['looping'],
                    f'Redland lost the {name} ambience after restart')
            require(math.isclose(emitter['time'], 2.0, abs_tol=.02),
                    f'Redland did not restore the {name} playback position')
    print('Redland passed native module, physics, camera, worker, canal collision layout, weather, and checkpoint restart checks.')


if __name__ == '__main__':
    main()
