"""Opt-in exterior art for the two opposed podiums. No gameplay or site changes."""

import argparse
from dataclasses import dataclass, field
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PLAN_PATH = HERE / "centre-plan.json"
COLLECTION = "BCC | Paired exterior facade review"
PODIUMS = {"SLS Lux podium", "Brickell Heights podium"}
TOWERS = {"SLS Lux", "Brickell Heights east", "Brickell Heights west"}
LIMITS = {"hero": 36_000, "district": 18_000}
LOWER_DETAIL_FLOORS = 12
# Visual bands above each podium, not a storey survey or navigation source. The
# architect documents unequal Heights twins; mapped input gave both one flat top.
BAND_COUNTS = {"SLS Lux": 51, "Brickell Heights east": 43, "Brickell Heights west": 41}
HEIGHT_ADJUST = {"Brickell Heights east": 5.6}
# An original kit in sRGB, deliberately not sampled or traced from an artwork.
PALETTE = {
    "ivory": ((222,224,214), .50, .02),
    "porcelain": ((237,234,218), .43, .02),
    "soffit": ((149,151,145), .69, .03),
    "smoked-blue": ((53,77,92), .46, .17),
    "rail-blue": ((61,90,104), .28, .21),
    "mullion": ((31,44,57), .49, .18),
    "slate": ((48,59,72), .58, .14),
    "shadow": ((31,41,52), .68, .13),
    "silver": ((156,169,178), .42, .39),
    "cyan": ((54,170,199), .47, .09),
    "teal": ((27,134,140), .46, .08),
    "pale-blue": ((143,192,209), .54, .08),
    "marine": ((43,94,140), .48, .11),
    "coral": ((204,88,87), .51, .05),
    "ocher": ((229,171,75), .52, .07),
    "rose": ((174,126,156), .55, .07),
    "cream": ((222,197,166), .56, .05),
}
COOL = {"cyan", "teal", "pale-blue", "marine"}
COOL_SEQUENCE = ("cyan","pale-blue","teal","marine","teal","cyan","pale-blue")
WARM_SEQUENCE = ("coral","ocher","rose","cream")


@dataclass
class Batch:
    part: str
    label: str
    positions: list = field(default_factory=list)
    faces: list = field(default_factory=list)
    materials: list = field(default_factory=list)

    def polygon(self, points, material):
        start = len(self.positions)
        self.positions.extend(points)
        self.faces.append(tuple(range(start, len(self.positions))))
        self.materials.append(material)

    def connect(self, a, b, material):
        for i in range(len(a)):
            k = (i+1) % len(a)
            self.polygon((a[i], a[k], b[k], b[i]), material)

    @property
    def triangles(self):
        return sum(len(face)-2 for face in self.faces)


def pairs(ring):
    return zip(ring, ring[1:]+ring[:1])


def unit(vector):
    magnitude = math.hypot(*vector)
    if magnitude < 1e-7:
        raise ValueError("Degenerate facade edge")
    return vector[0]/magnitude, vector[1]/magnitude


def mix(a, b, t):
    return tuple(x+(y-x)*t for x,y in zip(a,b,strict=True))


def ring_for(part):
    if len(part["rings"]) != 1:
        raise ValueError("Expected an unclipped outer envelope for a paired facade")
    ring = [tuple(p) for p in part["rings"][0]]
    # CCW loops mean the edge's right side faces out of the building.
    area = sum(p[0]*q[1]-p[1]*q[0] for p,q in pairs(ring))
    if abs(area) < 1:
        raise ValueError("Invalid facade outline")
    return ring if area > 0 else ring[::-1]


def rounded(ring, radius, subdivisions):
    result = []
    for i,p in enumerate(ring):
        a, b = ring[i-1], ring[(i+1)%len(ring)]
        left, right = math.dist(p,a), math.dist(p,b)
        # Adjacent rounded corners cannot overrun their segment.
        first = mix(p,a,min(radius/left,.34))
        last = mix(p,b,min(radius/right,.34))
        for j in range(subdivisions+1):
            t = j/subdivisions
            result.append(mix(mix(first,p,t),mix(p,last,t),t))
    return result


