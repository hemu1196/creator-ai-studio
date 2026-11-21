import os
import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont

# Try importing HarfBuzz and FreeType for complex-script Indian text shaping (Telugu & Devanagari)
try:
    import uharfbuzz as hb
    import freetype
    HARFBUZZ_AVAILABLE = True
except ImportError:
    HARFBUZZ_AVAILABLE = False

ASSETS_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

def detect_script(text: str) -> str:
    """Detects whether text contains Telugu, Devanagari, or Latin characters."""
    for ch in text:
        code = ord(ch)
        if 0x0C00 <= code <= 0x0C7F:
            return "telugu"
        elif 0x0900 <= code <= 0x097F:
            return "devanagari"
    return "latin"

def get_font_file_for_script(script: str) -> str:
    """Returns absolute path to the optimal font file for the detected script."""
    if script == "telugu":
        noto_te = ASSETS_FONTS_DIR / "NotoSansTelugu.ttf"
        if noto_te.exists():
            return str(noto_te)
        fallback_candidates = [
            "/System/Library/Fonts/Supplemental/Telugu Sangam MN.ttc",
            "/System/Library/Fonts/Supplemental/Telugu MN.ttc",
            "/System/Library/Fonts/KohinoorTelugu.ttc",
        ]
        for fp in fallback_candidates:
            if os.path.exists(fp):
                return fp
    elif script == "devanagari":
        noto_hi = ASSETS_FONTS_DIR / "NotoSansDevanagari.ttf"
        if noto_hi.exists():
            return str(noto_hi)
        fallback_candidates = [
            "/System/Library/Fonts/Supplemental/DevanagariMT.ttc",
            "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
            "/System/Library/Fonts/Supplemental/ITFDevanagari.ttc",
        ]
        for fp in fallback_candidates:
            if os.path.exists(fp):
                return fp

    # Default Latin / English candidates
    latin_candidates = [
        str(ASSETS_FONTS_DIR / "NotoSansTelugu.ttf"),  # Noto fonts contain Latin letters
        "/System/Library/Fonts/SFCompact.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial Bold.ttf"
    ]
    for fp in latin_candidates:
        if os.path.exists(fp):
            return fp

    return "/System/Library/Fonts/Supplemental/Arial.ttf"

def get_caption_font(size: int = 38, script: str = "latin"):
    """Load bold readable font for 1080x1920 video captions."""
    font_path = get_font_file_for_script(script)
    if os.path.exists(font_path):
        try:
            return ImageFont.truetype(font_path, size)
        except Exception:
            pass
    return ImageFont.load_default()

CAPTION_PRESETS = {
    "Modern Pop": {
        "text_color": (255, 255, 255, 255),
        "highlight_color": (255, 230, 0, 255),      # Neon Gold
        "bg_color": (15, 15, 20, 210),             # Dark translucent pill
        "outline_color": (0, 0, 0, 255),
        "font_size": 42,
        "y_position": 1500,                         # 1500px from top in 1920 height
    },
    "Minimal Clean": {
        "text_color": (245, 245, 250, 255),
        "highlight_color": (255, 255, 255, 255),
        "bg_color": (0, 0, 0, 0),                  # Transparent
        "outline_color": (0, 0, 0, 180),
        "font_size": 38,
        "y_position": 1520,
    },
    "Neon Viral": {
        "text_color": (0, 240, 255, 255),          # Cyan
        "highlight_color": (255, 20, 147, 255),     # Deep Pink
        "bg_color": (10, 0, 25, 220),              # Deep Purple pill
        "outline_color": (0, 0, 0, 255),
        "font_size": 42,
        "y_position": 1500,
    },
    "Classic Subtitle": {
        "text_color": (255, 255, 255, 255),
        "highlight_color": (255, 255, 0, 255),
        "bg_color": (0, 0, 0, 210),
        "outline_color": (0, 0, 0, 0),
        "font_size": 36,
        "y_position": 1540,
    }
}

