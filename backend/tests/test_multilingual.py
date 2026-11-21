import os
import json
import pytest
from pathlib import Path
from PIL import Image

from app.services.ai_transcription import (
    detect_audio_language, transcribe_audio, SUPPORTED_LANGUAGES
)
from app.services.caption_generator import (
    detect_script, get_font_file_for_script, render_harfbuzz_caption_card,
    build_caption_overlay_sequence, CAPTION_PRESETS
)
from app.services.ai_highlighter import (
    score_hook, score_coherence, generate_ai_title, generate_ai_hook,
    detect_highlight_clips, detect_text_language
)
from app.services.watermark_renderer import create_watermark_asset_image

STORAGE_DIR = Path(os.environ["CREATOR_STUDIO_STORAGE_DIR"])
STORAGE_DIR.mkdir(parents=True,exist_ok=True)
OUTPUT_DIR = STORAGE_DIR / "test_output"

def test_language_detection_and_supported():
    """Verify supported language mappings and detection logic."""
    assert "auto" in SUPPORTED_LANGUAGES
    assert "en" in SUPPORTED_LANGUAGES
    assert "te" in SUPPORTED_LANGUAGES
    assert "hi" in SUPPORTED_LANGUAGES

    # Detect script from text
    assert detect_script("This is pure English") == "latin"
    assert detect_script("ఈ రోజు మనం మాట్లాడుకుందాం") == "telugu"
    assert detect_script("आज हम बात करेंगे") == "devanagari"
    # Mixed code-switching
    assert detect_script("కొత్త AI tool వీడియో") == "telugu"
    assert detect_script("नया AI tool वीडियो") == "devanagari"

def test_harfbuzz_telugu_text_shaping():
    """Verify HarfBuzz shapes complex Telugu conjuncts and vowel marks without broken glyphs."""
    import uharfbuzz as hb
    import freetype

    font_path = get_font_file_for_script("telugu")
    assert os.path.exists(font_path)

    # Complex Telugu words with conjuncts (vattulu): "మాట్లాడుకుందాం", "సాధించడానికి", "కంటెంట్"
    text = "మాట్లాడుకుందాం"
    
    with open(font_path, "rb") as f:
        font_data = f.read()
    hb_face = hb.Face(font_data)
    hb_font = hb.Font(hb_face)
    hb_font.scale = (42 * 64, 42 * 64)

    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf)

    assert len(buf.glyph_infos) > 0
    # At least one glyph should have a negative x_offset (indicating a subjoined conjunct consonant)
    has_subjoined_conjunct = any(p.x_offset < 0 for p in buf.glyph_positions)
    assert has_subjoined_conjunct, "Telugu text must have subjoined consonant shaping"

def test_harfbuzz_hindi_text_shaping():
    """Verify HarfBuzz shapes Devanagari ligatures and matras correctly."""
    import uharfbuzz as hb
    import freetype

    font_path = get_font_file_for_script("devanagari")
    assert os.path.exists(font_path)

    # Devanagari words with ligatures and virama: "सफलता", "रहस्य", "नमस्ते"
    text = "सफलता का रहस्य"
    
    with open(font_path, "rb") as f:
        font_data = f.read()
    hb_face = hb.Face(font_data)
    hb_font = hb.Font(hb_face)
    hb_font.scale = (42 * 64, 42 * 64)

    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf)

    assert len(buf.glyph_infos) > 0
    # All codepoints should be valid glyphs (> 0)
    assert all(info.codepoint > 0 for info in buf.glyph_infos)

def test_multilingual_caption_card_rendering():
    """Verify transparent PNG caption cards render for Telugu, Hindi, and English."""
    preset = CAPTION_PRESETS["Modern Pop"]
    
    # 1. Telugu Card
    font_te = get_font_file_for_script("telugu")
    frame_te = render_harfbuzz_caption_card(
        word_texts=["ఈ", "రోజు", "కొత్త", "AI tool"],
        active_idx=1,
        font_path=font_te,
        preset=preset
    )
    assert frame_te.size == (1080, 1920)
    assert frame_te.mode == "RGBA"

    # 2. Hindi Card
    font_hi = get_font_file_for_script("devanagari")
    frame_hi = render_harfbuzz_caption_card(
        word_texts=["आज", "हम", "नए", "AI tool"],
        active_idx=2,
        font_path=font_hi,
        preset=preset
    )
    assert frame_hi.size == (1080, 1920)
    assert frame_hi.mode == "RGBA"

