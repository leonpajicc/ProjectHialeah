"""Seamless street, masonry and foliage maps with independent roughness and relief."""
import bpy
import numpy as np

from surfaces import image, to_srgb


def rescale_uv(material, size):
    old_size = material.get("vice_uv_meters", 1.0)
    material["vice_uv_meters"] = size
    if old_size != size:
        for mesh in bpy.data.meshes:
            uv = mesh.uv_layers.active
            if uv is None or material.name not in mesh.materials:
                continue
            for face in mesh.polygons:
                if mesh.materials[face.material_index] == material:
                    for loop in face.loop_indices:
                        uv.data[loop].uv *= old_size / size

def tile(material, size, kind, base, contrast, roughness, strength):
    tree = material.node_tree
    shader = tree.nodes.get("Principled BSDF")
    rescale_uv(material, size)
    n = 512
    rng = np.random.default_rng(sum(map(ord, material.name)))
    y, x = np.mgrid[:n, :n] / n

    def noise(cells):
        grid = rng.uniform(-1,1,(cells,cells))
        xx, yy = x*cells, y*cells
        ix, iy = xx.astype(int), yy.astype(int)
        fx, fy = xx-ix, yy-iy
        fx, fy = fx*fx*(3-2*fx), fy*fy*(3-2*fy)
        low = grid[iy, ix]*(1-fx) + grid[iy, (ix+1)%cells]*fx
        high = grid[(iy+1)%cells, ix]*(1-fx) + grid[(iy+1)%cells,(ix+1)%cells]*fx
        return low*(1-fy) + high*fy

    cloud = noise(5)*.58 + noise(11)*.29 + noise(21)*.13
    pits = noise(49)*.30 + noise(111)*.70
    grain = rng.normal(0, .22, (n, n))
    stain = cloud*.43 + pits*.24 + grain*.65
    relief = pits*.33 + grain*.43
    seam = np.zeros((n, n))
    if kind == "brick":
        row = np.floor(y*8).astype(int)
        col = np.floor(x*4 + .5*(row % 2)).astype(int) % 4
        joint_x = np.abs((x*4 + .5*(row % 2)) % 1 - .5)
        joint_y = np.abs((y*8) % 1 - .5)
        seam = np.clip((np.maximum(joint_x, joint_y) + .014*pits - .445)*36, 0, 1)
        stain += rng.uniform(-.44, .40, (8, 4))[row, col]
        relief -= seam*.65
    elif kind == "concrete":
        pores = np.maximum(0, pits + grain - .39)
        stain -= pores*.44
        relief -= pores*.39
    elif kind == "asphalt":
        aggregate = np.clip((pits + grain - .20)*1.6, 0, 1)
        stain += aggregate*.61 - .11
        relief += aggregate*.45
    elif kind == "leaf":
        veins = np.exp(-10*np.abs(np.sin(2*np.pi*(16*x + 5*y + .18*cloud))))
        stain += veins*.39
        relief = veins*.18 + grain*.09

    color = np.asarray(base)[None,None,:] * (1 + contrast*stain[:,:,None])
    if kind == "brick":
        color = color*(1-seam[:,:,None]) + np.array([.245,.211,.168])*seam[:,:,None]
    dx = (np.roll(relief,-1,axis=1) - np.roll(relief,1,axis=1))*.39
    dy = (np.roll(relief,-1,axis=0) - np.roll(relief,1,axis=0))*.39
    normal = np.dstack((-dx,-dy,np.ones_like(dx)))
    normal /= np.linalg.norm(normal,axis=2,keepdims=True)
    rough = np.clip(roughness + .14*stain + .09*seam, .27, .99)
    textures = (
        ("Base Color", to_srgb(np.clip(color,.0001,.98)), False),
        ("Roughness", np.repeat(rough[:,:,None],3,axis=2), True),
        ("Normal", normal*.5+.5, True),
    )
    for channel, pixels, linear in textures:
        socket = shader.inputs[channel]
        for link in list(socket.links):
            tree.links.remove(link)
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.label = channel
        tex.image = image(material.name+" street "+channel,pixels,linear)
        if channel == "Normal":
            node = tree.nodes.new("ShaderNodeNormalMap")
            node.inputs["Strength"].default_value = strength
            tree.links.new(tex.outputs["Color"],node.inputs["Color"])
            tree.links.new(node.outputs["Normal"],socket)
        else:
            tree.links.new(tex.outputs["Color"],socket)


def dress():
    for name, size, kind, base, contrast, roughness, strength in (
        ("asphalt", 1.4, "asphalt", (.046,.044,.041), .95, .91, .73),
        ("stone", 3.8, "concrete", (.35,.322,.263), .50, .79, .80),
        ("granite", 2.3, "concrete", (.26,.259,.244), .66, .87, .82),
        ("promenade red brick", 1.02, "brick", (.202,.075,.042), .79, .89, .78),
        ("promenade warm plaster", 2.1, "concrete", (.46,.385,.291), .50, .86, .68),
        ("plaster", 2.6, "concrete", (.61,.572,.52), .41, .86, .58),
        ("salt limestone edge", 2.1, "concrete", (.46,.43,.359), .57, .81, .68),
        ("transit concrete", 2.3, "concrete", (.32,.318,.288), .63, .88, .88),
        ("transit boardform", 1.7, "concrete", (.26,.252,.225), .79, .92, .88),
        ("transit soil", 1.34, "concrete", (.058,.043,.027), 1.12, .98, 1.15),
        ("transit leaf shade", .23, "leaf", (.043,.115,.023), .72, .70, .36),
        ("transit leaf sun", .29, "leaf", (.09,.204,.041), .67, .66, .36),
        ("transit leaf lime", .35, "leaf", (.147,.253,.061), .71, .68, .40),
    ):
        tile(bpy.data.materials[name],size,kind,base,contrast,roughness,strength)


def skyline_glazing():
    """Give measured envelope walls a storey scale and irregular nighttime occupancy."""
    material = bpy.data.materials["survey curtain wall"]
    rescale_uv(material,12.8)
    rng = np.random.default_rng(875)
    n = 512
    y,x = np.mgrid[:n,:n] / n
    u,v = (x*8)%1,(y*4)%1
    glass = (u>.029)&(u<.972)&(v>.125)&(v<.91)
    offset = rng.uniform(.65,1.24,(4,8))[(y*4).astype(int),(x*8).astype(int)]
    base = np.where(glass[:,:,None],np.array([.077,.126,.147])*offset[:,:,None],
                    np.array([.21,.228,.218]))
    blind = (glass&(v>.75)&(offset>.95))
    base[blind] *= .63
    occupancy = rng.choice([0,.34,.75,1.0],(4,8),p=(.68,.12,.13,.07))
    lit = (glass&(v<.77))*occupancy[(y*4).astype(int),(x*8).astype(int)]
    warm = np.array([.26,.163,.083])
    emission = (lit*(.72 + .26*np.cos(u*np.pi)))[:,:,None]*warm
    tree = material.node_tree
    shader = tree.nodes.get("Principled BSDF")
    for channel, data in (("Base Color",base),("Emission Color",emission)):
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = image("Skyline "+channel,to_srgb(data))
        tree.links.new(node.outputs["Color"],shader.inputs[channel])
    shader.inputs["Emission Strength"].default_value = .48
