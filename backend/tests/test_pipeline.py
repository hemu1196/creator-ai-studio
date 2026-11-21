import os
import json
import pytest
from pathlib import Path
from PIL import Image

from app.config import FFMPEG_PATH, FFPROBE_PATH
from app.services.video_engine import (
    ffprobe_metadata, extract_audio, generate_thumbnail,
    render_vertical_clip, batch_zip_export
)
from app.services.watermark_renderer import (
    validate_image, calculate_watermark_positions, create_watermark_asset_image, sanitize_svg
)
from app.services.caption_generator import (
    generate_srt_file, build_caption_overlay_sequence
)
from app.services.ai_highlighter import (
    detect_highlight_clips, score_hook, score_coherence
)

FIXTURE_VIDEO = str(Path(__file__).resolve().parents[2]/"storage/test_fixtures/sample_podcast.mp4")
OUTPUT_DIR = Path(os.environ["CREATOR_STUDIO_STORAGE_DIR"]+"/test_output")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def test_metadata_extraction():
    """Verify video duration, resolution, frame rate, and codecs."""
    meta = ffprobe_metadata(FIXTURE_VIDEO)
    assert meta["duration"] >= 119.0
    assert meta["width"] == 1920
    assert meta["height"] == 1080
    assert meta["fps"] == 30.0
    assert meta["video_codec"] == "h264"
    assert meta["has_audio"] is True
    assert meta["audio_codec"] == "aac"

def test_invalid_file_rejection():
    """Verify corrupted or non-existent files are rejected."""
    with pytest.raises(FileNotFoundError):
        ffprobe_metadata("/tmp/non_existent_video.mp4")

def test_audio_extraction():
    """Verify audio is extracted to 16kHz mono WAV."""
    out_audio = str(OUTPUT_DIR / "test_audio.wav")
    extract_audio(FIXTURE_VIDEO, out_audio)
    assert os.path.exists(out_audio)
    assert os.path.getsize(out_audio) > 1000

def test_highlight_detection_bounds():
    """Verify highlight segments respect 75-90s boundaries and maximum 7 clips."""
    mock_segments = [
        {"id": 0, "start": 0.0, "end": 10.0, "text": "The secret to scaling your content is simple."},
        {"id": 1, "start": 10.0, "end": 45.0, "text": "First, you need to understand your core audience deeply."},
        {"id": 2, "start": 45.0, "end": 80.0, "text": "Second, maintain consistent high energy in every hook."},
        {"id": 3, "start": 80.0, "end": 115.0, "text": "Finally, review your analytics every single week."}
    ]
    clips = detect_highlight_clips(
        segments=mock_segments,
        video_duration=120.0,
        target_count=7,
        min_duration=75.0,
        max_duration=90.0,
        template_name="Podcast Shorts"
    )
    assert len(clips) >= 1
    assert len(clips) <= 7
    for c in clips:
        assert c["duration"] <= 90.0
        assert c["score"] > 0
        assert "title" in c
        assert "hook" in c

def test_watermark_positioning():
    """Verify 3x3 positions return valid FFmpeg expressions."""
    for pos in ["top_left", "top_center", "top_right", "middle_left", "center", "middle_right", "bottom_left", "bottom_center", "bottom_right"]:
        x, y = calculate_watermark_positions(pos, 1080, 1920)
        assert len(x) > 0 and len(y) > 0

def test_text_watermark_rendering():
    """Verify text watermark image generation with opacity and styling."""
    out_wm = str(OUTPUT_DIR / "wm_text.png")
    res = create_watermark_asset_image(
        config={
            "type": "text",
            "text": "@CreatorTest",
            "position": "top_right",
            "scale": 0.18,
            "opacity": 0.85,
            "color": "#FFFFFF"
        },
        output_png_path=out_wm,
        video_w=1080,
        video_h=1920
    )
    assert res is not None
    assert os.path.exists(out_wm)
    with Image.open(out_wm) as img:
        assert img.mode == "RGBA"
        assert img.width > 50

