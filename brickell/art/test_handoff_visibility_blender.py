"""Real Blender/GLB check: render-hidden mesh proxies do not become orphan placements.

Run beside handoff.py using a VICE exporter checkout:
  blender -b --factory-startup --python-exit-code 1 \
    --python brickell/art/test_handoff_visibility_blender.py -- --engine-source /path/to/VICE
"""
import argparse
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import handoff


def cube(name, material=None, *, hidden=False, collider=False):
    bpy.ops.mesh.primitive_cube_add()
    obj = bpy.context.object
    obj.name = name
    obj.hide_render = hidden
    if material is not None:
        obj.data.materials.append(material)
    if collider:
        obj["vice_box"] = True
    return obj


def scene_glb(file):
    with file.open("rb") as stream:
        magic, version, length = struct.unpack("<4sII", stream.read(12))
        assert (magic, version, length) == (b"glTF", 2, file.stat().st_size)
        n, tag = struct.unpack("<I4s", stream.read(8))
        assert tag == b"JSON"
        return json.loads(stream.read(n))


def main():
    original = sys.argv[:]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-source", type=Path, required=True)
    args = parser.parse_args(original[original.index("--")+1:])
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    material = bpy.data.materials.new("Fixture limestone")
    material.use_nodes = True
    cube("Renderable revision", material)
    cube("Retired visual proxy", material, hidden=True)
    cube("Explicit concealed collider", hidden=True, collider=True)
    with TemporaryDirectory() as folder:
        output = Path(folder)/"bundle"
        sys.argv = ["blender", "--", "--engine-source", str(args.engine_source.resolve()),
                    "--output", str(output)]
        try:
            handoff.main()
        finally:
            sys.argv = original
        layout = json.loads((output/"layout.json").read_text())
        names = {node.get("name") for node in scene_glb(output/"scene.glb")["nodes"]
                 if "mesh" in node}
        assert names == set(layout["meshes"]) == {"Renderable revision"}
        assert set(layout["colliders"]) == {"Explicit concealed collider"}
        assert bpy.context.scene.objects["Retired visual proxy"].hide_render
    print("EXPORTED_VISUALS_MATCH_LAYOUT; HIDDEN_COLLIDER_PRESERVED")


if __name__ == "__main__":
    main()
