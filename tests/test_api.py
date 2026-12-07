"""
Automated tests for FastAPI endpoints and production web platform.
"""

from starlette.testclient import TestClient
from pathlib import Path
from src.aquaculture.api.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "Fish Detection" in data["supported_modules"]

def test_frontend_serving():
    response = client.get("/")
    assert response.status_code == 200
    assert "AI-Powered Smart Aquaculture Decision Support System" in response.text
    assert "Interactive Adjust Bars" in response.text

def test_full_analysis_endpoint():
    sample_img = Path("data/sample/fish_images/pond_fish_group_8.jpg")
    assert sample_img.exists()
    
    with open(sample_img, "rb") as f:
        files = {"file": ("test.jpg", f, "image/jpeg")}
        data = {
            "dissolved_oxygen": 5.5,
            "temperature": 29.0,
            "turbidity": 30.0,
            "ammonia": 0.03,
            "ph": 7.5
        }
        response = client.post("/api/analyze-full", files=files, data=data)
    
    assert response.status_code == 200
    res = response.json()
    assert res["success"] is True
    assert res["vision"]["fish_count"] > 0
    assert res["vision"]["annotated_image_base64"] is not None
    assert "banner" in res["decision"]
    assert "daily_feed_kg" in res["feed"]

