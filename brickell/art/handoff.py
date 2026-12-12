"""Export the saved .blend with VICE's production exporter and native authoring metadata."""
import argparse
import json
from math import pi
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion
from uuid import UUID, uuid5


DISTRICT = UUID("d030d2f8-2ad8-4b66-8dfe-c851f7f19758")
AXIS = Quaternion((1,0,0), -pi/2)


def pose(obj, optical=False):
    pos, rot, scale = obj.matrix_world.decompose()
    # Cameras and lights use their local -Z vector. The object's mesh uses Y-up coordinates.
    rotation = AXIS @ rot if optical else AXIS @ rot @ AXIS.conjugated()
    return {"position": list(AXIS @ pos), "rotation": [rotation.x,rotation.y,rotation.z,rotation.w],
            "scale": [scale.x,scale.z,scale.y]}


def surface(name):
    mat = bpy.data.materials[name]
    shader = mat.node_tree.nodes.get("Principled BSDF")
    base = shader.inputs["Base Color"]
    normal = shader.inputs["Normal"]
    channels = {}
    normal_strength = 0
    roughness = shader.inputs["Roughness"]
    if base.is_linked:
        channels["base_color"] = {"image": base.links[0].from_node.image.name}
    if normal.is_linked:
        node = normal.links[0].from_node
        channels["normal"] = {"image": node.inputs["Color"].links[0].from_node.image.name}
        normal_strength = node.inputs["Strength"].default_value
    if roughness.is_linked:
        channels["roughness"] = {"image": roughness.links[0].from_node.image.name}
    return {"id": str(uuid5(DISTRICT,"surface/"+name)), "uv": "UVMap", "texcoord": 0,
            "surface": mat.get("vice_surface","opaque"),
            "base_factor": [*((1,1,1) if base.is_linked else base.default_value[:3]),
                            mat.get("vice_blend_alpha",1)],
            "normal_scale": normal_strength,
            "roughness": 1.0 if roughness.is_linked else roughness.default_value,
            "metallic": shader.inputs["Metallic"].default_value,
            "emissive_factor": list(shader.inputs["Emission Color"].default_value[:3]),
            "emissive_intensity": shader.inputs["Emission Strength"].default_value,
            "channels": channels}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-source",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    sys.path.insert(0,str(args.engine_source / "tools" / "blender_export"))
    from export import export_scene

    bpy.context.view_layer.update()
    package = export_scene(args.output)
    layout = {"schema": "vice.district.authoring", "version": 1, "id": str(DISTRICT),
              "meshes": {}, "colliders": {}, "lights": {}, "cameras": {}, "probes": {}, "escalators": {}, "escalator_treads": {}}
    survey = bpy.data.collections.get("Miami-Dade surveyed district context")
    if survey is not None:
        layout["geographic_context"] = {
            "wgs84_anchor_lon_lat": list(survey["wgs84_anchor"]),
            "footprints": survey["outline_source"],
            "elevations": survey["roof_source"],
        }
    for obj in bpy.context.scene.objects:
        if "vice_probe_image" in obj:
            image = bpy.data.images[obj["vice_probe_image"]]
            if image.packed_file is None:
                raise ValueError(f"Pack the linear HDR image for {obj.name}")
            filename = f"probe-{uuid5(DISTRICT, obj.name)}.hdr"
            (args.output / filename).write_bytes(image.packed_file.data)
            x, y, z = obj["vice_probe_half_extents"]
            layout["probes"][obj.name] = {
                **pose(obj), "image": filename, "extents": [x, z, y],
                "blend": obj["vice_probe_blend"], "sky": "clear",
            }
        elif "vice_escalator" in obj:
            layout["escalators"][obj["vice_escalator"]] = list(obj["vice_escalator_profile"])
        elif obj.get("vice_box"):
            layout["colliders"][obj.name] = pose(obj)
        elif obj.type == "MESH":
            layout["meshes"][obj.name] = pose(obj)
            if "vice_escalator_tread" in obj:
                layout["escalator_treads"][obj.name] = [obj["vice_escalator_tread"],
                                                        obj["vice_escalator_slot"]]
        elif obj.type == "LIGHT" and "vice_intensity" in obj:
            layout["lights"][obj.name] = {**pose(obj,True), "kind": obj.data.type,
                                           "intensity": obj["vice_intensity"],
                                           "color": list(obj.data.color),
                                           "range": obj.get("vice_range",0)}
        elif obj.type == "CAMERA":
            layout["cameras"][obj.name] = {**pose(obj,True),
                                           "field_of_view": obj.data.angle*180/pi,
                                           "near": obj.data.clip_start, "far": obj.data.clip_end}
    for name, data in (("layout.json",layout),("material-map.json",
                       {name: surface(name) for name in package["materials"]})):
        (args.output/name).write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
