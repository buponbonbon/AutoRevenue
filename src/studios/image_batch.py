"""Image Processing Studio — Batch E-commerce Image Preparation (Pillow)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any
from PIL import Image, ImageEnhance, ImageOps

SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def process_product_image(
    input_path: Path,
    output_path: Path,
    size: tuple[int, int] = (1024, 1024),
    contrast: float = 1.08,
    sharpness: float = 1.12,
    output_format: str = "JPEG",
    quality: int = 92,
) -> Path:
    """Fix EXIF orientation, resize/pad to target size, enhance, and save."""
    with Image.open(input_path) as img:
        img = ImageOps.exif_transpose(img)
        rgb = img.convert("RGB")
        rgb.thumbnail(size, Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", size, (255, 255, 255))
        offset = ((size[0] - rgb.width) // 2, (size[1] - rgb.height) // 2)
        canvas.paste(rgb, offset)
        canvas = ImageEnhance.Contrast(canvas).enhance(contrast)
        canvas = ImageEnhance.Sharpness(canvas).enhance(sharpness)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(output_path, format=output_format, quality=quality, optimize=True)
    return output_path


def process_directory(
    input_dir: Path,
    output_dir: Path,
    size: tuple[int, int] = (1024, 1024),
    output_format: str = "JPEG",
) -> dict[str, Any]:
    """Batch-process all supported images in input_dir and return a structured report."""
    start = time.perf_counter()
    processed: list[str] = []
    failed: list[dict[str, str]] = []
    ext = ".jpg" if output_format.upper() == "JPEG" else f".{output_format.lower()}"

    for path in sorted(input_dir.iterdir()):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTS:
            continue
        out_path = output_dir / f"{path.stem}_{path.suffix.lstrip('.').lower()}{ext}"
        try:
            process_product_image(path, out_path, size=size, output_format=output_format)
            processed.append(out_path.name)
        except Exception as exc:
            failed.append({"file": path.name, "error": str(exc)})

    return {
        "processed_count": len(processed),
        "failed_count": len(failed),
        "processed": processed,
        "failed": failed,
        "elapsed_sec": round(time.perf_counter() - start, 4),
    }
