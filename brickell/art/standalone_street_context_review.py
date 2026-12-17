"""Optional decorative street fronts for the standalone exterior illustration only."""

import argparse
from math import cos, sin, tau
from pathlib import Path
from random import Random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
from geometry import Assembly

SCENE="Standalone canopy exterior art bay"
COLLECTION="Review | standalone street context"
FRONT="Canopy study | exterior-only silver and smoked returns"
GROUND="Canopy study | fictional open foreground"
PLANTS="Canopy study | long layered ornamental edge"
BASE="Standalone canopy | "
PANEL=BASE+"closed warm shop light"
WINDOWS=(2.64,8.04,13.44,24.24,29.64)
TRIANGLE_LIMIT=13_500

# All surfaces are original material factors or color-only detail; no imagery.
PALETTE={
    "pale facade stone":((.45,.43,.38),.55,.025,None,0),
    "dark reveal":((.065,.084,.085),.61,.06,None,0),
    "satin graphite frame":((.136,.159,.155),.37,.47,None,0),
    "clear storefront":((.47,.63,.64),.153,.05,.14,0),
    "muted interior plaster":((.33,.273,.179),.68,0,None,0),
    "shop terracotta":((.391,.150,.088),.55,.02,None,0),
    "ceramic celadon":((.30,.424,.37),.33,.08,None,0),
    "ceramic pearl":((.70,.61,.43),.39,.05,None,0),
    "wood display":((.188,.106,.061),.64,.03,None,0),
    "olive textile":((.135,.245,.185),.77,0,None,0),
    "cover green":((.129,.227,.062),.64,0,None,0),
    "shaded hedge green":((.036,.098,.039),.59,0,None,0),
    "fern olive":((.075,.175,.053),.62,0,None,0),
    "dry leaf olive":((.159,.243,.073),.66,0,None,0),
    "small warm lamp":((.70,.47,.26),.46,.01,None,2.3),
    "small neutral lamp":((.68,.60,.44),.41,.01,None,1.55),
    "quiet charcoal furniture":((.102,.113,.107),.43,.34,None,0),
    "bench timber":((.274,.151,.082),.59,.04,None,0),
    "blank porcelain marker":((.49,.473,.359),.61,.03,None,0),
}


def require_mesh(name):
    ob=bpy.context.scene.objects.get(name)
    if (not ob or ob.type!="MESH" or not ob.get("vice_exterior_study_only")
            or ob.matrix_world!=Matrix.Identity(4)):
        raise ValueError(f"Expected the known standalone study art: {name}")
    return ob


def placeholder_faces(source):
    # Find the exact six disconnected original faces per dummy panel, using
    # material ownership and its staged geometry, never hard-coded face IDs.
    remaining=[]
    shell=source.data
    for f in shell.polygons:
        mat=shell.materials[f.material_index]
        if mat and mat.name==PANEL:
            remaining.append((f.index,set(f.vertices)))
    groups=[]
    while remaining:
        seed=remaining.pop()
        component=[seed]
        seen=seed[1].copy()
        advanced=True
        while advanced:
            advanced=False
            rest=[]
            for face,points in remaining:
                if points&seen:
                    seen.update(points)
                    component.append((face,points))
                    advanced=True
                else:
                    rest.append((face,points))
            remaining=rest
        groups.append(component)
    expected={(sign,i) for sign in (-1,1) for i in range(len(WINDOWS))}
    planned=set()
    selected=[]
    for arr in groups:
        points=set().union(*(vs for _,vs in arr))
        if len(arr)!=6 or len(points)!=8:
            raise ValueError("Unexpected original warm graphic box")
        xs,ys,zs=zip(*(tuple(shell.vertices[i].co) for i in points))
        centers=tuple((min(a)+max(a))/2 for a in (xs,ys,zs))
        dims=tuple(max(a)-min(a) for a in (xs,ys,zs))
        sign=1 if centers[0]>0 else -1
        shell_x=15.54 if sign>0 else 15.76
        if (any(abs(a-b)>1e-5 for a,b in zip(dims,(.048,3.48,1.94),strict=True))
                or abs(centers[0]-sign*(shell_x-.006))>1e-5 or abs(centers[2]-1.64)>1e-5):
            raise ValueError("Unrecognized facade placeholder silhouette")
        match=[i for i,y in enumerate(WINDOWS) if abs(centers[1]-y)<1e-5]
        if len(match)!=1 or (sign,match[0]) in planned:
            raise ValueError("Unrecognized or repeated facade bay")
        planned.add((sign,match[0]))
        selected.extend(j for j,_ in arr)
    if planned!=expected or len(set(selected))!=60:
        raise ValueError("Exact ten warm prototype panels are required")
    return selected