def offset_loop(ring, width, z):
    result = []
    for i,p in enumerate(ring):
        a, b = ring[i-1], ring[(i+1)%len(ring)]
        u, v = unit((p[0]-a[0],p[1]-a[1]))
        w, x = unit((b[0]-p[0],b[1]-p[1]))
        n, m = unit((v+x,-u-w))
        # Limit miters on erratic mapped corners and keep all work at the wall.
        step = width/max(.78,n*v-m*u)
        result.append((p[0]+n*step,p[1]+m*step,z))
    return result


def skin(batch, ring, levels):
    for lower, upper in zip(levels,levels[1:]):
        z0, r0, surface = lower
        z1, r1, _ = upper
        batch.connect(offset_loop(ring,r0,z0),offset_loop(ring,r1,z1),surface)


def tower_batch(part, detail):
    high, base = part["roof"] + HEIGHT_ADJUST.get(part["name"],0), part["base"]
    is_lux = part["name"] == "SLS Lux"
    ring = ring_for(part)
    hero_ring = rounded(ring,1.75 if is_lux else 2.2,3) if detail == "hero" else ring
    cap = rounded(ring,1.65 if is_lux else 2.0,2 if detail == "hero" else 1)
    batch = Batch(part["name"], "Continuous rounded balcony fronts")
    skin(batch,ring,((base,0,"smoked-blue"),(high-.44,0,"slate")))
    skin(batch,cap,((high-.57,.01,"soffit"),(high-.32,1.18,"porcelain"),
                    (high-.09,1.18,"porcelain"),(high,.83,"slate")))
    batch.polygon(offset_loop(cap,.83,high),"slate")
    stories = BAND_COUNTS[part["name"]]
    for floor in range(stories):
        z = base + (high-base)*floor/stories + .16
        front = hero_ring if floor < LOWER_DETAIL_FLOORS else ring
        porcelain = "porcelain" if is_lux else "ivory"
        if detail == "hero" and floor < LOWER_DETAIL_FLOORS:
            skin(batch,front,((z,.06,"soffit"),(z+.04,1.37,"soffit"),
                             (z+.14,1.55,porcelain),(z+.31,1.55,porcelain),
                             (z+.33,1.23,"rail-blue"),(z+1.08,1.21,"mullion"),
                             (z+1.13,1.23,"silver")))
        else:
            # Upper/district shells keep the pale rhythm, not rail-post detail.
            skin(batch,front,((z,.08,"soffit"),(z+.11,1.44,porcelain),
                             (z+.30,1.44,"rail-blue"),(z+1.01,1.18,"silver")))
    return batch


def center(ring):
    return tuple(sum(p[i] for p in ring)/len(ring) for i in range(2))


def face_basis(a,b):
    x,y = unit((b[0]-a[0],b[1]-a[1]))
    return y,-x


def dot(a,b):
    return sum(x*y for x,y in zip(a,b,strict=True))


def street_edges(ring, peer):
    c = center(ring)
    inward = unit((peer[0]-c[0],peer[1]-c[1]))
    tangent = -inward[1],inward[0]
    edges = [(a,b) for a,b in pairs(ring) if dot(face_basis(a,b),inward) > .16]
    if not edges:
        raise ValueError("Missing an outer face toward the paired building")
    projected = [dot(p,tangent) for edge in edges for p in edge]
    lo,hi = min(projected),max(projected)
    if hi-lo < 3:
        raise ValueError("No coherent podium panel width")
    # Keep starts/ends continuous across the original rounded corners.
    return [(a,b,(dot(a,tangent)-lo)/(hi-lo),(dot(b,tangent)-lo)/(hi-lo)) for a,b in edges]


