"""Regression checks for static mesh sharing and bundle migration."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import UUID

from .mesh_sharing import migrate, share_meshes


class MeshSharing(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "source"
        self.output = Path(temp.name) / "shared"
        self.folder = self.source / "runtime-assets" / "meshes"
        self.folder.mkdir(parents=True)
        self.ids = [str(UUID(int=i)) for i in range(1, 5)]
        parts = []
        entities = []
        for index, identifier in enumerate(self.ids):
            geometry = "streamed" if index == 2 else "dense"
            uv = 1 if index == 3 else 0
            file = self.folder / f"{identifier}.vmesh"
            file.write_text(f"vice-mesh-source 2\nname {identifier}\nid {identifier}\n"
                            f"virtual_geometry {geometry}\nvertex 0 0 0 1 1 1 0 0 1 {uv} 0\n"
                            "vertex 1 0 0 1 1 1 0 0 1 1 0\nvertex 0 1 0 1 1 1 0 0 1 0 1\ntriangle 0 1 2\n")
            parts.append({"material": index, "chunks": [{"id": identifier, "triangles": 1}]})
            entities.append({"id": index, "kind": "mesh", "pose": [index, 0, 0],
                             "components": f"resource render_mesh {identifier} resource render_material {index}"})
        self.bindings = {"meshes": [{"primitives": parts[::-1]}]}
        district = {"schema": "vice.district", "version": 1, "resources": self.ids,
                    "asset_root": "runtime-assets", "entities": entities,
                    "triangle_counts": {"placed": 4, "unique": 4}}
        (self.source / "district.json").write_text(json.dumps(district))
        (self.source / "static-bindings.json").write_text(json.dumps(self.bindings))

    def test_shares_only_exact_streams_across_materials(self):
        report = migrate(self.source, self.output)
        self.assertEqual(report["aliases"], {self.ids[1]: self.ids[0]})
        self.assertEqual(len(list(self.folder.glob("*.vmesh"))), 4)
        self.assertEqual(len(list((self.output / "runtime-assets/meshes").glob("*.vmesh"))), 3)
        result = json.loads((self.output / "district.json").read_text())
        self.assertEqual(result["triangle_counts"], {"placed": 4, "unique": 3})
        self.assertEqual(result["entities"][1], {
            "id": 1, "kind": "mesh", "pose": [1, 0, 0],
            "components": f"resource render_mesh {self.ids[0]} resource render_material 1"})
        self.assertNotIn(self.ids[1], result["resources"])
        with self.assertRaises(ValueError):
            migrate(self.source, self.output)

    def test_rejects_header_mismatch_before_writing(self):
        (self.folder / f"{self.ids[0]}.vmesh").write_text("vice-mesh-source 3\n")
        with self.assertRaisesRegex(ValueError, "header"):
            migrate(self.source, self.output)
        self.assertFalse(self.output.exists())

    def test_rejects_incorrect_triangle_count(self):
        self.bindings["meshes"][0]["primitives"][0]["chunks"][0]["triangles"] = 2
        with self.assertRaisesRegex(ValueError, "Triangle count"):
            share_meshes(self.bindings, self.folder)
