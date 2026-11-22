import json
import os
import shutil
import subprocess
from app.services.processes import run_process
import zipfile
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from app.config import FFMPEG_PATH, FFPROBE_PATH, TEMP_DIR
from app.services.watermark_renderer import create_watermark_asset_image
from app.services.caption_generator import build_caption_overlay_sequence, generate_srt_file

def run_command(cmd: List[str]) -> subprocess.CompletedProcess:
    """Run shell command safely without shell=True."""
    return run_process(cmd, capture_output=True, text=True, check=False,timeout=int(os.getenv("LONGFORM_RENDER_TIMEOUT","7200")))

def ffprobe_metadata(video_path: str) -> Dict[str, Any]:
    """Extract metadata using ffprobe."""
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found at {video_path}")

    cmd = [
        FFPROBE_PATH,
        "-v", "error",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        video_path
    ]
    res = run_command(cmd)
    if res.returncode != 0:
        raise RuntimeError(f"FFprobe failed: {res.stderr}")

    data = json.loads(res.stdout)
    format_info = data.get("format", {})
    streams = data.get("streams", [])

    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    if not video_stream:
        raise ValueError("No video stream found in uploaded media.")

    # Duration
    duration = float(format_info.get("duration", video_stream.get("duration", 0.0)))
    width = int(video_stream.get("width", 0))
    height = int(video_stream.get("height", 0))

    # FPS calculation
    fps_str = video_stream.get("r_frame_rate", "30/1")
    if "/" in fps_str:
        num, den = fps_str.split("/")
        fps = round(float(num) / float(den), 2) if float(den) > 0 else 30.0
    else:
        fps = float(fps_str) if fps_str else 30.0

    return {
        "duration": duration,
        "width": width,
        "height": height,
        "fps": fps,
        "bitrate": int(format_info.get("bit_rate", 0)),
        "video_codec": video_stream.get("codec_name", "unknown"),
        "pix_fmt": video_stream.get("pix_fmt", "unknown"),
        "video_duration": float(video_stream.get("duration",duration)),
        "has_audio": audio_stream is not None,
        "audio_codec": audio_stream.get("codec_name", "none") if audio_stream else "none"
    }

def extract_audio(video_path: str, output_audio_path: str) -> str:
    """Extract 16kHz mono audio for transcription."""
    Path(output_audio_path).parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG_PATH,
        "-y",
        "-i", video_path,
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
        output_audio_path
    ]
    res = run_command(cmd)
    if res.returncode != 0:
        raise RuntimeError(f"Audio extraction failed: {res.stderr}")
    return output_audio_path

def generate_thumbnail(video_path: str, timestamp: float, output_thumb_path: str) -> str:
    """Generate high quality thumbnail at specific timestamp."""
    Path(output_thumb_path).parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG_PATH,
        "-y",
        "-ss", str(max(0.0, timestamp)),
        "-i", video_path,
        "-vframes", "1",
        "-q:v", "2",
        output_thumb_path
    ]
    res = run_command(cmd)
    if res.returncode != 0:
        # Fallback to timestamp 0 if out of range
        cmd[3] = "0.0"
        run_command(cmd)
    return output_thumb_path

