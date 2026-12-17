"""Opt-in exterior-only framing layer for the independent canopy study."""
from argparse import ArgumentParser
from pathlib import Path
import sys

BAY_NAME = "Standalone canopy exterior art bay"
COLLECTION = "Gallery review | static exterior section only"
KEY = "Canopy study | exterior-only silver and smoked returns"
LIMITS = (-16.0, -9.72, -7.13, 1.83, 9.19)
GALLERY_CAMERA = ((-11.82, -6.68, 10.82), (.63, 12.5, 13.45), 16.65)


def apply_gallery_terrace(scene):
    """Add a supported exterior shelf; never modify a populated game scene."""
    import bpy
    from mathutils import Vector

    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    from geometry import Assembly

    wall = scene.objects.get(KEY)
    if (not scene.name.startswith(BAY_NAME) or wall is None
        or not wall.get("vice_exterior_study_only")
        or scene.collection.children.get(COLLECTION) is not None):
        raise ValueError("Only the standalone canopy art bay accepts the new terrace")

    # The shelf starts in the exact visual exterior wall, and ends short of the
    # independent crossing. Confirm the structural visual interface explicitly.
    x0, x1, y0, y1, top = LIMITS
    before = {o.name for o in scene.objects}
    if bpy.context.scene != scene:
        raise ValueError("Activate the standalone art bay first")
    bpy.context.view_layer.update()
    d = bpy.context.evaluated_depsgraph_get()
    for y in (y0+.2, y0+1.42, y1-1.17, y1-.24):
        h, loc, _, _, ob, _ = scene.ray_cast(d, (x0+.65,y,top-.39), (-1,0,0), distance=1.25)
        if not h or ob != wall or abs(loc.x-x0)>.20:
            raise ValueError("Terrace cannot claim support at the original exterior wall")

    c = bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(c)
    base, rails = Assembly("Gallery review | anchored floor and edge"), Assembly("Gallery review | outward clear guard")
    base.box(((x0+x1)/2,(y0+y1)/2,top-.18),(x1-x0,y1-y0,.36),"slab underside")
    base.box(((x0+x1)/2,(y0+y1)/2,top-.003),(x1-x0-.04,y1-y0-.04,.042),"stone deck")
    # A broad stone floor with just a few shallow seams, rather than thin
    # generic floor strips. Wall-side section enclosed as an exterior model.
    for yy in (y0+(y1-y0)*i/5 for i in range(1,5)):
        base.box(((x0+x1)/2,yy,top+.018),(x1-x0-.09,.028,.007),"stone seam")
    for xx in (x0+2.12,x0+4.48):
        base.box((xx,(y0+y1)/2,top+.018),(.025,y1-y0-.10,.007),"stone seam")
    for yy in (y0+1.42,y0+4.96,y1-1.17):
        points=[(x0,yy-.16,top-1.05),(x0,yy-.16,top-.13),(x1-.37,yy-.16,top-.13),
                (x0+1.95,yy-.16,top-.72)]
        base.panel(points,.32,"slab underside")
    for y in (y0,y1):
        base.box(((x0+x1)/2,y,top-.065),(x1-x0,.094,.15),"slim silver edge")
    base.box((x1,(y0+y1)/2,top-.07),(.11,y1-y0,.17),"slim silver edge")

    def boundary(a,b,pieces):
        start,end=Vector((a[0],a[1],top+.07)),Vector((b[0],b[1],top+.07))
        for i in range(pieces):
            lo=start.lerp(end,(i+.018)/pieces)
            hi=start.lerp(end,(i+.982)/pieces)
            up=Vector((0.,0.,1.10))
            rails.panel((lo,hi,hi+up,lo+up),.028,"clear terrace glass")
            rail_hi=hi+up*1.02
            rail_lo=lo+up*1.02
            size=(abs(rail_hi.x-rail_lo.x)+.043,abs(rail_hi.y-rail_lo.y)+.043,.044)
            rails.box((rail_lo+rail_hi)/2,size,"slim silver edge")
            if i%2 == 0:
                lo.z=top+.47
                rails.box(lo,(.05,.05,.91),"slim silver edge")

    # Long outward elevation and two end returns stay at the terrace edge,
    # never over the street or atop the already separate W shell.
    boundary((x1-.072,y0+.039),(x1-.072,y1-.039),7)
    boundary((x0+.14,y0+.052),(x1-.034,y0+.052),4)
    boundary((x1-.034,y1-.056),(x0+.14,y1-.056),4)
    palette={
       "slab underside": ((.18,.225,.245),.76,.11,None),
       "stone deck": ((.265,.285,.291),.79,.04,None),
       "stone seam": ((.145,.169,.174),.72,.03,None),
       "slim silver edge": ((.54,.592,.619),.39,.51,None),
       "clear terrace glass": ((.45,.62,.68),.11,.025,.104),
    }
    mats={}
    for k,(rgb,rough,metal,alpha) in palette.items():
        m=bpy.data.materials.new("Exterior terrace | "+k)
        m.use_nodes=True
        m.diffuse_color=(*rgb,alpha if alpha is not None else 1.)
        bsdf=m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value=(*rgb,1.)
        bsdf.inputs["Roughness"].default_value=rough
        bsdf.inputs["Metallic"].default_value=metal
        if alpha is not None:
            bsdf.inputs["Alpha"].default_value=alpha
            m["vice_surface"]="architectural_glass"
            m["vice_blend_alpha"]=alpha
        mats[k]=m
    for kit in (base,rails):
        out=kit.finish(c,mats)
        out["vice_exterior_study_only"]=True
    assert before.issubset({o.name for o in scene.objects})
    return c


def choose_gallery_camera(scene):
    """Frame the supported visual floor and the glass, not an actual route."""
    import bpy
    from mathutils import Vector

    if scene.collection.children.get(COLLECTION) is None or scene.camera is None:
        raise ValueError("Need the scenic terrace and the normal standalone camera first")
    source = scene.camera
    data=source.data.copy()
    data.name="Exterior review | gallery eye-height"
    data.lens=GALLERY_CAMERA[2]
    camera=bpy.data.objects.new(data.name,data)
    scene.collection.objects.link(camera)
    camera.location=GALLERY_CAMERA[0]
    camera.rotation_euler=(Vector(GALLERY_CAMERA[1])-camera.location).to_track_quat("-Z","Y").to_euler()
    scene.camera=camera
    return camera


def main():
    import bpy
    p=ArgumentParser(description=__doc__)
    p.add_argument("--view",choices=("street","gallery"),required=True)
    p.add_argument("--output",type=Path)
    p.add_argument("--capture",type=Path)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if not (a.output or a.capture):
        p.error("Provide a new review output")
    for path,ext in ((a.output,".blend"),(a.capture,".png")):
        if path and (path.suffix!=ext or path.exists() or not path.resolve().parent.is_dir()):
            p.error(f"Expected a new {ext} file in an existing directory")
    s=bpy.context.scene
    apply_gallery_terrace(s)
    if a.view=="gallery":
        choose_gallery_camera(s)
    if a.output:
        bpy.ops.wm.save_as_mainfile(filepath=str(a.output.resolve()))
    if a.capture:
        s.render.filepath=str(a.capture.resolve())
        bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    main()
