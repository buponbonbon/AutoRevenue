"""Image Processing Studio — Batch E-commerce Image Preparation (Pillow)."""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageEnhance


def process_product_image(
    input_path: Path,
    output_path: Path,
    size: tuple[int, int] = (1024, 1024),
    contrast: float = 1.08,
    sharpness: float = 1.12,
) -> Path:
    """Resize, pad/fit to square, and enhance a product image for e-commerce."""
    with Image.open(input_path) as img:
        rgb = img.convert("RGB")
        rgb.thumbnail(size, Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", size, (255, 255, 255))
        offset = ((size[0] - rgb.width) // 2, (size[1] - rgb.height) // 2)
        canvas.paste(rgb, offset)
        canvas = ImageEnhance.Contrast(canvas).enhance(contrast)
        canvas = ImageEnhance.Sharpness(canvas).enhance(sharpness)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(output_path, format="JPEG", quality=92, optimize=True)
    return output_path
