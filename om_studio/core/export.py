"""Export system: JPG, PNG, PDF, layered PSD, project backup."""
from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path

from ..config import load_settings
from .layouts import get_style
from .psd_writer import spread_layers_for_psd, write_psd
from .render import render_layers

ALL_FORMATS = ("jpg", "png", "pdf", "psd", "backup")


def _cmyk(image, icc_path: str):
    from PIL import ImageCms
    src = ImageCms.createProfile("sRGB")
    dst = ImageCms.getOpenProfile(icc_path)
    return ImageCms.profileToProfile(image, src, dst, outputMode="CMYK")


def render_full_spread(store, spread: dict, ppu: float | None = None) -> dict:
    album = store.album()
    style = get_style(spread.get("style") or store.kv_get("style", "royal_editorial"))
    ids = [int(pl["photo_id"]) for pl in spread.get("slots") or []
           if isinstance(pl, dict) and pl.get("photo_id") is not None]
    photos = store.photos_for_render(ids)
    if ppu is None:
        ppu = float(album["dpi"]) / 100.0
    return render_layers(album, style, spread, photos, ppu=ppu)


def export_album(store, formats: list[str], job=None, options: dict | None = None) -> dict:
    """Export every spread. `job` is an optional Job with .update(pct, msg)."""
    options = options or {}
    settings = load_settings()
    album = store.album()
    dpi = int(album["dpi"])
    formats = [f.lower() for f in formats if f.lower() in ALL_FORMATS]
    if not formats:
        raise ValueError("Choose at least one export format (jpg, png, pdf, psd, backup).")
    spreads = store.spreads()
    if not spreads:
        raise ValueError("No spreads to export. Generate a design first.")
    color_mode = str(options.get("color_mode", "rgb")).lower()
    if color_mode == "cmyk":
        icc = str(settings.get("icc_profile") or "").strip()
        if not icc or not Path(icc).exists():
            raise ValueError("CMYK export needs an ICC profile. Set it in Settings first.")
        if "pdf" in formats:
            raise ValueError("CMYK PDF is not supported. Use RGB for PDF, or CMYK for JPG.")

    def progress(pct, msg):
        if job is not None:
            job.update(pct, msg)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = store.root / "exports" / f"export_{ts}"
    run_dir.mkdir(parents=True, exist_ok=True)
    files: list[dict] = []
    pdf_pages = []
    need_render = any(f in formats for f in ("jpg", "png", "pdf", "psd"))
    total = len(spreads)
    ppu = dpi / 100.0

    if need_render:
        for n, sp in enumerate(spreads):
            progress(int(100 * n / max(1, total)), f"Rendering spread {n + 1} of {total} at {dpi} DPI...")
            rendered = render_full_spread(store, sp, ppu=ppu)
            final = rendered["final"]
            name = f"spread_{n + 1:02d}"
            if "jpg" in formats:
                out = run_dir / "jpg" / f"{name}.jpg"
                out.parent.mkdir(parents=True, exist_ok=True)
                img = final
                extra = {}
                if color_mode == "cmyk":
                    icc_path = str(settings.get("icc_profile"))
                    img = _cmyk(final, icc_path)
                    extra["icc_profile"] = Path(icc_path).read_bytes()
                img.save(out, "JPEG", quality=int(options.get("jpg_quality", 95)), dpi=(dpi, dpi), **extra)
                files.append({"path": str(out.relative_to(store.root)), "kind": "jpg", "size": out.stat().st_size})
            if "png" in formats:
                out = run_dir / "png" / f"{name}.png"
                out.parent.mkdir(parents=True, exist_ok=True)
                final.save(out, "PNG", dpi=(dpi, dpi))
                files.append({"path": str(out.relative_to(store.root)), "kind": "png", "size": out.stat().st_size})
            if "psd" in formats:
                out = run_dir / "psd" / f"{name}.psd"
                W, H = rendered["size"]
                layers = spread_layers_for_psd(rendered)
                write_psd(out, W, H, layers, dpi=dpi)
                files.append({"path": str(out.relative_to(store.root)), "kind": "psd", "size": out.stat().st_size,
                              "layers": len(layers)})
            if "pdf" in formats:
                pdf_pages.append(final.copy())

    if "pdf" in formats and pdf_pages:
        progress(96, "Writing print PDF...")
        out = run_dir / "album.pdf"
        pdf_pages[0].save(
            out, "PDF", save_all=True, append_images=pdf_pages[1:],
            resolution=float(dpi), quality=int(options.get("pdf_quality", 92)),
            title=str(store.kv_get("name", "Om Studio Album")),
        )
        files.append({"path": str(out.relative_to(store.root)), "kind": "pdf", "size": out.stat().st_size,
                      "pages": len(pdf_pages)})

    if "backup" in formats:
        progress(98, "Creating project backup...")
        bz = store.backup_zip()
        dst = run_dir / bz.name
        shutil.copy2(bz, dst)
        files.append({"path": str(dst.relative_to(store.root)), "kind": "backup", "size": dst.stat().st_size})

    manifest = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "album": album, "formats": formats, "color_mode": color_mode,
        "spreads": len(spreads), "files": files,
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    store.history("Export", f"formats={formats} color={color_mode} dir={run_dir.name} files={len(files)}")
    store.touch()
    progress(100, "Export complete.")
    return {"run_dir": str(run_dir.relative_to(store.root)), "files": files, "color_mode": color_mode}


def list_exports(store) -> list[dict]:
    root = store.root / "exports"
    out = []
    if not root.exists():
        return out
    for p in root.rglob("*"):
        if p.is_file() and p.name != "manifest.json":
            out.append({
                "path": str(p.relative_to(root)),
                "kind": p.suffix.lower().lstrip("."),
                "size": p.stat().st_size,
                "mtime": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds"),
            })
    out.sort(key=lambda f: f["mtime"], reverse=True)
    return out
