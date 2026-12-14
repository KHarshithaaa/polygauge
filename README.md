# polygauge

> Zero-dependency 3D asset inspector and game-ready budget auditor for `.glb`, `.gltf`, and `.obj` files.

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Dependencies: None](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](#installation)

Checking polygon counts, missing UVs/normals, file sizes, and embedded texture resolutions across dozens of 3D assets normally requires opening Blender, Unity, Unreal, or installing heavy Node/C++ toolchains.

**polygauge** parses binary `.glb`, `.gltf`, and `.obj` files natively using **pure Python 3.10+ stdlib**—including reading embedded PNG/JPEG texture headers—so you can audit entire asset folders locally or in CI in milliseconds.

## Features

- **Pure-Stdlib Binary `.glb`, `.gltf`, & `.obj` Parsing**: Exact vertex counts, triangle counts (including quad/n-gon fan triangulation and triangle strips/fans), meshes, nodes, materials, animations, and 3D bounding dimensions.
- **Embedded Texture Inspection**: Reads PNG (`IHDR`) and JPEG (`SOF`) dimensions directly from GLB binary chunks or data URIs to catch oversized or non-power-of-two (NPOT) textures.
- **CI-Ready Budget Gates**: Enforce `--max-tris`, `--max-mb`, `--max-tex-dim`, `--require-uv`, `--require-normals`, and `--require-pot-tex` with non-zero exit codes on violation.
- **Output Formats**: Clean aligned table (`text`), `json`, and `markdown`.

## Installation

```bash
pip install .
```

Or run directly:

```bash
PYTHONPATH=src python -m polygauge --help
```

## Usage Examples

### Inspect all 3D assets in a directory
```bash
polygauge ./assets
```

### Enforce game-ready performance budgets (e.g. UEFN / Unity / Godot)
```bash
polygauge ./assets --max-tris 15000 --max-mb 10 --max-tex-dim 2048 --require-uv --require-normals --require-pot-tex
```

### Example Output
```text
polygauge v0.1.0 — inspected 2 3D asset(s)
--------------------------------------------------------------------------------------------
Asset                          Fmt        Tris     Verts     Size  MaxTex  UV Nrm Status
--------------------------------------------------------------------------------------------
crate.glb                      glb          12        24   0.00MB  3000px   Y   Y FAIL
   -> VIOLATION: Texture dimension 3000px exceeds budget 2048px
   -> VIOLATION: Non-power-of-two texture 'albedo' (3000x1500)
quad.obj                       obj           2         4   0.00MB       -   Y   Y PASS
--------------------------------------------------------------------------------------------
Summary: 1 passed, 1 failed
```

## Development & Testing

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## License

MIT License — see [LICENSE](LICENSE).
