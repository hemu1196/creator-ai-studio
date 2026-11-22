"""Tests must never open the user's SQLite database or write into their storage."""
import os,tempfile
from pathlib import Path
ROOT=Path(tempfile.mkdtemp(prefix='hemllm-tests-'))
os.environ['CREATOR_STUDIO_STORAGE_DIR']=str(ROOT/'storage')
os.environ['DATABASE_URL']='sqlite:///'+str(ROOT/'test.db')
os.environ['CREATOR_MODE']='local'
os.environ['LOCAL_TEMP_CLEANUP']='false'

import pytest
@pytest.fixture(scope='session',autouse=True)
def optional_synthetic_fixture(request):
    names={Path(str(item.path)).name for item in request.session.items}
    if names & {'test_api.py','test_pipeline.py','test_media_delivery.py'}:
        import subprocess,sys
        repo=Path(__file__).resolve().parents[2]
        if not (repo/'storage/test_fixtures/sample_podcast.mp4').exists():
            subprocess.run([sys.executable,str(repo/'scripts/generate-test-fixture.py')],check=True)