def stripe_lanes(is_heights, row, rows):
    """A deliberately original, stepped composition with deleted slate areas."""
    y = (row+.5)/rows
    if is_heights:
        # A blue field leaning across the wall. Remove an angular stripe from
        # its middle, then split a few of the survivors into shorter accents.
        left = .12 + .22*abs(y-.59) + .09*y
        right = .96 - .27*abs(y-.57)
        erased = ((.30+.40*y,.37+.55*y),) if .18 < y < .86 else ()
        spans = [(left,right)]
        if .33 < y < .60:
            spans.append((.04,.15+.055*y))
    else:
        # The opposite podium gets shorter painted runs and more charcoal.
        spans = [(.29+.20*y,.83-.13*y),(.12+.08*y,.29+.02*y)] if .24 < y < .77 else [(.41,.74)]
        erased = ((.57-.15*y,.62-.09*y),) if .32 < y < .68 else ()

    for a,b in erased:
        next_spans = []
        for l,r in spans:
            if b <= l or a >= r:
                next_spans.append((l,r))
            else:
                if a > l:
                    next_spans.append((l,a))
                if b < r:
                    next_spans.append((b,r))
        spans = next_spans
    lead = COOL_SEQUENCE[(row*3 + (1 if is_heights else 4)) % len(COOL_SEQUENCE)]
    warm = WARM_SEQUENCE[(row//2 + (1 if is_heights else 0)) % len(WARM_SEQUENCE)]
    for i,(a,b) in enumerate(spans):
        if b-a < .018:
            continue
        if (row+i*2) % 5 in (1,3) and b-a > .12:
            # Unequal colored stretches fade back to the dominant cool family.
            mid = a + (b-a)*(.32 if (row+i)%2 else .68)
            yield a,mid,warm
            yield mid,b,lead
        else:
            yield a,b,lead if row%7!=3 else warm


def clip_run(a,b,u0,u1,start,end):
    if abs(u0-u1) < 1e-6:
        return None
    lo,hi = max(min(u0,u1),start),min(max(u0,u1),end)
    if hi-lo < 1e-5:
        return None
    ts = sorted(((lo-u0)/(u1-u0),(hi-u0)/(u1-u0)))
    x,y = mix(a,b,ts[0]),mix(a,b,ts[1])
    return (x,y) if math.dist(x,y) > .08 else None


def strip(batch, a,b,z0,z1,depth,material):
    nx,ny = face_basis(a,b)
    def point(p,z):
        return p[0]+nx*depth,p[1]+ny*depth,z
    batch.polygon((point(a,z0),point(b,z0),point(b,z1),point(a,z1)),material)


def podium_batches(part, peer, detail):
    ring = ring_for(part)
    base,roof = part["base"],part["roof"]
    is_heights = part["name"] == "Brickell Heights podium"
    # A new panel finish over the same silhouette, not a real floor/door plan.
    shell = Batch(part["name"],"Charcoal podium and layered silver seams")
    skin(shell,ring,((base,0,"shadow"),(base+3.45,0,"slate"),(roof-.36,0,"slate"),
                     (roof-.22,.20,"silver"),(roof,.20,"silver"),(roof,.03,"slate")))
    shell.polygon(offset_loop(ring,.03,roof),"slate")
    sides = street_edges(ring,peer)
    color = Batch(part["name"],"Independently composed colored slats")
    rows = 46 if detail == "hero" else 20
    low,high = base+3.73,roof-.52
    row_height = (high-low)/rows
    for row in range(rows):
        z0 = low+row*row_height
        # Slight spacing and differing lengths preserve the dark panel field.
        z1 = z0+row_height*(.67,.81,.76,.89,.72)[row%5]
        for start,end,material in stripe_lanes(is_heights,row,rows):
            for a,b,u0,u1 in sides:
                clipped = clip_run(a,b,u0,u1,start,end)
                if clipped:
                    strip(color,*clipped,z0,z1,.05,material)
        if detail == "hero" and row%5==2:
            for a,b,_,_ in sides:
                strip(shell,a,b,z0-.047,z0-.018,.033,"shadow")
    return shell,color


def geometry(plan, detail="hero"):
    if detail not in LIMITS:
        raise ValueError("Unknown facade detail mode")
    selected = {p["name"]:p for p in plan["parts"] if p["name"] in PODIUMS|TOWERS}
    if len(selected) != len(PODIUMS|TOWERS):
        raise ValueError("The mapped paired block is incomplete")
    batches = [tower_batch(selected[name],detail) for name in sorted(TOWERS)]
    for name in sorted(PODIUMS):
        peer = next(other for other in PODIUMS if other != name)
        batches.extend(podium_batches(selected[name],center(ring_for(selected[peer])),detail))
    if not all(batch.triangles for batch in batches) or sum(b.triangles for b in batches)>LIMITS[detail]:
        raise ValueError("Missing facade geometry or over detail budget")
    return batches


def material_rgb(rgb):
    def linear(channel):
        x=channel/255
        return x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4
    return tuple(linear(x) for x in rgb)+(1,)


def apply_paired_facades(plan, detail="hero"):
    """Swap only five existing visual envelopes inside this opt-in Blend review."""
    import bpy
    if bpy.data.collections.get(COLLECTION):
        raise ValueError("Paired facade preview is already applied")
    batch_list = geometry(plan,detail)
    existing = {name:bpy.data.objects.get("BCC | "+name) for name in PODIUMS|TOWERS}
    if any(not obj or obj.type!="MESH" or obj.get("vice_box") for obj in existing.values()):
        raise ValueError("Open an unmodified mapped centre or its separate ribbon/gallery review")
    collection = bpy.data.collections.new(COLLECTION)
    bpy.context.scene.collection.children.link(collection)
    materials = {}
    for batch in batch_list:
        label = "Paired exterior | "+batch.part+" | "+batch.label
        mesh = bpy.data.meshes.new(label)
        mesh.from_pydata(batch.positions,[],batch.faces)
        slots = sorted(set(batch.materials))
        for name in slots:
            if name not in materials:
                rgb,rough,metal=PALETTE[name]
                mat=bpy.data.materials.new("Paired facade / "+name)
                mat.diffuse_color=material_rgb(rgb)
                mat.use_nodes=True
                node=mat.node_tree.nodes.get("Principled BSDF")
                node.inputs["Base Color"].default_value=mat.diffuse_color
                node.inputs["Roughness"].default_value=rough
                node.inputs["Metallic"].default_value=metal
                materials[name]=mat
            mesh.materials.append(materials[name])
        for poly,name in zip(mesh.polygons,batch.materials,strict=True):
            poly.material_index=slots.index(name)
        mesh.update()
        if mesh.validate(verbose=False) or any(face.area<1e-8 for face in mesh.polygons):
            raise ValueError("Invalid authoring geometry: "+label)
        obj=bpy.data.objects.new(label,mesh)
        obj["vice_review_only"]=True
        collection.objects.link(obj)
    for obj in existing.values():
        obj.hide_render=True
        obj.hide_set(True)
    bpy.context.view_layer.update()
    return collection,tuple(sorted(obj.name for obj in existing.values()))


def snapshot(scene):
    return {obj.name:(obj.type, obj.data.name if obj.data else None,
                      tuple(tuple(row) for row in obj.matrix_world),
                      obj.hide_render,obj.hide_get(),bool(obj.get("vice_box")))
            for obj in scene.objects}


def main():
    import bpy
    argv=sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--report",type=Path)
    parser.add_argument("--detail",choices=tuple(LIMITS),default="hero")
    parser.add_argument("--use-rebuilt",action="store_true")
    args=parser.parse_args(argv)
    out=args.output.resolve()
    report=args.report.resolve() if args.report else None
    if out.suffix!=".blend" or out.exists() or report and (report.suffix!=".json" or report.exists()):
        parser.error("Use a new .blend and optional new .json in scratch")
    if not args.use_rebuilt:
        sys.path.insert(0,str(HERE))
        from city_centre import rebuild
        rebuild()
    raw=PLAN_PATH.read_bytes()
    before=snapshot(bpy.context.scene)
    collection,hidden=apply_paired_facades(json.loads(raw),args.detail)
    after=snapshot(bpy.context.scene)
    for name,state in before.items():
        if state!=after.get(name) and (name not in hidden or after.get(name)!=(*state[:3],True,True,state[5])):
            raise ValueError("Unexpected baseline scene edit: "+name)
    if any(after[name][5] for name in hidden) or set(after)-set(before)!={o.name for o in collection.objects}:
        raise ValueError("Facade review altered the wrong scene objects")
    data={"review_only":True,"detail":args.detail,"plan_sha256":sha256(raw).hexdigest(),
          "original_instances_preserved":len(before),"collision_markers_unchanged":sum(state[5] for state in before.values()),
          "hidden_original_visual_meshes":list(hidden),"added_meshes":len(collection.objects),"added_triangles":0}
    for obj in collection.objects:
        obj.data.calc_loop_triangles()
        data["added_triangles"]+=len(obj.data.loop_triangles)
    if data["added_triangles"]>LIMITS[args.detail]:
        raise ValueError("Facade preview exceeded its post-Blender triangle budget")
    out.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
    if report:
        report.parent.mkdir(parents=True,exist_ok=True)
        report.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(data))


if __name__=="__main__":
    main()
