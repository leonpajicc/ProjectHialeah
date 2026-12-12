"""Small mesh drafting helpers for metre-scale architectural assemblies."""
from math import cos, pi, sin, tau

import bpy
from mathutils import Vector


class Assembly:
    def __init__(self, name):
        self.name = name
        self.vertices = []
        self.faces = []
        self.surfaces = []

    def add(self, vertices, faces, surface):
        offset = len(self.vertices)
        self.vertices.extend(vertices)
        self.faces.extend(tuple(offset + i for i in face) for face in faces)
        self.surfaces.extend([surface] * len(faces))

    def quad(self, vertices, surface):
        self.add(vertices, [(0, 1, 2, 3)], surface)

    def panel(self, vertices, thickness, surface):
        points = [Vector(point) for point in vertices]
        normal = (points[1]-points[0]).cross(points[2]-points[0]).normalized()
        # Triangle-based faces keep the canopy's slightly warped panels faceted.
        front = [point + normal*thickness/2 for point in points]
        back = [point - normal*thickness/2 for point in points]
        self.add(front+back, [(0,1,2),(0,2,3),(6,5,4),(7,6,4),
                              (0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)], surface)

    def box(self, center, size, surface):
        points = [(x * size[0]/2 + center[0], y * size[1]/2 + center[1],
                   z * size[2]/2 + center[2])
                  for z in (-1, 1) for x, y in ((-1,-1),(1,-1),(1,1),(-1,1))]
        self.add(points, [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),
                          (2,3,7,6),(3,0,4,7)], surface)

    def rings(self, sections, surface, cap=True):
        sides = len(sections[0])
        vertices = [point for ring in sections for point in ring]
        faces = [(k*sides+i, k*sides+(i+1)%sides, (k+1)*sides+(i+1)%sides,
                  (k+1)*sides+i) for k in range(len(sections)-1) for i in range(sides)]
        if cap:
            faces += [tuple(reversed(range(sides))),
                      tuple(range(len(vertices)-sides, len(vertices)))]
        self.add(vertices, faces, surface)

    def round_box(self, center, size, radius, surface, bevel=.015):
        x, y, z = center
        w, d, h = size
        sections = []
        for shift, height in ((bevel,-h/2),(0,-h/2+bevel),(0,h/2-bevel),(bevel,h/2)):
            ring = []
            for corner, (sx, sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                for step in range(4):
                    angle = (corner + step/3)*pi/2
                    ring.append((x+sx*(w/2-radius)+(radius-shift)*cos(angle),
                                 y+sy*(d/2-radius)+(radius-shift)*sin(angle), z+height))
            sections.append(ring)
        self.rings(sections, surface)

    def cylinder(self, center, radius, height, surface, sides=16, top=None):
        x, y, z = center
        self.rings([[(x+r*cos(i*tau/sides), y+r*sin(i*tau/sides), z+dz)
                     for i in range(sides)] for r,dz in
                    ((radius,-height/2),(radius if top is None else top,height/2))], surface)

    def line(self, points, radius, surface, sides=6, *, frame_axis=None):
        points = [Vector(p) for p in points]
        fixed_guide = Vector(frame_axis) if frame_axis is not None else None
        sections = []
        for i, point in enumerate(points):
            axis = (points[min(i+1, len(points)-1)]-points[max(0,i-1)]).normalized()
            if fixed_guide is None:
                guide = Vector((0,0,1)) if abs(axis.z) < .9 else Vector((0,1,0))
            else:
                guide = fixed_guide
            u = axis.cross(guide).normalized()
            v = axis.cross(u)
            sections.append([point + radius*(u*cos(j*tau/sides) + v*sin(j*tau/sides))
                             for j in range(sides)])
        self.rings(sections, surface)

    def finish(self, collection, materials):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.update()
        slots = list(dict.fromkeys(self.surfaces))
        for name in slots:
            mesh.materials.append(materials[name])
        mapping = {name: i for i, name in enumerate(slots)}
        uv = mesh.uv_layers.new(name="UVMap")
        for polygon, surface in zip(mesh.polygons, self.surfaces, strict=True):
            polygon.material_index = mapping[surface]
            axis = max(range(3), key=lambda i: abs(polygon.normal[i]))
            u, v = ((1,2),(0,2),(0,1))[axis]
            uv_scale = materials[surface].get("vice_uv_meters", 1.0)
            for loop in polygon.loop_indices:
                point = mesh.vertices[mesh.loops[loop].vertex_index].co
                uv.data[loop].uv = (point[u]/uv_scale, point[v]/uv_scale)
        item = bpy.data.objects.new(self.name, mesh)
        collection.objects.link(item)
        item.modifiers.new("Triangulated interchange", "TRIANGULATE")
        return item
