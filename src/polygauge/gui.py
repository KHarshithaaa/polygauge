"""Lightweight dark-mode Tkinter GUI for polygauge (decoupled from CLI)."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from polygauge import __version__
from polygauge.cli import ASSET_PRESETS, collect_assets, format_html, format_markdown, format_table
from polygauge.parsers import AssetMetrics, audit_metrics, inspect_asset


def launch_gui(initial_path: str | None = None) -> int:
    root = tk.Tk()
    root.title(f"polygauge v{__version__} — 3D Asset Budget Auditor")
    root.geometry("960x600")
    root.configure(bg="#0d1117")

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(".", background="#0d1117", foreground="#e6edf3", fieldbackground="#161b22")
    style.configure("TButton", background="#21262d", foreground="#e6edf3", padding=6)

    path_var = tk.StringVar(value=str(Path(initial_path or ".").resolve()))
    preset_var = tk.StringVar(value="web")
    status_var = tk.StringVar(value="Select a 3D asset folder or file (.glb, .gltf, .obj) and click Audit.")
    last_results: list[AssetMetrics] = []

    top = ttk.Frame(root, padding=10)
    top.pack(fill=tk.X)
    ttk.Label(top, text="Path:").pack(side=tk.LEFT)
    ttk.Entry(top, textvariable=path_var, width=52).pack(side=tk.LEFT, padx=6, fill=tk.X, expand=True)

    def browse_folder() -> None:
        chosen = filedialog.askdirectory(initialdir=path_var.get() or ".")
        if chosen:
            path_var.set(chosen)
            run_audit()

    def browse_file() -> None:
        chosen = filedialog.askopenfilename(filetypes=[("3D Assets", "*.glb *.gltf *.obj"), ("All", "*.*")])
        if chosen:
            path_var.set(chosen)
            run_audit()

    ttk.Button(top, text="Folder...", command=browse_folder).pack(side=tk.LEFT, padx=2)
    ttk.Button(top, text="File...", command=browse_file).pack(side=tk.LEFT, padx=2)
    ttk.Label(top, text="Preset:").pack(side=tk.LEFT, padx=(8, 2))
    ttk.Combobox(top, textvariable=preset_var, values=["(none)"] + list(ASSET_PRESETS.keys()), width=10, state="readonly").pack(side=tk.LEFT)

    output = tk.Text(
        root,
        bg="#161b22",
        fg="#e6edf3",
        font=("Consolas", 10),
        wrap=tk.NONE,
        relief=tk.FLAT,
        padx=10,
        pady=10,
    )
    output.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 8))

    def run_audit() -> None:
        last_results.clear()
        assets = collect_assets([path_var.get()])
        if not assets:
            output.delete("1.0", tk.END)
            output.insert("1.0", "No supported 3D assets (.glb, .gltf, .obj) found at the selected path.")
            status_var.set("0 assets found.")
            return

        preset_cfg = ASSET_PRESETS.get(preset_var.get(), {})
        for asset in assets:
            try:
                m = inspect_asset(asset)
                audit_metrics(
                    m,
                    max_tris=preset_cfg.get("max_tris"),  # type: ignore[arg-type]
                    max_mb=preset_cfg.get("max_mb"),  # type: ignore[arg-type]
                    max_tex_dim=preset_cfg.get("max_tex_dim"),  # type: ignore[arg-type]
                    require_uv=bool(preset_cfg.get("require_uv", False)),
                    require_normals=bool(preset_cfg.get("require_normals", False)),
                    require_pot_tex=bool(preset_cfg.get("require_pot_tex", False)),
                )
                last_results.append(m)
            except Exception as exc:
                messagebox.showerror("Inspect error", f"{asset}: {exc}")

        output.delete("1.0", tk.END)
        output.insert("1.0", format_table(last_results))
        failed = sum(1 for r in last_results if r.violations)
        status_var.set(f"Audited {len(last_results)} asset(s) | {len(last_results) - failed} PASS, {failed} FAIL")

    bottom = ttk.Frame(root, padding=10)
    bottom.pack(fill=tk.X)
    ttk.Label(bottom, textvariable=status_var).pack(side=tk.LEFT)

    def copy_md() -> None:
        if not last_results:
            return
        root.clipboard_clear()
        root.clipboard_append(format_markdown(last_results))
        status_var.set("Copied Markdown report to clipboard.")

    def export_html() -> None:
        if not last_results:
            return
        out = filedialog.asksaveasfilename(defaultextension=".html", filetypes=[("HTML Report", "*.html")])
        if out:
            Path(out).write_text(format_html(last_results), encoding="utf-8")
            status_var.set(f"Exported HTML report to {out}")

    ttk.Button(bottom, text="Export HTML...", command=export_html).pack(side=tk.RIGHT, padx=4)
    ttk.Button(bottom, text="Copy Markdown", command=copy_md).pack(side=tk.RIGHT, padx=4)
    ttk.Button(bottom, text="Audit", command=run_audit).pack(side=tk.RIGHT, padx=4)

    root.mainloop()
    return 0