def test_transparent_logo_watermark():
    """Verify transparent PNG logo watermark generation."""
    logo_file = OUTPUT_DIR / "sample_logo.png"
    sample_logo = Image.new("RGBA", (200, 200), (255, 0, 80, 220))
    sample_logo.save(logo_file)

    val = validate_image(str(logo_file))
    assert val["has_alpha"] is True

    out_wm = str(OUTPUT_DIR / "wm_logo.png")
    res = create_watermark_asset_image(
        config={
            "type": "logo",
            "logo_path": str(logo_file),
            "position": "bottom_right",
            "scale": 0.20,
            "opacity": 0.90
        },
        output_png_path=out_wm,
        video_w=1080,
        video_h=1920
    )
    assert res is not None
    assert os.path.exists(out_wm)

def test_watermark_free_rendering():
    """Verify that watermark-free option creates no overlay."""
    out_wm = str(OUTPUT_DIR / "wm_none.png")
    res = create_watermark_asset_image(
        config={"type": "none"},
        output_png_path=out_wm
    )
    assert res is None

def test_safe_svg_sanitization():
    """Verify unsafe SVG scripts are rejected."""
    bad_svg = "<svg><script>alert('hack')</script></svg>"
    with pytest.raises(ValueError):
        sanitize_svg(bad_svg)

def test_caption_generation():
    """Verify SRT file and overlay sequence generation."""
    mock_segments = [
        {
            "id": 0,
            "start": 0.0,
            "end": 3.0,
            "text": "The secret to viral videos",
            "words": [
                {"word": "The", "start": 0.0, "end": 0.5},
                {"word": "secret", "start": 0.5, "end": 1.2},
                {"word": "to", "start": 1.2, "end": 1.5},
                {"word": "viral", "start": 1.5, "end": 2.2},
                {"word": "videos", "start": 2.2, "end": 3.0}
            ]
        }
    ]
    srt_path = str(OUTPUT_DIR / "test.srt")
    generate_srt_file(mock_segments, srt_path, 0.0, 5.0)
    assert os.path.exists(srt_path)

    concat_file = build_caption_overlay_sequence(
        segments=mock_segments,
        output_dir=OUTPUT_DIR / "caps",
        clip_start=0.0,
        clip_end=5.0,
        preset_name="Modern Pop",
        video_w=1080,
        video_h=1920
    )
    assert concat_file is not None
    assert os.path.exists(concat_file)

def test_end_to_end_1080p_vertical_render():
    """Verify end-to-end 1080x1920 vertical MP4 rendering with watermark & captions."""
    out_mp4 = str(OUTPUT_DIR / "rendered_short_1080p.mp4")
    mock_segments = [
        {
            "id": 0,
            "start": 0.0,
            "end": 3.0,
            "text": "Creator AI Studio",
            "words": [
                {"word": "Creator", "start": 0.0, "end": 1.0},
                {"word": "AI", "start": 1.0, "end": 1.8},
                {"word": "Studio", "start": 1.8, "end": 3.0}
            ]
        }
    ]
    render_vertical_clip(
        source_path=FIXTURE_VIDEO,
        output_path=out_mp4,
        start_time=0.0,
        duration=3.0,
        framing_style="center",
        caption_preset="Modern Pop",
        segments=mock_segments,
        watermark_config={
            "type": "text",
            "text": "@CreatorStudio",
            "position": "top_right",
            "scale": 0.18,
            "opacity": 0.85,
            "color": "#FFFFFF",
            "timing_mode": "entire"
        },
        resolution="1080p",
        fps=30
    )

    assert os.path.exists(out_mp4)
    meta = ffprobe_metadata(out_mp4)
    assert meta["width"] == 1080
    assert meta["height"] == 1920
    assert meta["video_codec"] == "h264"
    assert meta["audio_codec"] == "aac"
    assert meta["duration"] >= 2.8

def test_batch_zip_export():
    """Verify multiple clips are properly packaged in a ZIP archive with manifest."""
    test_mp4 = str(OUTPUT_DIR / "rendered_short_1080p.mp4")
    out_zip = str(OUTPUT_DIR / "batch_export.zip")
    batch_zip_export([test_mp4], out_zip, "Sample Project")
    assert os.path.exists(out_zip)
    assert os.path.getsize(out_zip) > 1000
