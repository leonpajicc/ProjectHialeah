"""Author the packing house, shade nursery, arrival lane, and planting beds."""
import json
from math import cos, exp, sin, tau
from random import Random

from .geometry import Geometry, add, mul
from .plants import accessor_reader, grass_tuft, leaf, masked_emitter, plant_primitive, rosette


LANE_ATLAS=(-6,-23,5,13)
AWNING_BOX=(14.3,3.39,-4.95,17.9,.13,4.1)
RECEIVING_ROOF=(16.2,3.35,-9.70,4.24,.13,5.48)
PLANTING_ATLAS=(-10.8,-6.5,-5.6,5.2)
LANE_WET_AREAS=((-3.65,3.0,.95,1.40),(2.23,1.6,.77,1.25),(3.05,-1.9,1.1,1.73),
                (3.65,-3.54,.41,1.05),(-3.9,-5.6,.65,.98),(-1.63,-10.2,.82,1.22))


def packing_house(g):
    # Loading side faces the arrival lane. Break the facade at each roll-up bay.
    g.box('exterior_stucco',18,2.6,-19,25,5.2,.26,tile=1.94)
    g.box('exterior_stucco',30.5,2.6,-13,.26,5.2,12,tile=1.94)
    g.box('stucco',5.5,2.6,-13,.26,5.2,12,tile=2.8)
    west_wall_finish(g)
    g.box('cladding',18,4.12,-7,25,2.18,.28,tile=2.83)
    for x,width in ((6.8,2.6),(13.1,1.55),(19.2,1.55),(26.1,8.8)):
        g.box('exterior_stucco',x,1.54,-7,width,3.09,.29,tile=1.94)
        g.box('base',x,.27,-6.82,width,.54,.1,tile=1.45)
    for bay,x in enumerate((10.0,16.2)):
        for offset in (-2.03,2.03):
            g.box('metal',x+offset,1.62,-6.77,.16,3.24,.21,(.31,.39,.40))
        g.box('base',x,.19,-6.99,3.8,.38,.46,tile=1.4)
        if bay == 0:
            g.box('shutter',x,1.73,-6.98,3.94,2.95,.18,tile=1.95)
            g.box('metal',x,.34,-6.76,3.91,.11,.11,(.52,.53,.47))
        else:
            g.box('shutter',x,2.89,-6.92,3.96,.53,.17,tile=1.95)
    a,b,ridge=4.9,31.1,18
    low,high=5.18,7.96
    near,far=-6.53,-19.65
    g.face('cladding',[(a,5.17,-6.95),(b,5.17,-6.95),(ridge,7.85,-6.95)],
           uv=[(0,0),(9.26,0),(4.63,-.95)])
    g.face('stucco',[(b,5.17,-19.02),(a,5.17,-19.02),(ridge,7.85,-19.02)])
    for start,end,y1,y2 in ((a,ridge,low,high),(ridge,b,high,low)):
        g.face('roof',[(start,y1,far),(start,y1,near),(end,y2,near),(end,y2,far)],double=True)
        for i in range(55):
            t=(i+.25)/55
            x=start+(end-start)*t
            y=y1+(y2-y1)*t
            g.box('roof',x,y+.023,(near+far)/2,.047,.055,near-far,(.80,.92,.88))
        for z in (near,far):
            g.tube('metal',(start,y1,z),(end,y2,z),.082,.082,(.30,.44,.41),6)
    for x in (a,b):
        g.tube('metal',(x,low-.075,far),(x,low-.075,near),.10,.10,(.55,.61,.57),10)
        g.tube('metal',(x,low,near),(x,.27,near),.044,.044,(.48,.55,.50),10)
    # Deep steel awning, brackets, warm practical lamps and raised apron.
    g.box('roof',*AWNING_BOX)
    g.box('metal',14.3,3.29,-2.89,18,.24,.14,(.25,.37,.35))
    g.box('base',13.65,.11,-4.94,19.1,.22,4.15,tile=2.7)
    g.box('base',13.65,.059,-2.64,19.1,.115,.45,tile=2.7)
    for x in (5.75,12.85,19.8,23.12):
        g.box('metal',x,1.73,-2.96,.16,3.21,.17,(.32,.43,.38))
        g.chamfered_top('base',x,.229,-2.96,.36,.058,.39,.012,(.84,.85,.79),.70)
        g.chamfered_top('metal',x,.266,-2.96,.27,.019,.29,.004,(.32,.38,.33),.30)
        for dx in (-.101,.101):
            for dz in (-.110,.110):
                g.tube('metal',(x+dx,.276,-2.96+dz),(x+dx,.302,-2.96+dz),
                       .015,.012,(.49,.48,.43),sides=6,cap=True)
        g.tube('metal',(x,2.82,-2.96),(x,3.32,-4.1),.047,.047,(.33,.44,.40),6)
        g.box('lamp',x,3.303,-5.18,.31,.045,.095)
    for x in (7.7,12.0,14.0,18.35,20.1):
        g.tube('yellow',(x,.18,-3.75),(x,1.13,-3.75),.091,.091,sides=12,cap=True)
        g.tube('metal',(x,.18,-3.75),(x,.29,-3.75),.106,.106,(.19,.23,.24),12)
    for x in (22,25,28):
        g.box('metal',x,2.03,-6.807,2.16,1.20,.14,(.48,.52,.45))
        g.box('glass',x,2.035,-6.725,1.99,1.03,.034)
        g.box('metal',x,2.035,-6.694,.062,1.11,.044,(.55,.57,.50))
        g.box('base',x,1.43,-6.67,2.34,.16,.42,tile=1.2)
    g.box('metal',11.4,5.06,-6.79,8.65,1.01,.12,(.14,.30,.25))
    g.face('sign',[(7.08,4.555,-6.717),(15.72,4.555,-6.717),
                   (15.72,5.565,-6.717),(7.08,5.565,-6.717)],
           uv=[(0,1),(1,1),(1,0),(0,0)])
    for x in (7.25,15.55):
        g.box('metal',x,5.07,-6.702,.037,.037,.024,(.68,.65,.47))

    # Louvered vents with dark backing and sloped rain baffles.
    for z in (-14.1,-16.2):
        g.box('metal',5.342,3.35,z,.046,.51,1.27,(.15,.18,.16))
        for y in (3.095,3.605):
            g.box('metal',5.27,y,z,.18,.042,1.31,(.52,.54,.49))
        for offset in (-.633,.633):
            g.box('metal',5.27,3.35,z+offset,.18,.51,.037,(.50,.52,.48))
        for i in range(6):
            y=3.146+i*.079
            g.face('metal',[(5.18,y,z+.61),(5.18,y,z-.61),
                            (5.315,y+.046,z-.61),(5.315,y+.046,z+.61)],
                   (.53,.55,.51),double=True)
            g.box('metal',5.18,y-.008,z,.020,.017,1.22,(.43,.46,.42))
    # Receiving entrance details are visible from the lane and cast their own contact shadows.
    g.box('metal',5.293,1.25,-10.10,.075,2.52,1.31,(.38,.50,.44))
    g.box('metal',5.248,1.22,-10.10,.076,2.40,1.13,(.15,.37,.33))
    g.box('glass',5.204,1.92,-10.10,.022,.41,.58)
    g.box('metal',5.182,1.20,-9.69,.039,.058,.21,(.67,.70,.67))
    g.box('base',5.02,.061,-10.12,.68,.12,1.53,tile=1.18)
    g.box('roof',4.89,2.64,-10.11,1.28,.099,1.80)
    for z in (-10.91,-9.32):
        g.tube('metal',(4.33,2.60,z),(5.38,2.36,z),.025,.025,(.47,.58,.50),6)
    g.box('lamp',4.67,2.575,-10.14,.21,.049,.124)
    g.box('metal',5.275,1.37,-11.95,.12,.53,.38,(.61,.63,.58))
    g.box('metal',5.207,1.39,-11.95,.031,.44,.32,(.73,.72,.65))
    g.tube('metal',(5.32,.55,-11.95),(5.32,4.48,-11.95),.024,.024,(.40,.42,.40))
    g.tube('metal',(5.32,4.48,-11.95),(5.32,4.48,-15.1),.024,.024,(.40,.42,.40))
    g.tube('metal',(5.30,4.58,-7.04),(5.30,.37,-7.04),.059,.052,(.55,.57,.51),10)
    for y in (.83,2.20,4.10):
        g.box('metal',5.33,y,-7.04,.15,.037,.142,(.63,.64,.58))
    # Ventilated pump cabinet beside the insulated wall.
    g.box('base',5.13,.102,-13.6,.99,.18,1.29,tile=1.25)
    g.box('metal',5.08,.54,-13.6,.77,.67,1.02,(.54,.59,.52))
    g.box('metal',4.669,.55,-13.6,.027,.535,.89,(.20,.27,.24))
    for j in range(14):
        g.box('metal',4.643,.31+j*.035,-13.6,.033,.013,.87,(.64,.68,.62))
    for z in (-14.08,-13.13):
        g.box('metal',4.64,.55,z,.09,.67,.023,(.65,.69,.63))

    for x,z,levels in ((8.05,-5.42,1),(8.78,-5.45,2),(16.9,-4.86,2),(17.74,-4.9,1),(21,-5.74,2)):
        crate(g,x,z,.22,levels)


