"""Measure Brickell site massing from Miami-Dade polygons and NOAA 2021 LAZ tiles."""

import argparse
from collections import Counter, deque
import json
from pathlib import Path

import laspy
import numpy as np
from pyproj import Transformer
from shapely import constrained_delaunay_triangles, contains_xy, orient_polygons, prepare, transform, union_all
from shapely.geometry import Point, box, mapping, shape

FOOTPRINTS = "https://www.arcgis.com/home/item.html?id=d511e9ebc5aa4f49a23ff5fa2fb99786"
STREETS = "https://gisweb.miamidade.gov/arcgis/rest/services/LandManagement/MD_ZoningLandManagementViewer/MapServer/8"
LIDAR = "https://www.fisheries.noaa.gov/inport/item/76028"
ANCHOR = (-80.19357, 25.76739)
CRS = "EPSG:6346"
RADIUS = 420
TERRAIN_STEP = 12
ARCADE = box(-35, -44, 37, 49)


def read_lidar(paths, x0, y0):
    tiles = []
    for path in paths:
        with laspy.CopcReader.open(path) as source:
            crs = source.header.parse_crs()
            if crs is None or crs.to_epsg(min_confidence=20) not in (6346,):
                # A LAS compound CRS can have no EPSG identifier of its own.
                horizontal = crs.sub_crs_list[0] if crs is not None and crs.is_compound else None
                if horizontal is None or horizontal.to_epsg(min_confidence=20) != 6346:
                    raise ValueError(f"Expected NOAA's NAD83(2011) UTM 17N metres: {path}")
            if source.header.mins[0] > x0 + RADIUS or source.header.maxs[0] < x0 - RADIUS:
                continue
            bounds = laspy.copc.Bounds(np.array([x0-RADIUS-60, y0-RADIUS-60]),
                                       np.array([x0+RADIUS+60, y0+RADIUS+60]))
            points = source.query(bounds=bounds, resolution=.42)
            selected = np.isin(points.classification, (2, 6, 20))
            x = np.asarray(points.x)[selected] - x0
            y = np.asarray(points.y)[selected] - y0
            extent = x*x + y*y <= (RADIUS + 60)**2
            if np.any(extent):
                tiles.append(np.column_stack((x[extent], y[extent],
                                              np.asarray(points.z)[selected][extent],
                                              points.classification[selected][extent])))
    if not tiles:
        raise ValueError("No LiDAR coverage intersects the Brickell extraction")
    return np.concatenate(tiles)


def crop(points, bounds):
    xmin, ymin, xmax, ymax = bounds
    return points[(points[:,0] >= xmin) & (points[:,0] <= xmax) &
                  (points[:,1] >= ymin) & (points[:,1] <= ymax)]


def roof_clusters(points, footprint, ground):
    # The large BCC parcel polygon combines towers, podiums and the retail
    # canopy. Segment measured tall roof returns before making exterior shells.
    cell = 2.5
    coordinates = np.floor(points[:, :2] / cell).astype(int)
    cells = {}
    for (x, y), z in zip(coordinates, points[:, 2], strict=True):
        if z-ground > 52:
            cells.setdefault((int(x), int(y)), []).append(z)
    remaining = {key: float(np.median(values)) for key, values in cells.items() if len(values) >= 2}
    parts = []
    while remaining:
        seed = min(remaining)
        queue = deque([seed])
        level = remaining.pop(seed)
        occupied = [seed]
        levels = [level]
        while queue:
            x,y = queue.popleft()
            for adjacent in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if adjacent in remaining and abs(remaining[adjacent]-level) < 5:
                    levels.append(remaining.pop(adjacent))
                    occupied.append(adjacent)
                    queue.append(adjacent)
        if len(occupied) < 19:
            continue
        shape_cells = union_all([box(x*cell,y*cell,(x+1)*cell,(y+1)*cell) for x,y in occupied])
        shell = shape_cells.buffer(1.7,join_style="mitre").buffer(-1.7,join_style="mitre")
        shell = shell.intersection(footprint)
        polygons = [shell] if shell.geom_type == "Polygon" else getattr(shell,"geoms",[])
        for polygon in polygons:
            if polygon.geom_type == "Polygon" and polygon.area >= 110:
                parts.append((polygon,float(np.median(levels)),len(levels)))
    merged = []
    while parts:
        polygon, height, samples = parts.pop(0)
        group = [(polygon,height,samples)]
        for outline, elevation, count in parts[:]:
            if abs(elevation-height) <= 18 and polygon.distance(outline) <= 6:
                group.append((outline,elevation,count))
                parts.remove((outline,elevation,count))
        # Close small sampling gaps across the same roof while retaining the
        # courtyard hole and limiting the shell to the county's outer footprint.
        solid = union_all([outline.buffer(3.2,join_style="mitre")
                           for outline,_,_ in group]).buffer(-3.2,join_style="mitre")
        solid = solid.intersection(footprint)
        simple = [solid] if solid.geom_type == "Polygon" else getattr(solid,"geoms",[])
        top = max(level for _,level,_ in group)
        support = sum(count for _,_,count in group)
        merged.extend((ring,top,support) for ring in simple
                      if ring.geom_type == "Polygon" and ring.area >= 160)
    return merged


def ground_grid(terrain, datum):
    bins = {}
    nodes = np.rint(terrain[:, :2] / TERRAIN_STEP).astype(int)
    for (x,y), z in zip(nodes,terrain[:, 2],strict=True):
        px, py = x*TERRAIN_STEP, y*TERRAIN_STEP
        if px*px+py*py < RADIUS**2:
            bins.setdefault((int(x),int(y)),[]).append(z)
    return [[x,y,round(float(np.median(values)-datum),2)]
            for (x,y),values in sorted(bins.items()) if len(values) >= 8]


