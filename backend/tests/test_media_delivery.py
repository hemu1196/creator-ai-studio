"""Real-file regression coverage without touching application project data."""
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.main import app
from app.database import Base, get_db
from app.models import Project, Clip
from app.config import STORAGE_DIR

@pytest.fixture
def media_client():
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    source = Path(Path(__file__).resolve().parents[2]/"storage/test_fixtures/sample_podcast.mp4")
    import shutil
    local = STORAGE_DIR / 'videos' / 'media-fixture.mp4'
    shutil.copyfile(source, local)
    source = local
    # Source is a real FFmpeg fixture, never fabricated MP4 bytes.
    p = Project(id='media-project', title='../Unicode Telugu తెలుగు', source_filename=source.name, source_path=str(source))
    c = Clip(id='media-clip', project=p, title='తెలుగు Short', start_time=0, end_time=10, duration=10, status='rendered', rendered_video_path=str(source))
    session.add_all([p, c]); session.commit()
    def db():
        yield session
    app.dependency_overrides[get_db] = db
    try:
        yield TestClient(app), source
    finally:
        app.dependency_overrides.clear()
        session.close(); engine.dispose()

def test_mp4_headers_ranges_and_head(media_client):
    client, source = media_client
    data = source.read_bytes()
    url = '/api/clips/media-clip/download'
    response = client.get(url)
    assert response.status_code == 200
    assert response.content == data
    assert response.headers['content-type'] == 'video/mp4'
    assert response.headers['accept-ranges'] == 'bytes'
    assert 'attachment;' in response.headers['content-disposition']
    head = client.head(url)
    assert head.status_code == 200 and head.content == b''
    assert int(head.headers['content-length']) == len(data)
    for header, expected in [('bytes=0-1023', data[:1024]), ('bytes=-1024', data[-1024:]), ('bytes=1024-', data[1024:])]:
        part = client.get(url, headers={'Range': header})
        assert part.status_code == 206 and part.content == expected
        assert 'content-range' in part.headers
    invalid = client.get(url, headers={'Range': f'bytes={len(data)}-'})
    assert invalid.status_code == 416
    assert invalid.headers['content-range'] == f'bytes */{len(data)}'

def test_download_tickets(media_client):
    client, source = media_client
    ticket = client.get('/api/clips/media-clip/download-token').json()
    assert client.get(ticket['download_url']).content == source.read_bytes()
    assert client.get(ticket['download_url'] + 'broken').status_code == 403
    assert client.get('/api/clips/media-clip/download?token=media-clip.1.invalid').status_code == 403
    assert client.get('/api/clips/media-clip/download?token=broken').status_code == 403

def test_zip_real_bytes_and_cleanup(media_client):
    import io, zipfile
    client, source = media_client
    response = client.get('/api/projects/media-project/export-zip')
    assert response.status_code == 200
    assert response.headers['content-type'] == 'application/zip'
    with zipfile.ZipFile(io.BytesIO(response.content)) as z:
        assert z.testzip() is None
        assert z.read(source.name) == source.read_bytes()
    assert not list((STORAGE_DIR/'exports').glob('media-project_*.zip'))

def test_serialized_media_urls(media_client):
    client, source = media_client
    # Test path resolution separately: no client assumptions about filename casing.
    assert Clip.media_url('/nonexistent/file.mp4') is None
    result = client.get('/api/clips/media-clip').json()
    assert result['rendered_url'].startswith('/storage/videos/media-fixture.mp4?v=')
    assert result['preview_url'] == '/storage/videos/media-fixture.mp4'
    assert client.get('/api/health').json()['status'] == 'healthy'


def test_missing_clip_and_missing_render(media_client):
    client, source = media_client
    assert client.get('/api/clips/missing/download').status_code == 404
    source.unlink()  # Isolated copy only; the original fixture is untouched.
    assert client.get('/api/clips/media-clip/download').status_code == 404
    assert client.get('/api/clips/media-clip/download-token').status_code == 404
    assert client.get('/api/clips/media-clip').json()['rendered_url'] is None
