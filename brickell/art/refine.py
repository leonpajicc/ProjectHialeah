"""Refine the existing arcade scene without altering its playable footprint."""
import argparse
from math import atan2, tau
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geometry import Assembly


def tile_shader(name, inputs, scan, uv_meters, normal_strength):
    material = bpy.data.materials[name]
    tree = material.node_tree
    shader = tree.nodes.get("Principled BSDF")
    current_scale = material.get("vice_uv_meters", 1.0)
    material["vice_uv_meters"] = uv_meters
    for mesh in bpy.data.meshes:
        uv_layer = mesh.uv_layers.active
        if uv_layer is None:
            continue
        for polygon in mesh.polygons:
            if mesh.materials and mesh.materials[polygon.material_index] == material:
                for index in polygon.loop_indices:
                    uv_layer.data[index].uv *= current_scale/uv_meters
    for channel in ("Base Color","Roughness","Normal"):
        socket = shader.inputs[channel]
        for link in list(socket.links):
            tree.links.remove(link)
    for filename, channel, linear in (
        (f"{scan}-color.jpg","Base Color",False),
        (f"runtime-{scan}-normal.png","Normal",True),
        (f"runtime-{scan}-roughness.png","Roughness",True),
    ):
        path = inputs/filename
        if (inputs/("runtime-"+filename)).exists():
            path = inputs/("runtime-"+filename)
        if not path.exists():
            continue
        image = bpy.data.images.load(str(path),check_existing=True)
        if linear:
            image.colorspace_settings.name = "Non-Color"
        image.pack()
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = image
        if channel == "Normal":
            normal = tree.nodes.new("ShaderNodeNormalMap")
            normal.inputs["Strength"].default_value = normal_strength
            tree.links.new(node.outputs["Color"],normal.inputs["Color"])
            tree.links.new(normal.outputs["Normal"],shader.inputs[channel])
        else:
            tree.links.new(node.outputs["Color"],shader.inputs[channel])


def finish(name, rgb, rough, metallic=0):
    mat = bpy.data.materials[name]
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb,1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = rough
    mat.diffuse_color = (*rgb,1)
    return mat, shader


def surfaces(inputs):
    for name, scan, size, depth in (
        ("granite","plaster",1.0,.12),("plaster","plaster",1.0,.09),
        ("stone","paving",2.5,.11),("terrazzo","paving",2.2,.10),
        ("walnut","walnut",1.2,.28),("palm bark","bark",.56,.44),
    ):
        tile_shader(name,inputs,scan,size,depth)
    mat, shader = finish("fabric",(.77,.76,.71),.83)
    for pin in ("Normal","Base Color"):
        for link in list(shader.inputs[pin].links):
            mat.node_tree.links.remove(link)
    for name,color,rough,alpha in (
        ("canopy glass",(.83,.88,.86),.10,.024),
        ("store glass",(.92,.93,.89),.10,.025),
        ("balustrade",(.78,.84,.79),.14,.036),
    ):
        mat, _ = finish(name,color,rough)
        mat["vice_surface"] = "architectural_glass"
        mat["vice_blend_alpha"] = alpha
    finish("tower glass",(.14,.18,.19),.23,.20)
    finish("tower blue",(.24,.28,.28),.31,.16)
    finish("steel",(.48,.51,.50),.36,.72)
    finish("bronze",(.31,.25,.17),.37,.55)
    finish("joint",(.33,.32,.29),.77)


def broaden_leaflets(mesh):
    neighbors = [set() for _ in mesh.vertices]
    for edge in mesh.edges:
        a,b = edge.vertices
        neighbors[a].add(b)
        neighbors[b].add(a)
    unseen = set(range(len(mesh.vertices)))
    while unseen:
        component = [unseen.pop()]
        for vertex in component:
            connected = neighbors[vertex] & unseen
            unseen.difference_update(connected)
            component.extend(connected)
        if len(component) < 4:
            continue
        points = np.array([mesh.vertices[i].co for i in component])
        centered = points - points.mean(axis=0)
        _, axes = np.linalg.eigh(centered.T @ centered)
        cross = axes[:,1]
        expanded = points + .42*(centered@cross)[:,None]*cross
        for index, coordinate in zip(component,expanded,strict=True):
            mesh.vertices[index].co = coordinate


def palms(inputs):
    instances = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"
                 and obj.data.name == "Pinnate palm"]
    if not instances:
        raise ValueError("The authored arcade must still contain the original palm placements")
    previous = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(inputs/"palm.glb"))
    imported = [obj for obj in bpy.data.objects if obj not in previous and obj.type == "MESH"]
    if not imported:
        raise ValueError("The verified botanical asset contained no mesh objects")
    colors = ((.045,.155,.026),(.070,.220,.034),(.115,.290,.049))
    for index,rgb in enumerate(colors):
        material=bpy.data.materials.new(f"Palm leaflet {index+1}")
        material.use_nodes=True
        finish(material.name,rgb,.48)
    bpy.ops.object.select_all(action="DESELECT")
    for item in imported:
        item.data.transform(Matrix.Scale(.68,4) @ item.matrix_world)
        item.matrix_world = Matrix.Identity(4)
        is_bark = item.name.startswith(("Palm trunk","Trunk leaf scar"))
        if is_bark:
            material = "palm bark"
            uv = item.data.uv_layers.active or item.data.uv_layers.new(name="UVMap")
            for loop in item.data.loops:
                p = item.data.vertices[loop.vertex_index].co
                uv.data[loop.index].uv = (atan2(p.y,p.x)/tau, p.z/.44)
        elif item.name.startswith("Palm leaflets"):
            broaden_leaflets(item.data)
            material = "Palm leaflet "+str(int(item.name.split()[-1])+1)
        else:
            material = "palm leaf"
        item.data.materials.clear()
        item.data.materials.append(bpy.data.materials[material])
        item.select_set(True)
    bpy.context.view_layer.objects.active = imported[0]
    bpy.ops.object.join()
    botanical = bpy.context.object
    data = botanical.data
    data.name = "Innerscene Detailed Palm, Brickell fit"
    for item in instances:
        item.data = data
    bpy.data.objects.remove(botanical,do_unlink=True)