def measured_part(attrs, index, outline, ground, roof, datum, returns, method):
    poly = orient_polygons(outline.simplify(.35, preserve_topology=True))
    coords = mapping(poly)["coordinates"]
    indices = {p: i for i, p in enumerate(p for ring in coords for p in ring[:-1])}
    triangles = [[indices[p] for p in triangle.exterior.coords[:-1]]
                 for triangle in constrained_delaunay_triangles(poly).geoms]
    return {
        "county_id": attrs["OBJECTID"], "part": index, "method": method,
        "footprint_year": attrs.get("YEARUPDATE"),
        "rings": [[[round(x,2),round(y,2)] for x,y in ring[:-1]] for ring in coords],
        "roof_triangles": triangles, "base_m": round(ground-datum,2),
        "roof_m": round(roof-datum,2), "roof_sample_count": returns,
        "overlaps_gallery": ARCADE.intersects(outline),
    }


def measure(path, tiles, street_path=None):
    project = Transformer.from_crs(4326, CRS, always_xy=True)
    x0, y0 = project.transform(*ANCHOR)

    def local(lon, lat):
        x, y = project.transform(lon, lat)
        return np.asarray(x)-x0, np.asarray(y)-y0

    points = read_lidar(tiles, x0, y0)
    roofs = points[np.isin(points[:,3], (6, 20)), :3]
    terrain = points[points[:,3] == 2, :3]
    site_ground = crop(terrain, (-90,-90,90,90))
    if len(site_ground) < 32:
        raise ValueError("LiDAR does not establish the local vertical datum")
    datum = np.median(site_ground[:,2])
    coverage = Point(0, 0).buffer(RADIUS)
    buildings = []
    skipped = Counter()
    for feature in json.loads(path.read_text())["features"]:
        if feature["geometry"] is None:
            continue
        geom = transform(shape(feature["geometry"]), local, interleaved=False)
        polygons = [geom] if geom.geom_type == "Polygon" else geom.geoms
        for index, footprint in enumerate(polygons):
            if not footprint.is_valid or not coverage.covers(footprint) or footprint.area < 65:
                continue
            # Expose the measured footprints that overlap the gallery for alignment
            # review, but do not render their opaque envelopes across the playable art.
            overlap = ARCADE.intersects(footprint)
            interior = footprint.buffer(-.7)
            if interior.is_empty:
                skipped["narrow_outline"] += 1
                continue
            candidates = crop(roofs, interior.bounds)
            prepare(interior)
            inside = candidates[contains_xy(interior, candidates[:,0], candidates[:,1])]
            local_ground = crop(terrain, footprint.buffer(14).bounds)
            if len(local_ground) < 32 or len(inside) < 32:
                skipped["insufficient_classified_returns"] += 1
                continue
            ground = float(np.percentile(local_ground[:,2], 30))
            roof = float(np.percentile(inside[:,2], 80))
            if roof-ground < 5:
                skipped["below_context_height"] += 1
                continue
            attrs = feature["properties"]
            if overlap and footprint.area > 6000 and roof-ground > 35:
                # Keep sub-roof segments only when they clear the authored gallery.
                clusters = roof_clusters(inside, footprint, ground)
                buildings.extend(
                    measured_part(attrs, index*1000+part, outline, ground, height, datum,
                                  cells, "lidar_roof_cells")
                    for part,(outline,height,cells) in enumerate(clusters, 1)
                )
                if not clusters:
                    skipped["unresolved_combined_footprint"] += 1
                continue
            buildings.append(measured_part(attrs,index,footprint,ground,roof,datum,len(inside),
                                           "county_outline_lidar_height"))
    streets = []
    if street_path is not None:
        street_area = coverage.difference(ARCADE.buffer(4))
        for feature in json.loads(street_path.read_text())["features"]:
            if feature["geometry"] is None:
                continue
            attrs = feature["properties"]
            if attrs["CLASS"] not in {"2", "3", "4", "5"}:
                continue
            line = transform(shape(feature["geometry"]), local, interleaved=False)
            paths = street_area.intersection(line)
            paths = [paths] if paths.geom_type == "LineString" else getattr(paths, "geoms", [])
            for path in paths:
                if path.geom_type != "LineString" or path.length < 4:
                    continue
                streets.append({
                    "county_id": attrs["OBJECTID"],
                    "name": " ".join(attrs[key] for key in ("PRE_DIR", "ST_NAME", "ST_TYPE") if attrs[key]),
                    "class": attrs["CLASS"],
                    "path": [[round(x,2),round(y,2)] for x,y in path.simplify(.3).coords],
                })
    return {
        "schema": "vice.context.lidar-massing", "version": 1, "footprints": FOOTPRINTS,
        "street_centerlines": STREETS if street_path else None, "streets": streets,
        "lidar": LIDAR, "lidar_tiles": sorted(path.name for path in tiles),
        "horizontal_crs": CRS, "wgs84_anchor": ANCHOR, "ground_datum_navd88_m": round(float(datum),3),
        "radius_m": RADIUS, "excluded": dict(skipped),
        "terrain_step_m": TERRAIN_STEP, "terrain_nodes": ground_grid(terrain,datum),
        "buildings": sorted(buildings, key=lambda entry: (entry["county_id"], entry["part"])),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("footprints", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("tiles", type=Path, nargs="+")
    parser.add_argument("--streets", type=Path)
    args = parser.parse_args()
    report = measure(args.footprints, args.tiles, args.streets)
    args.output.write_text(json.dumps(report, separators=(",", ":"))+"\n", encoding="utf-8")
    print(f'{len(report["buildings"])} measured building parts; {report["excluded"]}')


if __name__ == "__main__":
    main()
