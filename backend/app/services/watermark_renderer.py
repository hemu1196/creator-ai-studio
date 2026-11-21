import os
import re
from pathlib import Path
from typing import Dict, Any, Tuple, Optional
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

SAFE_SVG_TAGS = {"svg", "path", "g", "polygon", "polyline", "rect", "circle", "ellipse", "line", "text", "defs", "style"}
DANGEROUS_PATTERNS = [re.compile(r"<script", re.IGNORECASE), re.compile(r"javascript:", re.IGNORECASE), re.compile(r"onload=", re.IGNORECASE), re.compile(r"onerror=", re.IGNORECASE)]

def sanitize_svg(svg_content: str) -> str:
    """Reject active content and external references, then normalize a strict SVG subset."""
    import xml.etree.ElementTree as ET
    if re.search(r"<!DOCTYPE|<!ENTITY|@import|url\s*\(|javascript:", svg_content, re.I):
        raise ValueError("SVG external resources and entities are forbidden.")
    root = ET.fromstring(svg_content)
    nodes = list(root.iter())
    if len(nodes) > 5000:
        raise ValueError("SVG is too complex.")
    for node in nodes:
        tag = node.tag.split("}")[-1]
        if tag not in SAFE_SVG_TAGS or tag in {"style", "text"}:
            raise ValueError(f"Unsupported SVG element: {tag}")
        for key, value in node.attrib.items():
            name = key.split("}")[-1].lower()
            if name.startswith("on") or name in {"href", "src"} or re.search(r"url\s*\(|javascript:|https?:|file:", value, re.I):
                raise ValueError("Unsafe SVG attribute.")
    return ET.tostring(root, encoding="unicode")

def validate_image(image_path: str) -> Dict[str, Any]:
    """Validate image file, get dimensions, and check alpha channel."""
    p = Path(image_path)
    if not p.exists():
        raise FileNotFoundError(f"Image not found at {image_path}")
    
    ext = p.suffix.lower()
    if ext == ".svg":
        with open(p, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        sanitize_svg(content)
        return {"width": 512, "height": 512, "has_alpha": True, "format": "svg"}
    
    with Image.open(image_path) as img:
        if img.width * img.height > 16_000_000:
            raise ValueError("Logo dimensions exceed the 16 megapixel limit.")
        img.verify()
    with Image.open(image_path) as img:
        has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
        return {
            "width": img.width,
            "height": img.height,
            "has_alpha": has_alpha,
            "format": img.format.lower() if img.format else ext.replace(".", "")
        }

ASSETS_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

def get_font(size: int = 24, text: str = ""):
    """Try to load multilingual system or Noto fonts, fallback to default."""
    has_telugu = any(0x0C00 <= ord(c) <= 0x0C7F for c in text)
    has_devanagari = any(0x0900 <= ord(c) <= 0x097F for c in text)

    font_candidates = []
    if has_telugu:
        font_candidates.extend([
            str(ASSETS_FONTS_DIR / "NotoSansTelugu.ttf"),
            "/System/Library/Fonts/Supplemental/Telugu Sangam MN.ttc",
            "/System/Library/Fonts/KohinoorTelugu.ttc"
        ])
    elif has_devanagari:
        font_candidates.extend([
            str(ASSETS_FONTS_DIR / "NotoSansDevanagari.ttf"),
            "/System/Library/Fonts/Supplemental/DevanagariMT.ttc",
            "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc"
        ])

    font_candidates.extend([
        str(ASSETS_FONTS_DIR / "NotoSansTelugu.ttf"),
        "/System/Library/Fonts/SFCompact.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/Library/Fonts/Arial.ttf"
    ])

    for fp in font_candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()

def hex_to_rgba(hex_code: str, opacity: float = 1.0) -> Tuple[int, int, int, int]:
    """Convert hex color (#RRGGBB or #RGB) to (r, g, b, a) tuple."""
    hex_clean = hex_code.lstrip("#")
    if len(hex_clean) == 3:
        hex_clean = "".join([c * 2 for c in hex_clean])
    elif len(hex_clean) < 6:
        hex_clean = hex_clean.ljust(6, "F")
    
    r = int(hex_clean[0:2], 16)
    g = int(hex_clean[2:4], 16)
    b = int(hex_clean[4:6], 16)
    a = int(max(0.0, min(1.0, opacity)) * 255)
    return (r, g, b, a)

def calculate_watermark_positions(
    position_name: str,
    video_w: int = 1080,
    video_h: int = 1920,
    margin_x: int = 40,
    margin_y: int = 70,
    custom_norm_x: Optional[float] = None,
    custom_norm_y: Optional[float] = None
) -> Tuple[str, str]:
    """
    Returns FFmpeg coordinate expressions (x_expr, y_expr) for 3x3 positions or custom x/y.
    """
    if custom_norm_x is not None and custom_norm_y is not None:
        x = int(custom_norm_x * video_w)
        y = int(custom_norm_y * video_h)
        return str(x), str(y)

    pos = (position_name or "top_center").lower().replace("-", "_")

    # X positioning
    if "left" in pos:
        x_expr = str(margin_x)
    elif "center" in pos and "middle" not in pos and pos != "center":
        x_expr = "(W-w)/2"
    elif pos == "center":
        x_expr = "(W-w)/2"
    elif "right" in pos:
        x_expr = f"W-w-{margin_x}"
    else:
        x_expr = f"W-w-{margin_x}"

    # Y positioning
    if "top" in pos:
        y_expr = str(margin_y)
    elif "middle" in pos or pos == "center":
        y_expr = "(H-h)/2"
    elif "bottom" in pos:
        # Keep clear of bottom controls and TikTok/Shorts UI
        y_expr = f"H-h-{margin_y + 140}"
    else:
        y_expr = str(margin_y)

    return x_expr, y_expr

def create_watermark_asset_image(
    config: Dict[str, Any],
    output_png_path: str,
    video_w: int = 1080,
    video_h: int = 1920
) -> Optional[Tuple[str, str, str]]:
    """
    Generates a high-quality transparent PNG containing the rendered watermark (logo, text, or both)
    with exact scaling, font rendering, background pill, and opacity.
    Returns (png_path, x_expr, y_expr) or None if no watermark.
    """
    from app.services.overlay_layout import watermark_tile, watermark_rect
    tile = watermark_tile(config, video_w, video_h)
    if tile is None:
        return None
    Path(output_png_path).parent.mkdir(parents=True, exist_ok=True)
    tile.save(output_png_path, "PNG")
    x, y, _, _ = watermark_rect(config, tile, video_w, video_h)
    return output_png_path, str(x), str(y)


def rasterize_svg(safe_content, output_path):
    """Rasterize sanitized bytes in a bounded process; honor the installed macOS Cairo library."""
    import sys
    import subprocess
    env = os.environ.copy()
    if sys.platform == "darwin" and Path("/opt/homebrew/lib/libcairo.2.dylib").exists():
        env["DYLD_FALLBACK_LIBRARY_PATH"] = "/opt/homebrew/lib:" + env.get("DYLD_FALLBACK_LIBRARY_PATH", "")
    result = subprocess.run([sys.executable, "-m", "cairosvg", "-f", "png", "--output-width", "1024", "--output-height", "1024", "-o", str(output_path), "-"],
        input=safe_content.encode(), capture_output=True, env=env, timeout=30)
    if result.returncode:
        raise ValueError("SVG rasterization failed. Check the SVG and Cairo installation.")
