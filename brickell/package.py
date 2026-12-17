"""Stage an independent Brickell district and compose the Project Hialeah adapter."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import UUID, uuid5

import numpy as np

from .mesh_sharing import share_meshes
from .looks import LOOKS, sun_pose
from . import escalators, weather
from .window_rooms import read_plan, review_cameras, validate_review


HERE = Path(__file__).resolve().parent
PLAYER = "a9ea1ea0-4b51-4dbd-91c8-000000000003"
CAMERA = "a9ea1ea0-4b51-4dbd-91c8-000000000004"
IDENTITY = [0,0,0,1]
UNIT = [1,1,1]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fields(values):
    return " ".join(f"{value:.9g}" for value in values)


def entity(identifier, pose, components, region=1, origin=(0,0,0)):
    position = [value + offset for value,offset in zip(pose["position"],origin,strict=True)]
    return (f"entity {identifier} spatial {fields(position)} {region} "
            f"transform {fields(pose['rotation'] + pose['scale'])} {components}")


def boxes(objects, identity, region, origin=(0,0,0)):
    for name, pose in objects.items():
        yield entity(identity("collision/"+name), pose,
                     "rigid_box static .5 .5 .5 0 0 0 0 0 0 1 0 discrete solid",region,origin)


def sky(folder, name, identifier, photographic=None, strength=1):
    folder.mkdir(exist_ok=True)
    if photographic:
        shutil.copyfile(photographic,folder/f"{name}.hdr")
    else:
        top,glow,ground,_ = LOOKS[name]
        w,h = 512,256
        y,x = np.mgrid[:h,:w]
        altitude = np.cos(np.pi*(y+.5)/h)
        upper = np.clip(altitude,0,1)
        horizon = np.exp(-12*np.abs(altitude))
        color = np.zeros((h,w,3))
        for i,(zenith,low,land) in enumerate(zip(top,glow,ground,strict=True)):
            scatter = zenith*.13*(.5+.5*np.cos((x/w-.38)*2*np.pi))*upper
            color[:,:,i] = np.where(altitude>0,zenith+(low-zenith)*horizon+scatter,
                                    land+(low-land)*horizon)
        maximum = color.max(axis=2)
        exponent = np.frexp(maximum)[1]
        encoded = np.empty((h,w,4),dtype="uint8")
        encoded[:,:,:3] = (color*np.exp2(8-exponent[:,:,None])).astype("uint8")
        encoded[:,:,3] = exponent+128
        with (folder/f"{name}.hdr").open("wb") as image:
            image.write(f"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {h} +X {w}\n".encode("ascii"))
            for scan in encoded:
                image.write(bytes([2,2,w>>8,w&255]))
                for channel in scan.T:
                    for start in range(0,w,128):
                        part = channel[start:start+128]
                        image.write(bytes([len(part)]) + part.tobytes())
    (folder/f"{name}.venv").write_text(
        f'vice-environment 1\nid {identifier}\nimage "environment/{name}.hdr"\n'
        f'color_space linear\nscope global\nintensity {strength:.7g}\nbackground_intensity 1\n'
        f'rotation_degrees 0\nirradiance_size 48 24\nspecular_size {1024 if photographic else 512} {512 if photographic else 256}\n'
        'specular_mips 8\nbrdf_lut_size 96\nsamples 24\n',encoding="utf-8")


def matrix(position, rotation, scale):
    x,y,z,w = np.asarray(rotation)/np.linalg.norm(rotation)
    basis = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                      [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                      [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
    result = np.eye(4)
    result[:3,:3] = basis*scale
    result[:3,3] = position
    return result


def mesh_placements(bindings, authored):
    placements = {}
    nodes = bindings["nodes"]

    def visit(index, parent):
        node = nodes[index]
        if "matrix" in node:
            local = np.asarray(node["matrix"]).reshape(4,4).T
        else:
            local = matrix(node.get("translation",(0,0,0)),
                           node.get("rotation",IDENTITY),node.get("scale",UNIT))
        world = parent @ local
        if "mesh" in node:
            name = node["name"]
            if name in placements or name not in authored:
                raise ValueError(f"Duplicate or unknown GLB mesh node: {name}")
            pose = authored[name]
            documented = matrix(pose["position"],pose["rotation"],pose["scale"])
            if not np.allclose(world,documented,rtol=1e-6,atol=1e-5):
                raise ValueError(f"GLB/Blender transform mismatch for {name}")
            placements[name] = bindings["meshes"][node["mesh"]]["primitives"]
        for child in node.get("children",()):
            visit(child,world)

    for root in bindings["scenes"][bindings["active_scene"]]["nodes"]:
        visit(root,np.eye(4))
    if set(placements) != set(authored):
        raise ValueError(f"GLB/Blender placement mismatch: {set(placements)^set(authored)}")
    return placements


def district(bundle, target, tools, *, strict_geometry=False, window_rooms=False):
    layout = read(bundle/"layout.json")
    mapping = read(bundle/"material-map.json")
    if (layout["schema"],layout["version"]) != ("vice.district.authoring",1):
        raise ValueError("Unsupported district authoring layout")
    review = layout.get("window_rooms", {})
    modes = {name for name, entry in mapping.items() if entry.get("surface") == "window_room"}
    if bool(review) != window_rooms or bool(modes) != window_rooms:
        raise ValueError("Fresh glass review export requires both the opt-in .blend and --window-rooms")
    if window_rooms:
        plan = read_plan()
        validate_review(review, mapping, layout["cameras"], plan)
        if modes != {room[key] for room in review.values() for key in ("day_material", "night_material")}:
            raise ValueError("Window-room materials must belong to the reviewed facade only")
        stage_source = (tools / "stage_material.py").read_text(encoding="utf-8")
        if not all(field in stage_source for field in ("window_room", "room_depth_ratio", "room_seed")):
            raise ValueError("Selected VICE checkout does not support the window_room material contract")
    namespace = UUID(layout["id"])
    identity = lambda name: uuid5(namespace,name)
    binding_file = bundle/"static-bindings.json"
    subprocess.run([sys.executable, tools/"package_audit.py",bundle,"--require-triangle-parity",
                    "--report",bundle/"package-audit.json"],check=True)
    with TemporaryDirectory(dir=bundle) as scratch:
        stage = Path(scratch)
        mesh_command = [sys.executable, tools/"stage_meshes.py", bundle, stage, bundle/"material-map.json",
                        "--namespace", str(namespace), "--bindings", stage/"static-bindings.json"]
        if strict_geometry:
            mesh_command.append("--strict-geometry")
        subprocess.run(mesh_command, check=True)
        bindings = read(stage/"static-bindings.json")
        sharing = share_meshes(bindings, stage/"meshes")
        for identifier in sharing["aliases"]:
            (stage / "meshes" / f"{identifier}.vmesh").unlink()
        target.mkdir(parents=True, exist_ok=True)
        (stage/"meshes").rename(target/"meshes")
    binding_file.write_text(json.dumps(bindings,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    subprocess.run([sys.executable, tools/"stage_material.py",bundle,target,bundle/"material-map.json"],check=True)
    resources = {entry["id"] for entry in mapping.values()}
    daytime = {entry["id"]:mapping[entry["daytime_fallback"]]["id"] for entry in mapping.values()
               if entry.get("daytime_fallback")}
    placement = mesh_placements(bindings,layout["meshes"])
    if library := layout.get("library_placements"):
        library_lock = read(HERE / "lobby-library.json")
        for name, item in library.items():
            source = library_lock[f'{item["asset"]}/{item["asset"]}.gltf']
            if name not in placement or any(item[k] != source[k] for k in ("license", "source", "sha256")):
                raise ValueError(f"Invalid library placement provenance: {name}")

    records = []
    steps = {}
    review_entities = {}
    for name, parts in sorted(placement.items()):
        if name in review:
            material = mapping[review[name]["night_material"]]["id"]
            if len(parts) != 1 or len(parts[0]["chunks"]) != 1 or parts[0]["material"] != material:
                raise ValueError(f"Window room must stage as one plane with its own optical material: {name}")
        for part_index, part in enumerate(parts):
            for chunk_index, chunk in enumerate(part["chunks"]):
                resources.add(chunk["id"])
                identifier = str(identity(f"instance/{name}/{part_index}/{chunk_index}"))
                if name in layout.get("escalator_treads", {}):
                    flight, slot = layout["escalator_treads"][name]
                    slots = steps.setdefault(flight, {})
                    if slot in slots:
                        raise ValueError(f"Escalator step must cook to one part: {name}")
                    slots[slot] = identifier
                if name in review:
                    review_entities[name] = {**review[name], "entity_id": identifier}
                records.append({
                    "id": identifier,
                    "pose": layout["meshes"][name], "kind": "mesh",
                    **({"daytime_material":daytime[part["material"]], "night_material":part["material"]}
                       if part["material"] in daytime else {}),
                    "components": (f'resource render_mesh {chunk["id"]} '
                                   f'resource render_material {part["material"]}')
                })
    if window_rooms and set(review_entities) != set(review):
        raise ValueError("Some authored window rooms are missing from the staged mesh placements")
    for name, pose in layout["lights"].items():
        suffix = f'{fields(pose["color"])} {pose["intensity"]:.9g}'
        kind = pose["kind"]
        if kind == "SUN":
            components = f"light directional {suffix} enabled"
        elif kind == "POINT":
            components = f'light point {suffix} {pose["range"]:.9g} enabled'
        elif kind == "SPOT":
            components = (f'light spot {suffix} {pose["range"]:.9g} '
                          f'{pose["spot_half_angle"]:.9g} 0 0 -1 0 enabled')
        else:
            raise ValueError(f"Unsupported VICE light: {name}/{kind}")
        records.append({"id": str(identity("light/"+name)), "pose": pose,
                        "kind": kind, "components": components, "profile": pose.get("profile", "")})
    skies = {look: str(identity("sky/"+look)) for look in LOOKS}
    metadata = read(bundle/"scene.vice.json")
    world = metadata["scene"].get("world") or {}
    reference = world.get("vice",{}).get("daylight_image")
    photo = bundle/metadata["images"][reference]["files"][0]["path"] if reference else None
    for name,identifier in skies.items():
        strength = world.get("vice", {}).get("daylight_strength", 1) if name == "clear" else 1
        sky(target/"environment",name,identifier,photo if name=="clear" else None,strength)
    for name, probe in sorted(layout.get("probes", {}).items()):
        identifier = str(identity("radiance/" + name))
        sky_id = skies[probe["sky"]]
        resources.update((identifier, sky_id))
        env = target / "environment"
        shutil.copyfile(bundle / probe["image"], env / f"{identifier}.hdr")
        (env / f"{identifier}.venv").write_text(
            f'vice-environment 1\nid {identifier}\nimage "environment/{identifier}.hdr"\n'
            "color_space linear\nscope local\nintensity 1\nrotation_degrees 0\n"
            "irradiance_size 32 16\nspecular_size 512 256\nspecular_mips 9\nbrdf_lut_size 96\nsamples 96\n",
            encoding="utf-8",
        )
        records.append({
            "id": str(identity("probe/" + name)), "pose": probe, "kind": "reflection_probe",
            "components": (f'reflection_probe {fields(probe["extents"])} {probe["blend"]:.7g} 0 enabled '
                           f'resource reflection_environment {identifier} resource sky_environment {sky_id}'),
        })
    neutral = {"schema": "vice.district", "version": 1, "id": str(namespace),
               "units": "metres", "basis": "right-handed Y-up, north -Z",
               "resources": sorted(resources), "entities": records, "colliders": layout["colliders"],
               "asset_root": target.name, "sky_profiles": skies,
               "named_materials": {name: item["id"] for name,item in mapping.items()},
               "review_cameras": layout["cameras"],
               "escalators": escalators.compose(layout.get("escalators", {}), steps),
               "geographic_context": layout.get("geographic_context"),
               "source": read(bundle/"scene.vice.json")["source"],
               "mesh_sharing": sharing,
               **({"glass_review": {"version": 1, "rooms": review_entities,
                                    "storefront": "Side A", "cameras": list(review_cameras(plan))}}
                  if window_rooms else {}),
               "triangle_counts": {
                   "unique": sharing["unique_triangles"],
                   "placed": sum(c["triangles"] for parts in placement.values()
                                 for part in parts for c in part["chunks"]),
               }}
    integrity = Counter()
    for mesh in bindings["meshes"]:
        for part in mesh["primitives"]:
            integrity.update(part.get("integrity", {}))
    if integrity:
        neutral["geometry_integrity"] = dict(integrity)
    if library:
        neutral["library_placements"] = {
            name: {**item, "triangles": sum(chunk["triangles"] for part in placement[name]
                                            for chunk in part["chunks"])}
            for name, item in library.items()
        }
    (bundle/"district.json").write_text(json.dumps(neutral,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return neutral


def district_rows(data, region, *, origin=(0,0,0), include_sun=False, look="clear"):
    """Emit game-independent resources and entities into an existing World region."""
    if (data["schema"],data["version"]) != ("vice.district",1):
        raise ValueError("Unsupported district package")
    namespace = UUID(data["id"])
    yield from (f"resource {identifier}" for identifier in data["resources"])
    for item in data["entities"]:
        pose,components = item["pose"],item["components"]
        if item["kind"] == "SUN":
            if not include_sun:
                continue
            override = LOOKS[look][3]
            if override is not None:
                elevation,yaw,color,power = override
                pose = {**pose, "rotation": sun_pose(yaw,elevation)}
                components = f'light directional {fields(color)} {power} {"enabled" if power else "disabled"}'
        if look != "night" and "daytime_material" in item:
            components = components.replace(item["night_material"],item["daytime_material"])
        if item.get("profile") == "after_dark" and look != "night":
            words = components.split()
            words[5] = f"{pose['intensity']*.18:.9g}"
            components = " ".join(words)
        yield entity(item["id"],pose,components,region,origin)
    yield from boxes(data["colliders"],lambda name: uuid5(namespace,name),region,origin)


def hialeah_world(data, assets, selected, look):
    game_namespace = UUID("f01c5c09-5ef3-4e4d-9a6b-b683cda87a5c")
    identity = lambda name: uuid5(game_namespace,name)
    environment = data["sky_profiles"][look]
    camera = data["review_cameras"][selected]
    x,y,z = camera["position"]
    base_pose = {"position":[x,y-1.6,z],"rotation":IDENTITY,"scale":UNIT}
    world = ["vice-world-source 1","region 1 10 0 0 0 0 0 0 full none",
             *weather.rows(data,entity),
             *district_rows(data,1,include_sun=True,look=look),
             entity(PLAYER,base_pose,"character 1.8 .30 70 100 .872664626 .35 .48 0 0 0 0 0 0 0"),
             entity(CAMERA,camera,f'camera perspective {camera["field_of_view"]:.7g} '
                                  f'{camera["near"]:.7g} {camera["far"]:.7g} primary '
                                  f'resource sky_environment {environment}')]
    if look not in ("clear","rain") and environment not in data["resources"]:
        world.insert(2,f"resource {environment}")
    extents = {
        "west": ([-20.52,1.4,-5],[.20,2.80,43]),
        "east": ([20.52,1.4,-5],[.20,2.80,43]),
        "north": ([0,1.40,-28.9],[41.1,2.80,.25]),
        "south": ([0,1.40,20.25],[41.1,2.80,.27]),
        "west at bridge": ([-20.5,5,-11],[.3,1.5,35]),
        "north at bridge": ([0,5,-28.55],[41,1.5,.2]),
    }
    if "East Promenade main public floor" in data["colliders"]:
        # Retain the original perimeter except for the opening from the
        # existing sidewalk and court into the new public footprint.
        extents["east"] = ([20.52,1.40,-16.24],[.20,2.80,20.52])
        extents.update({
            "east beside the avenue": ([20.52,1.40,14.32],[.20,2.80,5.42]),
            "promenade north": ([31.23,1.40,-6.07],[21.43,2.80,.16]),
            "promenade east": ([42.05,1.40,2.76],[.18,2.80,17.65]),
        })
    if "Transit block main footway" in data["colliders"]:
        del extents["promenade east"], extents["east beside the avenue"]
        extents["south"] = ([-4.32,1.40,20.25],[32.46,2.80,.27])
    world.extend(boxes({name: {"position": pos,"rotation": IDENTITY,"scale": scale}
                        for name,(pos,scale) in extents.items()},identity,1))
    folder = assets/"worlds"
    folder.mkdir(exist_ok=True)
    (folder/"brickell.vworld").write_text("\n".join(world)+"\n",encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-source",type=Path)
    parser.add_argument("--blender",type=Path)
    parser.add_argument("--bundle-only",action="store_true",help="Export the neutral district without replacing the standalone assets")
    parser.add_argument("--prepared",action="store_true",help="Compose Hialeah from a previously audited bundle")
    parser.add_argument("--window-rooms", action="store_true",
                        help="Explicitly accept the authored glass-review scene and optional material")
    parser.add_argument("--strict-geometry", action="store_true",
                        help="Apply VICE production geometry admission to the imported meshes")
    parser.add_argument("--look",choices=tuple(look for look in LOOKS if look != "rain"),default="clear")
    parser.add_argument("--bundle",type=Path,required=True,help="Directory for verified GLB interchange and neutral runtime inputs")
    parser.add_argument("--blend",type=Path,default=HERE/"art"/"arcade.blend")
    parser.add_argument("--camera",default="Arrival",help="Name of an authored review camera")
    args = parser.parse_args()
    if args.strict_geometry and args.prepared:
        parser.error("--strict-geometry requires a fresh export")
    bundle = args.bundle.resolve()
    assets = HERE/"assets"
    if assets.exists() and not args.bundle_only:
        parser.error(f"Move or remove the earlier generated assets at {assets} before rebuilding.")
    neutral_assets = bundle/"runtime-assets"
    if args.prepared:
        neutral = read(bundle/"district.json")
        if bool(neutral.get("glass_review")) != args.window_rooms:
            parser.error("Glass review bundles require an explicit --window-rooms opt-in")
    else:
        if args.blender is None or args.engine_source is None:
            parser.error("Provide --blender and --engine-source when exporting a blend.")
        engine = args.engine_source.resolve()
        subprocess.run([args.blender,"-b","--factory-startup",args.blend.resolve(),
                        "--python-exit-code","1","--python",HERE/"art"/"handoff.py","--",
                        "--engine-source",engine,"--output",bundle],check=True)
        neutral = district(bundle, neutral_assets, engine/"tools"/"blender_export",
                           strict_geometry=args.strict_geometry, window_rooms=args.window_rooms)
    if args.bundle_only:
        return
    if args.camera not in neutral["review_cameras"]:
        parser.error(f"Unknown review camera {args.camera!r}; choose from {', '.join(neutral['review_cameras'])}")
    with TemporaryDirectory(prefix=".brickell-stage-",dir=HERE) as folder:
        target = Path(folder)/"assets"
        shutil.copytree(neutral_assets,target)
        weather.install(target,neutral)
        escalators.install(target,neutral)
        hialeah_world(neutral,target,args.camera,args.look)
        shutil.move(target,assets)


if __name__ == "__main__":
    main()
