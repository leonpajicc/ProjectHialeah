"""Ground-only horizon continuation for the original non-playable exterior study."""
from argparse import ArgumentParser
from pathlib import Path
import sys

COLLECTION="Exterior depth review | far visual ground only"
SCENE_NAME="Standalone canopy exterior art bay"
OLD_GROUND="Canopy study | fictional open foreground"
OLD_TERRACE="Gallery review | anchored floor and edge"
ROAD_EDGE=8.9
JOINT=58.0
FAR_EDGE=181.0
LEFT_APRON_WIDTH=4.85
APRON_TRANSITION_END=72.0


def apply_far_street_depth(scene):
    """Extend visible static scenery; never create a route or touch existing art."""
    import bpy

    path=str(Path(__file__).resolve().parent)
    if path not in sys.path:
        sys.path.insert(0,path)
    from geometry import Assembly

    original=scene.objects.get(OLD_GROUND)
    if (bpy.context.scene!=scene or scene.name!=SCENE_NAME or original is None
        or not original.get("vice_exterior_study_only") or scene.objects.get(OLD_TERRACE) is None
        or scene.collection.children.get(COLLECTION) is not None):
        raise ValueError("Far street depth requires the untouched standalone gallery review")
    bpy.context.view_layer.update()
    d=bpy.context.evaluated_depsgraph_get()
    for x in (-7.9,0,7.9):
        did_hit,where,_,_,obj,_=scene.ray_cast(d,(x,JOINT-.13,.26),(0,0,-1),distance=.41)
        if not did_hit or obj!=original or abs(where.z)>.00005:
            raise ValueError("The visible asphalt does not match the exact backdrop seam")

    def make(name,rgb,rough,metal=0):
        m=bpy.data.materials.new("Exterior depth review | "+name)
        m.use_nodes=True
        m.diffuse_color=(*rgb,1.)
        s=m.node_tree.nodes.get("Principled BSDF")
        s.inputs["Base Color"].default_value=(*rgb,1.)
        s.inputs["Roughness"].default_value=rough
        s.inputs["Metallic"].default_value=metal
        return m

    materials={
      "ground":bpy.data.materials["Standalone canopy | paving deck"],
      "asphalt":bpy.data.materials["Standalone canopy | asphalt stage"],
      "curb":make("cool distant curb",(.216,.227,.229),.78),
      "seam":make("expansion joint",(.093,.113,.124),.83),
      "aged marking":make("worn ivory paint",(.29,.29,.242),.92),
      "join":make("quiet asphalt repair",(.058,.067,.075),.93),
    }
    collection=bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(collection)
    ground=Assembly("Exterior depth review | continuous far visual grade")
    details=Assembly("Exterior depth review | subdued far curb and surface rhythm")
    mid=(JOINT+FAR_EDGE)/2
    # Meet the exact original asphalt edge and height; no blending plane or
    # sky card. Beyond the seam its left side blends into a fictional apron
    # before the pre-existing visible (closed) background volume edge.
    def left_edge(y):
        q=min(1.,max(0.,(y-JOINT)/(APRON_TRANSITION_END-JOINT)))
        return -(ROAD_EDGE+(LEFT_APRON_WIDTH-ROAD_EDGE)*q)

    def flat_volume(art,outline,lo,hi,material):
        art.rings([[(x,y,z) for x,y in outline] for z in (lo,hi)],material)

    edge=[(left_edge(JOINT),JOINT),(ROAD_EDGE,JOINT),(ROAD_EDGE,FAR_EDGE),
          (left_edge(FAR_EDGE),FAR_EDGE),(left_edge(APRON_TRANSITION_END),APRON_TRANSITION_END)]
    flat_volume(ground,edge,-.112,0.,"asphalt")
    left=[(-34.,JOINT),(left_edge(JOINT),JOINT),
          (left_edge(APRON_TRANSITION_END),APRON_TRANSITION_END),
          (left_edge(FAR_EDGE),FAR_EDGE),(-34.,FAR_EDGE)]
    flat_volume(ground,left,-.61,-.06,"ground")
    ground.box((ROAD_EDGE+12.55,mid,-.335),(25.1,FAR_EDGE-JOINT,.55),"ground")
    for side in (-1,1):
        def x_at(y):
            return left_edge(y) if side<0 else ROAD_EDGE
        # Side strips sit beyond the asphalt and stay low at distance. No
        # vehicular signage, crossings, traffic systems or actual map detail.
        for ya,yb in ((58.05,71.98),(72.02,74.70),(75.02,102.46),
                      (102.8,141.03),(141.39,174.9)):
            start,end=x_at(ya),x_at(yb)
            def strip(fit,w,z0,z1,surface):
                boundary=[(start+side*fit,ya),(start+side*(fit+w),ya),
                          (end+side*(fit+w),yb),(end+side*fit,yb)]
                flat_volume(details,boundary if side>0 else boundary[::-1],z0,z1,surface)
            strip(.008,.247,-.125,.079,"curb")
            strip(.29,4.03,-.07,-.038,"curb")
            for j in range(int((yb-ya)//3.4)):
                yy=ya+.93+j*3.4
                details.box((x_at(yy)+side*2.26,yy,-.035),(3.92,.018,.007),"seam")
    # Very restrained wear/paint only in the far-only optic region.
    for yy in (68.1,76.4,85.8,95.8,107.4,121.4,136.4,151.8):
        details.box((0,yy,.0015),(.085,2.62,.003),"aged marking")
    for x,y,w,l in ((-3.64,66.2,.71,2.43),(4.07,72.89,.58,3.53),(-4.18,92.41,.70,4.38),
                    (3.08,112.1,1.03,5.85),(-2.84,127.4,1.19,5.23)):
        details.box((x,y,.001),(w,l,.002),"join")
    for kit in (ground,details):
        obj=kit.finish(collection,materials)
        obj["vice_exterior_study_only"]=True
    return collection


def main():
    import bpy
    p=ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if a.output.suffix!=".blend" or a.output.exists() or not a.output.resolve().parent.is_dir():
        p.error("Expected a new .blend in an existing private directory")
    apply_far_street_depth(bpy.context.scene)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.output.resolve()))


if __name__=="__main__":
    main()
