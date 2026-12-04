"""Irrigation canal and farm service loop beyond the packing yard."""
from math import cos, sin, sqrt, tau
from random import Random

CROSSINGS = ((0, 3.0), (-26, 1.6))
SOUTH_BANK = -67
NORTH_BANK = -75
NORTH_LIMIT = -108
WEST_LIMIT = -47
EAST_LIMIT = 43


def canal_details(g):
    rng = Random(23440)
    # Cut the ground back to the sloped limestone banks. The water sits below the deck.
    g.ground('canal_water', -132, -74.58, 132, -67.42, -.62, 4.8)
    for shore, toe in ((SOUTH_BANK, -68.4), (NORTH_BANK, -73.6)):
        direction = 1 if toe > shore else -1
        xs = list(range(-132,133,2))
        toe_points = [(x,-.99,toe+rng.uniform(-.22,.22)) for x in xs]
        outer_points = [(x,-.027,shore) for x in xs]
        midpoints = [(x,rng.uniform(-.56,-.39),shore+(toe-shore)*rng.uniform(.38,.59)) for x in xs]
        for upper, lower in ((outer_points,midpoints),(midpoints,toe_points)):
            for index in range(len(xs)-1):
                points = [upper[index],lower[index],lower[index+1],upper[index+1]]
                if direction < 0:
                    points.reverse()
                tint = rng.uniform(.78,.95) if upper is outer_points else rng.uniform(.53,.77)
                uv = [(x/1.8, (z-shore-y*.84)/1.8) for x,y,z in points]
                g.face('canal_bank',points,(tint,tint,tint*.90),uv)
        for _ in range(120):
            x = rng.uniform(-63,74)
            if any(abs(x-cx)<half+.35 for cx, half in CROSSINGS):
                continue
            z = shore+direction*rng.uniform(.18,.93)
            scale = rng.uniform(.09,.26)
            center_y = -.35*abs(z-shore)-.045
            a = rng.uniform(0,tau)
            ring = [(x+cos(a+i*tau/6)*scale*rng.uniform(.85,1.2),
                     center_y-scale*.23,z+sin(a+i*tau/6)*scale*rng.uniform(.82,1.13)) for i in range(6)]
            crown = (x+.17*scale,center_y+scale*rng.uniform(.25,.75),z-.30*scale)
            tint = rng.uniform(.66,.95)
            for index in range(6):
                points = [ring[(index+1)%6],ring[index],crown]
                g.face('canal_bank',points,(tint,tint,tint*.86),
                       [(px/1.8, (py+pz*.67)/1.8) for px,py,pz in points])
    # Gravel paths connect the two crossings on both banks.
    g.ground('farm_gravel', -28.3, -66.45, 3.9, -63.8, -.011, 2.1)
    g.ground('farm_gravel', -28.3, -78.1, 3.9, -75.55, -.011, 2.1)
    g.ground('farm_gravel', -28, -100, -24, -77.9, -.011, 2.1)
    g.ground('farm_gravel', -26, -100, 3.3, -96.8, -.011, 2.1)
    g.ground('asphalt', -3, -99.0, 3, -64, .006, 4.25)
    for x, half in CROSSINGS:
        edges = (x-half, x+half)
        g.chamfered_top('shoulder', x, -.11, -71, half*2, .22, 8.2, .025,
                        (.74, .76, .66), 2.1)
        for edge in edges:
            for z in (-67.1, -69.05, -71, -72.95, -74.9):
                g.box('metal', edge, .40, z, .087, .95, .09)
                g.chamfered_top('shoulder', edge, .041, z, .30, .082, .25,
                                .012, (.69, .69, .63), 1.2)
            for y in (.38, .83):
                g.tube('metal', (edge, y, -75.07), (edge, y, -66.93),
                       .038, .038, (.56, .60, .58), sides=9)
    for shore, direction in ((-66.94, 1), (-75.06, -1)):
        sections = ((WEST_LIMIT, -27.6), (-24.4, -3), (3, EAST_LIMIT))
        for lo, hi in sections:
            count = round((hi-lo)/2.6)
            for index in range(count+1):
                x = lo + (hi-lo)*index/count
                g.tube('wood', (x,-.02,shore), (x,.98,shore), .09,.075,
                       (.65,.61,.48), 9, tile=1.8, cap=True)
            for height in (.47,.79):
                g.tube('wire',(lo,height,shore),(hi,height,shore),.013,.013,sides=5)
        # Strands grow irregularly along the water line and do not obstruct the path.
        for _ in range(140):
            x = rng.uniform(-44, 40)
            if any(abs(x-cx)<half+.5 for cx, half in CROSSINGS):
                continue
            z = shore - direction*rng.uniform(.18,.58)
            height = rng.uniform(.18,.62)
            for blade in range(5):
                lean = rng.uniform(-.16,.16)
                width = rng.uniform(.011,.027)
                g.face('blades', [(x-width,-.29,z), (x+width,-.29,z),
                                  (x+lean,height-.29,z+rng.uniform(-.11,.11))],
                       (.31,.47+rng.random()*.18,.19), double=True)
    # Irrigated rows and their headland leave an open loop beside the canal.
    for index in range(8):
        x = 10 + index*3.8
        for length, z in ((11.0,-86.3),(8.8,-99.1)):
            g.chamfered_top('litter', x, .021, z, 1.52, .095, length,
                            .031, (.78,.65,.51), 1.60)
            g.tube('wire',(x,.071,z-length/2),(x,.071,z+length/2),
                   .014,.014, sides=5)
            for k in range(int(length/.65)):
                pz = z - length/2 + .4 + k*.65
                px = x + rng.uniform(-.23,.23)
                h = rng.uniform(.20,.44)
                for j in range(5):
                    angle = j*tau/5 + rng.uniform(-.27,.27)
                    u, v = cos(angle), sin(angle)
                    g.face('blades', [(px,.065,pz),(px-u*.13-v*.04,h,pz-v*.13+u*.04),
                                      (px-u*.22,h*.75,pz-v*.22),
                                      (px-u*.13+v*.04,h,pz-v*.13-u*.04)],
                           (.38,.53+rng.uniform(0,.2),.25), double=True)
    # Intake headwall, screened pipe, weathered access deck and bollards.
    g.chamfered_top('shoulder', 8.2, .01, -65.35, 3.2,.23,1.7,.033,
                    (.67,.68,.58),2.0)
    g.box('exterior_stucco', 8.2, .62, -65.9, 1.55,1.34,.54,(.77,.83,.77),2.1)
    g.tube('metal',(8.2,-.35,-65.7),(8.2,-.35,-68.95),.19,.19,sides=20,cap=True)
    for x in (7.12,9.28):
        g.tube('yellow',(x,.12,-64.77),(x,.87,-64.77),.06,.06,sides=14,cap=True)