def recesses(art, sign):
    wall=15.54 if sign>0 else 15.76
    for j,y in enumerate(WINDOWS):
        # Shallow, closed exterior display cells, not usable shops/interiors.
        variant=(j+(0 if sign<0 else 2))%5
        width=(4.73,4.64,4.60,4.47,4.52)[variant]
        mouth=(.63,.54,.68,.58,.52)[variant]
        band=("pale facade stone","dark reveal","pale facade stone",
              "satin graphite frame","dark reveal")[variant]
        def box(depth,y0,z,w_depth,w_y,w_z,mat):
            art.box((sign*(wall-depth),y0,z),(w_depth,w_y,w_z),mat)
        # Recess roof, angled-looking long sides, physical sill and header.
        for flank in (-1,1):
            box((mouth+.015)/2,y+flank*(width/2-.102),1.71,
                mouth-.015,.204,2.38,band)
            box(mouth+.017,y+flank*(width/2-.09),1.73,.036,.19,2.53,
                "satin graphite frame")
        box((mouth+.015)/2,y,.615,mouth-.015,width,.185,"pale facade stone")
        box((mouth+.015)/2,y,2.872,mouth-.015,width,.205,band)
        box(mouth+.022,y,2.937,.045,width,.078,"satin graphite frame")
        box(.026,y,1.724,.026,width-.38,2.02,
            "muted interior plaster" if variant in (0,2,3) else "dark reveal")
        box(.075,y,.802,.08,width-.45,.119,"dark reveal")
        # Not every pane is a lit display. Offset partitions and a dark return
        # keep that the case even from the diagonal view.
        for pos in ((-.215,.198) if variant in (0,4) else (-.066,.31) if variant==2 else (-.18,.27)):
            box(mouth-.021,y+pos*width,1.74,.052,.052,2.155,"satin graphite frame")
        box(mouth-.071,y,1.738,.018,width-.39,2.10,"clear storefront")
        # Backlit objects are ordinary abstract still life; no silhouettes of people.
        displays={
            0:((-.26,.55,"ceramic celadon"),(.14,.36,"ceramic pearl")),
            1:((-.08,.39,"olive textile"),),
            2:((.23,.49,"ceramic pearl"),(-.18,.56,"shop terracotta")),
            3:((-.18,.44,"ceramic celadon"),(.27,.33,"ceramic pearl")),
            4:((.20,.41,"olive textile"),),
        }[variant]
        for u,h,material in displays:
            slot=y+u*width
            box(.223,slot,1.02,.36,min(.83,width*.23),.235,"wood display")
            if material=="olive textile":
                for k in range(4):
                    box(.274,slot-.14+k*.095,1.143+(k%2)*.026,
                        .228,.087,.076,material if k!=1 else "wood display")
            else:
                x=sign*(wall-.212)
                for k,offset in enumerate((-.198,.046,.206)):
                    radius=.046+.012*((j+k)%3)
                    height=h*(.45+.145*k)
                    art.cylinder((x,slot+offset,1.135+height*.5),radius,height,
                                 material if k!=1 else "ceramic pearl",9,top=radius*.68)
        # Warmth comes from very small enclosed lenses and dim surrounding
        # materials, not emissive glass or a flat full-height rectangle.
        if variant!=4:
            reach=(1.17,.76,1.38,.99)[variant]
            patch=y+(.42 if variant==1 else -.41 if variant==2 else .1)
            box(.287,patch,2.759,.052,reach,.022,"small warm lamp" if variant!=1 else "small neutral lamp")
            if variant in (0,3):
                box(.15,patch,1.155,.061,reach*.57,.013,"small neutral lamp")