def test_multilingual_overlay_sequence_generation():
    """Verify build_caption_overlay_sequence generates concat file and frames for Telugu."""
    segments = [
        {
            "id": 0,
            "start": 0.0,
            "end": 5.0,
            "text": "ఈ రోజు మనం ఒక కొత్త AI tool చూద్దాం.",
            "words": [
                {"word": "ఈ", "start": 0.0, "end": 0.8},
                {"word": "రోజు", "start": 0.8, "end": 1.6},
                {"word": "మనం", "start": 1.6, "end": 2.4},
                {"word": "ఒక", "start": 2.4, "end": 3.0},
                {"word": "కొత్త", "start": 3.0, "end": 3.8},
                {"word": "AI", "start": 3.8, "end": 4.4},
                {"word": "tool", "start": 4.4, "end": 5.0}
            ]
        }
    ]
    out_dir = OUTPUT_DIR / "telugu_captions"
    concat_path = build_caption_overlay_sequence(
        segments=segments,
        output_dir=out_dir,
        clip_start=0.0,
        clip_end=5.0,
        preset_name="Modern Pop"
    )
    assert concat_path is not None
    assert os.path.exists(concat_path)
    with open(concat_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "file 'cap_frame_" in content
    assert "duration" in content

def test_multilingual_highlight_detection():
    """Verify highlight detection evaluates Telugu and Hindi hooks and outputs native titles."""
    # Telugu transcript
    te_segments = [
        {"id": 0, "start": 0.0, "end": 4.0, "text": "విజయం సాధించడానికి ముఖ్యమైన రహస్యం ఏమిటి?"},
        {"id": 1, "start": 4.0, "end": 80.0, "text": "ప్రతిరోజూ నాణ్యమైన కంటెంట్ సృష్టించడమే ప్రధాన మార్గం."},
        {"id": 2, "start": 80.0, "end": 160.0, "text": "మనం ఎల్లప్పుడూ కొత్త విషయాలు నేర్చుకుంటూ ఉండాలి."}
    ]
    te_clips = detect_highlight_clips(
        segments=te_segments,
        video_duration=160.0,
        target_count=2,
        min_duration=75.0,
        max_duration=90.0,
        template_name="Podcast Shorts",
        language="te"
    )
    assert len(te_clips) > 0
    assert te_clips[0]["language"] == "te"
    assert "ముఖ్యమైన" in te_clips[0]["title"] or "భాగం" in te_clips[0]["title"]
    assert "💡" in te_clips[0]["hook"]

    # Hindi transcript
    hi_segments = [
        {"id": 0, "start": 0.0, "end": 4.0, "text": "सफलता पाने का सबसे बड़ा रहस्य क्या है?"},
        {"id": 1, "start": 4.0, "end": 80.0, "text": "लगातार काम करना और नई बातें सीखना ही असली तरीका है।"},
        {"id": 2, "start": 80.0, "end": 160.0, "text": "अगर आप ध्यान दें तो यह नियम हमेशा काम करता है।"}
    ]
    hi_clips = detect_highlight_clips(
        segments=hi_segments,
        video_duration=160.0,
        target_count=2,
        min_duration=75.0,
        max_duration=90.0,
        template_name="Motivational Videos",
        language="hi"
    )
    assert len(hi_clips) > 0
    assert hi_clips[0]["language"] == "hi"
    assert "रहस्य" in hi_clips[0]["title"] or "भाग" in hi_clips[0]["title"]
    assert "💡" in hi_clips[0]["hook"]

def test_multilingual_text_watermark():
    """Verify Telugu and Hindi text watermarks generate valid transparent PNG overlays."""
    # Telugu watermark
    config_te = {
        "type": "text",
        "text": "@తెలుగుక్రియేటర్",
        "position": "top_right",
        "scale": 0.20,
        "opacity": 0.90,
        "color": "#FFD700"
    }
    out_te = str(OUTPUT_DIR / "watermark_telugu.png")
    res_te = create_watermark_asset_image(config_te, out_te)
    assert res_te is not None
    png_path, x_expr, y_expr = res_te
    assert os.path.exists(png_path)
    with Image.open(png_path) as img:
        assert img.mode == "RGBA"
        assert img.width > 50 and img.height > 20

    # Hindi watermark
    config_hi = {
        "type": "text",
        "text": "@क्रिएटरस्टूडियो",
        "position": "bottom_right",
        "scale": 0.20,
        "opacity": 0.90,
        "color": "#00FFFF"
    }
    out_hi = str(OUTPUT_DIR / "watermark_hindi.png")
    res_hi = create_watermark_asset_image(config_hi, out_hi)
    assert res_hi is not None
    png_path_hi, _, _ = res_hi
    assert os.path.exists(png_path_hi)

def test_render_telugu_vertical_short_1080x1920():
    """Verify end-to-end rendering of a 1080x1920 Telugu Short with HarfBuzz captions & Telugu watermark."""
    from app.services.video_engine import render_vertical_clip, ffprobe_metadata
    
    source_video = str(Path(__file__).resolve().parents[2]/"storage/test_fixtures/authorized_7_shorts_source.mp4")
    if not os.path.exists(source_video):pytest.skip("Optional long acceptance fixture not supplied")

    out_mp4 = str(OUTPUT_DIR / "telugu_short_1080x1920.mp4")
    segments = [
        {
            "id": 0,
            "start": 0.0,
            "end": 2.5,
            "text": "ఈ రోజు మనం కొత్త AI టెక్నాలజీ గురించి తెలుసుకుందాం",
            "words": [
                {"word": "ఈ", "start": 0.0, "end": 0.4},
                {"word": "రోజు", "start": 0.4, "end": 0.8},
                {"word": "మనం", "start": 0.8, "end": 1.2},
                {"word": "కొత్త", "start": 1.2, "end": 1.6},
                {"word": "AI", "start": 1.6, "end": 2.0},
                {"word": "టెక్నాలజీ", "start": 2.0, "end": 2.5}
            ]
        }
    ]
    watermark_config = {
        "type": "text",
        "text": "@తెలుగుక్రియేటర్",
        "position": "top_right",
        "scale": 0.18,
        "opacity": 0.85,
        "color": "#FFFFFF"
    }

    res_path = render_vertical_clip(
        source_path=source_video,
        start_time=0.0,
        duration=2.5,
        output_path=out_mp4,
        framing_style="center",
        caption_preset="Modern Pop",
        segments=segments,
        watermark_config=watermark_config,
        resolution="1080p"
    )

    assert os.path.exists(res_path)
    meta = ffprobe_metadata(res_path)
    assert meta["width"] == 1080
    assert meta["height"] == 1920
    assert abs(meta["duration"] - 2.5) < 0.3
    assert meta["fps"] == 30.0
    assert meta["has_audio"] is True
    print(f"Telugu Short successfully rendered: {meta['width']}x{meta['height']} @ {meta['fps']}fps, duration {meta['duration']}s")

def test_render_hindi_vertical_short_1080x1920():
    """Verify end-to-end rendering of a 1080x1920 Hindi Short with HarfBuzz captions & Hindi watermark."""
    from app.services.video_engine import render_vertical_clip, ffprobe_metadata
    
    source_video = str(Path(__file__).resolve().parents[2]/"storage/test_fixtures/authorized_7_shorts_source.mp4")
    if not os.path.exists(source_video):pytest.skip("Optional long acceptance fixture not supplied")

    out_mp4 = str(OUTPUT_DIR / "hindi_short_1080x1920.mp4")
    segments = [
        {
            "id": 0,
            "start": 0.0,
            "end": 2.5,
            "text": "सफलता पाने का सबसे बड़ा नियम क्या है",
            "words": [
                {"word": "सफलता", "start": 0.0, "end": 0.5},
                {"word": "पाने", "start": 0.5, "end": 0.9},
                {"word": "का", "start": 0.9, "end": 1.2},
                {"word": "सबसे", "start": 1.2, "end": 1.6},
                {"word": "बड़ा", "start": 1.6, "end": 2.0},
                {"word": "नियम", "start": 2.0, "end": 2.5}
            ]
        }
    ]
    watermark_config = {
        "type": "text",
        "text": "@क्रिएटरस्टूडियो",
        "position": "bottom_right",
        "scale": 0.18,
        "opacity": 0.85,
        "color": "#FFD700"
    }

    res_path = render_vertical_clip(
        source_path=source_video,
        start_time=0.0,
        duration=2.5,
        output_path=out_mp4,
        framing_style="center",
        caption_preset="Modern Pop",
        segments=segments,
        watermark_config=watermark_config,
        resolution="1080p"
    )

    assert os.path.exists(res_path)
    meta = ffprobe_metadata(res_path)
    assert meta["width"] == 1080
    assert meta["height"] == 1920
    assert abs(meta["duration"] - 2.5) < 0.3
    assert meta["fps"] == 30.0
    assert meta["has_audio"] is True
    print(f"Hindi Short successfully rendered: {meta['width']}x{meta['height']} @ {meta['fps']}fps, duration {meta['duration']}s")
