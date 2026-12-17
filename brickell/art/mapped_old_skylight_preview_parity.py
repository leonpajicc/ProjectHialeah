"""Match the old exterior skylight preview to its existing VICE alpha."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys

BASE_SHA="17046d2dc16bedef2e18235f3eec0399d002c0d6d09d660a4e7d502f1f8cb0b4"
TARGET="BCC | Climate Ribbon and elevated crossings"
LEGACY="ribbon skylight review"
ALPHA=.032


def apply(scene):
    import bpy
    if bpy.context.scene!=scene:
        raise ValueError("Open the verified review scene, not a different active world")
    owner=scene.objects.get(TARGET)
    mat=bpy.data.materials.get(LEGACY)
    actual=[]
    for ob in bpy.data.objects:
        if ob.type!="MESH":
            continue
        actual.extend((ob,i) for i,m in enumerate(ob.data.materials) if m and m==mat)
    if (owner is None or mat is None or len(actual)!=1
        or actual[0][0]!=owner or mat.users!=1):
        raise ValueError("The old optical material is not exclusively owned by the mapped exterior canopy")
    slot=actual[0][1]
    n=sum(f.material_index==slot for f in owner.data.polygons)
    if n!=1536 or mat.get("vice_surface")!="architectural_glass" or abs(mat.get("vice_blend_alpha",0)-ALPHA)>1e-8:
        raise ValueError("Existing native alpha or original skylight-face provenance changed")
    bsdf=mat.node_tree.nodes.get("Principled BSDF") if mat.use_nodes else None
    if bsdf is None or bsdf.inputs["Alpha"].is_linked or bsdf.inputs["Alpha"].default_value!=1.0 or mat.diffuse_color[3]!=1.0:
        raise ValueError("Only the verified opaque-in-preview original mat may be corrected")
    # Change two preview values only. No replacement object/mesh, no shader
    # choice or surface phase change, and the native contract stays the same.
    bsdf.inputs["Alpha"].default_value=ALPHA
    mat.diffuse_color=(*mat.diffuse_color[:3],ALPHA)
    return {"skylight_faces":n,"preview_before":1.0,"preview_after":ALPHA,"native_alpha_unchanged":ALPHA}


if __name__=="__main__":
    import bpy

    p=ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if a.output.suffix!=".blend" or a.output.exists() or not a.output.resolve().parent.is_dir():
        p.error("Use a new offline .blend copy in an existing review folder")
    if sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()!=BASE_SHA:
        p.error("Only the exact known exterior review artifact is permitted")
    print("Mapped skylight alpha only:",apply(bpy.context.scene),flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.output.resolve()))
