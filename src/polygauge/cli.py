"""Command-line interface for polygauge."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from polygauge import __version__
from polygauge.parsers import SUPPORTED_EXTENSIONS, AssetMetrics, audit_metrics, inspect_asset


def _collect_assets(paths: list[str]) -> list[Path]:
    found: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_file():
            if p.suffix.lower() in SUPPORTED_EXTENSIONS:
                found.append(p)
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and child.suffix.lower() in SUPPORTED_EXTENSIONS:
                    found.append(child)
    return found


def format_table(results: list[AssetMetrics]) -> str:
    lines = [
        f"polygauge v{__version__} — inspected {len(results)} 3D asset(s)",
        "-" * 92,
        f"{'Asset':<30} {'Fmt':<5} {'Tris':>9} {'Verts':>9} {'Size':>8} {'MaxTex':>7} {'UV':>3} {'Nrm':>3} {'Status':<6}",
        "-" * 92,
    ]
    for m in results:
        name = Path(m.path).name[:30]
        tex_str = f"{m.max_texture_dim}px" if m.max_texture_dim else "-"
        status = "FAIL" if m.violations else "PASS"
        lines.append(
            f"{name:<30} {m.format:<5} {m.triangles:>9,} {m.vertices:>9,} "
            f"{m.file_size_mb:>6.2f}MB {tex_str:>7} "
            f"{'Y' if m.has_uvs else 'N':>3} {'Y' if m.has_normals else 'N':>3} {status:<6}"
        )
        for v in m.violations:
            lines.append(f"   -> VIOLATION: {v}")
    lines.append("-" * 92)
    failed = sum(1 for m in results if m.violations)
    lines.append(f"Summary: {len(results) - failed} passed, {failed} failed")
    return "\n".join(lines)


def format_markdown(results: list[AssetMetrics]) -> str:
    lines = [
        f"## polygauge 3D Asset Report (v{__version__})",
        "",
        "| Asset | Format | Triangles | Vertices | Size (MB) | Max Texture | UV | Normals | Status |",
        "|---|---|---:|---:|---:|---:|---|---|---|",
    ]
    for m in results:
        tex_str = f"{m.max_texture_dim}px" if m.max_texture_dim else "-"
        status = "FAIL" if m.violations else "PASS"
        lines.append(
            f"| `{Path(m.path).name}` | `{m.format}` | {m.triangles:,} | {m.vertices:,} | "
            f"{m.file_size_mb:.2f} | {tex_str} | {'Yes' if m.has_uvs else 'No'} | "
            f"{'Yes' if m.has_normals else 'No'} | **{status}** |"
        )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="polygauge",
        description="Zero-dependency 3D asset inspector and game-ready budget auditor (.glb, .gltf, .obj).",
    )
    parser.add_argument("--version", action="version", version=f"polygauge {__version__}")
    parser.add_argument("paths", nargs="+", help="3D asset file(s) or directory(ies) to inspect.")
    parser.add_argument("--max-tris", type=int, default=None, help="Maximum allowed triangle count.")
    parser.add_argument("--max-mb", type=float, default=None, help="Maximum allowed file size in MB.")
    parser.add_argument("--max-tex-dim", type=int, default=None, help="Maximum texture width/height in pixels.")
    parser.add_argument("--require-uv", action="store_true", help="Fail if UV coordinates are missing.")
    parser.add_argument("--require-normals", action="store_true", help="Fail if vertex normals are missing.")
    parser.add_argument("--require-pot-tex", action="store_true", help="Fail if any texture is non-power-of-two.")
    parser.add_argument("--format", choices=("text", "json", "markdown"), default="text")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    assets = _collect_assets(args.paths)
    if not assets:
        print("No supported 3D assets (.glb, .gltf, .obj) found.", file=sys.stderr)
        return 2

    results: list[AssetMetrics] = []
    for asset in assets:
        try:
            m = inspect_asset(asset)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Error inspecting {asset}: {exc}", file=sys.stderr)
            return 2

        audit_metrics(
            m,
            max_tris=args.max_tris,
            max_mb=args.max_mb,
            max_tex_dim=args.max_tex_dim,
            require_uv=args.require_uv,
            require_normals=args.require_normals,
            require_pot_tex=args.require_pot_tex,
        )
        results.append(m)

    if args.format == "json":
        print(json.dumps([m.to_dict() for m in results], indent=2))
    elif args.format == "markdown":
        print(format_markdown(results))
    else:
        print(format_table(results))

    return 1 if any(m.violations for m in results) else 0