def west_wall_finish(g):
    # Silt accumulates in the splash zone and runoff follows the downspout.
    heights=(0,.09,.20,.38,.69,1.13,1.77,2.61,3.43,4.32,5.20)
    depths=tuple(-19+i*.30 for i in range(41))
    surface='exterior_stucco'
    for bottom,top in zip(heights,heights[1:]):
        for lower,upper in zip(depths,depths[1:]):
            points=[(5.367,bottom,lower),(5.367,bottom,upper),
                    (5.367,top,upper),(5.367,top,lower)]
            g.face(surface,points,uv=[(z/1.94,-y/1.94) for _,y,z in points])
            vertices=g.vertices[surface]
            for index in range(len(vertices)-4,len(vertices)):
                x,y,z,_,_,_,*normal_uv=vertices[index]
                soil=(.28+.12*sin(z*2.4)+.05*sin(z*8.1))*exp(-y/.48)
                runoff=.21*exp(-((z+7.39)/.25)**2)*sin(y*.60)**2
                age=soil+runoff
                vertices[index]=(x,y,z,.94-age,.93-.96*age,.86-.86*age,*normal_uv)


def receiving(g, source):
    floor = .22
    g.box('base',16.2,.11,-9.58,4.13,.22,5.76,tile=1.9)
    g.box('stucco',16.2,1.69,-12.43,4.18,3.38,.16,(.74,.68,.54),tile=1.85)
    for x in (14.13,18.27):
        g.box('stucco',x,1.69,-9.70,.13,3.38,5.46,(.65,.70,.65),tile=1.85)
        g.box('roof',x,.67,-9.70,.15,.90,5.44,(.44,.59,.49))
    g.box('roof',*RECEIVING_ROOF,(.68,.73,.68))
    for z in (-7.56,-9.24,-11.48):
        g.box('metal',16.20,3.16,z,4.22,.24,.15,(.38,.47,.42))
    for i in range(17):
        g.box('metal',14.25+i*.24,3.26,-9.70,.038,.06,5.44,(.51,.55,.50))
    g.tube('metal',(16.71,3.16,-12.26),(16.71,3.16,-7.54),.017,.017,(.72,.74,.70))
    g.tube('metal',(16.71,3.16,-12.26),(16.71,1.46,-12.26),.017,.017,(.72,.74,.70))
    g.box('metal',16.71,1.48,-12.26,.22,.31,.13,(.63,.66,.60))

    # Bolt-together rack, plywood shelves and incoming stock on the back wall.
    for x in (14.56,16.37):
        for z in (-12.20,-11.35):
            g.box('metal',x,1.39,z,.065,2.34,.065,(.32,.43,.42))
        for y in (.54,1.24,1.95):
            g.box('metal',x,y,-11.775,.066,.063,.92,(.45,.53,.50))
    for y in (.59,1.29,2.00):
        g.box('wood',15.47,y,-11.775,1.79,.045,.89,(.78,.69,.53),tile=.75)
        for z in (-12.18,-11.37):
            g.box('metal',15.47,y-.055,z,1.86,.11,.075,(.55,.39,.23))
    crate(g,15.06,-11.78,.61,1)
    carton(g,15.86,-11.63,1.31,.57,.42,.48)
    carton(g,15.23,-11.61,1.31,.52,.36,.51)
    carton(g,14.94,-11.63,2.02,.46,.31,.45)
    crate(g,17.60,-11.37,floor,2)
    crate(g,17.57,-10.60,floor,1)
    carton(g,17.54,-10.53,.89,.57,.46,.48)
    carton(g,17.59,-11.30,1.59,.62,.36,.56)
    g.box('wood',17.40,2.13,-12.28,.71,.54,.045,(.66,.61,.45),tile=.82)
    g.face('receiving_board',[(17.071,1.89,-12.252),(17.729,1.89,-12.252),
                             (17.729,2.37,-12.252),(17.071,2.37,-12.252)],
           uv=[(0,1),(1,1),(1,0),(0,0)])
    for x in (14.43,17.96):
        g.ground('striping',x,-11.35,x+.064,-7.22,floor+.003,.75)

    dolly = Geometry()
    prop_mesh(dolly, source/'hand_truck.gltf', 0, ('dolly',))
    g.stamp(dolly,'dolly','dolly',(16.80,floor,-8.40),-.42,1)
    fixture = Geometry()
    prop_mesh(fixture, source/'mounted_fluorescent_lights.gltf', 3,
              ('fluorescent','fluorescent_tube'))
    for z in (-8.08,-10.82):
        for x in (15.69,16.71):
            g.box('metal',x,3.21,z,.045,.14,.045,(.67,.69,.64))
        for surface in fixture.vertices:
            g.stamp(fixture,surface,surface,(16.20,3.14,z),0,1.32)


