"""Build editable, attributed skyline and street context from the survey handoff."""
import json
from math import ceil, floor, hypot, radians

import bpy
from mathutils import Vector

from geometry import Assembly
from reference_arcade import shade


def envelope(building):
    rings = building["rings"]
    boundary = [tuple(point) for ring in rings for point in ring]
    ground, roof = building["base_m"], building["roof_m"]
    key = f"{building['county_id']}.{building['part']}"
    art = Assembly(f"Miami-Dade measured envelope {key}")
    top = [(x, y, roof) for x, y in boundary]
    # The survey handoff triangulates the roof with interior courtyard holes.
    faces = [(a,b,c) if (top[b][0]-top[a][0])*(top[c][1]-top[a][1]) >
             (top[b][1]-top[a][1])*(top[c][0]-top[a][0]) else (c,b,a)
             for a,b,c in building["roof_triangles"]]
    art.add(top, faces, "survey roof")
    wall = "survey curtain wall" if roof-ground > 35 else "survey podium"
    for ring in rings:
        for (x,y),(xx,yy) in zip(ring,ring[1:]+ring[:1],strict=True):
            art.quad([(x,y,ground-.55),(xx,yy,ground-.55),(xx,yy,roof),(x,y,roof)], wall)
    return art


def terrain_patch(data, site):
    step = data["terrain_step_m"]
    nodes = {(x,y): z-.2 for x,y,z in data["terrain_nodes"]}
    terrain = site.batch("Miami-Dade surveyed district context", "Miami-Dade bare-earth elevation mesh")
    for x,y in nodes:
        corners = ((x,y),(x+1,y),(x+1,y+1),(x,y+1))
        # No interpolation over unsupported cells or across the authored site.
        if not all(corner in nodes for corner in corners):
            continue
        if x*step < 37 and (x+1)*step > -35 and y*step < 49 and (y+1)*step > -44:
            continue
        terrain.quad([(i*step,j*step,nodes[i,j]) for i,j in corners], "survey ground")
    return step,nodes


def corridor(art, street, step, nodes):
    # The county describes centerlines. These ribbons are schematic road widths.
    width = {"2":6.4,"3":5.2,"4":3.9,"5":3.2}[street["class"]]

    def road_height(x,y):
        fx, fy = x/step, y/step
        ix, iy = floor(fx), floor(fy)
        tx, ty = fx-ix, fy-iy
        weighted = [(nodes[i,j],wx*wy)
                    for i,wx in ((ix,1-tx),(ix+1,tx))
                    for j,wy in ((iy,1-ty),(iy+1,ty))
                    if (i,j) in nodes]
        total = sum(weight for _,weight in weighted)
        return sum(z*weight for z,weight in weighted)/total+.035 if total > .6 else None

    for (x,y),(xx,yy) in zip(street["path"],street["path"][1:]):
        length = hypot(xx-x,yy-y)
        if length < .08:
            continue
        dx,dy = width*(yy-y)/length,width*(x-xx)/length
        sections = ceil(length/6)
        for section in range(sections):
            a,b = section/sections,(section+1)/sections
            points = [(x+(xx-x)*t+side*dx,y+(yy-y)*t+side*dy)
                      for t,side in ((a,1),(b,1),(b,-1),(a,-1))]
            heights = [road_height(*point) for point in points]
            if all(h is not None for h in heights):
                art.quad([(*point,z) for point,z in zip(points,heights,strict=True)], "survey roadway")

def load_context(path, site, cameras):
    data = json.loads(path.read_text())
    if (data["schema"],data["version"]) != ("vice.context.lidar-massing",1):
        raise ValueError("Unsupported Brickell LiDAR handoff")
    collection = site.collection("Miami-Dade surveyed district context")
    for name,rgb,rough,metal in (
        ("survey curtain wall",(.145,.194,.207),.29,.27),
        ("survey podium",(.41,.408,.377),.66,.02),
        ("survey roof",(.32,.31,.288),.71,0),
        ("survey roadway",(.086,.084,.079),.79,0),
        ("survey ground",(.18,.17,.142),.87,0),
    ):
        site.materials[name] = shade(name,rgb,rough,metal)
    for building in data["buildings"]:
        if building["overlaps_gallery"]:
            continue
        obj = envelope(building).finish(collection,site.materials)
        obj["county_footprint_id"] = building["county_id"]
        obj["lidar_roof_sample_count"] = building["roof_sample_count"]
        obj["survey_method"] = building["method"]
    step,nodes = terrain_patch(data,site)
    roads = Assembly("Miami-Dade road centerlines - context widths")
    for street in data["streets"]:
        corridor(roads,street,step,nodes)
    if roads.faces:
        roads.finish(collection,site.materials)
    collection["wgs84_anchor"] = data["wgs84_anchor"]
    collection["roof_source"] = data["lidar"]
    collection["outline_source"] = data["footprints"]
    for obj in list(bpy.data.collections["Skyline"].objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    name = "Measured district overview"
    lens = bpy.data.cameras.new(name)
    lens.angle, lens.clip_start, lens.clip_end = radians(66), .12, 575
    camera = bpy.data.objects.new(name,lens)
    cameras.objects.link(camera)
    camera.location = (-39,-87,33)
    camera.rotation_euler = (Vector((31,128,36))-camera.location).to_track_quat("-Z","Y").to_euler()
