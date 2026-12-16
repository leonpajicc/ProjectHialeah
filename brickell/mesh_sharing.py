"""Share exact static VICE streams, retaining distinct entities and material bindings."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from uuid import UUID


def payload(folder, identifier):
    if str(UUID(identifier)) != identifier:
        raise ValueError(f"Invalid mesh ID {identifier!r}")
    path = folder / f"{identifier}.vmesh"
    with path.open("rb") as stream:
        expected = ("vice-mesh-source 2", f"name {identifier}", f"id {identifier}")
        if any(stream.readline().rstrip(b"\r\n") != row.encode() for row in expected):
            raise ValueError(f"Unexpected mesh header: {path}")
        # Keep virtual geometry policy, vertex attributes and triangle order verbatim.
        return stream.read()


def share_meshes(bindings, folder):
    groups = {}
    counts = {}
    aliases = {}
    saved = 0
    chunks = [chunk for mesh in bindings["meshes"] for part in mesh["primitives"]
              for chunk in part["chunks"]]
    for chunk in sorted(chunks, key=lambda row: row["id"]):
        identifier = chunk["id"]
        if identifier in counts:
            if chunk["triangles"] != counts[identifier]:
                raise ValueError(f"Inconsistent triangle count for {identifier}")
            continue
        data = payload(folder, identifier)
        counts[identifier] = data.count(b"\ntriangle ")
        if not counts[identifier] or counts[identifier] != chunk["triangles"]:
            raise ValueError(f"Triangle count mismatch for {identifier}")
        canonical = groups.setdefault(hashlib.sha256(data).digest(), identifier)
        if canonical != identifier:
            if payload(folder, canonical) != data:
                raise ValueError(f"Conflicting mesh digest for {identifier}")
            aliases[identifier] = canonical
            saved += (folder / f"{identifier}.vmesh").stat().st_size
    for chunk in chunks:
        if chunk["id"] in aliases:
            chunk["id"] = aliases[chunk["id"]]
    return {"aliases": aliases, "source_bytes_saved": saved,
            "unique_triangles": sum(counts[key] for key in groups.values()),
            "source_meshes": len(counts), "runtime_meshes": len(groups)}


def migrate(source, output):
    """Emit a prepared runtime bundle, with no changes to the source archive."""
    if output.exists() or source.resolve() in output.resolve().parents:
        raise ValueError("Choose a new directory outside the original bundle")
    district = json.loads((source / "district.json").read_text())
    bindings = json.loads((source / "static-bindings.json").read_text())
    if (district["schema"], district["version"], district["asset_root"]) != (
            "vice.district", 1, "runtime-assets") or "mesh_sharing" in district:
        raise ValueError("Expected a pre-sharing VICE district v1 bundle")
    assets = source / "runtime-assets"
    meshes = assets / "meshes"
    report = share_meshes(bindings, meshes)
    aliases = report["aliases"]
    triangles = {c["id"]: c["triangles"] for m in bindings["meshes"]
                 for p in m["primitives"] for c in p["chunks"]}
    if set(meshes.glob("*.vmesh")) != {meshes / f"{key}.vmesh" for key in set(triangles) | set(aliases)}:
        raise ValueError("Unexpected or missing mesh files")
    placed = 0
    for entity in district["entities"]:
        if entity["kind"] == "mesh":
            words = entity["components"].split()
            if words[:2] != ["resource", "render_mesh"] or words[2] not in district["resources"]:
                raise ValueError(f"Invalid mesh binding {entity['id']}")
            words[2] = aliases.get(words[2], words[2])
            placed += triangles[words[2]]
            entity["components"] = " ".join(words)
    if placed != district["triangle_counts"]["placed"] or not triangles.keys() <= set(district["resources"]):
        raise ValueError("District placement or resource mismatch")
    district["triangle_counts"]["unique"] = report["unique_triangles"]
    district["mesh_sharing"] = report
    district["resources"] = sorted(set(district["resources"]) - aliases.keys())
    with TemporaryDirectory(dir=output.parent) as scratch:
        stage = Path(scratch) / "bundle"
        def ignore(folder, names):
            return [f"{key}.vmesh" for key in aliases] if Path(folder) == meshes else []
        shutil.copytree(assets, stage / "runtime-assets", ignore=ignore)
        for filename, data in (("district.json", district), ("static-bindings.json", bindings)):
            (stage / filename).write_text(json.dumps(data, sort_keys=True, indent=2)+"\n", encoding="utf-8")
        stage.rename(output)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=migrate.__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(migrate(args.source, args.output), indent=2))