def prop_mesh(geometry, source, node_index, surfaces):
    model = json.loads(source.read_text())
    buffer, = model['buffers']
    rows = accessor_reader(model,(source.parent/buffer['uri']).read_bytes())
    node = model['nodes'][node_index]
    # Positions are relative to the prop pivot. The lamp nodes' translations
    # arrange the vendor's variants for display and are omitted in the bay.
    if any(key in node for key in ('matrix','rotation','scale','children')):
        raise ValueError(f'Unsupported transform in {source.name}')
    for primitive in model['meshes'][node['mesh']]['primitives']:
        if primitive.get('mode',4) != 4:
            raise ValueError(f'Expected a triangle list in {source.name}')
        surface = surfaces[primitive['material']]
        attributes = primitive['attributes']
        vertices = geometry.vertices[surface]
        start = len(vertices)
        vertices.extend((*pos,1,1,1,*normal,*uv) for pos,normal,uv in zip(
            rows(attributes['POSITION']), rows(attributes['NORMAL']), rows(attributes['TEXCOORD_0'])))
        indices = rows(primitive['indices'])
        geometry.triangles[surface].extend(tuple(start+indices[i+j][0] for j in range(3))
                                           for i in range(0,len(indices),3))


def display_crate(geometry, source):
    model=json.loads((source/'plastic_crate_02.gltf').read_text())
    read=accessor_reader(model,(source/'plastic_crate_02.bin').read_bytes())
    mesh,=model['meshes']
    primitive,=mesh['primitives']
    emit=masked_emitter(geometry,'nursery_crate',(1,1,1),source/'crate-opacity.png')
    plant_primitive(geometry,'nursery_crate',primitive,read,emit,1)


