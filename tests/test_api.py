"""
Automated end-to-end tests for Auth/RBAC, Multi-Pond, IoT Security,
Analytics, Growth Prediction, Reports, and Production Web Platform.
"""

import hashlib
import hmac
import time
import uuid
from pathlib import Path

from starlette.testclient import TestClient

from aquaculture.config import DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_USERNAME
from src.aquaculture.api.main import app

client = TestClient(app)


def _admin_headers():
    resp = client.post(
        "/api/auth/login",
        json={"username": DEFAULT_ADMIN_USERNAME, "password": DEFAULT_ADMIN_PASSWORD},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_check_and_frontend_assets():
    assert client.get("/health").status_code == 200
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "AquaPro" in r_home.text
    assert client.get("/i18n.js").status_code == 200
    assert client.get("/app.js").status_code == 200


def test_auth_rbac_and_api_security():
    # Unauthenticated access to protected endpoints must fail
    assert client.get("/api/ponds").status_code == 401
    assert client.get("/api/alerts").status_code == 401

    # Register a new operator
    uid = uuid.uuid4().hex[:6]
    reg = client.post(
        "/api/auth/register",
        json={
            "username": f"farmer_{uid}",
            "email": f"farmer_{uid}@farm.in",
            "full_name": "Test Farmer",
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201
    op_token = reg.json()["access_token"]
    assert reg.json()["user"]["role"] == "operator"
    op_headers = {"Authorization": f"Bearer {op_token}"}

    # Operator cannot list all users (admin only)
    assert client.get("/api/auth/users", headers=op_headers).status_code == 403

    # Admin can list users and demote operator to viewer
    admin_hdrs = _admin_headers()
    users_resp = client.get("/api/auth/users", headers=admin_hdrs)
    assert users_resp.status_code == 200
    op_id = reg.json()["user"]["id"]
    assert client.patch(f"/api/auth/users/{op_id}/role", json={"role": "viewer"}, headers=admin_hdrs).status_code == 200

    # Viewer cannot create ponds
    assert (
        client.post("/api/ponds", json={"name": "Blocked Pond"}, headers=op_headers).status_code
        == 403
    )


def test_multipond_analysis_alerts_analytics_growth_and_reports():
    hdrs = _admin_headers()
    pond_id = f"pond_{uuid.uuid4().hex[:6]}"

    # 1. Create custom pond
    p_resp = client.post(
        "/api/ponds",
        json={
            "pond_id": pond_id,
            "name": "Custom Rohu Pond",
            "species": "Rohu (Labeo rohita)",
            "stocking_count": 1200,
            "initial_mean_weight_kg": 0.10,
            "location": "East Block",
            "volume_liters": 60000.0,
        },
        headers=hdrs,
    )
    assert p_resp.status_code == 201

    # 2. Run full vision + abnormal water analysis on this pond
    sample_img = Path("data/sample/fish_images/pond_fish_group_8.jpg")
    assert sample_img.exists()
    with open(sample_img, "rb") as f:
        res_analyze = client.post(
            "/api/analyze-full",
            files={"file": ("pond.jpg", f, "image/jpeg")},
            data={
                "pond_id": pond_id,
                "dissolved_oxygen": 2.3,
                "temperature": 30.0,
                "turbidity": 35.0,
                "ammonia": 0.12,
                "ph": 8.6,
            },
            headers=hdrs,
        )
    assert res_analyze.status_code == 200
    body = res_analyze.json()
    assert body["pond_id"] == pond_id
    assert body["vision"]["fish_count"] > 0
    assert body["decision"]["aerator_triggered"] is True

    # 3. Verify automatic alert was persisted and can be acknowledged
    alerts_resp = client.get(f"/api/alerts?pond_id={pond_id}&status=open", headers=hdrs)
    assert alerts_resp.status_code == 200
    alerts = alerts_resp.json()["alerts"]
    assert len(alerts) >= 1
    ack = client.post(f"/api/alerts/{alerts[0]['id']}/acknowledge", headers=hdrs)
    assert ack.status_code == 200
    assert ack.json()["alert"]["status"] == "acknowledged"

    # 4. Analytics (daily/weekly/monthly) & Growth Prediction
    for period in ("daily", "weekly", "monthly"):
        an = client.get(f"/api/analytics/water?pond_id={pond_id}&period={period}", headers=hdrs)
        assert an.status_code == 200
        assert an.json()["summary"]["total_readings"] >= 1

    gr = client.get(f"/api/growth/predict?pond_id={pond_id}&horizon_days=90", headers=hdrs)
    assert gr.status_code == 200
    assert len(gr.json()["forecast_points"]) >= 4

    # 5. Report exports (CSV, XLSX, PDF)
    for fmt in ("csv", "xlsx", "pdf"):
        rep = client.get(f"/api/reports/export?pond_id={pond_id}&format={fmt}", headers=hdrs)
        assert rep.status_code == 200
        assert len(rep.content) > 100


def test_iot_device_auth_hmac_and_suspicious_monitoring():
    hdrs = _admin_headers()
    dev_id = f"esp32_{uuid.uuid4().hex[:6]}"

    # 1. Register ESP32 device
    reg = client.post(
        "/api/iot/devices",
        json={"device_id": dev_id, "pond_id": "pond_1", "name": "ESP32 Sensor A"},
        headers=hdrs,
    )
    assert reg.status_code == 201
    api_key = reg.json()["credentials"]["api_key"]
    hmac_secret = reg.json()["credentials"]["hmac_secret"]

    # 2. Valid HMAC-signed ingestion
    ts = str(int(time.time()))
    payload = {
        "temperature": 28.5,
        "ph": 7.4,
        "dissolved_oxygen": 6.1,
        "ammonia": 0.02,
        "turbidity": 24.0,
    }
    canonical = (
        f"{dev_id}:{ts}:{payload['temperature']}:{payload['ph']}:"
        f"{payload['dissolved_oxygen']}:{payload['ammonia']}:{payload['turbidity']}"
    )
    sig = hmac.new(hmac_secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()

    ingest_ok = client.post(
        "/api/iot/ingest",
        json=payload,
        headers={
            "X-Device-ID": dev_id,
            "X-Device-Key": api_key,
            "X-Timestamp": ts,
            "X-Signature": sig,
        },
    )
    assert ingest_ok.status_code == 200
    assert ingest_ok.json()["accepted"] is True

    # 3. Suspicious invalid API key attempt -> 401 & logged
    bad_key = client.post(
        "/api/iot/ingest",
        json=payload,
        headers={"X-Device-ID": dev_id, "X-Device-Key": "wrong_key"},
    )
    assert bad_key.status_code == 401

    # 4. Suspicious out-of-physics spoof -> 422 & logged
    spoof = client.post(
        "/api/iot/ingest",
        json={**payload, "temperature": 199.0},
        headers={"X-Device-ID": dev_id, "X-Device-Key": api_key},
    )
    assert spoof.status_code == 422

    # 5. Verify suspicious activity logs captured both anomalies
    logs_resp = client.get(f"/api/iot/activity?device_id={dev_id}&suspicious_only=true", headers=hdrs)
    assert logs_resp.status_code == 200
    event_types = {row["event_type"] for row in logs_resp.json()["logs"]}
    assert "INVALID_API_KEY" in event_types
    assert "SENSOR_ANOMALY_SPOOF" in event_types
