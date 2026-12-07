"""Original southern live oak model, built from editable branch and leaf recipes."""
from math import cos, dist, pi, sin, tau
from random import Random

from PIL import Image, ImageDraw

from ..build_nursery import identity
from ..geometry import Geometry, add, cross, mul, sub, unit

ATLAS = 'live-oak-sprays'
VARIANTS = ('live-oak-field', 'live-oak-yard')
CELL = 256


def sprays():
    """Draw four clear silhouettes of leathery, elliptical leaf sprays."""
    image = Image.new('RGBA', (2 * CELL, 2 * CELL), (69, 90, 33, 0))
    draw = ImageDraw.Draw(image)
    rng = Random(5983)
    for card in range(4):
        cx, cy = (card % 2) * CELL, (card // 2) * CELL
        endpoints = [(cx+39+8*i, cy+219-i*20) for i in range(10)]
        draw.line(endpoints, fill=(97, 103, 48, 255), width=2)
        for i, (x, y) in enumerate(endpoints[1:]):
            for flank in (-1, 1):
                angle = -pi/2 + flank * rng.uniform(.51, 1.30)
                length = rng.uniform(48, 82) * (1 - .041*i)
                width = length * rng.uniform(.24, .34)
                dx, dy = cos(angle), sin(angle)
                tip = (x + length*dx, y + length*dy)
                polygon = []
                for side in (1, -1):
                    for t in ((.05, .19, .41, .64, .86, 1.) if side == 1 else (1., .86, .64, .41, .19, .05)):
                        bulge = side * width * sin(pi*t)**.84
                        polygon.append((x+dx*length*t-dy*bulge, y+dy*length*t+dx*bulge))
                green = rng.randrange(73, 116)
                fill = (round(green*.62), green, round(green*.36), 255)
                draw.polygon(polygon, fill=fill)
                draw.line(((x, y), tip), fill=(fill[0]+10, green+12, fill[2]+6, 255), width=1)
    return image


def build_tree(geometry, name, seed, openness):
    rng = Random(seed)
    bark, crown = name + '-wood', name + '-leaves'
    twigs = []

    def limb(points, radius, sides):
        # Share the complete ring at every joint and transport its frame so
        # curves do not leave gaps or restart the bark UVs.
        direction = unit(sub(points[1], points[0]))
        reference = (0, 0, 1) if abs(direction[2]) < .85 else (1, 0, 0)
        side = unit(cross(direction, reference))
        rings, normals, lengths = [], [], [0.0]
        for i, point in enumerate(points):
            previous, following = points[max(0, i-1)], points[min(len(points)-1, i+1)]
            tangent = unit(sub(following, previous))
            normal = unit(cross(side, tangent))
            side = unit(cross(tangent, normal))
            fraction = i/(len(points)-1)
            radius_at_ring = radius * (.13 + .87*(1-fraction)**1.27)
            ring, radial = [], []
            for j in range(sides):
                angle = tau * j / sides
                outward = add(mul(side, cos(angle)), mul(normal, sin(angle)))
                texture = 1 + .087*sin(3*angle + .67*i) + .046*sin(5*angle - .29*i)
                radial.append(outward)
                ring.append(add(point, mul(outward, radius_at_ring*texture)))
            rings.append(ring)
            normals.append(radial)
            if i:
                lengths.append(lengths[-1] + dist(points[i-1],point))
        for i, (lower, upper) in enumerate(zip(rings, rings[1:])):
            for j in range(sides):
                k = (j+1) % sides
                u, v = j/sides, (j+1)/sides
                low, high = lengths[i] / .72, lengths[i+1] / .72
                geometry.face(bark, [lower[j], lower[k], upper[k], upper[j]],
                              uv=[(u, low), (v, low), (v, high), (u, high)],
                              normals=[normals[i][j], normals[i][k], normals[i+1][k], normals[i+1][j]])
        geometry.face(bark, rings[-1], uv=[(cos(j*tau/sides)*.5+.5, sin(j*tau/sides)*.5+.5)
                                           for j in range(sides)])

    def shoot(origin, angle, length, rise, radius):
        direction = (cos(angle), 0, sin(angle))
        el = add(origin, add(mul(direction, length*.45), (0, rise*.22, 0)))
        end = add(origin, add(mul(direction, length), (0, rise, 0)))
        limb((origin, el, end), radius, 6)
        twigs.extend((el, end))
        for side in (-1, 1):
            theta = angle + side*rng.uniform(.44, 1.12)
            spread = rng.uniform(.46, .98)*length
            fork = add(el, (spread*cos(theta), rng.uniform(.28, .87)*rise, spread*sin(theta)))
            limb((el, fork), radius*.37, 5)
            twigs.append(fork)
        return end

    limb(((0, -.22, 0), (-.12, 1.10, .11), (.19, 2.63, -.07), (.48, 4.64, .14), (.79, 6.39, -.26)), .71, 14)
    for i in range(7):
        bearing = i * tau/7 + rng.uniform(-.22, .22)
        dx, dz = cos(bearing), sin(bearing)
        distance = rng.uniform(1.25, 2.08)
        limb(((dx*distance,-.055,dz*distance), (dx*.75,.24,dz*.75), (0,.76,0)), .19, 8)
    for index in range(10):
        angle = index*2.399963 + rng.uniform(-.18, .18)
        direction = (cos(angle), 0, sin(angle))
        y = 2.42 + .345*index + rng.uniform(-.22, .19)
        reach = rng.uniform(4.45, 6.4) * (1 - .027 * index)
        rise = rng.uniform(1.15, 2.95) + .17 * index
        start = (.10 + .035*index, y, rng.uniform(-.15,.15))
        points = [start]
        for step in range(1, 6):
            t = step/5
            points.append(add(start, add(mul(direction, reach*t),
                              (.22*sin(step*1.5+angle), rise*t**1.56, .31*sin(step*1.21-angle)))))
        limb(points, rng.uniform(.24,.38)*(1-.045*index), 10)
        for step, joint in enumerate(points[2:], 2):
            for side in (-1, 1):
                shoot(joint, angle + side*rng.uniform(.40, 1.22),
                      rng.uniform(.84, 2.1)*(1.19-.075*step), rng.uniform(.61,1.65), rng.uniform(.035,.072))
        twigs.append(points[-1])

    for center in twigs:
        for _ in range(int(56 * openness)):
            angle = rng.random()*tau
            lift = rng.uniform(-.5, .7)
            spread = rng.uniform(.17, 1.19) * (1-.42*abs(lift))
            position = add(center, (cos(angle)*spread, lift, sin(angle)*spread))
            pitch = rng.uniform(-.65, .83)
            side = (cos(angle)*cos(pitch), sin(pitch), sin(angle)*cos(pitch))
            normal = unit((rng.uniform(-.74,.74), 1, rng.uniform(-.74,.74)))
            stem = unit(cross(normal, side))
            w, h = rng.uniform(.148,.31), rng.uniform(.166,.36)
            points = [add(position, add(mul(side,w*s), mul(stem,h*t)))
                      for s,t in ((-1,-1),(-1,1),(1,1),(1,-1))]
            card = rng.randrange(4)
            u, v = card % 2 * .5, card // 2 * .5
            colors = rng.uniform(.62, 1.0)
            geometry.face(crown, points, (colors, colors, .87*colors),
                          [(u+.004,v+.004),(u+.004,v+.496),(u+.496,v+.496),(u+.496,v+.004)])


def write_oaks(root):
    image = sprays()
    image.save(root / 'textures' / f'{ATLAS}.png')
    tex = identity('texture:' + ATLAS)
    (root / 'textures' / f'{ATLAS}.vtex').write_text(
        f'vice-texture-source 1\nid {tex}\nimage "textures/{ATLAS}.png"\n'
        'color_space srgb\nalpha_coverage 0.5\n')
    geometry = Geometry()
    for variant, seed, openness in zip(VARIANTS, (1157, 6613), (1.0,.84)):
        build_tree(geometry, variant, seed, openness)
        bark = variant + '-wood'
        trunk = (root / 'materials/coast_bark_near.vmat').read_text()
        (root / 'materials' / f'{bark}.vmat').write_text(trunk.replace(
            str(identity('material:coast_bark_near')), str(identity('material:' + bark))))
        canopy = variant + '-leaves'
        (root / 'materials' / f'{canopy}.vmat').write_text(
            f'vice-render-material 5\nid {identity("material:" + canopy)}\n'
            'shader "shaders/vice_surface_v3.hlsl"\nvertex vice_surface_vs\n'
            'fragment vice_masked_foliage_fs\nbase_color 1 1 1 1\nmetallic 0\nroughness .72\n'
            f'base_color_texture {tex}\nnormal_texture {identity("texture:flat")}\n'
            f'orm_texture {identity("texture:data")}\nemissive_texture {tex}\n'
            'normal_scale 0\nemissive_color 0 0 0\nemissive_intensity 0\n'
            'sampler linear linear linear clamp clamp clamp 4\n')
    geometry.write(root / 'meshes', identity)