def carton(g,x,z,floor,width,height,depth):
    front=z+depth/2
    g.box('cardboard',x,floor+height/2,z,width,height,depth,tile=.68)
    g.box('packing_tape',x,floor+height+.002,z,.056,.004,depth-.004)
    g.box('packing_tape',x,floor+height-.042,front+.002,.056,.085,.004)
    g.face('shipping_label',[(x-.125,floor+.112,front+.003),(x+.125,floor+.112,front+.003),
                            (x+.125,floor+.249,front+.003),(x-.125,floor+.249,front+.003)],
           uv=[(0,1),(1,1),(1,0),(0,0)])


def crate(g,x,z,y,levels):
    for j in range(levels):
        base=y+.69*j
        g.box('wood',x,base+.34,z,.67,.59,.62,(.61,.53,.40),tile=.8)
        for i in range(6):
            xx=x-.31+i*.124
            g.box('wood',xx,base+.34,z+.333,.112,.615,.025,
                  (.71+i*.032,.64+i*.026,.45+i*.014),tile=.69)
        for i in range(5):
            offset=z-.273+i*.138
            g.box('wood',x,base+.656,offset,.725,.035,.125,(.86,.75,.57),tile=.8)
        for xx in (x-.34,x+.34):
            for yy in (base+.09,base+.57):
                g.box('metal',xx,yy,z+.380,.016,.016,.013,(.21,.23,.22))
        for xx in (x-.33,x+.33):
            g.box('wood',xx,base+.34,z+.353,.066,.646,.025,(.64,.56,.44),tile=.7)
        for yy in (base+.07,base+.59):
            g.box('wood',x,yy,z+.358,.73,.066,.039,(.76,.64,.43),tile=.75)
        for k in range(4):
            g.box('wood',x-.29+k*.19,base+.031,z,.105,.066,.80,(.76,.65,.45))


