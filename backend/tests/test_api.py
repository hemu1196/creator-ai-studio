from pathlib import Path
import os
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, engine, SessionLocal
from app.models import Project, Clip, BrandKit

client = TestClient(app)

FIXTURE_VIDEO = str(Path(__file__).resolve().parents[2]/"storage/test_fixtures/sample_podcast.mp4")

def test_api_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"

def test_api_upload_video():
    with open(FIXTURE_VIDEO, "rb") as f:
        res = client.post(
            "/api/upload",
            files={"file": ("test_podcast.mp4", f, "video/mp4")},
            data={
                "rights_json": '{"category":"original","holder":"Synthetic fixture author","confirmed":true}',
                "title": "API Test Project",
                "template_name": "Podcast Shorts",
                "target_shorts_count": "3",
                "min_duration": "75.0",
                "max_duration": "90.0"
            }
        )
    assert res.status_code == 200
    data = res.json()
    assert "project_id" in data

def test_api_list_projects():
    res = client.get("/api/projects")
    assert res.status_code == 200
    projects = res.json()
    assert isinstance(projects, list)
    assert len(projects) > 0

def test_api_brand_kit_crud():
    # Create brand kit
    payload = {
        "name": "Integration Brand Kit",
        "text_watermark": "@TestCreator",
        "watermark_type": "text",
        "position": "bottom_right",
        "pos_x": 0.85,
        "pos_y": 0.85,
        "scale": 0.18,
        "opacity": 0.90,
        "color": "#FFD700",
        "font": "Arial-Bold",
        "timing_mode": "entire",
        "timing_start": 0.0,
        "timing_end": 0.0,
        "caption_preset": "Neon Viral",
        "brand_primary_color": "#FFD700",
        "brand_secondary_color": "#FF007F",
        "is_default": False
    }
    create_res = client.post("/api/brand-kits", json=payload)
    assert create_res.status_code == 200
    kit_data = create_res.json()
    kit_id = kit_data["id"]
    assert kit_data["name"] == "Integration Brand Kit"

    # Get brand kits
    list_res = client.get("/api/brand-kits")
    assert list_res.status_code == 200
    assert any(k["id"] == kit_id for k in list_res.json())

    # Delete brand kit
    del_res = client.delete(f"/api/brand-kits/{kit_id}")
    assert del_res.status_code == 200

def test_api_settings():
    res = client.get("/api/settings")
    assert res.status_code == 200
    data = res.json()
    assert "Creator AI Studio" in data["platform"]
    assert "Whisper" in data["transcription_engine"]
    assert "complex_script_shaping" in data

def test_direct_upload_ticket_and_signed_upload():
    """Verify cryptographically signed upload tickets and direct signed upload."""
    ticket_res = client.post(
        "/api/upload/direct-ticket",
        json={"filename": "large_podcast_78mb.mp4", "file_size": 82171529}
    )
    assert ticket_res.status_code == 200
    ticket_data = ticket_res.json()
    assert "token" in ticket_data
    assert "upload_url" in ticket_data
    assert ticket_data["max_size_bytes"] >= 82171529

    # Test direct upload using the signed token
    with open(FIXTURE_VIDEO, "rb") as f:
        upload_res = client.post(
            "/api/upload/signed",
            data={
                "token": ticket_data["token"],
                "rights_json": '{"category":"original","holder":"Synthetic fixture author","confirmed":true}',
                "title": "Signed Upload 78MB Video",
                "template_name": "Podcast Shorts",
                "target_shorts_count": "2",
                "min_duration": "75.0",
                "max_duration": "90.0"
            },
            files={"file": ("large_podcast_78mb.mp4", f, "video/mp4")}
        )
    assert upload_res.status_code == 200
    up_data = upload_res.json()
    assert up_data["project_id"] == ticket_data["project_id"]

def test_signed_upload_invalid_token_rejected():
    """Verify forged or expired tokens are rejected with 403."""
    with open(FIXTURE_VIDEO, "rb") as f:
        res = client.post(
            "/api/upload/signed",
            data={"token": "forged_project.9999999999.invalid_signature"},
            files={"file": ("test.mp4", f, "video/mp4")}
        )
    assert res.status_code == 403

@pytest.fixture(autouse=True)
def isolate_api_dispatch(monkeypatch):
    # Queue assertions belong to worker tests; actual rendering is covered by local E2E.
    import app.api as api_module
    monkeypatch.setattr(api_module,'dispatch_project_pipeline',lambda id:None)
