"""Opt-in original decorative foliage and fabric for a fixed exterior art view."""

from argparse import ArgumentParser
from dataclasses import dataclass
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys

COLLECTION = "Review | diagonal exterior landscape"
TRIANGLE_LIMIT = 14_000
GROUND = "BCC | lower pavement and gallery apron"
BRIDGE = "BCC | Climate Ribbon and elevated crossings"
RIGHT_LEDGE = "BCC | East podium"

# Artist placement on existing fictional supports, not a survey. Footprints
# are small and checked against upward-facing topmost visual support first.
@dataclass(frozen=True)
class Bed:
    label: str
    x: float
    y: float
    width: float
    length: float
    support: str
    surface_z: float
    height: float
    count: int
    plant_size: float


BEDS = (
    Bed("left near bed", 67.1, 22.65, 1.50, 3.00, GROUND, -.37, .31, 5, 1.09),
    Bed("left distant bed", 66.4, 27.95, 1.51, 2.93, GROUND, -.37, .32, 5, 1.17),
    Bed("right near bed", 85.15, 22.95, 1.89, 3.54, GROUND, -.37, .42, 7, 1.32),
    Bed("right distant bed", 85.90, 28.63, 1.67, 3.19, GROUND, -.37, .40, 6, 1.14),
    Bed("bridge-left foliage", 72.28, 28.33, 3.40, .70, BRIDGE, 10.675, .23, 6, .82),
    Bed("bridge-right foliage", 81.54, 28.62, 3.72, .79, BRIDGE, 10.675, .22, 6, .91),
    Bed("upper-right ledge", 88.46, 23.8, .33, 3.80, RIGHT_LEDGE, 15.28, .25, 7, .79),
)
# Each pole is an ordinary independently grounded scenic prop, not a marker
# for any route, door or tenant. The plain flag is deliberately unbranded.
POLES = (
    ("foreground flag", 67.72, 18.65, 6.50, 2.12, 1.11, True),
    ("farther pale banner", 67.02, 24.35, 5.45, .70, 1.28, False),
)
PALETTE = {
    "warm pale stone": ((.51,.49,.415), .66, .02),
    "deep recess and soil": ((.055,.041,.023), .84, .0),
    "trunk pale": ((.30,.254,.171), .72, .0),
    "trunk dark": ((.176,.141,.081), .76, .0),
    "crown sheath": ((.173,.235,.071), .61, .0),
    "fern green": ((.056,.134,.037), .61, .0),
    "frond sunward": ((.122,.252,.059), .58, .0),
    "leaf shadow": ((.030,.083,.026), .70, .0),
    "leaf olive": ((.095,.171,.044), .59, .0),
    "pole brushed": ((.62,.66,.68), .38, .51),
    "cloth red": ((.42,.037,.036), .67, .0),
    "cloth ivory": ((.77,.754,.704), .66, .0),
    "cloth blue": ((.027,.055,.169), .63, .0),
}


def bounds(bed, inset=0.0):
    return tuple((bed.x+x*(bed.width/2-inset), bed.y+y*(bed.length/2-inset))
                 for x,y in ((-1,-1),(1,-1),(1,1),(-1,1)))


def cloth_point(u, v, width, height):
    # Fixed cloth shape with original folds; the left edge is attached to the
    # pole. Every patch uses this same function to avoid cracks.
    out = width*u
    return (out, .07*out*sin(tau*(1.65*u+.14*v)),
            -height*v - .045*out*(1.0+.4*sin(pi*v)))


def support_height(scene, deps, points, allowed, expected, tolerance=.048):
    from mathutils import Vector

    heights = []
    for x,y in points:
        hit,loc,normal,_,obj,_ = scene.ray_cast(
            deps, Vector((x,y,expected+.58)), Vector((0,0,-1)), distance=1.10)
        if (not hit or obj is None or obj.hide_render or
                not obj.name.startswith(allowed) or normal.z < .92 or
                abs(loc.z-expected) > tolerance):
            raise ValueError(f"Unsuitable visual support for {allowed}, refusing review placement")
        heights.append(loc.z)
    return min(heights)


def support_points(bed):
    lx,rx=bed.x-bed.width/2,bed.x+bed.width/2
    py,ny=bed.y+bed.length/2,bed.y-bed.length/2
    # Check dimensions and the full footprint interior, not just root centres.
    return [(lx+(rx-lx)*i/4, ny+(py-ny)*j/5) for i in range(5) for j in range(6)]


