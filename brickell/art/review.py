"""Render the saved Blender scene at the three authored review cameras."""
import argparse
from pathlib import Path
import sys

import bpy


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.output.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    for name, stem in (("Arrival","arrival"),("Canopy from bridge","bridge"),("Caliza café","cafe")):
        scene.camera = bpy.data.objects[name]
        scene.render.filepath = str((args.output / (stem+".jpg")).resolve())
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