def shade_house(g,rng):
    # Open customer shade house with nursery benches and plant stock.
    a,b=-20.8,-6.3
    front,back=-10.5,-29.5
    for z in (front,-15.25,-20,-24.75,back):
        for x in (a,b):
            g.box('metal',x,1.56,z,.13,3.12,.13,(.40,.49,.44))
            g.box('base',x,.11,z,.30,.22,.31,tile=1)
        g.tube('metal',(a,2.95,z),(b,2.95,z),.045,.045,(.43,.51,.44),6)
        g.tube('metal',(a,2.95,z),(-13.55,3.98,z),.052,.052,(.42,.49,.42),6)
        g.tube('metal',(-13.55,3.98,z),(b,2.95,z),.052,.052,(.42,.49,.42),6)
    for x,y in ((a,3.05),(-17.2,3.55),(-13.55,4.02),(-9.9,3.55),(b,3.05)):
        g.tube('metal',(x,y,front),(x,y,back),.054,.054,(.49,.55,.48),6)
    for xa,ya,xb,yb in ((a,3.03,-13.55,4.01),(-13.55,4.01,b,3.03)):
        for band in range(24):
            t=band/24
            end=t+.022
            x1,x2=xa+(xb-xa)*t,xa+(xb-xa)*end
            y1,y2=ya+(yb-ya)*t,ya+(yb-ya)*end
            g.face('shade',[(x1,y1,back),(x1,y1,front),(x2,y2,front),(x2,y2,back)],double=True)
    for row,(x,z) in enumerate(((-9.05,-13.9),(-11.55,-16.4),(-15.6,-14.6),(-18.0,-17.4),(-8.85,-21.4),(-13,-24))):
        g.box('wood',x,.75,z,1.75,.085,3.78,(.71,.67,.52),tile=1.2)
        for offset in (-1.62,1.62):
            for xx in (x-.74,x+.74):
                g.box('metal',xx,.34,z+offset,.079,.68,.086,(.30,.35,.31))
        for plant_z in range(5):
            for sign in (-1,1):
                if rng.random()<.12:
                    continue
                xx=x+sign*.42+rng.uniform(-.08,.08)
                zz=z-1.47+plant_z*.72+rng.uniform(-.08,.08)
                pot(g,xx,.79,zz,rng.uniform(.18,.245),rng.uniform(.55,.87),rng,
                    'terra' if row in (0,3) and plant_z%2==0 else 'pot')
    for x,z in ((-6.85,-9.82),(-7.68,-9.66),(-19.75,-9.88),(-5.19,-11.1)):
        pot(g,x,0,z,.30,1.35,rng,'terra')