def leaf(art, base, angle, length, spread, rise, bend, shade):
    # A midrib and two returns give this original blade a lit face and a
    # distinct silhouette, unlike flat billboards. Lower ends are tapered.
    x,y,z=base
    c, s = cos(angle),sin(angle)
    def point(t,side=0):
        d=t*length
        lateral=side*spread*(.18+.82*sin(pi*t))
        return (x+c*d-s*lateral,y+s*d+c*lateral,
                z+rise*sin(pi*t*.87)-bend*t*t-.14*abs(lateral))
    stages=(0,.52,1) if length<.38 else ((0,.40,.73,1) if length<.56 else (0,.28,.57,.79,1))
    stem=[point(t) for t in stages]
    for i,(a,b) in enumerate(zip(stages,stages[1:])):
        for side in (-1,1):
            edge=(point(a,side),point(b,side))
            pts=[stem[i],stem[i+1],edge[1],edge[0]]
            art.quad(pts if side==1 else pts[::-1],shade)


def understory(art, x,y,z, size, seed, spray=False):
    rng=Random(seed)
    for k in range(7 if spray else 6):
        angle=tau*k/7+rng.uniform(-.28,.28)
        leaf(art,(x,y,z), angle, size*rng.uniform(.39,.72),
             size*rng.uniform(.07,.15), size*rng.uniform(.34,.70),
             size*rng.uniform(.10,.22),
             ("fern green","leaf olive","leaf shadow","frond sunward")[(k+seed)%4])


def palm(art,x,y,z,height,seed,feathered):
    rng=Random(seed)
    drift=rng.choice((-1,1))*.13*height
    art.line([(x,y,z), (x+drift*.18,y,z+height*.38),
              (x+drift*.52,y-.07,z+height*.69), (x+drift,y-.11,z+height)],
             .0145*height, "trunk pale" if feathered else "trunk dark", 9)
    top=(x+drift,y-.11,z+height)
    art.cylinder(top,.024*height,.080*height,"crown sheath",9)
    phase=rng.uniform(0,tau)
    for j in range(9 if feathered else 7):
        angle=phase+j*tau/(9 if feathered else 7)+rng.uniform(-.21,.21)
        length=height*rng.uniform(.27,.40)
        c,s=cos(angle),sin(angle)
        hue=("frond sunward","fern green","leaf shadow")[j%3]
        if not feathered:
            for spread in (-.29,-.14,0,.15,.30):
                length_scale=1.0-.54*abs(spread)
                leaf(art,top,angle+spread,length*length_scale,length*.067,
                     length*(.66-.60*abs(spread)),length*.48,hue)
            continue
        def stem_at(t):
            return (top[0]+length*t*c,top[1]+length*t*s,
                    top[2]+length*(.44*sin(pi*t)-.24*t*t))
        art.line([stem_at(k/5) for k in range(6)],length*.013,"crown sheath",4)
        for k in range(1,7):
            t=k/7
            base=stem_at(t)
            for sign in (-1,1):
                l=length*(.19+.16*sin(pi*t))*rng.uniform(.8,1.1)
                leaf(art,base,angle+sign*.96,l,l*.102,l*.33,l*.46,hue)