def render_vertical_clip(
    source_path: str,
    output_path: str,
    start_time: float,
    duration: float,
    framing_style: str = "center",
    caption_preset: str = "Modern Pop",
    segments: Optional[List[Dict[str, Any]]] = None,
    watermark_config: Optional[Dict[str, Any]] = None,
    resolution: str = "1080p",
    fps: int = 30,
    engagement_config: Optional[Dict[str, Any]] = None,
    audio_override: Optional[str] = None,
    preserve_visuals: bool = False,
    synthetic_audio: bool = False,
    output_size: Optional[Tuple[int,int]] = None,
    caption_style: Optional[Dict[str,Any]] = None
) -> str:
    """
    Renders 9:16 vertical Short (1080x1920 or 720x1280) with:
    1. Center crop or blur-background reframing
    2. Optional Watermark (Logo, text, opacity, timing, 3x3 positions)
    3. Synchronized active-word burned captions
    4. Fast H.264 / AAC MP4 encoding
    """
    from app.services.local_storage import require_space, processing_estimate
    require_space(processing_estimate(duration))
    target_w = 1080 if resolution == "1080p" else 720
    target_h = 1920 if resolution == "1080p" else 1280
    if preserve_visuals:
        metadata = ffprobe_metadata(source_path)
        target_w = metadata["width"] + metadata["width"] % 2
        target_h = metadata["height"] + metadata["height"] % 2

    if output_size:target_w,target_h=output_size

    import uuid
    final_output = output_path
    output_path = str(Path(output_path).with_name(Path(output_path).stem + "." + uuid.uuid4().hex + ".part.mp4"))
    clip_id_slug = Path(output_path).stem
    clip_temp_dir = TEMP_DIR / clip_id_slug
    clip_temp_dir.mkdir(parents=True, exist_ok=True)

    from app.services.local_storage import mark_workspace,finish_workspace
    mark_workspace(clip_temp_dir)
    completed=False
    image_input = Path(source_path).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")
    try:
        input_args = (["-loop", "1"] if image_input else []) + (["-ss", str(start_time)] if start_time > 0 else []) + ["-t", str(duration), "-i", source_path]
        current_input_idx = 1
        filter_chains = []

        audio_index = 0
        if audio_override:
            input_args.extend(["-i", audio_override]); audio_index = 1; current_input_idx = 2

        # 1. Base video crop/reframe
        if preserve_visuals:
            base_filter = "[0:v]pad=ceil(iw/2)*2:ceil(ih/2)*2,setsar=1[v_base]"
        elif framing_style == "blur_background":
            base_filter = (
                f"[0:v]split=2[bg_in][fg_in]; "
                f"[bg_in]scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
                f"crop={target_w}:{target_h}:(in_w-{target_w})/2:(in_h-{target_h})/2,boxblur=25:5[bg]; "
                f"[fg_in]scale={target_w}:-2:force_original_aspect_ratio=decrease[fg]; "
                f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v_base]"
            )
        else:  # Center crop
            base_filter = (
                f"[0:v]scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
                f"crop={target_w}:{target_h}:(in_w-{target_w})/2:(in_h-{target_h})/2,setsar=1[v_base]"
            )
        filter_chains.append(base_filter)
        last_v = "[v_base]"

        # 2. Watermark overlay
        if watermark_config and watermark_config.get("type", "none").lower() != "none":
            wm_png_path = clip_temp_dir / "watermark_rendered.png"
            res_wm = create_watermark_asset_image(
                config=watermark_config,
                output_png_path=str(wm_png_path),
                video_w=target_w,
                video_h=target_h
            )
            if res_wm:
                wm_file, x_expr, y_expr = res_wm
                input_args.extend(["-i", wm_file])
                wm_idx = current_input_idx
                current_input_idx += 1

                timing_mode = watermark_config.get("timing_mode", "entire")
                if timing_mode == "intro":
                    t_expr = "between(t,0,5)"
                elif timing_mode == "outro":
                    t_expr = f"between(t,{max(0.0, duration - 5)},{duration})"
                elif timing_mode == "custom":
                    t_start = float(watermark_config.get("timing_start", 0))
                    t_end = float(watermark_config.get("timing_end", duration))
                    t_expr = f"between(t,{t_start},{t_end})"
                else:
                    t_expr = f"between(t,0,{duration})"

                next_v = "[v_wm]"
                filter_chains.append(
                    f"{last_v}[{wm_idx}:v]overlay=x={x_expr}:y={y_expr}:enable='{t_expr}'{next_v}"
                )
                last_v = next_v

        # 3. Captions overlay
        if caption_preset and caption_preset != "None" and segments:
            captions_dir = clip_temp_dir / "captions"
            concat_file = build_caption_overlay_sequence(
                segments=segments,
                output_dir=captions_dir,
                clip_start=start_time,
                clip_end=start_time + duration,
                preset_name=caption_preset,
                video_w=target_w,
                video_h=target_h,
                style=caption_style
            )
            if concat_file and os.path.exists(concat_file):
                input_args.extend(["-f", "concat", "-safe", "0", "-i", concat_file])
                cap_idx = current_input_idx
                current_input_idx += 1

                next_v = "[v_cap]"
                filter_chains.append(f"{last_v}[{cap_idx}:v]overlay=0:0:shortest=1{next_v}")
                last_v = next_v

        # Shared full-canvas social graphics are static and repeat through the entire clip.
        from app.services.overlay_layout import engagement_layer
        social, _ = engagement_layer(engagement_config, target_w, target_h)
        if social.getbbox():
            social_path = clip_temp_dir / "engagement.png"
            social.save(social_path)
            input_args.extend(["-i", str(social_path)])
            timing=engagement_config or {}
            social_start=float(timing.get('timing_start',0));social_end=timing.get('timing_end')
            social_end=duration if social_end is None else min(duration,float(social_end))
            filter_chains.append(f"{last_v}[{current_input_idx}:v]overlay=0:0:eof_action=repeat:enable='between(t,{social_start},{social_end})'[v_social]")
            last_v = "[v_social]"
        complex_filter = "; ".join(filter_chains)

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            FFMPEG_PATH,
            "-y",
            *input_args,
            "-filter_complex", complex_filter,
            "-map", last_v,
            "-map", f"{audio_index}:a?",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-c:a", "aac",
            "-b:a", "192k",
            "-r", str(fps),
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            "-t", str(duration),
            *(["-metadata", "comment=Synthetic narration generated with Maya 2 Native; see project voice disclosure."] if synthetic_audio else []),
            output_path
        ]

        res = run_command(cmd)
        if res.returncode != 0:
            Path(output_path).unlink(missing_ok=True)
            raise RuntimeError(f"FFmpeg rendering failed: {res.stderr}")
        os.replace(output_path, final_output)

        completed=True
        return final_output
    finally:
        finish_workspace(clip_temp_dir,completed)
        Path(output_path).unlink(missing_ok=True)

def batch_zip_export(clip_paths: List[str], output_zip_path: str, project_title: str = "Creator AI Studio Shorts") -> str:
    """Create a ZIP file containing rendered MP4s and a summary manifest."""
    Path(output_zip_path).parent.mkdir(parents=True, exist_ok=True)
    import shutil
    expected=sum(Path(p).stat().st_size for p in clip_paths if Path(p).is_file())
    if shutil.disk_usage(Path(output_zip_path).parent).free<expected+int(os.getenv('EXPORT_MIN_FREE_BYTES',str(2*1024**3))):
        raise ValueError('Insufficient working disk to prepare this ZIP safely.')
    with zipfile.ZipFile(output_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        readme_lines = [
            f"# {project_title}",
            "Exported with HemLLM Creator Studio",
            f"Total videos: {len(clip_paths)}",
            "",
            "Clips included:"
        ]
        for p in clip_paths:
            path_obj = Path(p)
            if path_obj.exists():
                zf.write(p, arcname=path_obj.name)
                readme_lines.append(f"- {path_obj.name}")

        zf.writestr("README.txt", "\n".join(readme_lines))

    return output_zip_path
