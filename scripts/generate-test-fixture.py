#!/usr/bin/env python3
"""Generate a local-only test pattern and sine tone; no recordings or models."""
import shutil,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1];path=root/'storage/test_fixtures/sample_podcast.mp4'
if path.exists():raise SystemExit('Fixture already exists; preserving it.')
path.parent.mkdir(parents=True,exist_ok=True)
subprocess.run([shutil.which('ffmpeg') or 'ffmpeg','-v','error','-f','lavfi','-i','testsrc=size=1920x1080:rate=30','-f','lavfi','-i','sine=frequency=440:sample_rate=44100','-t','120','-c:v','libx264','-preset','ultrafast','-crf','32','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(path)],check=True)
print('Generated synthetic fixture (ignored by Git).')
