#!/usr/bin/env bash
# Run on the intended Linux architecture after building. No credentials or env_file loaded.
set -euo pipefail
image="${1:-hemllm-creator:v6}"
docker run --rm "$image" python -c '
import json,platform,subprocess,torch,whisper,cairosvg,PIL,psycopg
from pathlib import Path
assert platform.system()=="Linux"
assert platform.machine() in ("x86_64","aarch64")
assert torch.version.cuda is None, "CPU image unexpectedly contains a CUDA torch build"
encoders=subprocess.check_output(["ffmpeg","-hide_banner","-encoders"],stderr=subprocess.STDOUT,text=True)
filters=subprocess.check_output(["ffmpeg","-hide_banner","-filters"],stderr=subprocess.STDOUT,text=True)
assert "libx264" in encoders and " aac " in encoders
assert all(name in filters for name in ["overlay","scale","crop","loudnorm","adelay"])
assert all(Path("/app/backend/app/assets/fonts/"+name).is_file() for name in ["NotoSansTelugu.ttf","NotoSansDevanagari.ttf"])
print(json.dumps({"status":"PASS","architecture":platform.machine(),"cpu_torch":True,"codecs_filters_fonts":True}))
'
docker run --rm \
  -e CREATOR_MODE=local \
  -e DATABASE_URL=sqlite:////tmp/acceptance.db \
  -e CREATOR_STUDIO_STORAGE_DIR=/tmp/acceptance-media \
  -e CREATOR_PRIVATE_DIR=/tmp/acceptance-private \
  "$image" python -m pytest backend/tests/test_cloud_deployment.py backend/tests/test_object_storage.py backend/tests/test_cloud_security.py -q --disable-warnings
