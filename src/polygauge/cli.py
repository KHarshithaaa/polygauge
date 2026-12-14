"""Command-line interface, presets, and text/JSON/Markdown/HTML formatters for polygauge."""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path
from typing import Sequence

from polygauge import __version__
from polygauge.parsers import SUPPORTED_EXTENSIONS, AssetMetrics, audit_metrics, inspect_asset

ASSET_PRESETS: dict[str, dict[str, object]] = {
    "mobile": {
        "max_tris": 10_000,
        "max_mb": 5.0,
        "max_tex_dim": 1024,
        "require_uv": True,
        "require_normals": True,
        "require_pot_tex": True,
    },
    "web": {
        "max_tris": 25_000,
        "max_mb": 8.0,
        "max_tex_dim": 2048,
        "require_uv": True,
        "require_normals": True,
        "require_pot_tex": True,
    },
    "desktop": {
        "max_tris": 100_000,
        "max_mb": 50.0,
        "max_tex_dim": 4096,
        "require_uv": True,
        "require_normals": True,
        "require_pot_tex": False,
    },
}


def collect_assets(paths: list[str]) -> list[Path]:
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


def format_html(results: list[AssetMetrics]) -> str:
    total_tris = sum(m.triangles for m in results)
    failed = sum(1 for m in results if m.violations)
    passed = len(results) - failed
    max_tex = max((m.max_texture_dim for m in results), default=0)

    rows: list[str] = []
    for m in results:
        status = "fail" if m.violations else "pass"
        tex_str = f"{m.max_texture_dim}px" if m.max_texture_dim else "-"
        viol_html = "".join(f'<div class="viol">{html.escape(v)}</div>' for v in m.violations)
        rows.append(
            "<tr>"
            f"<td><code>{html.escape(Path(m.path).name)}</code>{viol_html}</td>"
            f"<td><code>{html.escape(m.format)}</code></td>"
            f"<td>{m.triangles:,}</td>"
            f"<td>{m.vertices:,}</td>"
            f"<td>{m.file_size_mb:.2f} MB</td>"
            f"<td>{tex_str}</td>"
            f"<td>{'Yes' if m.has_uvs else 'No'}</td>"
            f"<td>{'Yes' if m.has_normals else 'No'}</td>"
            f'<td><span class="badge {status}">{status.upper()}</span></td>'
            "</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>polygauge 3D Performance Report</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ font-family: system-ui, sans-serif; background: #0d1117; color: #e6edf3; margin: 0; padding: 24px; }}
  .wrap {{ max-width: 1120px; margin: 0 auto; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin: 16px 0 20px; }}
  .card {{ background: #161b22; border: 1px solid #30363d; border-radius: 8px; padding: 14px; }}
  .card .label {{ color: #8b949e; font-size: 0.78rem; text-transform: uppercase; }}
  .card .val {{ font-size: 1.5rem; font-weight: 700; margin-top: 4px; }}
  table {{ width: 100%; border-collapse: collapse; background: #161b22; border: 1px solid #30363d; }}
  th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid #21262d; font-size: 0.9rem; }}
  th {{ background: #1c2128; color: #8b949e; }}
  .badge {{ padding: 2px 8px; border-radius: 999px; font-size: 0.75rem; font-weight: 700; }}
  .badge.pass {{ background: #0f3d1e; color: #3fb950; border: 1px solid #238636; }}
  .badge.fail {{ background: #490202; color: #ff7b72; border: 1px solid #f85149; }}
  .viol {{ color: #ff7b72; font-size: 0.8rem; margin-top: 4px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>polygauge 3D Asset Performance Report</h1>
  <p style="color:#8b949e">Version {html.escape(__version__)}</p>
  <div class="cards">
    <div class="card"><div class="label">Assets</div><div class="val">{len(results)}</div></div>
    <div class="card"><div class="label">Total Triangles</div><div class="val">{total_tris:,}</div></div>
    <div class="card"><div class="label">Passed</div><div class="val" style="color:#3fb950">{passed}</div></div>
    <div class="card"><div class="label">Failed</div><div class="val" style="color:#ff7b72">{failed}</div></div>
    <div class="card"><div class="label">Max Texture</div><div class="val">{max_tex}px</div></div>
  </div>
  <table>
    <thead><tr><th>Asset</th><th>Fmt</th><th>Triangles</th><th>Vertices</th><th>Size</th><th>Max Tex</th><th>UV</th><th>Normals</th><th>Status</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
</div>
</body>
</html>
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="polygauge",
        description="Zero-dependency 3D asset inspector and game-ready budget auditor (.glb, .gltf, .obj).",
    )
    parser.add_argument("--version", action="version", version=f"polygauge {__version__}")
    parser.add_argument("paths", nargs="*", help="3D asset file(s) or directory(ies) to inspect.")
    parser.add_argument("--preset", choices=tuple(ASSET_PRESETS.keys()), default=None, help="Target platform preset.")
    parser.add_argument("--max-tris", type=int, default=None, help="Maximum allowed triangle count.")
    parser.add_argument("--max-mb", type=float, default=None, help="Maximum allowed file size in MB.")
    parser.add_argument("--max-tex-dim", type=int, default=None, help="Maximum texture width/height in pixels.")
    parser.add_argument("--require-uv", action="store_true", help="Fail if UV coordinates are missing.")
    parser.add_argument("--require-normals", action="store_true", help="Fail if vertex normals are missing.")
    parser.add_argument("--require-pot-tex", action="store_true", help="Fail if any texture is non-power-of-two.")
    parser.add_argument("--format", choices=("text", "json", "markdown", "html"), default="text")
    parser.add_argument("-o", "--output", help="Write report to file instead of stdout.")
    parser.add_argument("--gui", action="store_true", help="Launch lightweight dark-mode Tkinter GUI.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.gui:
        from polygauge.gui import launch_gui

        return launch_gui(args.paths[0] if args.paths else None)

    if not args.paths:
        print("Error: Provide at least one file or directory (or use --gui).", file=sys.stderr)
        return 2

    assets = collect_assets(args.paths)
    if not assets:
        print("No supported 3D assets (.glb, .gltf, .obj) found.", file=sys.stderr)
        return 2

    p_cfg = ASSET_PRESETS.get(args.preset, {})
    max_tris = args.max_tris if args.max_tris is not None else p_cfg.get("max_tris")
    max_mb = args.max_mb if args.max_mb is not None else p_cfg.get("max_mb")
    max_tex_dim = args.max_tex_dim if args.max_tex_dim is not None else p_cfg.get("max_tex_dim")
    require_uv = args.require_uv or bool(p_cfg.get("require_uv", False))
    require_normals = args.require_normals or bool(p_cfg.get("require_normals", False))
    require_pot_tex = args.require_pot_tex or bool(p_cfg.get("require_pot_tex", False))

    results: list[AssetMetrics] = []
    for asset in assets:
        try:
            m = inspect_asset(asset)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"Error inspecting {asset}: {exc}", file=sys.stderr)
            return 2

        audit_metrics(
            m,
            max_tris=max_tris,  # type: ignore[arg-type]
            max_mb=max_mb,  # type: ignore[arg-type]
            max_tex_dim=max_tex_dim,  # type: ignore[arg-type]
            require_uv=require_uv,
            require_normals=require_normals,
            require_pot_tex=require_pot_tex,
        )
        results.append(m)

    if args.format == "json":
        rendered = json.dumps([m.to_dict() for m in results], indent=2)
    elif args.format == "markdown":
        rendered = format_markdown(results)
    elif args.format == "html":
        rendered = format_html(results)
    else:
        rendered = format_table(results)

    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
        print(f"Wrote {args.format} report to {args.output}")
    else:
        print(rendered)

    return 1 if any(m.violations for m in results) else 0
