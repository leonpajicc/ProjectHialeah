"""Run the real canopy generator in a disposable Blender fixture."""

from collections import Counter
from pathlib import Path
import json
import sys

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from city_centre import canopy
from reference_arcade import shade


def stats(item):
    mesh = item.data
    mesh.calc_loop_triangles()
    return Counter(mesh.materials[p.material_index].name for p in mesh.loop_triangles)


def run(plan=None):
    if plan is None:
        plan = json.loads(Path(__file__).with_name("centre-plan.json").read_text())
    roof, = (part for part in plan["parts"] if part["name"] == "Climate Ribbon")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.data.collections.new("Disposable original/candidate canopy fixture")
    bpy.context.scene.collection.children.link(col)
    materials = {name: shade(name,(.58,.57,.55),.45) for name in
                 ("railing","pearl slab","soffit","fabric")}
    original = canopy(roof,col,materials)
    candidate = canopy(roof,col,materials,ribbon_review=True)
    old,new = stats(original),stats(candidate)
    assert "vice_ribbon_review" not in original and candidate["vice_ribbon_review"] is True
    assert new["fabric"] < old["fabric"] and new["fabric"]>1000, (old,new)
    assert new["ribbon frame review"]>0 and new["ribbon skylight review"]>0
    assert new["pearl slab"]==old["pearl slab"], "original deck and column geometry must remain"
    assert new["soffit"]==old["soffit"], "original overhead structural supports must remain"
    assert "vice_box" not in candidate and "vice_intensity" not in candidate
    print("Blender continuous ribbon geometry fixture passed; old and new cloth triangles:",
          old["fabric"],new["fabric"])


if __name__ == "__main__":
    run()
