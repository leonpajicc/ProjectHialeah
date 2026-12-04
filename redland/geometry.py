"""VICE mesh source helpers for the authored Redland nursery."""
from collections import defaultdict
from math import cos, sin, sqrt, tau


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def mul(a, k):
    return tuple(x * k for x in a)


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


def unit(a):
    return mul(a, 1 / sqrt(sum(x * x for x in a)))


def fields(seq):
    return " ".join(f"{value:.6g}" for value in seq)


class Geometry:
    def __init__(self):
        self.vertices = defaultdict(list)
        self.triangles = defaultdict(list)

    def face(self, surface, points, color=(1, 1, 1), uv=None, normals=None, double=False):
        if uv is None:
            uv = [(0, 0), (0, 1), (1, 1), (1, 0)][:len(points)]
        normal = unit(cross(sub(points[1], points[0]), sub(points[2], points[0])))
        start = len(self.vertices[surface])
        for i, (point, texcoord) in enumerate(zip(points, uv)):
            vertex_normal = normals[i] if normals else normal
            self.vertices[surface].append((*point, *color, *vertex_normal, *texcoord))
        for i in range(1, len(points) - 1):
            self.triangles[surface].append((start, start + i, start + i + 1))
        if double:
            self.face(surface, points[::-1], color, uv[::-1],
                      [mul(n, -1) for n in normals[::-1]] if normals else None)

    def ground(self, surface, x1, z1, x2, z2, y, tile, color=(1, 1, 1)):
        points = [(x1, y, z1), (x1, y, z2), (x2, y, z2), (x2, y, z1)]
        self.face(surface, points, color, [(x / tile, z / tile) for x, _, z in points])

    def box(self, surface, x, y, z, width, height, depth, color=(1, 1, 1), tile=1):
        a, b, c = x - width / 2, y - height / 2, z - depth / 2
        d, e, f = x + width / 2, y + height / 2, z + depth / 2
        for points, axes in (
            ([(a,b,f),(d,b,f),(d,e,f),(a,e,f)], (0,1)),
            ([(d,b,c),(a,b,c),(a,e,c),(d,e,c)], (0,1)),
            ([(d,b,f),(d,b,c),(d,e,c),(d,e,f)], (2,1)),
            ([(a,b,c),(a,b,f),(a,e,f),(a,e,c)], (2,1)),
            ([(a,e,f),(d,e,f),(d,e,c),(a,e,c)], (0,2)),
            ([(a,b,c),(d,b,c),(d,b,f),(a,b,f)], (0,2)),
        ):
            self.face(surface, points, color, [(p[axes[0]]/tile, -p[axes[1]]/tile) for p in points])

    def chamfered_top(self, surface, x, y, z, width, height, depth, bevel, color, tile):
        """Build a slab with a chamfer around its exposed top edge."""
        bottom = y - height / 2
        top = y + height / 2
        corners = ((-1, -1), (-1, 1), (1, 1), (1, -1))

        def ring(elevation, inset):
            return [(x+sx*(width/2-inset), elevation, z+sz*(depth/2-inset)) for sx, sz in corners]

        lower, shoulder, upper = ring(bottom, 0), ring(top-bevel, 0), ring(top, bevel)
        self.face(surface, upper, color, [(vx/tile, -vz/tile) for vx, _, vz in upper])
        for i, axis in enumerate((2, 0, 2, 0)):
            j = (i+1) % 4
            side = [lower[i], lower[j], shoulder[j], shoulder[i]]
            chamfer = [shoulder[i], shoulder[j], upper[j], upper[i]]
            for points in (side, chamfer):
                self.face(surface, points, color, [(p[axis]/tile, -p[1]/tile) for p in points])

    def tube(self, surface, begin, end, bottom, top, color=(1,1,1), sides=10, tile=1, cap=False):
        direction = unit(sub(end, begin))
        side = unit(cross(direction, (0,0,1) if abs(direction[2]) < .9 else (1,0,0)))
        up = cross(direction, side)
        length = sqrt(sum(t*t for t in sub(end, begin)))
        radial = [add(mul(side,cos(tau*i/sides)),mul(up,sin(tau*i/sides))) for i in range(sides)]
        ring_a = [add(begin,mul(n,bottom)) for n in radial]
        ring_b = [add(end,mul(n,top)) for n in radial]
        for i in range(sides):
            j = (i+1) % sides
            u, v = i / sides, (i+1) / sides
            self.face(surface, [ring_a[i],ring_a[j],ring_b[j],ring_b[i]], color,
                      [(u,0),(v,0),(v,length/tile),(u,length/tile)], [radial[i],radial[j],radial[j],radial[i]])
        if cap:
            self.face(surface, ring_b, color, [(p[0]/tile,p[2]/tile) for p in ring_b])

    def stamp(self, source, surface, destination, translation, rotation, scale):
        """Bake a small background instance into a shared mesh."""
        c, s = cos(rotation), sin(rotation)
        dx, dy, dz = translation
        vertices = self.vertices[destination]
        start = len(vertices)
        for x, y, z, r, g, b, nx, ny, nz, u, v in source.vertices[surface]:
            vertices.append(((x*c+z*s)*scale+dx,y*scale+dy,(-x*s+z*c)*scale+dz,
                             r,g,b,nx*c+nz*s,ny,-nx*s+nz*c,u,v))
        self.triangles[destination].extend(tuple(start+i for i in row)
                                          for row in source.triangles[surface])

    def write(self, folder, identity):
        for name, vertices in sorted(self.vertices.items()):
            with (folder / (name+'.vmesh')).open('w') as file:
                file.write(f'vice-mesh-source 2\nname {name}\nid {identity("mesh:"+name)}\n'
                           'virtual_geometry dense\n')
                indexed_vertices = {}
                remap = []
                for vertex in vertices:
                    # Position, tint, normal, and UV must match after source serialization.
                    key = fields(vertex)
                    remap.append(indexed_vertices.setdefault(key, len(indexed_vertices)))
                file.writelines('vertex '+key+'\n' for key in indexed_vertices)
                file.writelines(f'triangle {remap[i]} {remap[j]} {remap[k]}\n'
                                for i,j,k in self.triangles[name])
