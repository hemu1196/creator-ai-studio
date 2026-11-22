import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = BASE_DIR / "backend"
STORAGE_DIR = Path(os.environ.get("CREATOR_STUDIO_STORAGE_DIR", str(BASE_DIR / "storage")))

# Subdirectories for storage
VIDEOS_DIR = STORAGE_DIR / "videos"
AUDIO_DIR = STORAGE_DIR / "audio"
TRANSCRIPTS_DIR = STORAGE_DIR / "transcripts"
THUMBNAILS_DIR = STORAGE_DIR / "thumbnails"
WATERMARKS_DIR = STORAGE_DIR / "watermarks"
RENDERS_DIR = STORAGE_DIR / "renders"
EXPORTS_DIR = STORAGE_DIR / "exports"
TEMP_DIR = STORAGE_DIR / "temp"

for d in [STORAGE_DIR, VIDEOS_DIR, AUDIO_DIR, TRANSCRIPTS_DIR, THUMBNAILS_DIR, WATERMARKS_DIR, RENDERS_DIR, EXPORTS_DIR, TEMP_DIR]:
    d.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{STORAGE_DIR / 'creator_studio.db'}")

FFMPEG_PATH = os.environ.get("FFMPEG_PATH") or __import__("shutil").which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE_PATH = os.environ.get("FFPROBE_PATH") or __import__("shutil").which("ffprobe") or "/opt/homebrew/bin/ffprobe"

DEFAULT_EXPORT_WIDTH = 1080
DEFAULT_EXPORT_HEIGHT = 1920
DEFAULT_EXPORT_FPS = 30
DEFAULT_MIN_DURATION = 75.0
DEFAULT_MAX_DURATION = 90.0
MAX_UPLOAD_SIZE_BYTES = int(os.getenv("MAX_UPLOAD_SIZE_BYTES",str(2 * 1024 * 1024 * 1024)))  # 2 GB