def generate_srt_file(segments: List[Dict[str, Any]], output_srt_path: str, clip_start: float, clip_end: float) -> str:
    """Generate a clean SRT subtitle file relative to clip start (UTF-8 encoded)."""
    lines = []
    idx = 1
    for seg in segments:
        s_start = float(seg.get("start", 0))
        s_end = float(seg.get("end", 0))
        if s_end <= clip_start or s_start >= clip_end:
            continue

        rel_start = max(0.0, s_start - clip_start)
        rel_end = max(rel_start + 0.5, min(clip_end - clip_start, s_end - clip_start))

        def format_srt_time(sec: float) -> str:
            h = int(sec // 3600)
            m = int((sec % 3600) // 60)
            s = int(sec % 60)
            ms = int((sec - int(sec)) * 1000)
            return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

        text = seg.get("text", "").strip()
        if text:
            lines.append(f"{idx}")
            lines.append(f"{format_srt_time(rel_start)} --> {format_srt_time(rel_end)}")
            lines.append(text)
            lines.append("")
            idx += 1

    Path(output_srt_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_srt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return output_srt_path

def render_harfbuzz_caption_card(
    word_texts: List[str],
    active_idx: int,
    font_path: str,
    preset: Dict[str, Any],
    video_w: int = 1080,
    video_h: int = 1920
) -> Image.Image:
    """
    Renders shaped text using HarfBuzz + FreeType into a 1080x1920 RGBA frame.
    Guarantees correct conjunct, matra, and cluster shaping for Telugu and Devanagari.
    """
    font_size = preset["font_size"]
    ft_face = freetype.Face(font_path)
    ft_face.set_char_size(font_size * 64)

    with open(font_path, "rb") as f:
        font_data = f.read()
    hb_face = hb.Face(font_data)
    hb_font = hb.Font(hb_face)
    hb_font.scale = (font_size * 64, font_size * 64)

    shaped_words = []
    total_w = 0
    space_w = font_size // 3

    for idx, w_str in enumerate(word_texts):
        buf = hb.Buffer()
        buf.add_str(w_str)
        buf.guess_segment_properties()
        hb.shape(hb_font, buf)

        w_width = sum(p.x_advance for p in buf.glyph_positions) >> 6
        shaped_words.append({
            "text": w_str,
            "infos": buf.glyph_infos,
            "positions": buf.glyph_positions,
            "width": w_width,
            "color": preset["highlight_color"] if idx == active_idx else preset["text_color"]
        })
        total_w += w_width + (space_w if idx < len(word_texts) - 1 else 0)

    if total_w > video_w * 0.88 and font_size > 12:
        smaller = {**preset, "font_size": max(12, int(font_size * video_w * 0.86 / total_w))}
        return render_harfbuzz_caption_card(word_texts, active_idx, font_path, smaller, video_w, video_h)

    frame = Image.new("RGBA", (video_w, video_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(frame)

    ascent = ft_face.size.ascender >> 6
    descent = abs(ft_face.size.descender >> 6)
    padding_scale=min(video_w/1080,video_h/1920)
    card_h = ascent + descent + max(4,round(20*padding_scale))
    base_y = preset["y_position"]

    start_x = (video_w - total_w) // 2

    # Background Pill
    if preset["bg_color"][3] > 0:
        pad_x, pad_y = max(4,round(30*padding_scale)),max(3,round(16*padding_scale))
        pill = [
            start_x - pad_x,
            base_y - pad_y,
            start_x + total_w + pad_x,
            base_y + card_h + pad_y
        ]
        draw.rounded_rectangle(pill, radius=24, fill=preset["bg_color"])

    cursor_x = start_x
    baseline = base_y + ascent + max(2,round(8*padding_scale))

    # Render glyphs
    for w_obj in shaped_words:
        wx = cursor_x
        for info, pos in zip(w_obj["infos"], w_obj["positions"]):
            ft_face.load_glyph(info.codepoint, freetype.FT_LOAD_RENDER)
            bm = ft_face.glyph.bitmap
            if bm.width > 0 and bm.rows > 0:
                g_img = Image.frombytes("L", (bm.width, bm.rows), bytes(bm.buffer))
                g_rgba = Image.new("RGBA", g_img.size, w_obj["color"])
                g_rgba.putalpha(g_img)

                px = wx + ft_face.glyph.bitmap_left + (pos.x_offset >> 6)
                py = baseline - ft_face.glyph.bitmap_top - (pos.y_offset >> 6)
                frame.alpha_composite(g_rgba, (px, py))
            wx += (pos.x_advance >> 6)

        cursor_x += w_obj["width"] + space_w

    return frame

def build_caption_overlay_sequence(
    segments: List[Dict[str, Any]],
    output_dir: Path,
    clip_start: float,
    clip_end: float,
    preset_name: str = "Modern Pop",
    video_w: int = 1080,
    video_h: int = 1920,
    style: Optional[Dict[str,Any]] = None
) -> Optional[str]:
    """
    Renders transparent PNG caption cards with active word highlighting and
    generates an FFmpeg concat demuxer text file for seamless burning.
    Supports English, Telugu, Hindi, and mixed-language scripts with HarfBuzz.
    """
    preset = dict(CAPTION_PRESETS.get(preset_name, CAPTION_PRESETS["Modern Pop"]))
    style=style or {}
    preset["font_size"] = max(8,round(max(12,preset["font_size"] * min(video_w/1080,video_h/1920))*float(style.get('font_scale',1))))
    preset["y_position"] = round(video_h * float(style.get('position_y',0.735)))
    from PIL import ImageColor
    if style.get('text_color_hex'):preset['text_color']=(*ImageColor.getrgb(style['text_color_hex']),255)
    if style.get('highlight_color_hex'):preset['highlight_color']=(*ImageColor.getrgb(style['highlight_color_hex']),255)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Blank transparent frame for silent gaps
    blank_frame = Image.new("RGBA", (video_w, video_h), (0, 0, 0, 0))
    blank_path = output_dir / "cap_blank.png"
    blank_frame.save(blank_path)

    # Filter segments within clip duration
    relevant_segments = []
    for s in segments:
        s_start = float(s.get("start", 0))
        s_end = float(s.get("end", 0))
        if s_end > clip_start and s_start < clip_end:
            relevant_segments.append(s)

    if not relevant_segments:
        return None

    concat_lines = []
    current_time = 0.0
    clip_duration = clip_end - clip_start
    frame_idx = 0

    for seg in relevant_segments:
        s_start = max(0.0, float(seg.get("start", 0)) - clip_start)
        s_end = min(clip_duration, float(seg.get("end", 0)) - clip_start)

        # Gap before this segment
        if s_start > current_time + 0.05:
            gap_duration = s_start - current_time
            concat_lines.append(f"file '{blank_path.name}'\nduration {gap_duration:.3f}")
            current_time = s_start

        words = seg.get("words", [])
        if not words:
            words = [{"word": w, "start": s_start, "end": s_end} for w in seg.get("text", "").split()]

        # Break words into readable chunks (3 to 4 words each)
        chunk_size = 4
        for i in range(0, len(words), chunk_size):
            chunk = words[i:i + chunk_size]
            c_start = max(s_start, float(chunk[0].get("start", s_start)) - clip_start)
            c_end = max(c_start + 0.2, min(s_end, float(chunk[-1].get("end", s_end)) - clip_start))

            if c_end <= c_start:
                c_end = c_start + 0.5

            word_texts = [w.get("word", "").strip() for w in chunk if w.get("word", "").strip()]
            if not word_texts:
                continue

            # Detect script of chunk
            chunk_full_text = " ".join(word_texts)
            chunk_script = detect_script(chunk_full_text)
            font_path = get_font_file_for_script(chunk_script)

            # Word-by-word active highlighting inside this chunk
            for active_idx, target_word in enumerate(chunk):
                w_start = max(c_start, float(target_word.get("start", c_start)) - clip_start)
                w_end = max(w_start + 0.15, min(c_end, float(target_word.get("end", c_end)) - clip_start))

                if w_start > current_time + 0.02:
                    gap = w_start - current_time
                    concat_lines.append(f"file '{blank_path.name}'\nduration {gap:.3f}")
                    current_time = w_start

                frame_duration = max(0.1, w_end - w_start)

                # Render caption frame using HarfBuzz if available
                if HARFBUZZ_AVAILABLE and os.path.exists(font_path):
                    frame_img = render_harfbuzz_caption_card(
                        word_texts=word_texts,
                        active_idx=active_idx,
                        font_path=font_path,
                        preset=preset,
                        video_w=video_w,
                        video_h=video_h
                    )
                else:
                    # Fallback basic rendering
                    font = get_caption_font(preset["font_size"], chunk_script)
                    frame_img = Image.new("RGBA", (video_w, video_h), (0, 0, 0, 0))
                    draw = ImageDraw.Draw(frame_img)
                    bbox = draw.textbbox((0, 0), chunk_full_text, font=font)
                    total_w = bbox[2] - bbox[0]
                    total_h = bbox[3] - bbox[1]
                    start_x = (video_w - total_w) // 2
                    base_y = preset["y_position"]

                    if preset["bg_color"][3] > 0:
                        pill_box = [start_x - 28, base_y - 16, start_x + total_w + 28, base_y + total_h + 16]
                        draw.rounded_rectangle(pill_box, radius=24, fill=preset["bg_color"])

                    cursor_x = start_x
                    space_w = draw.textlength(" ", font=font)
                    for j, w_str in enumerate(word_texts):
                        w_color = preset["highlight_color"] if j == active_idx else preset["text_color"]
                        draw.text((cursor_x, base_y), w_str, font=font, fill=w_color)
                        cursor_x += draw.textlength(w_str, font=font) + space_w

                # Save frame
                frame_filename = f"cap_frame_{frame_idx:04d}.png"
                frame_path = output_dir / frame_filename
                frame_img.save(frame_path)
                concat_lines.append(f"file '{frame_filename}'\nduration {frame_duration:.3f}")

                current_time += frame_duration
                frame_idx += 1

    # End gap to clip end
    if current_time < clip_duration:
        end_gap = clip_duration - current_time
        concat_lines.append(f"file '{blank_path.name}'\nduration {end_gap:.3f}")

    if concat_lines:
        last_file = concat_lines[-1].split("\n")[0]
        concat_lines.append(last_file)

    concat_file_path = output_dir / "captions_concat.txt"
    with open(concat_file_path, "w", encoding="utf-8") as f:
        f.write("\n".join(concat_lines))

    return str(concat_file_path)