def millwork():
    pieces = Assembly("Café entry reveals, thresholds and soffit tracks")
    for y in (-4.84,-1.75,1.59,10.34):
        pieces.line(((6.235,y,.06),(6.235,y,3.15)),.031,"bronze",6)
        pieces.box((6.27,y,3.12),(.27,.08,.08),"steel")
    for y in (-1.75,1.59):
        # The reveals stay beside the original traversable threshold.
        pieces.box((6.14,y,1.61),(.20,.085,3.17),"walnut")
        pieces.box((6.025,y,.10),(.02,.093,.165),"bronze")
    pieces.box((6.18,-.08,.017),(.32,3.25,.028),"bronze")
    pieces.box((6.15,2.73,3.11),(.22,15.13,.048),"steel")
    for x,y0,y1 in ((-5.38,-6.6,17.9),(5.38,-6.6,17.9)):
        for z in (4.08,8.30):
            pieces.box((x,(y0+y1)/2,z),(.042,y1-y0,.05),"steel")
    pieces.finish(bpy.data.collections["Café"],bpy.data.materials)


def write_hdr(path, rgb):
    h,w,_ = rgb.shape
    exp = np.frexp(rgb.max(axis=2))[1]
    colors = np.empty((h,w,4),dtype=np.uint8)
    colors[:,:,:3] = (rgb*np.exp2(8-exp[:,:,None])).astype(np.uint8)
    colors[:,:,3] = exp+128
    with path.open("wb") as stream:
        stream.write(f"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {h} +X {w}\n".encode())
        for row in colors:
            stream.write(bytes((2,2,w>>8,w&255)))
            for channel in row.T:
                for start in range(0,w,128):
                    part = channel[start:start+128]
                    stream.write(bytes((len(part),)) + part.tobytes())


def daylight(inputs, converted):
    source = bpy.data.images.load(str(inputs/"daylight-sky.hdr"))
    w,h = source.size
    pixels = np.empty(w*h*4,dtype=np.float32)
    source.pixels.foreach_get(pixels)
    rgb = np.maximum(pixels.reshape(h,w,4)[::-1,:,:3].copy(),1e-6)
    y,x = np.mgrid[:h,:w]
    theta = (y+.5)/h*np.pi
    phi = ((x+.5)/w-.5)*tau
    directions = np.stack((np.sin(theta)*np.cos(phi),-np.sin(theta)*np.sin(phi),np.cos(theta)),axis=-1)
    luminance = rgb @ np.array([.2126,.7152,.0722])
    sun_y,sun_x = np.unravel_index(np.argmax(luminance),luminance.shape)
    direction = directions[sun_y,sun_x]
    angle = np.degrees(np.arccos(np.clip(directions@direction,-1,1)))
    ring = (angle > 3) & (angle < 6)
    sky = np.median(rgb[ring],axis=0)
    fade = np.clip((angle-1.4)/1.6,0,1)[...,None]
    rgb = sky*(1-fade)+rgb*fade
    # Set hemisphere midtones to a known scene-linear value. The removed
    # direct disk is represented by a separate directional light.
    scale = .58 / np.median(luminance[(theta<1.30)&(angle>7)])
    rgb = np.minimum(rgb*scale,10).astype(np.float32)
    write_hdr(converted,rgb)
    image = bpy.data.images.load(str(converted))
    image.pack()
    world = bpy.context.scene.world
    world["vice_daylight_image"] = image.name
    nodes = world.node_tree.nodes
    nodes.clear()
    shader = nodes.new("ShaderNodeTexEnvironment")
    shader.image = image
    incoming = nodes.new("ShaderNodeNewGeometry").outputs["Incoming"]
    reverse = nodes.new("ShaderNodeVectorMath")
    reverse.operation = "SCALE"
    reverse.inputs["Scale"].default_value = -1
    bg = nodes.new("ShaderNodeBackground")
    out = nodes.new("ShaderNodeOutputWorld")
    links = world.node_tree.links
    links.new(incoming,reverse.inputs[0])
    links.new(reverse.outputs[0],shader.inputs["Vector"])
    links.new(shader.outputs["Color"],bg.inputs["Color"])
    links.new(bg.outputs["Background"],out.inputs["Surface"])
    sun = bpy.data.objects["Florida sun"]
    sun.rotation_euler = Vector(-direction).to_track_quat("-Z","Y").to_euler()
    sun.data.energy = 3.8
    sun.data.color = (1.0,.97,.91)
    sun["vice_intensity"] = 3.8


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    bpy.context.preferences.filepaths.save_version = 0
    surfaces(args.source_dir)
    palms(args.source_dir)
    millwork()
    daylight(args.source_dir,args.source_dir/"arcade-daylight.hdr")
    scene = bpy.context.scene
    scene.render.resolution_x,scene.render.resolution_y = 1280,720
    scene.cycles.samples = 28
    bpy.ops.outliner.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()),compress=True)


if __name__ == "__main__":
    main()
