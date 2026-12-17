"""Export the saved .blend with VICE's production exporter and native authoring metadata."""
import argparse
import json
from math import degrees, isfinite, pi
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion
from uuid import UUID, uuid5

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from brickell.window_rooms import validate_room_fields


DISTRICT = UUID("d030d2f8-2ad8-4b66-8dfe-c851f7f19758")
AXIS = Quaternion((1,0,0), -pi/2)


def pose(obj, optical=False):
    pos, rot, scale = obj.matrix_world.decompose()
    # Cameras and lights use their local -Z vector. The object's mesh uses Y-up coordinates.
    rotation = AXIS @ rot if optical else AXIS @ rot @ AXIS.conjugated()
    return {"position": list(AXIS @ pos), "rotation": [rotation.x,rotation.y,rotation.z,rotation.w],
            "scale": [scale.x,scale.z,scale.y]}


def surface(material_name, scalar_texture_source):
    mat = bpy.data.materials[material_name]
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
    factors = {}
    for name, socket in (("roughness", roughness), ("metallic", shader.inputs["Metallic"]),
                         ("alpha", shader.inputs["Alpha"])):
        if not socket.is_linked:
            factors[name] = socket.default_value
            continue
        source = scalar_texture_source(socket)
        if source is None:
            raise ValueError(f"{name} on {mat.name} must use a prepared texture image")
        channels[name], factors[name] = source
    for name in ("occlusion","optical_thickness"):
        if image_name := mat.get(f"vice_{name}_image"):
            if image_name not in bpy.data.images:
                raise ValueError(f"Missing {name} map for {mat.name}: {image_name}")
            channels[name] = {"image": image_name}
    emission = shader.inputs["Emission Color"]
    if emission.is_linked:
        channels["emissive"] = {"image": emission.links[0].from_node.image.name}
    mode = mat.get("vice_surface","opaque")
    room = (validate_room_fields(mat.get("vice_room_depth_ratio"), mat.get("vice_room_seed"))
            if mode == "window_room" else {})
    if room and "metallic" in channels:
        raise ValueError(f"Window room {material_name} must not map metallic")
    emissive_factor = list((1,1,1) if emission.is_linked else emission.default_value[:3])
    if room and (tint := mat.get("vice_room_emissive_factor")) is not None:
        emissive_factor = list(tint)
        if len(emissive_factor) != 3 or any(not isfinite(color) or not 0 <= color <= 1 for color in emissive_factor):
            raise ValueError(f"Invalid linear emission tint on window room {material_name}")
    return {"id": str(uuid5(DISTRICT,"surface/"+material_name)), "uv": "UVMap", "texcoord": 0,
            "surface": mode, **room,
            "base_factor": [*((1,1,1) if base.is_linked else base.default_value[:3]),
                            mat.get("vice_blend_alpha", factors["alpha"] if "alpha" in channels else 1)],
            "normal_scale": normal_strength,
            "roughness": factors["roughness"],
            **({} if room else {"metallic": factors["metallic"]}),
            "emissive_factor": emissive_factor,
            "emissive_intensity": shader.inputs["Emission Strength"].default_value,
            "channels": channels, "daytime_fallback": mat.get("vice_night_fallback","")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-source",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    sys.path.insert(0,str(args.engine_source / "tools" / "blender_export"))
    from export import export_scene
    from materials import scalar_texture_source

    bpy.context.view_layer.update()
    package = export_scene(args.output)
    library = {}
    layout = {"schema": "vice.district.authoring", "version": 1, "id": str(DISTRICT),
              "meshes": {}, "colliders": {}, "lights": {}, "cameras": {}, "probes": {}, "escalators": {}, "escalator_treads": {}}
    survey = bpy.data.collections.get("Miami-Dade surveyed district context")
    if survey is not None:
        layout["geographic_context"] = {
            "wgs84_anchor_lon_lat": list(survey["wgs84_anchor"]),
            "footprints": survey["outline_source"],
            "elevations": survey["roof_source"],
        }
        if "utm_offset_to_site" in survey:
            layout["geographic_context"].update({
                "utm_offset_to_site": list(survey["utm_offset_to_site"]),
                "attribution": survey["centre_attribution"],
            })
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
                "blend": obj["vice_probe_blend"], "sky": obj.get("vice_probe_sky","clear"),
            }
        elif "vice_escalator" in obj:
            layout["escalators"][obj["vice_escalator"]] = list(obj["vice_escalator_profile"])
        elif obj.get("vice_box"):
            layout["colliders"][obj.name] = pose(obj)
        elif obj.type == "MESH":
            layout["meshes"][obj.name] = pose(obj)
            if room := obj.get("vice_window_room"):
                layout.setdefault("window_rooms", {})[obj.name] = json.loads(room)
            if name := obj.get("vice_library_asset"):
                library[obj.name] = {
                    "asset": name,
                    "license": obj["vice_library_license"],
                    "source": obj["vice_library_source"],
                    "sha256": obj["vice_library_sha256"],
                }
            if "vice_escalator_tread" in obj:
                layout["escalator_treads"][obj.name] = [obj["vice_escalator_tread"],
                                                        obj["vice_escalator_slot"]]
        elif obj.type == "LIGHT" and "vice_intensity" in obj:
            layout["lights"][obj.name] = {**pose(obj,True), "kind": obj.data.type,
                                           "intensity": obj["vice_intensity"],
                                           "color": list(obj.data.color),
                                           "range": obj.get("vice_range",0),
                                           "spot_half_angle": degrees(obj.data.spot_size/2) if obj.data.type=="SPOT" else 0,
                                           "profile": obj.get("vice_light_profile","")}
        elif obj.type == "CAMERA":
            layout["cameras"][obj.name] = {**pose(obj,True),
                                           "field_of_view": obj.data.angle*180/pi,
                                           "near": obj.data.clip_start, "far": obj.data.clip_end}
    if library:
        layout["library_placements"] = library
    for name, data in (("layout.json",layout),("material-map.json",
                       {name: surface(name, scalar_texture_source) for name in package["materials"]})):
        (args.output/name).write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
