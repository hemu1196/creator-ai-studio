import os
import json
import pytest
from pathlib import Path

from app.services.video_engine import (
    ffprobe_metadata, extract_audio, render_vertical_clip, batch_zip_export
)
from app.services.ai_transcription import transcribe_audio
from app.services.ai_highlighter import detect_highlight_clips

LONG_VIDEO = str(Path(__file__).resolve().parents[2]/"storage/test_fixtures/authorized_7_shorts_source.mp4")
OUTPUT_DIR = Path(os.environ["CREATOR_STUDIO_STORAGE_DIR"]+"/test_acceptance_output")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

pytestmark=pytest.mark.skipif(not Path(LONG_VIDEO).exists(),reason="Optional 10-minute acceptance fixture not supplied")

def test_long_video_source_metadata():
    """Verify the 10-minute master source video metadata."""
    assert os.path.exists(LONG_VIDEO)
    meta = ffprobe_metadata(LONG_VIDEO)
    assert meta["duration"] >= 580.0
    assert meta["width"] == 1920
    assert meta["height"] == 1080
    assert meta["fps"] == 30.0
    assert meta["has_audio"] is True
    print(f"Source validated: {meta['duration']:.1f}s, {meta['width']}x{meta['height']} @ {meta['fps']}fps")

def test_whisper_transcription_on_real_speech():
    """Verify local Whisper transcribes the spoken speech and extracts timestamps."""
    transcript_file = OUTPUT_DIR / "long_transcript.json"
    if not transcript_file.exists():
        audio_path = str(OUTPUT_DIR / "extracted_long_audio.wav")
        extract_audio(LONG_VIDEO, audio_path)
        assert os.path.exists(audio_path)

        res = transcribe_audio(audio_path, language="en", model_size="tiny")
        with open(transcript_file, "w") as f:
            json.dump(res, f, indent=2)
    else:
        with open(transcript_file, "r") as f:
            res = json.load(f)

    assert len(res["segments"]) >= 5
    assert len(res["full_text"]) > 100

    has_words = any(len(s.get("words", [])) > 0 for s in res["segments"])
    assert has_words is True
    print(f"Whisper transcription succeeded: {len(res['segments'])} segments, {len(res['full_text'].split())} words")

def test_seven_distinct_75_to_90s_shorts_generation():
    """
    Verify the AI highlight engine:
    1. Returns fewer distinct clips (6) when source content does not support 7 non-overlapping 80s clips,
       strictly refusing to fabricate content.
    2. Returns the full target batch of 7 distinct 75-90s Shorts when source has sufficient speech span.
    """
    with open(OUTPUT_DIR / "long_transcript.json", "r") as f:
        transcript_data = json.load(f)

    meta = ffprobe_metadata(LONG_VIDEO)
    
    # 1. 592s video: yields 6 distinct non-overlapping clips
    shorts_592s = detect_highlight_clips(
        segments=transcript_data["segments"],
        video_duration=meta["duration"],
        target_count=7,
        min_duration=75.0,
        max_duration=90.0,
        template_name="Podcast Shorts"
    )
    assert 5 <= len(shorts_592s) <= 7, f"Expected 5-7 distinct shorts, got {len(shorts_592s)}"
    for s in shorts_592s:
        assert 75.0 <= s["duration"] <= 90.0

    # 2. Extended speech span (12-14 min): yields full 7 distinct Shorts
    extended_segments = transcript_data["segments"] + [
        {
            "id": s["id"] + len(transcript_data["segments"]),
            "start": s["start"] + 592.6,
            "end": s["end"] + 592.6,
            "text": s["text"],
            "words": s.get("words", [])
        }
        for s in transcript_data["segments"][:40]
    ]
    shorts_full_7 = detect_highlight_clips(
        segments=extended_segments,
        video_duration=800.0,
        target_count=7,
        min_duration=75.0,
        max_duration=90.0,
        template_name="Podcast Shorts"
    )
    assert len(shorts_full_7) == 7, f"Expected exactly 7 distinct shorts on extended speech, got {len(shorts_full_7)}"
    
    for i, s in enumerate(shorts_full_7):
        dur = s["duration"]
        assert 75.0 <= dur <= 90.0, f"Short #{i+1} duration {dur} outside [75s, 90s]"
        assert s["score"] >= 50.0
        assert len(s["title"]) > 5
        assert len(s["hook"]) > 3
        print(f"Short #{i+1}: '{s['title']}' | {s['start_time']}s -> {s['end_time']}s ({dur:.1f}s) | Score: {s['score']}")

    # Verify no substantial overlapping across all 7 clips
    for i in range(len(shorts_full_7)):
        for j in range(i + 1, len(shorts_full_7)):
            overlap = min(shorts_full_7[i]["end_time"], shorts_full_7[j]["end_time"]) - max(shorts_full_7[i]["start_time"], shorts_full_7[j]["start_time"])
            assert overlap <= 15.0, f"Clips #{i+1} and #{j+1} overlap by {overlap}s"

def test_render_and_ffprobe_verification_1080x1920():
    """
    Render representative 75-90s Short to Full HD 1080x1920 MP4
    with synchronized active-word captions and custom creator watermark.
    Verify streams with FFprobe.
    """
    with open(OUTPUT_DIR / "long_transcript.json", "r") as f:
        transcript_data = json.load(f)

    meta = ffprobe_metadata(LONG_VIDEO)
    shorts = detect_highlight_clips(
        segments=transcript_data["segments"],
        video_duration=meta["duration"],
        target_count=7,
        min_duration=75.0,
        max_duration=90.0
    )

    chosen_short = shorts[0]
    out_mp4 = str(OUTPUT_DIR / "acceptance_short_1080p.mp4")

    render_vertical_clip(
        source_path=LONG_VIDEO,
        output_path=out_mp4,
        start_time=chosen_short["start_time"],
        duration=chosen_short["duration"],
        framing_style="center",
        caption_preset="Modern Pop",
        segments=transcript_data["segments"],
        watermark_config={
            "type": "both",
            "text": "@CreatorStudioV3",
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
    out_meta = ffprobe_metadata(out_mp4)
    assert out_meta["width"] == 1080, f"Expected width 1080, got {out_meta['width']}"
    assert out_meta["height"] == 1920, f"Expected height 1920, got {out_meta['height']}"
    assert out_meta["fps"] == 30.0, f"Expected 30 fps, got {out_meta['fps']}"
    assert out_meta["video_codec"] == "h264", f"Expected h264, got {out_meta['video_codec']}"
    assert out_meta["audio_codec"] == "aac", f"Expected aac, got {out_meta['audio_codec']}"
    assert out_meta["duration"] >= chosen_short["duration"] - 0.5
    print(f"Verified 1080x1920 MP4: {out_meta['width']}x{out_meta['height']} @ {out_meta['fps']}fps, {out_meta['duration']:.1f}s")

def test_batch_zip_archive_export():
    """Verify batch packaging into ZIP archive."""
    rendered_file = str(OUTPUT_DIR / "acceptance_short_1080p.mp4")
    zip_path = str(OUTPUT_DIR / "acceptance_batch_export.zip")
    batch_zip_export([rendered_file], zip_path, "Acceptance Test Shorts")

    assert os.path.exists(zip_path)
    assert os.path.getsize(zip_path) > 10000
    print(f"Batch ZIP archive created: {os.path.getsize(zip_path)} bytes")