def water_normals(destination):
    """Bake the slope of a seamless, directional field of capillary waves."""
    from PIL import Image

    extent = 256
    waves = ((2,5,.043,.7),(5,-8,.033,2.8),(-11,7,.029,5.4),(17,3,.023,4.9),
             (8,-17,.021,.9),(25,31,.018,3.7),(39,-52,.012,2.6),(41,13,.011,1.3))
    pixels = []
    for y in range(extent):
        for x in range(extent):
            sx, sy = 0.0, 0.0
            for u,v,steepness,phase in waves:
                gradient = cos(tau*(u*x+v*y)/extent+phase)*steepness/sqrt(u*u+v*v)
                sx -= gradient*u
                sy -= gradient*v
            length = sqrt(sx*sx+sy*sy+1)
            pixels.append(tuple(round(.5*255*(1+component/length)) for component in (sx,sy,1)))
    image = Image.new('RGB',(extent,extent))
    image.putdata(pixels)
    image.save(destination)


def canal_colliders():
    yield 'canal-north-limit', (0,1.7,NORTH_LIMIT), (112,3.4,.4)
    for shore in (-66.94, -75.06):
        for lo, hi in ((WEST_LIMIT,-27.6),(-24.4,-3),(3,EAST_LIMIT)):
            yield f'canal-fence-{shore}-{lo}', ((lo+hi)/2,.47,shore),(hi-lo,.94,.15)
    for x, half in CROSSINGS:
        z = (SOUTH_BANK+NORTH_BANK)/2
        yield f'canal-deck-{x}', (x,-.22,z), (half*2,.44,8.2)
        for edge in (x-half, x+half):
            yield f'canal-railing-{edge}', (edge,.49,z), (.10,.98,8.10)
    yield 'pump-headwall', (8.2,.62,-65.9), (1.55,1.34,.54)
