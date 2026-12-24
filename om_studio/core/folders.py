"""Non-destructive folder helpers: scan source folders, copy originals if asked."""
from __future__ import annotations

import shutil
from pathlib import Path

from .imaging import IMAGE_EXT


def iter_images(folder: str) -> list[str]:
    """Recursively list supported image files in a folder (read-only)."""
    root = Path(folder).expanduser()
    if not root.exists():
        raise ValueError(f"Photo folder does not exist: {root}")
    if not root.is_dir():
        raise ValueError(f"Photo path is not a folder: {root}")
    out = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix.lower() in IMAGE_EXT:
            out.append(str(p))
    return out


def copy_originals(folder: str, project_root: Path) -> dict:
    """Copy source photos into <project>/original_photos when enabled. Never modifies sources."""
    src = Path(folder).expanduser()
    dst = Path(project_root) / "original_photos"
    dst.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}
    copied = 0
    for p in sorted(src.rglob("*")):
        if not (p.is_file() and p.suffix.lower() in IMAGE_EXT):
            continue
        rel = p.relative_to(src)
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.stat().st_size != p.stat().st_size:
            shutil.copy2(p, target)
            copied += 1
        mapping[str(p.resolve())] = str(target.resolve())
    return {"copied": copied, "mapping": mapping}
