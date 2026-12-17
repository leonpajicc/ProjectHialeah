"""Opt-in stepped skyline silhouette, using one existing art-only proxy's bounds."""

import argparse
from dataclasses import dataclass, field
from pathlib import Path
import sys

COLLECTION = "BCC | Outer skyline context review"
SOURCE_ID = 773438
LIMIT = 6500
PALETTE = {
    "powder porcelain": ((.72, .76, .75), .44, .06),
    "warm concrete": ((.34, .37, .37), .67, .02),
    "gulf blue": ((.078, .19, .28), .29, .14),
    "deep gulf blue": ((.041, .093, .15), .32, .15),
    "spine zinc": ((.29, .38, .43), .42, .32),
}

# Artist's normalized layers, exterior geometry only. The left shoulder tucks
# back in three stages so the old shaft no longer reads as one rectangle.
# Heights, half-widths, half-depths, horizontal offset; based on our own art.
CORE = (
    (.00, .455, .458, 0.0),
    (.135, .455, .458, 0.0),
    (.15, .422, .413, 0.0),
    (.70, .422, .413, 0.0),
    (.735, .387, .364, .032),
    (.808, .387, .364, .032),
    (.823, .329, .322, .065),
    (.879, .329, .322, .065),
    (.900, .262, .263, .105),
    (.951, .262, .263, .105),
    (.968, .210, .234, .121),
    (.975, .168, .209, .134),
)
# Bands deliberately break around terrace shoulders. A wider stretch between
# bands reads as a recess, avoiding the identical parallel lines of the old mass.
BAND_GROUPS = (
    (.166, .414, 14, .452, .453, 0.0),
    (.455, .705, 15, .467, .462, 0.0),
    (.747, .805, 4, .413, .408, .032),
    (.835, .873, 3, .359, .365, .065),
    (.912, .945, 2, .287, .291, .105),
)


@dataclass
class Batch:
    label: str
    vertices: list = field(default_factory=list)
    faces: list = field(default_factory=list)
    slots: list = field(default_factory=list)

    def solid(self, rings, walls, bottom, top):
        start = len(self.vertices)
        n = len(rings[0])
        self.vertices.extend(p for ring in rings for p in ring)

        def add(face, slot):
            self.faces.append(tuple(start + i for i in face))
            self.slots.append(slot)

        add(reversed(range(n)), bottom)
        for k, wall in enumerate(walls):
            for i in range(n):
                j = (i + 1) % n
                add((k*n+i, k*n+j, (k+1)*n+j, (k+1)*n+i),
                    wall if isinstance(wall, str) else wall[i])
        add(range((len(rings)-1)*n, len(rings)*n), top)

    @property
    def triangles(self):
        return sum(len(face) - 2 for face in self.faces)


def loop(cx, cy, z, half_w, half_d, cut):
    # Start at the southeast corner and wind counterclockwise.
    # Two intermediate corner points keep the silhouette beveled in perspective.
    hw, hd = half_w, half_d
    h, v = cut*hw, cut*hd
    return [
        (cx+x, cy+y, z) for x, y in (
            (hw-h*.293, -hd+v*.293), (hw, -hd+v),
            (hw, hd-v), (hw-h*.293, hd-v*.293),
            (hw-h, hd), (-hw+h, hd),
            (-hw+h*.293, hd-v*.293), (-hw, hd-v),
            (-hw, -hd+v), (-hw+h*.293, -hd+v*.293),
            (-hw+h, -hd), (hw-h, -hd),
        )
    ]


