"""Unit and CLI tests for polygauge (binary .glb, .gltf, and .obj)."""

from __future__ import annotations

import io
import json
import struct
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from polygauge.cli import main
from polygauge.parsers import audit_metrics, inspect_asset, parse_image_dimensions


def make_png_header(width: int, height: int) -> bytes:
    """Create a minimal valid PNG IHDR prefix for dimension parsing tests."""
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_len = struct.pack(">I", 13)
    ihdr_type = b"IHDR"
    ihdr_body = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return sig + ihdr_len + ihdr_type + ihdr_body + b"\x00\x00\x00\x00"


def make_glb(gltf_obj: dict, bin_payload: bytes) -> bytes:
    """Assemble a valid glTF 2.0 binary (.glb) byte stream."""
    json_bytes = json.dumps(gltf_obj).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "
    bin_padded = bin_payload
    while len(bin_padded) % 4 != 0:
        bin_padded += b"\x00"

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_padded)
    header = struct.pack("<4sII", b"glTF", 2, total_len)
    json_chunk = struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes
    bin_chunk = struct.pack("<II", len(bin_padded), 0x004E4942) + bin_padded
    return header + json_chunk + bin_chunk


class TestPolyGauge(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_parse_png_dimensions(self) -> None:
        png = make_png_header(2048, 1024)
        self.assertEqual(parse_image_dimensions(png), (2048, 1024))

    def test_inspect_glb_with_embedded_texture_and_budgets(self) -> None:
        png = make_png_header(3000, 1500)  # intentionally non-power-of-two & > 2048
        gltf = {
            "asset": {"version": "2.0"},
            "nodes": [{"mesh": 0}],
            "materials": [{"name": "Mat0"}],
            "meshes": [
                {
                    "primitives": [
                        {
                            "attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                            "indices": 3,
                            "mode": 4,
                        }
                    ]
                }
            ],
            "accessors": [
                {"count": 24, "min": [-1.0, 0.0, -1.0], "max": [1.0, 2.0, 1.0]},
                {"count": 24},
                {"count": 24},
                {"count": 36},
            ],
            "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(png)}],
            "images": [{"name": "albedo", "mimeType": "image/png", "bufferView": 0}],
        }
        glb_path = self.root / "crate.glb"
        glb_path.write_bytes(make_glb(gltf, png))

        m = inspect_asset(glb_path)
        self.assertEqual(m.format, "glb")
        self.assertEqual(m.vertices, 24)
        self.assertEqual(m.triangles, 12)
        self.assertTrue(m.has_normals)
        self.assertTrue(m.has_uvs)
        self.assertEqual(m.dimensions, [2.0, 2.0, 2.0])
        self.assertEqual(m.max_texture_dim, 3000)

        violations = audit_metrics(m, max_tris=10, max_tex_dim=2048, require_pot_tex=True)
        self.assertEqual(len(violations), 3)

    def test_inspect_obj_quad_triangulation(self) -> None:
        obj_path = self.root / "quad.obj"
        obj_path.write_text(
            "o Plane\n"
            "v 0 0 0\n"
            "v 1 0 0\n"
            "v 1 1 0\n"
            "v 0 1 0\n"
            "vt 0 0\n"
            "vn 0 0 1\n"
            "usemtl Default\n"
            "f 1/1/1 2/1/1 3/1/1 4/1/1\n",
            encoding="utf-8",
        )
        m = inspect_asset(obj_path)
        self.assertEqual(m.vertices, 4)
        self.assertEqual(m.triangles, 2)  # 1 quad = 2 triangles
        self.assertTrue(m.has_uvs)
        self.assertTrue(m.has_normals)
        self.assertEqual(m.materials, 1)

    def test_cli_json_and_exit_codes(self) -> None:
        obj_path = self.root / "tri.obj"
        obj_path.write_text("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")

        buf = io.StringIO()
        with redirect_stdout(buf):
            code_pass = main([str(obj_path), "--max-tris", "10", "--format", "json"])
        self.assertEqual(code_pass, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data[0]["triangles"], 1)

        with redirect_stdout(io.StringIO()):
            code_fail = main([str(obj_path), "--require-uv", "--require-normals"])
        self.assertEqual(code_fail, 1)


if __name__ == "__main__":
    unittest.main()
