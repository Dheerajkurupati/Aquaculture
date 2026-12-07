"""
Automated end-to-end tests for 2-Role Auth/RBAC, Account-Scoped Multi-Pond,
5-Parameter Historical Analytics, Growth Prediction, Automatic Alerts, and PDF/CSV Reports.
"""

import os
import tempfile
import uuid
from pathlib import Path

# Isolate API tests to a temporary SQLite database so live data/aquaculture.db is never polluted
_TEST_DB_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_PATH"] = str(Path(_TEST_DB_DIR.name) / "test_aquaculture.db")

from starlette.testclient import TestClient

import aquaculture.config as cfg
import aquaculture.database.db as db_mod
cfg.DATABASE_PATH = Path(os.environ["DATABASE_PATH"])
db_mod.DATABASE_PATH = cfg.DATABASE_PATH
db_mod.init_db()

from aquaculture.config import DEFAULT_ADMIN_PASSWORD, DEFAULT_ADMIN_USERNAME
from src.aquaculture.api.main import app

client = TestClient(app)


def _admin_headers():
    resp = client.post(
        "/api/auth/login",
        json={"username": DEFAULT_ADMIN_USERNAME, "password": DEFAULT_ADMIN_PASSWORD},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _register_farmer():
    uid = uuid.uuid4().hex[:6]
    reg = client.post(
        "/api/auth/register",
        json={
            "username": f"farmer_{uid}",
            "email": f"farmer_{uid}@farm.in",
            "full_name": f"Farmer {uid}",
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201
    return reg.json()["user"], {"Authorization": f"Bearer {reg.json()['access_token']}"}


def test_health_check_and_frontend_assets():
    assert client.get("/health").status_code == 200
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "Smart Aquaculture" in r_home.text
    assert client.get("/styles.css").status_code == 200
    assert client.get("/i18n.js").status_code == 200
    assert client.get("/app.js").status_code == 200
    # IoT endpoints are enabled and protected by auth
    assert client.get("/api/iot/devices").status_code == 401


def test_two_role_rbac_account_isolation_and_admin_settings():
    assert client.get("/api/ponds").status_code == 401
    assert client.get("/api/alerts").status_code == 401

    farmer_a, hdrs_a = _register_farmer()
    farmer_b, hdrs_b = _register_farmer()
    assert farmer_a["role"] == "farmer"

    # Farmer cannot access admin user/settings endpoints
    assert client.get("/api/auth/users", headers=hdrs_a).status_code == 403
    assert client.get("/api/auth/settings", headers=hdrs_a).status_code == 403

    # Farmer A sees only their own ponds; cannot access Farmer B's pond
    ponds_a = client.get("/api/ponds", headers=hdrs_a).json()["ponds"]
    ponds_b = client.get("/api/ponds", headers=hdrs_b).json()["ponds"]
    assert len(ponds_a) >= 1
    assert len(ponds_b) >= 1
    pond_b_id = ponds_b[0]["pond_id"]
    assert client.get(f"/api/ponds/{pond_b_id}", headers=hdrs_a).status_code == 403

    # Admin can manage users and basic app settings
    admin_hdrs = _admin_headers()
    assert client.get("/api/auth/users", headers=admin_hdrs).status_code == 200
    settings_resp = client.put(
        "/api/auth/settings",
        json={"do_safe_min": 5.2, "ammonia_safe_max": 0.04},
        headers=admin_hdrs,
    )
    assert settings_resp.status_code == 200
    assert settings_resp.json()["settings"]["do_safe_min"] == "5.2"


def test_multipond_5param_analytics_alerts_growth_and_reports():
    _, hdrs = _register_farmer()
    pond_id = f"pond_{uuid.uuid4().hex[:6]}"

    # 1. Create a custom pond under farmer account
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

    # 3. Verify automatic alert includes affected_parameter, risk_level, remediation_summary
    alerts_resp = client.get(f"/api/alerts?pond_id={pond_id}&status=open", headers=hdrs)
    assert alerts_resp.status_code == 200
    alerts = alerts_resp.json()["alerts"]
    assert len(alerts) >= 1
    assert alerts[0]["affected_parameter"]
    assert alerts[0]["risk_level"]
    assert alerts[0]["remediation_summary"]
    ack = client.post(f"/api/alerts/{alerts[0]['id']}/acknowledge", headers=hdrs)
    assert ack.status_code == 200
    assert ack.json()["alert"]["status"] == "acknowledged"

    # 4. 5-parameter Historical Analytics (daily/weekly/monthly/custom) & Growth Prediction
    for period in ("daily", "weekly", "monthly", "custom"):
        an = client.get(f"/api/analytics/water?pond_id={pond_id}&period={period}", headers=hdrs)
        assert an.status_code == 200
        summary = an.json()["summary"]
        assert summary["total_readings"] >= 1
        assert summary["avg_turbidity"] is not None
        assert summary["avg_temperature"] is not None
        assert summary["avg_ph"] is not None
        assert summary["avg_do"] is not None
        assert summary["avg_ammonia"] is not None

    gr = client.get(f"/api/growth/predict?pond_id={pond_id}&horizon_days=90", headers=hdrs)
    assert gr.status_code == 200
    assert len(gr.json()["forecast_points"]) >= 4

    # 5. Report exports (PDF and CSV with period/range)
    for fmt in ("csv", "pdf"):
        rep = client.get(f"/api/reports/export?pond_id={pond_id}&format={fmt}&period=daily", headers=hdrs)
        assert rep.status_code == 200
        assert len(rep.content) > 100


def test_iot_device_auth_hmac_and_suspicious_monitoring():
    import hashlib
    import hmac
    import time

    _, hdrs = _register_farmer()
    pond_res = client.post(
        "/api/ponds",
        headers=hdrs,
        json={"name": "IoT Test Pond", "species": "Labeo rohita", "area_m2": 1000, "fish_count": 900, "mean_weight_kg": 0.4},
    )
    assert pond_res.status_code == 201
    pond_id = pond_res.json()["pond"]["pond_id"]

    # 1. Register ESP32 device
    dev_res = client.post(
        "/api/iot/devices",
        headers=hdrs,
        json={"pond_id": pond_id, "name": "ESP32-Pond-Sensor", "device_type": "ESP32_WQ_NODE"},
    )
    assert dev_res.status_code == 201
    dev_data = dev_res.json()
    dev_id = dev_data["device"]["device_id"]
    api_key = dev_data["credentials"]["api_key"]
    hmac_secret = dev_data["credentials"]["hmac_secret"]

    # 2. Valid HMAC-SHA256 telemetry ingest
    ts = str(int(time.time()))
    payload = {"temperature": 28.5, "ph": 7.4, "dissolved_oxygen": 5.6, "ammonia": 0.02, "turbidity": 24.0}
    canonical = f"{dev_id}:{ts}:{payload['temperature']}:{payload['ph']}:{payload['dissolved_oxygen']}:{payload['ammonia']}:{payload['turbidity']}"
    sig = hmac.new(hmac_secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()

    ing_ok = client.post(
        "/api/iot/ingest",
        headers={"X-Device-ID": dev_id, "X-Device-Key": api_key, "X-Timestamp": ts, "X-Signature": sig},
        json=payload,
    )
    assert ing_ok.status_code == 200
    assert ing_ok.json()["accepted"] is True

    # 3. Wrong API key -> 401
    ing_bad_key = client.post(
        "/api/iot/ingest",
        headers={"X-Device-ID": dev_id, "X-Device-Key": "wrong_key", "X-Timestamp": ts, "X-Signature": sig},
        json=payload,
    )
    assert ing_bad_key.status_code == 401

    # 4. Out-of-range sensor anomaly spoof -> 422
    ts2 = str(int(time.time()))
    spoof = {"temperature": 199.0, "ph": 7.4, "dissolved_oxygen": 5.6, "ammonia": 0.02, "turbidity": 24.0}
    canon_spoof = f"{dev_id}:{ts2}:{spoof['temperature']}:{spoof['ph']}:{spoof['dissolved_oxygen']}:{spoof['ammonia']}:{spoof['turbidity']}"
    sig_spoof = hmac.new(hmac_secret.encode("utf-8"), canon_spoof.encode("utf-8"), hashlib.sha256).hexdigest()
    ing_spoof = client.post(
        "/api/iot/ingest",
        headers={"X-Device-ID": dev_id, "X-Device-Key": api_key, "X-Timestamp": ts2, "X-Signature": sig_spoof},
        json=spoof,
    )
    assert ing_spoof.status_code == 422

    # 5. Suspicious activity logs capture both events
    act = client.get(f"/api/iot/activity?device_id={dev_id}&suspicious_only=true", headers=hdrs)
    assert act.status_code == 200
    events = {row["event_type"] for row in act.json()["logs"]}
    assert "INVALID_API_KEY" in events
    assert "SENSOR_ANOMALY_SPOOF" in events

    # 6. Software twin simulation endpoint
    sim = client.post(
        "/api/iot/simulate",
        headers=hdrs,
        json={"pond_id": pond_id, "temperature": 29.0, "ph": 7.5, "dissolved_oxygen": 5.4, "ammonia": 0.02, "turbidity": 25.0},
    )
    assert sim.status_code == 200
    assert sim.json()["simulated"] is True
