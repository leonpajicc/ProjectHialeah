"""Capture production-art review poses and a native west service traversal."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image

from .landscape import BOUNDS, CAMERA
from ..build_nursery import PLAYER

ROOT = Path(__file__).parent


def position_view(text, position, target, gameplay=False):
    x,y,z = position
    yaw = math.atan2(x-target[0],z-target[1])
    rotation = f'0 {math.sin(yaw/2):.9f} 0 {math.cos(yaw/2):.9f} 1 1 1'

    def pose(entity, height, component, world):
        pattern = rf'^(entity {entity} spatial) [^\n]+? ({component} [^\n]+)$'
        updated,count = re.subn(pattern,lambda m:
            f'{m[1]} {x} {height} {z} 1 transform {rotation} {m[2]}',world,flags=re.M)
        if count != 1:
            raise ValueError(f'Could not locate exactly one {component} entity in the unified World')
        return updated

    if gameplay:
        text = pose(PLAYER,0,'character',text)
    return pose(CAMERA,y,'camera perspective',text)


def check_walk(path):
    with path.open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 140:
        raise ValueError('Expected the complete 140-frame west service walk')
    points = [tuple(float(row[f'camera_{axis}']) for axis in 'xyz') for row in rows]
    west,south,east,north = BOUNDS
    if not all(west<=x<=east and south<=z<=north and y>0 for x,y,z in points):
        raise ValueError('The player left the bounded site or fell through the road')
    if max(z for _,_,z in points) < 38.5:
        raise ValueError('The player did not reach the playable northern end of the service road')
    return {'frames':len(points),'start':points[0],'finish':points[-1],
            'camera_extent':[(min(axis),max(axis)) for axis in zip(*points)]}


def review(build, world_cooker, capture, output, walk, views_path):
    report = json.loads(build.read_text())
    if report.get('command') != 'project.build' or not report.get('ok'):
        raise ValueError('Use a successful project build JSON file')
    project = report['data']
    if project.get('game_target') != 'hialeah-redland-world':
        raise ValueError('Use the unified Redland production-art stage')
    authored = Path(project['startup_world']).read_text()
    output.mkdir(parents=True)
    views = json.loads(views_path.read_text())
    with TemporaryDirectory(prefix='redland-review-',dir=output) as temporary:
        scratch = Path(temporary)
        content = scratch/'content'
        shutil.copytree(project['runtime_content_root'],content,copy_function=os.link,
                        ignore=shutil.ignore_patterns('*.vworldc','*.vice-lock'))
        source = scratch/'review.vworld'
        world = content/project['project_id']/'worlds/redland.vworldc'

        def render(position, target, dest, native_walk=False):
            source.write_text(position_view(authored,position,target,native_walk))
            world.unlink(missing_ok=True)
            subprocess.run([world_cooker,'--input',source,'--output',world],
                           check=True,stdout=subprocess.DEVNULL)
            dest.mkdir()
            command = [capture,project['runtime_manifest'],content,dest,'1280','720','10',
                       '140' if native_walk else '1','0','1','0']
            if native_walk:
                command += ['--gameplay',ROOT/'west-service.input','12']
            subprocess.run(command,check=True)

        for view in views:
            destination = scratch/view['id']
            render(view['position'],view['target'],destination)
            with Image.open(destination/'0-display.ppm') as frame:
                frame.save(output/f'{view["id"]}.png')
        if walk:
            destination = output/'west-service'
            render((-69.,1.6,16.),(-69.,39.),destination,native_walk=True)
            summary = check_walk(destination/'frames.csv')
            (output/'west-service.json').write_text(json.dumps(summary,indent=2)+'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('build','world-cooker','capture','output'):
        parser.add_argument(f'--{name}',type=Path,required=True)
    parser.add_argument('--walk',action='store_true',help='Retain 140 native frames for video encoding')
    parser.add_argument('--views',type=Path,default=ROOT/'survey.json',
                        help='Camera pose manifest for this part of the production World')
    args = parser.parse_args()
    review(args.build,args.world_cooker.resolve(),args.capture.resolve(),args.output,args.walk,args.views)


if __name__ == '__main__':
    main()
