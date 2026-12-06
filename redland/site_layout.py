"""Shared metre coordinates for the nursery and the imported canal."""
import json
from pathlib import Path
import shutil

# The art study's y=28 bridge meets the nursery drive at x=0.
# Study z=.65 is the elevation of the surrounding nursery ground.
CANAL_X = (-35, 25)
CANAL_Z = (-93, -49)
BOUNDS = (-100, -160, 100, 40)
BRIDGE_STATION = 28
CANAL_CENTER = -71
GROUND_ELEVATION = .65


def runtime_id(number):
    return f'a9ea1ea0-4b51-4dbd-91c8-{number:012x}'


def import_canal(source: Path, assets: Path):
    """Install the generated canal resources and return the authored World rows."""
    audit_path = source.parent / 'geometry-audit.json'
    if not audit_path.is_file():
        raise ValueError('Export the canal with --canal-site to produce its fidelity audit')
    audit = json.loads(audit_path.read_text())
    if (not audit.get('source_placements') or
            audit['source_placements'] != audit.get('exported_placements') or
            any(row['opacity_path'] == 'geometric-cutout' for row in audit['materials'].values())):
        raise ValueError('Redland requires the authored canal placements and texture opacity')
    for folder in ('environment', 'textures', 'materials', 'meshes'):
        for path in sorted((source / folder).iterdir()):
            target = assets / folder / path.name
            if target.exists():
                if path.read_bytes() == target.read_bytes():
                    continue
                raise ValueError(f'Canal resource collides with the nursery cook: {target.name}')
            shutil.copyfile(path, target)
    rows = (source / 'worlds' / 'canal.vworld').read_text().splitlines()
    return [row for row in rows if row.startswith(('resource ', 'entity '))]


def site_floor():
    x0, z0, x1, z1 = BOUNDS
    cx0, cx1 = CANAL_X
    cz0, cz1 = CANAL_Z
    for index, (left, south, right, north) in enumerate((
        (x0, z0, x1, cz0), (x0, cz1, x1, z1),
        (x0, cz0, cx0, cz1), (cx1, cz0, x1, cz1),
    )):
        yield (f'site-floor-{index}', ((left + right)/2, -.50, (south + north)/2),
               (right - left, 1, north - south))
    for x in (x0, x1):
        yield (f'site-limit-x-{x}', (x, 1.7, (z0 + z1)/2), (.4, 3.4, z1 - z0))
    for z in (z0, z1):
        yield (f'site-limit-z-{z}', ((x0 + x1)/2, 1.7, z), (x1 - x0, 3.4, .4))


def in_canal(x, z):
    return CANAL_X[0] <= x <= CANAL_X[1] and CANAL_Z[0] <= z <= CANAL_Z[1]


def surrounding_land(geometry=None):
    """Build the service loop and the edge of the residential area."""
    houses = ((42,-120,13,9), (68,-126,11,8), (77,-101,14,9), (62,-145,11,9))
    if geometry is None:
        return [(f'house-{index}', (x,1.45,z), (w,2.9,d))
                for index,(x,z,w,d) in enumerate(houses)]

    g = geometry
    for x0,z0,x1,z1 in ((-1.50,-114,1.50,-93),(-66,-119,53,-114),
                        (30,-152,35,-117),(35,-134,87,-129),(-72,-114,-66,14)):
        g.ground('farm_gravel',x0,z0,x1,z1,.008,2.6,(.70,.70,.61))
    for x,z,w,d in houses:
        g.box('base',x,.11,z,w+.44,.22,d+.46,(.81,.79,.70),tile=2.2)
        g.box('exterior_stucco',x,1.53,z,w,2.84,d,(.87,.84,.72),tile=2.5)
        g.box('wood',x,2.99,z,w+1.00,.19,d+1.00,(.63,.59,.51))
        left, right = x-w/2-.55, x+w/2+.55
        front, rear = z+d/2+.58, z-d/2-.58
        eaves, ridge = 3.08, 4.18
        g.face('roof',[(right,eaves,front),(right,ridge,z),(left,ridge,z),(left,eaves,front)],(.29,.22,.18))
        g.face('roof',[(left,eaves,rear),(left,ridge,z),(right,ridge,z),(right,eaves,rear)],(.29,.22,.18))
        for flank, wing in ((left,1),(right,-1)):
            corners = [(flank+.35*wing,eaves,front-.4),(flank+.35*wing,eaves,rear+.4),
                       (flank+.35*wing,ridge-.05,z)]
            g.face('exterior_stucco',corners if wing<0 else corners[::-1],(.76,.75,.68))
        for dx in (-w*.32,w*.25):
            g.box('base',x+dx,1.81,z+d/2,1.52,1.18,.14,(.92,.93,.85))
            g.box('glass',x+dx,1.81,z+d/2+.076,1.34,1.00,.027,(.66,.72,.71))
            g.box('wood',x+dx,1.81,z+d/2+.099,.052,.99,.025,(.75,.78,.74))
            g.box('wood',x+dx,1.81,z+d/2+.099,1.32,.056,.025,(.75,.78,.74))
        g.box('wood',x-.65,1.17,z+d/2+.055,.96,2.05,.12,(.53,.52,.40))
        g.box('base',x-.65,.11,z+d/2+.57,1.36,.22,.96,(.77,.75,.66))
        g.ground('farm_gravel',x-1.4,z+d/2+.6,x+.1,z+d/2+4.4,.012,1.4)
    for x,z in ((-37,-109),(-56,-115),(25,-112)):
        g.box('base',x,.12,z,8,.24,5.5,(.70,.67,.58),tile=2.5)
        g.box('cladding',x,1.28,z-2.65,8,2.56,.16,(.69,.73,.65),tile=1.8)
        g.box('roof',x,2.59,z,8.6,.14,5.85,(.34,.40,.34))
        for support in (-3.85,3.85):
            for offset in (-2.55,2.55):
                g.box('metal',x+support,1.30,z+offset,.14,2.60,.14,(.58,.61,.58))


def prepare_site_textures(assets):
    """Apply the shared map budget to runtime derivatives only."""
    from PIL import Image

    # Keep the uniquely authored atlases and foreground plant/worker detail at
    # their authored size. Repeating scans carry detail through UV tiling.
    keep = ('arrival-road-', 'terrain-', 'plant-leaves-', 'planting-ground-',
            'worker_', 'sign-', 'receiving-board-', 'shipping-label-')
    texture_root = assets / 'textures'
    for path in sorted(texture_root.glob('*.png')):
        if path.name.startswith(keep):
            continue
        maximum = 512 if path.stem.endswith('-orm') else 1024
        with Image.open(path) as image:
            if max(image.size) <= maximum:
                continue
            image.thumbnail((maximum, maximum), Image.Resampling.LANCZOS)
            # The prepared inputs can be hardlinks to locked originals.
            temporary = path.with_suffix('.resized.png')
            image.save(temporary)
        temporary.replace(path)
