import os
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import Base, engine, SessionLocal
from app.models import Project, Clip, BrandKit

client = TestClient(app)

FIXTURE_VIDEO = "/Users/hemachandra/creator/storage/test_fixtures/sample_podcast.mp4"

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
