import os
import re
from pathlib import Path
from typing import Dict, Any, Tuple, Optional
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

SAFE_SVG_TAGS = {"svg", "path", "g", "polygon", "polyline", "rect", "circle", "ellipse", "line", "text", "defs", "style"}
DANGEROUS_PATTERNS = [re.compile(r"<script", re.IGNORECASE), re.compile(r"javascript:", re.IGNORECASE), re.compile(r"onload=", re.IGNORECASE), re.compile(r"onerror=", re.IGNORECASE)]

def sanitize_svg(svg_content: str) -> str:
    """Sanitize SVG content by stripping dangerous tags and scripts."""
    for pattern in DANGEROUS_PATTERNS:
        if pattern.search(svg_content):
            raise ValueError("SVG contains unsafe elements or script tags.")
    return svg_content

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

    pos = (position_name or "top_right").lower().replace("-", "_")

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
    wm_type = config.get("type", "none").lower()
    if wm_type == "none":
        return None

    text = config.get("text", "").strip()
    logo_path = config.get("logo_path")
    scale = float(config.get("scale", 0.18))  # fraction of video width
    opacity = float(config.get("opacity", 0.85))
    color_hex = config.get("color", "#FFFFFF")
    position = config.get("position", "top_right")
    custom_norm_x = config.get("pos_x")
    custom_norm_y = config.get("pos_y")

    # Target maximum width for logo
    target_logo_w = max(60, int(video_w * scale))

    logo_img = None
    if wm_type in ("logo", "both") and logo_path and os.path.exists(logo_path):
        try:
            raw_logo = Image.open(logo_path).convert("RGBA")
            ratio = target_logo_w / float(raw_logo.width)
            target_logo_h = max(20, int(raw_logo.height * ratio))
            logo_img = raw_logo.resize((target_logo_w, target_logo_h), Image.Resampling.LANCZOS)
        except Exception as e:
            print(f"Warning: Failed to load logo {logo_path}: {e}")

    # Text setup
    font_size = max(18, int(target_logo_w * 0.22 if logo_img else video_w * 0.035))
    font = get_font(font_size, text)
    text_color = hex_to_rgba(color_hex, opacity)

    if wm_type == "logo" and logo_img:
        # Logo only
        final_img = Image.new("RGBA", (logo_img.width + 20, logo_img.height + 20), (0, 0, 0, 0))
        # Apply opacity to logo
        r, g, b, a = logo_img.split()
        a = a.point(lambda p: int(p * opacity))
        logo_img.putalpha(a)
        final_img.paste(logo_img, (10, 10), logo_img)

    elif wm_type == "text" and text:
        # Text only - with soft dark pill background for readability
        dummy_img = Image.new("RGBA", (10, 10))
        d_dummy = ImageDraw.Draw(dummy_img)
        bbox = d_dummy.textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

        pad_x = 24
        pad_y = 14
        canvas_w = text_w + pad_x * 2
        canvas_h = text_h + pad_y * 2

        final_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(final_img)
        
        # Subtle dark pill background
        pill_alpha = int(opacity * 130)
        d.rounded_rectangle([0, 0, canvas_w - 1, canvas_h - 1], radius=canvas_h // 2, fill=(15, 15, 20, pill_alpha))
        d.text((pad_x, pad_y - 2), text, font=font, fill=text_color)

    elif wm_type == "both":
        # Both logo and text
        dummy_img = Image.new("RGBA", (10, 10))
        d_dummy = ImageDraw.Draw(dummy_img)
        bbox = d_dummy.textbbox((0, 0), text or "CREATOR", font=font)
        text_w = bbox[2] - bbox[0] if text else 0
        text_h = bbox[3] - bbox[1] if text else 0

        logo_w = logo_img.width if logo_img else 0
        logo_h = logo_img.height if logo_img else 0

        pad_x = 20
        pad_y = 12
        spacing = 16 if (logo_w and text_w) else 0

        content_w = logo_w + spacing + text_w
        content_h = max(logo_h, text_h)

        canvas_w = content_w + pad_x * 2
        canvas_h = content_h + pad_y * 2

        final_img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(final_img)

        # Subtle translucent pill
        pill_alpha = int(opacity * 140)
        d.rounded_rectangle([0, 0, canvas_w - 1, canvas_h - 1], radius=max(12, canvas_h // 2), fill=(10, 10, 15, pill_alpha))

        cur_x = pad_x
        if logo_img:
            r, g, b, a = logo_img.split()
            a = a.point(lambda p: int(p * opacity))
            logo_img.putalpha(a)
            offset_y = (canvas_h - logo_img.height) // 2
            final_img.paste(logo_img, (cur_x, offset_y), logo_img)
            cur_x += logo_img.width + spacing

        if text:
            offset_y = (canvas_h - text_h) // 2 - 2
            d.text((cur_x, offset_y), text, font=font, fill=text_color)

    else:
        return None

    Path(output_png_path).parent.mkdir(parents=True, exist_ok=True)
    final_img.save(output_png_path, "PNG")

    x_expr, y_expr = calculate_watermark_positions(
        position_name=position,
        video_w=video_w,
        video_h=video_h,
        custom_norm_x=custom_norm_x,
        custom_norm_y=custom_norm_y
    )

    return output_png_path, x_expr, y_expr