def mesh_bvh(obj,material_name):
    me=obj.data
    me.calc_loop_triangles()
    faces=[list(triangle.vertices) for triangle in me.loop_triangles
           if me.materials[me.polygons[triangle.polygon_index].material_index].name==material_name]
    if not faces:
        raise ValueError(f"Missing authored support material {material_name}")
    return BVHTree.FromPolygons([tuple(v.co) for v in me.vertices],faces,all_triangles=True)


def support_at(bvh,x,y,limit):
    p,n,_,_=bvh.ray_cast(Vector((x,y,limit)),Vector((0,0,-1)),limit+1)
    return p.z if p is not None and n.z>.70 else None


def understory(art,soil):
    samples=0
    for sign in (-1,1):
        rng=Random(319 if sign<0 else 811)
        for low,high,count in ((-9.6,.03,33),(3.34,10.72,23),(13.36,20.69,25)):
            for j in range(count):
                t=(j+.4)/count
                y=low+(high-low)*t+rng.uniform(-.09,.11)
                x=sign*(12.9+rng.uniform(-.56,.56))
                base=support_at(soil,x,y,1.1)
                if base is None or abs(base-.5395)>.027:
                    raise ValueError("New curb planting is outside an existing soil bed")
                samples+=1
                bunch=rng.choice((4,5,6,7))
                h=rng.uniform(.17,.49)*(1+.22*sin(j*.77))
                wide=rng.uniform(.17,.49)
                roll=rng.uniform(0,tau)
                for k in range(bunch):
                    phi=roll+tau*k/bunch+rng.uniform(-.18,.18)
                    u,v=cos(phi),sin(phi)
                    width=wide*rng.uniform(.66,1.10)
                    flare=width*rng.uniform(.145,.235)
                    stem=(x,y,base+.003)
                    lift=h*rng.uniform(.71,1.24)
                    rib=(x+width*u*.52,y+width*v*.52,base+lift)
                    tip=(x+width*u,y+width*v,base+lift*rng.uniform(.47,.78))
                    w1=(rib[0]-v*flare,rib[1]+u*flare,rib[2]-.028)
                    w2=(rib[0]+v*flare,rib[1]-u*flare,rib[2]-.036)
                    art.add([stem,w1,rib,w2,tip],[(0,1,2),(0,2,3),(1,4,2),(2,4,3)],
                            ("cover green","shaded hedge green","fern olive","dry leaf olive")
                            [(j+k+int(y>2))%4])
    return samples


def street_objects(art,paver):
    feet=0
    # Single timber bench and a differently shaped stone seat; shell remains clear.
    for x,y,kind in ((-14.34,-1.12,0),(14.32,4.85,1)):
        for dx in (-.18,.18):
            for dy in (-.51,.51):
                z=support_at(paver,x+dx,y+dy,.17)
                if z is None or abs(z+.06)>.008:
                    raise ValueError("Street furniture lacks original apron support")
                feet+=1
        if kind==0:
            for span in (-.56,.56):
                art.box((x,y+span,.152),(.28,.105,.424),"quiet charcoal furniture")
            for j in range(5):
                art.box((x-.219+j*.108,y,.408),(.088,1.63,.061),"bench timber")
            for j in range(3):
                art.box((x-.266,y,.564+j*.078),(.045,1.52,.054),"bench timber")
        else:
            art.round_box((x,y,.185),(.45,1.47,.49),.13,"pale facade stone",.037)
            art.round_box((x,y,.415),(.49,1.51,.067),.15,"quiet charcoal furniture",.018)
    for x,y in ((-14.42,1.55),(14.21,7.58)):
        z=support_at(paver,x,y,.17)
        if z is None or abs(z+.06)>.008:
            raise ValueError("Decorative receptacle lacks original apron support")
        art.cylinder((x,y,.292),.176,.706,"quiet charcoal furniture",12)
        art.cylinder((x,y,.612),.187,.058,"satin graphite frame",12)
        feet+=1
    x,y=-14.39,7.73
    z=support_at(paver,x,y,.17)
    if z is None or abs(z+.06)>.008:
        raise ValueError("Text-free fabric blade lacks original apron support")
    art.cylinder((x,y,1.28),.041,2.68,"quiet charcoal furniture",8)
    art.box((x+.012,y+.24,2.18),(.036,.43,.59),"blank porcelain marker")
    art.box((x+.037,y+.24,2.338),(.019,.39,.079),"shop terracotta")
    return feet+1