def build_meshes(lower, upper):
    """Produce closed meshes without touching Blender or external plans."""
    span = tuple(hi-lo for lo, hi in zip(lower, upper, strict=True))
    if not (28 < span[0] < 30 and 24 < span[1] < 26 and 207 < span[2] < 211):
        raise ValueError("Selected context proxy outside expected envelope")

    def place(p):
        x, y, z = p
        return tuple(lo+(a+offset)*d for lo,a,offset,d in
                     zip(lower, (x,y,z), (.5,.5,0), span, strict=True))

    def ring(cx, cy, z, w, d, cut=.23):
        return [place(p) for p in loop(cx, cy, z, w, d, cut)]

    side_glass = ("gulf blue", "deep gulf blue", "gulf blue",
                   "spine zinc", "gulf blue", "gulf blue", "deep gulf blue",
                   "gulf blue", "spine zinc", "gulf blue",
                   "deep gulf blue", "gulf blue")
    core = Batch("Stepped tower and recessed glazing")
    core.solid([ring(x,0,z,w,d) for z,w,d,x in CORE],
               ["warm concrete"]*2+[side_glass]*8+["spine zinc"],
               "warm concrete", "powder porcelain")

    balconies = Batch("Layered balcony fronts")
    for group,(lo,hi,count,w,d,cx) in enumerate(BAND_GROUPS):
        for i in range(count):
            z = lo + (hi-lo)*i/(count-1)
            # Small coordinated variation within the slab rhythm, not random
            # floor detail or geometry repeated on the entire neighborhood.
            pulse = (.0, .0, -.006, -.014, -.006, .0)[(i+group) % 6]
            ww, dd = w+pulse, d+pulse*.75
            balconies.solid(
                [ring(cx,0,z,ww-.018,dd-.022,.29),
                 ring(cx,0,z+.0010,ww,dd,.29),
                 ring(cx,0,z+.0035,ww,dd,.29)],
                ["warm concrete", "powder porcelain"],
                "warm concrete", "powder porcelain",
            )
    # Coarse paired edge ribs stand away from the glass, but do not carry floor
    # detail: two continuous highlights remain legible at district distance.
    ribs = Batch("Two vertical outer mullions")
    for x in (-.218, .272):
        for sign in (-1, 1):
            y = sign*.411
            ribs.solid([ring(x,y,z,.010,.012,.30) for z in (.165,.699)],
                       ["spine zinc"], "deep gulf blue", "spine zinc")
    result = (core, balconies, ribs)
    if sum(b.triangles for b in result) > LIMIT:
        raise ValueError("Skyline context exceeds art review triangle budget")
    return result


def apply_skyline_context():
    """Replace one matched render proxy in this scratch Blender scene only."""
    import bpy
    from mathutils import Vector

    if bpy.data.collections.get(COLLECTION):
        raise ValueError("The skyline context review is already staged")
    scene = bpy.context.scene
    matches = [o for o in scene.objects
               if o.get("county_footprint_id") == SOURCE_ID]
    if len(matches) != 1:
        raise ValueError("Expected one existing skyline context render proxy")
    old, = matches
    if (old.type != "MESH" or not old.name.startswith("Miami-Dade measured envelope ")
            or any(str(k).startswith(("vice_collider", "vice_spawn", "vice_nav"))
                   for k in old.keys())
            or old.get("vice_box") or old.rigid_body or old.hide_render or old.hide_get()):
        raise ValueError("Source is not a visible, static context render proxy")
    corners = [old.matrix_world @ Vector(v) for v in old.bound_box]
    lower = tuple(min(v[k] for v in corners) for k in range(3))
    upper = tuple(max(v[k] for v in corners) for k in range(3))
    batches = build_meshes(lower, upper)

    collection = bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(collection)
    materials = {}
    for name,(rgb,roughness,metallic) in PALETTE.items():
        material = bpy.data.materials.new("Skyline review | " + name)
        material.diffuse_color = (*rgb, 1)
        material.use_nodes = True
        node = material.node_tree.nodes.get("Principled BSDF")
        node.inputs["Base Color"].default_value = (*rgb, 1)
        node.inputs["Roughness"].default_value = roughness
        node.inputs["Metallic"].default_value = metallic
        materials[name] = material
    for batch in batches:
        mesh = bpy.data.meshes.new("Skyline review | " + batch.label)
        mesh.from_pydata(batch.vertices, [], batch.faces)
        mesh.update()
        slots = list(dict.fromkeys(batch.slots))
        for slot in slots:
            mesh.materials.append(materials[slot])
        mapping = {slot:i for i,slot in enumerate(slots)}
        for poly,slot in zip(mesh.polygons,batch.slots,strict=True):
            poly.material_index = mapping[slot]
        obj = bpy.data.objects.new(mesh.name, mesh)
        collection.objects.link(obj)
        obj["vice_exterior_skyline_review"] = True
        obj.modifiers.new("Triangulated visual mesh", "TRIANGULATE")
    old.hide_render = True
    old.hide_set(True)
    return old, collection


def main(argv=None):
    import bpy

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    path = args.output.resolve()
    if path.suffix != ".blend" or path.exists() or not path.parent.is_dir():
        parser.error("--output must be a new .blend in an existing directory")
    old, col = apply_skyline_context()
    bpy.ops.wm.save_as_mainfile(filepath=str(path))
    print(f"Staged {len(col.objects)} exterior meshes over {old.name}")


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