def pot(g,x,y,z,r,size,rng,surface):
    h=r*1.54
    shade=rng.uniform(.80,1)
    g.tube(surface,(x,y,z),(x,y+h,z),r*.72,r,(shade,shade,shade),12)
    g.tube(surface,(x,y+h-.045,z),(x,y+h+.013,z),r*1.018,r*1.025,(shade,shade,shade),12)
    g.tube('soil',(x,y+h-.06,z),(x,y+h-.018,z),r*.85,r*.87,sides=12,cap=True)
    rosette(g,x,y+h-.02,z,size,rng)


def field_ground(g, z_start, z_end, left=-132, right=132):
    """Feather broad soil and vigor variation under the tiled grass scan."""
    xs = sorted(set(range(left, right, 4)) | {right})
    zs = sorted(set(range(z_start, z_end, 4)) | {z_start, z_end})

    def color(x, z):
        strength = (.058 * sin(.41*x + .29*z) + .044 * sin(.13*x - .26*z)
                    + .022 * sin(.78*x - .47*z))
        blend = min(1, max(0, (-33-z) / 20))
        return (.78 + blend * strength, .87 + blend * strength,
                .74 + blend * strength * .7)

    for x0, x1 in zip(xs, xs[1:]):
        for z0, z1 in zip(zs, zs[1:]):
            corners = ((x0,-.025,z0), (x0,-.025,z1), (x1,-.025,z1), (x1,-.025,z0))
            g.face('grass', corners, uv=[(x/3.75,z/3.75) for x,_,z in corners])
            vertices = g.vertices['grass']
            for index in range(len(vertices)-4, len(vertices)):
                x, y, z, _, _, _, nx, ny, nz, u, v = vertices[index]
                vertices[index] = (x, y, z, *color(x,z), nx, ny, nz, u, v)