def model_bed(assembly, bed, z, index):
    def loop(scale,h):
        w, l = bed.width*.5*scale, bed.length*.5*scale
        return [(bed.x+x*w,bed.y+y*l,h)
                for x,y in ((-.77,-1),(.77,-1),(1,-.78),(1,.78),
                            (.77,1),(-.77,1),(-1,.78),(-1,-.78))]
    assembly.rings([loop(.92,z-.025),loop(1.,z+bed.height-.07),
                    loop(.95,z+bed.height),loop(.83,z+bed.height)],"warm pale stone",False)
    assembly.rings([loop(.81,z+bed.height-.028),loop(.81,z+bed.height-.014)],
                   "deep recess and soil")
    rng=Random(1009+index)
    for i in range(bed.count):
        u=(-.32+.64*(i+.5)/bed.count)
        if bed.width > bed.length:
            x=bed.x+u*bed.width
            y=bed.y+rng.uniform(-.16,.16)*bed.length
        else:
            y=bed.y+u*bed.length
            x=bed.x+rng.uniform(-.12,.12)*bed.width
        size=bed.plant_size*(.67+.40*rng.random())
        understory(assembly,x,y,z+bed.height-.03,size,111+index*31+i,bed.support!=GROUND)
    if bed.support==BRIDGE:
        # Separate tall and short leaves so crowns rise into real gaps above
        # the existing clear front rail, without putting geometry over it.
        for i,yaw in enumerate((.55,2.2,3.98,5.17)):
            x=bed.x+(-.34+.21*i)*bed.width
            base=(x,bed.y+.05,z+bed.height-.025)
            top=(x+.12*cos(yaw),bed.y+.05+.12*sin(yaw),base[2]+.46+.07*(i%2))
            assembly.line([base,top],.022,"trunk pale",5)
            understory(assembly,*top,.90+.18*(i%2),301+index*41+i,True)
    if bed.support==RIGHT_LEDGE:
        # Leaves spill toward the exposed outer face, not into the solid wall.
        for i in range(9):
            x=bed.x-.12
            y=bed.y+(-.42+.101*i)*bed.length
            leaf(assembly,(x,y,z+bed.height),pi+.53*sin(.8*i),.78+.19*(i%3),
                 .12,.57+.10*(i%3),.40,
                 ("fern green","leaf olive","frond sunward")[i%3])
    if index < 4:
        heights=(3.35,4.45,6.15,4.94)
        palm(assembly,bed.x,bed.y,z+bed.height,heights[index],74+index, index in (1,2))
        # Small crown adds a different profile without another trunk row.
        if index in (0,2):
            palm(assembly,bed.x-.26,bed.y+.67,z+bed.height,
                 (2.2,2.85)[index//2],201+index,index==0)


def pole_mesh(assembly,x,y,z,height,width,fabric_height,flag):
    assembly.cylinder((x,y,z+.071),.16,.142,"warm pale stone",12,top=.117)
    assembly.cylinder((x,y,z+height*.5),.042 if flag else .032,height,
                      "pole brushed",12,top=.023)
    assembly.cylinder((x,y,z+height+.010),.039,.07,"pole brushed",12,top=.017)
    top=z+height-.115
    def point(u,v, offset=0.):
        a,b,c=cloth_point(u,v,width,fabric_height)
        return (x+.031+a, y+b+offset, top+c)
    def tile(u0,u1,v0,v1, mat, offset=0.):
        assembly.quad([point(u0,v0,offset),point(u0,v1,offset),
                       point(u1,v1,offset),point(u1,v0,offset)],mat)
    if not flag:
        for i in range(12):
            tile(i/12,(i+1)/12,0,1,"cloth ivory")
        return
    canton=.40
    for j in range(13):
        for a,b in zip((0,.10,.20,.30,canton,.50,.60,.70,.80,.90),
                       (.10,.20,.30,canton,.50,.60,.70,.80,.90,1)):
            tile(a,b,j/13,(j+1)/13,"cloth blue" if j<7 and b<=canton else
                 "cloth red" if j%2==0 else "cloth ivory")
    # Original coarse star geometry. Preserve the alternating six/five
    # arrangement at close direction without relying on a photo or logo.
    for row in range(9):
        n=6 if row%2==0 else 5
        for col in range(n):
            u=(col+(1 if row%2 else .5))*canton/6
            v=(row+.70)*7/13/9.4
            for offset in (-.005,.005):
                points=[point(u+(.012 if k%2==0 else .005)*cos(k*pi/5-pi/2),
                              v+(.024 if k%2==0 else .010)*sin(k*pi/5-pi/2),offset)
                        for k in range(10)]
                assembly.add([point(u,v,offset),*points],
                             [(0,k+1,(k+1)%10+1) for k in range(10)],"cloth ivory")


def apply_diagonal_landscape():
    import bpy
    here=Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0,str(here))
    from geometry import Assembly

    if bpy.data.collections.get(COLLECTION):
        raise ValueError("Diagonal exterior landscape is already staged")
    scene=bpy.context.scene
    if not any(o.name.startswith("Exterior review | pale diagonal frame") for o in scene.objects):
        raise ValueError("Stage the approved decorative frame first")
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    plan=[]
    for i,bed in enumerate(BEDS):
        z=support_height(scene,deps,support_points(bed),bed.support,bed.surface_z)
        art=Assembly("Diagonal landscape | "+bed.label)
        model_bed(art,bed,z,i)
        plan.append((art,bed.label))
    for label,x,y,h,w,f,flag in POLES:
        # Test a full base disk rather than assume pavement at the pole center.
        points=[(x,y)]+[(x+.163*cos(tau*k/16),y+.163*sin(tau*k/16)) for k in range(16)]
        try:
            z=support_height(scene,deps,points,GROUND,-.37)
        except ValueError:
            print(f"Skipping unsupported decorative prop: {label}",flush=True)
            continue
        art=Assembly("Diagonal landscape | "+label)
        pole_mesh(art,x,y,z,h,w,f,flag)
        plan.append((art,label))
    triangles=sum(len(face)-2 for art,_ in plan for face in art.faces)
    if triangles>TRIANGLE_LIMIT:
        raise ValueError(f"Exceeded focused triangle budget: {triangles}")
    group=bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(group)
    mats={}
    for label,(rgb,roughness,metallic) in PALETTE.items():
        mat=bpy.data.materials.new("Diagonal landscape | "+label)
        mat.diffuse_color=(*rgb,1)
        mat.use_nodes=True
        bsdf=mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value=(*rgb,1)
        bsdf.inputs["Roughness"].default_value=roughness
        bsdf.inputs["Metallic"].default_value=metallic
        mats[label]=mat
    for art,label in plan:
        art.finish(group,mats)["vice_diagonal_landscape_review"]=label
    return group


def main():
    import bpy

    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    path=args.output.resolve()
    if path.suffix!=".blend" or path.exists() or not path.parent.is_dir():
        parser.error("Use a new .blend in an existing directory")
    group=apply_diagonal_landscape()
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    print(f"Staged {len(group.objects)} decorative exterior meshes")


if __name__=="__main__":
    main()