def plan_street_context():
    s=bpy.context.scene
    if s.name!=SCENE or any(o.get("vice_box") or o.rigid_body for o in s.objects):
        raise ValueError("Street context is only for the non-playable standalone scene")
    face,ground,flora=[require_mesh(n) for n in (FRONT,GROUND,PLANTS)]
    chosen=placeholder_faces(face)
    asphalt=[ground.data.vertices[i].co for p in ground.data.polygons
             if ground.data.materials[p.material_index].name==BASE+"asphalt stage" for i in p.vertices]
    if not asphalt or abs(max(v.x for v in asphalt)-8.9)>.0001 or abs(min(v.x for v in asphalt)+8.9)>.0001:
        raise ValueError("Unexpected original paved half-width")
    left=Assembly("Standalone street context | left closed display recesses")
    right=Assembly("Standalone street context | right closed display recesses")
    curb=Assembly("Standalone street context | low layered bed foliage")
    decor=Assembly("Standalone street context | original apron fixtures")
    recesses(left,-1)
    recesses(right,1)
    roots=understory(curb,mesh_bvh(flora,BASE+"shadow soil"))
    feet=street_objects(decor,mesh_bvh(ground,BASE+"paving deck"))
    art=(left,right,curb,decor)
    if any(abs(v[0])<=8.9+.18 or v[2]>3.16 for kit in art for v in kit.vertices):
        raise ValueError("Details must remain below the bridge and outside the road")
    triangles=sum(len(poly)-2 for kit in art for poly in kit.faces)
    if not 4_000 < triangles < TRIANGLE_LIMIT:
        raise ValueError("Standalone decorative mesh budget")
    return face,chosen,art,{"removed_placeholders":len(chosen)//6,"plant_roots":roots,
                            "fixture_support_points":feet,"triangles":triangles}


def apply_street_context():
    if bpy.data.collections.get(COLLECTION):
        raise ValueError("Standalone street context is already applied")
    source,chosen,art,metrics=plan_street_context()
    clean=source.data.copy()
    bm=bmesh.new()
    try:
        bm.from_mesh(clean)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm,geom=[bm.faces[i] for i in chosen],context="FACES")
        bm.to_mesh(clean)
    finally:
        bm.free()
    clean.update()
    group=bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(group)
    materials={}
    for name,(rgb,rough,metal,alpha,emission) in PALETTE.items():
        mat=bpy.data.materials.new("Standalone street context | "+name)
        mat.use_nodes=True
        mat.diffuse_color=(*rgb,alpha if alpha is not None else 1.)
        bsdf=mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value=(*rgb,1.)
        bsdf.inputs["Roughness"].default_value=rough
        bsdf.inputs["Metallic"].default_value=metal
        if alpha is not None:
            bsdf.inputs["Alpha"].default_value=alpha
            mat["vice_surface"]="architectural_glass"
            mat["vice_blend_alpha"]=alpha
        if emission:
            bsdf.inputs["Emission Color"].default_value=(*rgb,1.)
            bsdf.inputs["Emission Strength"].default_value=emission
        materials[name]=mat
    for kit in art:
        ob=kit.finish(group,materials)
        ob["vice_exterior_study_only"]=True
        ob["vice_street_context_review"]=True
    source.data=clean
    bpy.context.view_layer.update()
    return group,metrics


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    out=args.output.resolve()
    if out.exists() or out.suffix!=".blend" or not out.parent.is_dir():
        raise ValueError("Use a new standalone preview file")
    _,metrics=apply_street_context()
    print(metrics)
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)


if __name__=="__main__":
    main()