def grounds(g,rng,unified=False):
    if unified:
        from .site_layout import BOUNDS, CANAL_X, CANAL_Z
        x0, z0, x1, z1 = BOUNDS
        c0, c1 = CANAL_X
        a, b = CANAL_Z
        field_ground(g,z0,a,x0,x1)
        field_ground(g,b,z1,x0,x1)
        field_ground(g,a,b,x0,c0)
        field_ground(g,a,b,c1,x1)
    else:
        field_ground(g, -67, 25)
        field_ground(g, -148, -75)
    x1,z1,x2,z2=PLANTING_ATLAS
    g.face('planting_ground',[(x1,-.009,z1),(x1,-.009,z2),(x2,-.009,z2),(x2,-.009,z1)],
           (.78,.87,.74),[(0,0),(0,1),(1,1),(1,0)])
    for z1,z2,x1,x2 in ((-13.7,-6.8,-10.8,-6.25),(-16.6,-8.0,4.82,5.34)):
        g.ground('litter',x1,z1,x2,z2,-.009,1.43)
    # Uneven shoulders use a staggered road edge with a second aggregate material.
    left=[-5.65,-5.70,-5.48,-5.59,-5.34,-5.13,-5.04,-4.91,-4.72,-4.54]
    right=[4.55,4.59,4.39,4.45,4.37,4.20,4.10,4.06,3.91,3.78]
    spans=[20,13,6,1,-6,-13,-23,-34,-49,-64]
    if unified:
        spans = spans[:-2] + [-44, -49]
    for i,(znear,zfar) in enumerate(zip(spans,spans[1:])):
        quad=[(left[i],.003,znear),(right[i],.003,znear),
              (right[i+1],.003,zfar),(left[i+1],.003,zfar)]
        x1,z1,x2,z2=LANE_ATLAS
        if zfar>=z1 and znear<=z2:
            g.face('arrival_asphalt',quad,(.92,.94,.93),[((x-x1)/(x2-x1),(z-z1)/(z2-z1)) for x,_,z in quad])
        else:
            g.face('asphalt',quad,(.92,.94,.93),[((x*.96+z*.28)/3.85,(z*.96-x*.28)/4.80) for x,_,z in quad])
        for side,edge in ((-1,left),(1,right)):
            width_near=rng.uniform(.32,.92)
            width_far=rng.uniform(.23,.89)
            coords=[(edge[i],-.002,znear),(edge[i]+width_near*side,-.008,znear),
                    (edge[i+1]+width_far*side,-.008,zfar),(edge[i+1],-.002,zfar)]
            if side<0: coords.reverse()
            g.face('shoulder',coords,(.74,.76,.66),[(x/2,z/2) for x,_,z in coords])
    for za,zb in ((2.8,-.8),(-5.1,-8.5),(-13,-16.7),(-21,-24.6)):
        g.ground('striping',-.064,zb,.054,za,.009,1,(.94,.93,.78))
    # A tapered planted splitter shelters the nursery display from the loading lane.
    bed=[]
    for i in range(24):
        angle=-i*tau/24
        bed.append((-2.58+1.31*cos(angle),.138,-13.7+4.35*sin(angle)))
    for i in range(24):
        j=(i+1)%24
        a,b=bed[i],bed[j]
        x,_,z=a
        xx,_,zz=b
        g.face('base',[(x,.005,z),(xx,.005,zz),b,a],(.83,.83,.76))
        inner_a=(-2.58+(x+2.58)*.89,.138,-13.7+(z+13.7)*.96)
        inner_b=(-2.58+(xx+2.58)*.89,.138,-13.7+(zz+13.7)*.96)
        g.face('base',[a,b,inner_b,inner_a],(.96,.94,.85))
        pts=[(-2.58,.133,-13.7),(inner_a[0],.133,inner_a[2]),(inner_b[0],.133,inner_b[2])]
        g.face('soil',pts,(.78,.76,.68),
               [(px/.83,pz/.83) for px,_,pz in pts])
    for x,z,sz in ((-2.77,-10.95,.59),(-2.11,-12.27,.66),(-2.48,-17.1,.67)):
        rosette(g,x,.137,z,sz,rng)
    for x in (4.29,4.55,4.84,5.13):
        g.ground('striping',x,-3.09,x+.098,-1.12,.019,1,(.83,.77,.47))
    g.ground('base',4.46,-7.1,6.05,8.9,.041,1.8)
    for z in (-4.3,.45,4.93,8.1):
        g.box('metal',4.79,.044,z,.53,.007,.31,(.17,.21,.19))
        for i in range(8):
            g.box('metal',4.56+i*.067,.05,z,.021,.009,.28,(.46,.47,.41))
    # Nursery sale display next to the service lane, with individual slab seams.
    for row in range(5):
        for col in range(4):
            x=-6.95+col*.70+(row%2)*.11
            z=.85-row*.72
            tint=(rng.uniform(.80,.99),rng.uniform(.83,.96),.82)
            settled=.026+.005*sin(row*2.7+col*1.3)
            g.chamfered_top('base',x,settled,z,.689,.064,.711,.010,tint,.81)
    # Repaired nursery workbench. The apron and stretchers support the slatted top.
    for x in (-5.14,-4.18):
        for z in (-4.38,-3.63):
            g.box('wood',x,.315,z,.078,.622,.078,(.60,.54,.46),tile=.74)
        g.box('wood',x,.588,-4.005,.046,.104,.75,(.65,.58,.48),tile=.64)
        g.box('wood',x,.232,-4.005,.051,.062,.75,(.58,.52,.43),tile=.67)
    for z in (-4.38,-3.63):
        g.box('wood',-4.66,.585,z,.96,.112,.049,(.70,.62,.51),tile=.71)
    g.box('wood',-4.66,.228,-4.005,.96,.063,.052,(.58,.51,.42),tile=.69)
    for i,tint in enumerate((.74,.82,.77,.67,.79,.75)):
        z=-3.55-i*.18
        length=(1.30,1.31,1.29,1.30,1.32,1.30)[i]
        g.chamfered_top('wood',-4.66,.650,z,length,.050,.168,.005,
                        (tint,.94*tint,.85*tint),.67)
        for x in (-5.14,-4.18):
            g.tube('metal',(x,.675,z),(x,.678,z),.008,.007,(.40,.37,.31),sides=6,cap=True)
    # A short loop of irrigation hose and galvanized stand.
    center=(-5.45,.10,-2.87)
    rounds=[]
    for i in range(65):
        angle=i*tau/29
        radius=.35+.025*i/29
        rounds.append((center[0]+cos(angle)*radius,center[1]+.023*i/29,
                       center[2]+sin(angle)*radius))
    for start,end in zip(rounds,rounds[1:]):
        g.tube('metal',start,end,.021,.021,(.11,.32,.28),6)
    # Grade and cap the canal crossing with stone and pipe headwalls.
    for x in (-8,-7.17):
        g.box('base',x,.1,4.45,.29,.53,2.75,tile=1.8)
        g.box('base',x,.38,4.45,.37,.045,2.93,(.98,.96,.88),tile=2)
    for x,z,size in ((-9.8,4.30,.95),(6.2,6.0,.73),(6.1,3.42,.56),(5.35,1.0,.59)):
        rosette(g,x,.08,z,size,rng)
    for _ in range(190):
        x=rng.choice((-1,1))*rng.uniform(5.3,13.2)
        z=rng.uniform(-30,12)
        if x>5.3 and -8.5<z<-1.7:
            continue
        grass_tuft(g,x,0,z,rng.uniform(.14,.35),rng)
    for _ in range(45):
        x=rng.uniform(-27,29)
        z=rng.uniform(-56,-30)
        if -5<x<5:
            continue
        rosette(g,x,0,z,rng.uniform(.46,1.48),rng)
    for x,z in ((-11,1.0),(-10,-8.8),(-6.4,-18.7),(4.0,-20.7),(4.4,-29.2),(-8.5,-32.5)):
        g.tube('metal',(x,.0,z),(x,1.06,z),.061,.055,(.39,.49,.41),8)
        g.tube('metal',(x,1.06,z),(x,1.115,z),.062,.050,(.74,.78,.62),8,cap=True)


def utility(g):
    poles=[(-7.9,-11.15,8.5),(-7.6,-29.35,8.2),(-7.25,-52.8,8.8)]
    for x,z,h in poles:
        g.tube('wood',(x,-.04,z),(x+.10,h,z),.151,.105,(.62,.55,.43),12,tile=2)
        g.box('wood',x,h-.72,z,2.75,.12,.15,(.59,.51,.36),tile=1.4)
        for dx in (-1.17,0,1.17):
            g.tube('glass',(x+dx,h-.62,z),(x+dx,h-.42,z),.062,.047,sides=8,cap=True)
    for (x,z,h),(x2,z2,h2) in zip(poles,poles[1:]):
        for dx in (-1.17,0,1.17):
            points=[]
            for i in range(21):
                t=i/20
                points.append((x+dx+(x2-x)*t,h-.39+(h2-h)*t-1.15*4*t*(1-t),z+(z2-z)*t))
            for p,q in zip(points,points[1:]):
                g.tube('wire',p,q,.016,.016,sides=4)
