"""Original periodic base-color and tangent-normal tiles shared by Blender and VICE."""
from math import tau

import bpy
import numpy as np


# Linear RGB, roughness, metallic. Alpha and true offline transmission are supplied separately.
PALETTE = {
    "asphalt": (.087,.091,.095,.86,0),
    "stone": (.47,.395,.287,.55,0),
    "granite": (.26,.273,.272,.60,0),
    "terrazzo": (.44,.37,.27,.53,0),
    "honed green": (.06,.127,.097,.38,0),
    "walnut": (.135,.066,.032,.42,0),
    "plaster": (.75,.69,.58,.74,0),
    "fabric": (.77,.74,.67,.78,0),
    "leather": (.33,.135,.061,.50,0),
    "painted ivory": (.83,.80,.70,.40,0),
    "road paint": (.69,.65,.54,.73,0),
    "bronze": (.26,.161,.091,.33,.75),
    "steel": (.43,.48,.50,.31,.75),
    "tower glass": (.071,.151,.197,.15,.49),
    "tower blue": (.115,.215,.258,.23,.36),
    "canopy glass": (.72,.89,.94,.17,0),
    "store glass": (.78,.91,.90,.09,0),
    "balustrade": (.39,.58,.53,.13,0),
    "light strip": (1,.68,.36,.30,0),
    "joint": (.17,.158,.128,.79,0),
    "soil": (.052,.032,.016,.87,0),
    "palm bark": (.27,.235,.173,.8,0),
    "palm leaf": (.068,.202,.042,.52,0),
    "light leaf": (.127,.275,.059,.48,0),
}
TEXTURES = {
    "asphalt": (.30,1.1), "stone": (.12,1.5), "granite": (.24,1.0),
    "terrazzo": (.32,.92), "honed green": (.37,.83), "walnut": (.31,1.0),
    "palm bark": (.26,.44), "fabric": (.09,.42), "leather": (.14,.66)
}
GLASS = {"canopy glass": .12, "store glass": .15, "balustrade": .23}


def to_srgb(value):
    return np.where(value < .0031308, value*12.92, 1.055*value**(1/2.4)-.055)


def image(name, rgb, linear=False):
    h,w,_ = rgb.shape
    item = bpy.data.images.new(name + ".png", width=w, height=h, alpha=False)
    if linear:
        item.colorspace_settings.name = "Non-Color"
    rgba = np.dstack((rgb, np.ones((h,w),dtype=np.float32))).astype("f")
    item.pixels.foreach_set(rgba.ravel())
    item.file_format = "PNG"
    item.pack()
    return item


def make_tile(name, base, contrast):
    n = 512
    random = np.random.default_rng(sum(ord(c) for c in name))
    y,x = np.mgrid[:n,:n]*tau/n
    grain = random.uniform(-1,1,(n,n))
    cloud = (.46*sin_array(3*x+2*y) + .28*sin_array(13*x-9*y)
             + .19*sin_array(29*x+17*y))
    if name in ("walnut","palm bark"):
        height = .46*sin_array(32*x+3*sin_array(2*y)+.55*sin_array(7*x+y))+.22*cloud+.12*grain
    elif name == "honed green":
        height = .69*np.exp(-8*np.abs(sin_array(3*x-2*y+1.9*cloud)))+.18*grain
    elif name == "terrazzo":
        height = cloud*.27 + grain*.23 + np.where(grain > .73, .45, 0)
    elif name == "fabric":
        height = .27*(sin_array(181*x)+sin_array(181*y))+.11*grain
    else:
        height = .66*cloud + .34*grain
    tint = np.clip(np.asarray(base)[None,None,:]*(1+contrast*height[:,:,None]),.0001,.98)
    dy,dx = (np.roll(height,-1,axis)-np.roll(height,1,axis) for axis in (0,1))
    pump = .15 if name in ("asphalt","palm bark","granite") else .07
    normals = np.dstack((-dx*pump,-dy*pump,np.ones_like(dx)))
    normals /= np.linalg.norm(normals,axis=-1,keepdims=True)
    return image(name+" color", to_srgb(tint)), image(name+" normal", normals*.5+.5, True)


sin_array = np.sin


def make_materials():
    output = {}
    for name, (*rgb, roughness, metallic) in PALETTE.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.diffuse_color = (*rgb,1)
        tree = mat.node_tree
        shader = tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (*rgb,1)
        shader.inputs["Roughness"].default_value = roughness
        shader.inputs["Metallic"].default_value = metallic
        mat["vice_surface"] = "blend" if name in GLASS else "opaque"
        if name in GLASS:
            shader.inputs["Transmission Weight"].default_value = 1
            shader.inputs["IOR"].default_value = 1.48
            mat["vice_blend_alpha"] = GLASS[name]
        if name == "light strip":
            shader.inputs["Emission Color"].default_value = (*rgb,1)
            shader.inputs["Emission Strength"].default_value = 2.8
        if name in TEXTURES:
            contrast, uv_meters = TEXTURES[name]
            mat["vice_uv_meters"] = uv_meters
            color, normal = make_tile(name,rgb,contrast)
            for item, channel in ((color,"Base Color"),(normal,"Normal")):
                tex = tree.nodes.new("ShaderNodeTexImage")
                tex.image = item
                if channel == "Base Color":
                    tree.links.new(tex.outputs["Color"],shader.inputs[channel])
                else:
                    normal_node = tree.nodes.new("ShaderNodeNormalMap")
                    normal_node.inputs["Strength"].default_value = .74
                    tree.links.new(tex.outputs["Color"],normal_node.inputs["Color"])
                    tree.links.new(normal_node.outputs["Normal"],shader.inputs[channel])
        output[name] = mat
    return output
