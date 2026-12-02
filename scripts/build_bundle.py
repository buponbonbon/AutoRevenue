"""Reproducible build script for AutoRevenue Web Templates v1.0 ZIP bundle."""

from __future__ import annotations

import zipfile
from pathlib import Path

REQUIRED_FILES = {
    "README_SETUP.md",
    "LICENSE.txt",
    "templates/01-coffee-roastery/index.html",
    "templates/02-minimal-portfolio/index.html",
    "templates/03-digital-product-launch/index.html",
}


def build_bundle(repo_root: Path | None = None) -> Path:
    root = repo_root or Path(__file__).resolve().parents[1]
    src_dir = root / "products" / "web_templates_v1"
    out_zip = root / "dist" / "autorevenue-web-templates-v1.zip"
    out_zip.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(src_dir.rglob("*")):
            if file_path.is_file():
                rel = file_path.relative_to(src_dir).as_posix()
                zf.write(file_path, arcname=rel)

    with zipfile.ZipFile(out_zip, "r") as zf:
        names = set(zf.namelist())
        missing = REQUIRED_FILES - names
        if missing:
            raise RuntimeError(f"Bundle missing required files: {sorted(missing)}")

    return out_zip


if __name__ == "__main__":
    bundle = build_bundle()
    print(f"Built and verified: {bundle} ({bundle.stat().st_size} bytes)")
