"""Rebuild the compact ODbL handoff from a local OSM API XML extract."""

import json, sys
from math import sin, cos
from pathlib import Path
import xml.etree.ElementTree as ET
from pyproj import Transformer
from shapely import (
    Polygon,
    box,
    orient_polygons,
    constrained_delaunay_triangles,
    union_all,
)
from shapely.affinity import affine_transform

ART = Path(__file__).parent / "art"
URL = "https://api.openstreetmap.org/api/0.6/map?bbox=-80.1975,25.764,-80.190,25.7695"
# Site frame follows the centreline of SW 8th Street.
a = 0.0379
matrix = [cos(a), sin(a), -sin(a), cos(a), 55, 92]
profiles = {
    813418717: ("Rise", 156, 34),
    813418713: ("Reach", 159, 37),
    813418712: ("EAST Miami", 159, 31),
    813418716: ("West office", 66, 34),
    813418714: ("East office", 72, 31),
    1472210259: ("West podium", 34, -1),
    1472210260: ("East podium", 31, -1),
    1472210261: ("North podium", 37, -1),
    813418715: ("Climate Ribbon", 19, 5),
    954745211: ("Solitair", 169, 18),
    954745212: ("Solitair podium", 18, -1),
    954745213: ("Brickell Heights east", 161, 22),
    954745214: ("Brickell Heights west", 161, 22),
    954745215: ("Brickell Heights podium", 22, -1),
    954745216: ("SLS Lux podium", 23, -1),
    954745217: ("SLS Lux", 189, 23),
    995060605: ("830 Brickell", 220, -1),
    300449063: ("South restaurant", 6, -1),
    300462441: ("South retail", 6, -1),
    435378384: ("Frame Art", 13.5, -1),
    436124777: ("West commercial", 35.7, -1),
}


def extract(path):
    root = ET.parse(path)
    project = Transformer.from_crs(4326, 6346, always_xy=True)
    x0, y0 = project.transform(-80.19357, 25.76739)
    nodes = {
        n.get("id"): project.transform(float(n.get("lon")), float(n.get("lat")))
        for n in root.findall("node")
    }
    parts = {}
    for w in root.findall("way"):
        k = int(w.get("id"))
        if k in profiles:
            poly = Polygon(
                [
                    (x - x0, y - y0)
                    for x, y in (nodes[p.get("ref")] for p in w.findall("nd"))
                ]
            )
            parts[k] = (affine_transform(poly, matrix), w.get("version"))
    if profiles.keys() - parts.keys():
        raise ValueError(profiles.keys() - parts.keys())
    out = []
    for k, (name, h, z) in profiles.items():
        poly, version = parts[k]
        rings = [list(poly.exterior.coords)[:-1]]
        if k in (1472210259, 1472210260, 1472210261):
            poly = poly.difference(parts[813418715][0])
        if k == 1472210259:
            # Keep the playable entrance, two galleries and exit court open.
            poly = poly.difference(
                union_all([box(-19, -15, 19, 83), box(18, -15, 81, 9)])
            )
        if k == 954745216:
            poly = poly.difference(parts[995060605][0])
        for piece in getattr(poly, "geoms", [poly]):
            if piece.area < 1:
                continue
            p = orient_polygons(piece)

            def points(r):
                return [[round(x, 3), round(y, 3)] for x, y in list(r.coords)[:-1]]

            out.append(
                dict(
                    way=k,
                    version=version,
                    name=name,
                    roof=h,
                    base=z,
                    outline=[[round(x, 3), round(y, 3)] for x, y in rings[0]],
                    rings=[points(r) for r in (p.exterior, *p.interiors)],
                    roof_faces=[
                        points(t.exterior)
                        for t in constrained_delaunay_triangles(p).geoms
                    ],
                )
            )
    paths = []
    from shapely import LineString

    for way in root.findall("way"):
        tags = {t.get("k"): t.get("v") for t in way.findall("tag")}
        rail = tags.get("railway") == "monorail" and tags.get("name") == "Metromover"
        if not rail and tags.get("highway") not in (
            "primary",
            "secondary",
            "tertiary",
            "residential",
            "trunk",
            "unclassified",
        ):
            continue
        route = LineString(
            [
                (x - x0, y - y0)
                for x, y in (nodes[p.get("ref")] for p in way.findall("nd"))
            ]
        )
        mapped = affine_transform(route, matrix).intersection(box(-151, -139, 236, 214))
        if not rail:
            # Never draw a second road through the collidable street mesh.
            mapped = mapped.difference(box(-32, -24, 79, -8))
        for line in getattr(mapped, "geoms", [mapped]):
            if line.length < 0.15:
                continue
            paths.append(
                dict(
                    way=int(way.get("id")),
                    version=way.get("version"),
                    name=tags.get("name", ""),
                    rail=rail,
                    lanes=int(tags.get("lanes", "2").split(";")[0]),
                    path=[[round(x, 3), round(y, 3)] for x, y in line.coords],
                )
            )
    return dict(
        paths=paths,
        attribution="© OpenStreetMap contributors, ODbL 1.0 https://www.openstreetmap.org/copyright",
        source=URL,
        utm_offset_to_site=matrix,
        parts=out,
    )


if __name__ == "__main__":
    (ART / "centre-plan.json").write_text(
        json.dumps(extract(sys.argv[1]), separators=(",", ":")) + "\n"
    )
