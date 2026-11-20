import os
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from PIL import Image, ImageDraw, ImageFont

def get_caption_font(size: int = 38):
    """Load bold readable font for 1080x1920 video captions."""
    font_paths = [
        "/System/Library/Fonts/SFCompact.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/Library/Fonts/Arial Bold.ttf"
    ]
    for fp in font_paths:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                continue
    return ImageFont.load_default()

CAPTION_PRESETS = {
    "Modern Pop": {
        "text_color": (255, 255, 255, 255),
        "highlight_color": (255, 230, 0, 255),      # Neon Gold
        "bg_color": (15, 15, 20, 200),             # Dark translucent pill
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
    """Generate a clean SRT subtitle file relative to clip start."""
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

def build_caption_overlay_sequence(
    segments: List[Dict[str, Any]],
    output_dir: Path,
    clip_start: float,
    clip_end: float,
    preset_name: str = "Modern Pop",
    video_w: int = 1080,
    video_h: int = 1920
) -> Optional[str]:
    """
    Renders transparent PNG caption cards with active word highlighting and
    generates an FFmpeg concat demuxer text file for seamless burning.
    Returns path to concat demuxer file or None.
    """
    preset = CAPTION_PRESETS.get(preset_name, CAPTION_PRESETS["Modern Pop"])
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Blank transparent frame for silent gaps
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

    font = get_caption_font(preset["font_size"])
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
            # Fallback to chunking plain text
            words = [{"word": w, "start": s_start, "end": s_end} for w in seg.get("text", "").split()]

        # Break words into readable chunks (3 to 5 words each)
        chunk_size = 4
        for i in range(0, len(words), chunk_size):
            chunk = words[i:i + chunk_size]
            c_start = max(s_start, float(chunk[0].get("start", s_start)) - clip_start)
            c_end = max(c_start + 0.2, min(s_end, float(chunk[-1].get("end", s_end)) - clip_start))

            if c_end <= c_start:
                c_end = c_start + 0.5

            # Word-by-word active highlighting inside this chunk
            for active_idx, target_word in enumerate(chunk):
                w_start = max(c_start, float(target_word.get("start", c_start)) - clip_start)
                w_end = max(w_start + 0.15, min(c_end, float(target_word.get("end", c_end)) - clip_start))

                if w_start > current_time + 0.02:
                    gap = w_start - current_time
                    concat_lines.append(f"file '{blank_path.name}'\nduration {gap:.3f}")
                    current_time = w_start

                frame_duration = max(0.1, w_end - w_start)

                # Render caption card frame
                frame_img = Image.new("RGBA", (video_w, video_h), (0, 0, 0, 0))
                draw = ImageDraw.Draw(frame_img)

                # Calculate word dimensions
                word_texts = [w.get("word", "").strip() for w in chunk]
                # Measure total width
                total_text = " ".join(word_texts)
                bbox = draw.textbbox((0, 0), total_text, font=font)
                total_w = bbox[2] - bbox[0]
                total_h = bbox[3] - bbox[1]

                start_x = (video_w - total_w) // 2
                base_y = preset["y_position"]

                # Background pill
                if preset["bg_color"][3] > 0:
                    pad_x = 28
                    pad_y = 16
                    pill_box = [
                        start_x - pad_x,
                        base_y - pad_y,
                        start_x + total_w + pad_x,
                        base_y + total_h + pad_y
                    ]
                    draw.rounded_rectangle(pill_box, radius=24, fill=preset["bg_color"])

                # Draw words
                cursor_x = start_x
                space_w = draw.textlength(" ", font=font)

                for j, w_str in enumerate(word_texts):
                    w_color = preset["highlight_color"] if j == active_idx else preset["text_color"]
                    
                    # Optional text shadow
                    if preset["outline_color"][3] > 0:
                        for ox, oy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
                            draw.text((cursor_x + ox, base_y + oy), w_str, font=font, fill=preset["outline_color"])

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

    # FFmpeg concat demuxer quirk: repeat last file once
    if concat_lines:
        last_file = concat_lines[-1].split("\n")[0]
        concat_lines.append(last_file)

    concat_file_path = output_dir / "captions_concat.txt"
    with open(concat_file_path, "w", encoding="utf-8") as f:
        f.write("\n".join(concat_lines))

    return str(concat_file_path)
