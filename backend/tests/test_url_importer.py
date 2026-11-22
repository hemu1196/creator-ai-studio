import pytest
from app.services.url_importer import validate_remote_url, is_private_host
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_ssrf_protection_private_hosts():
    """Verify SSRF protection rejects localhost, 127.0.0.1, and private IPs."""
    assert is_private_host("127.0.0.1") is True
    assert is_private_host("localhost") is True
    assert is_private_host("192.168.1.1") is True
    assert is_private_host("10.0.0.5") is True

    valid, err, prov = validate_remote_url("https://127.0.0.1:8000/video.mp4")
    assert valid is False
    assert "SSRF" in err or "restricted" in err

def test_http_scheme_rejected():
    """Verify insecure HTTP scheme is rejected."""
    valid, err, prov = validate_remote_url("http://example.com/video.mp4")
    assert valid is False
    assert "HTTPS" in err

def test_youtube_url_detection():
    """Verify YouTube URLs are recognized and given compliant guidance."""
    valid, err, prov = validate_remote_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert valid is True
    assert prov.get("provider") == "youtube"

    res = client.post("/api/import/inspect-url", json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"})
    assert res.status_code == 200
    data = res.json()
    assert data["provider"] == "youtube"
    assert data["can_import_directly"] is False
    assert "YouTube Studio" in data["message"]

def test_direct_media_url_allowed():
    """Verify direct HTTPS media URLs are recognized for import."""
    valid, err, prov = validate_remote_url("https://storage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4")
    assert valid is True
    assert prov.get("provider") == "direct_media"

    res = client.post("/api/import/inspect-url", json={"url": "https://storage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4"})
    assert res.status_code == 200
    data = res.json()
    assert data["provider"] == "direct_media"
    assert data["can_import_directly"] is True

@pytest.fixture(autouse=True)
def deterministic_public_dns(monkeypatch):
    import socket
    import app.api as api_module
    async def unavailable_metadata(url):return {}
    monkeypatch.setattr(api_module,'fetch_youtube_oembed',unavailable_metadata)
    real=socket.getaddrinfo
    def addresses(host,*args,**kwargs):
        if host in ('www.youtube.com','storage.googleapis.com'):
            return [(socket.AF_INET,socket.SOCK_STREAM,6,'',('8.8.8.8',443))]
        return real(host,*args,**kwargs)
    monkeypatch.setattr(socket,'getaddrinfo',addresses)
