"""Capability Router — Maps opportunity requirements to verified local tools."""

from __future__ import annotations

CAPABILITY_MAP = {
    "image_processing": {"tool": "src/studios/image_batch.py (Pillow/OpenCV)", "status": "available"},
    "svg_design": {"tool": "src/studios/svg_pack.py (Python SVG)", "status": "available"},
    "data_pseudonymization": {"tool": "src/safeseed/core.py (Python stdlib)", "status": "available"},
    "static_web": {"tool": "web/index.html (HTML/CSS/JS)", "status": "available"},
    "background_removal": {"tool": "rembg", "status": "not_installed"},
    "video_editing": {"tool": "ffmpeg", "status": "not_installed"},
}


def route_capability(required_skill: str) -> dict[str, str]:
    """Return the mapped tool and availability status for a skill."""
    key = required_skill.lower().strip()
    return CAPABILITY_MAP.get(key, {"tool": "none", "status": "unsupported"})
