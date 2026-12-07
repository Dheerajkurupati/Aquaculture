"""
IoT Device Authentication, ESP32 Telemetry Ingestion & Suspicious Activity Monitoring.
"""

import hashlib
import hmac
import secrets
import time
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from aquaculture.api.pond_routes import ensure_pond_access
from aquaculture.auth.security import get_current_user, require_roles
from aquaculture.config import (
    IOT_MAX_TIMESTAMP_SKEW_SECONDS,
    IOT_RATE_LIMIT_MAX_PER_MIN,
)
from aquaculture.database.db import (
    count_recent_device_requests,
    create_iot_device,
    get_iot_device,
    get_pond,
    get_recent_water_readings,
    list_device_activity_logs,
    list_iot_devices,
    log_device_activity,
    save_decision_alert,
    save_water_reading,
    touch_iot_device,
    update_iot_device_status,
)
from aquaculture.water_quality.alerts import evaluate_water_quality_risk

router = APIRouter(prefix="/api/iot", tags=["IoT Hardware & Security"])


class DeviceCreateRequest(BaseModel):
    device_id: Optional[str] = Field(None, min_length=3, max_length=48, pattern=r"^[a-zA-Z0-9_-]+$")
    pond_id: str = Field("pond_1", min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=80)
    device_type: str = Field("ESP32_WQ_NODE", max_length=40)


class DeviceStatusRequest(BaseModel):
    status: str


class IoTTelemetryPayload(BaseModel):
    temperature: float
    ph: float
    dissolved_oxygen: float
    ammonia: float
    turbidity: float
    timestamp: Optional[str] = None
    simulated: bool = False


class SimulateTelemetryRequest(BaseModel):
    pond_id: str = "pond_1"
    device_id: Optional[str] = None
    temperature: float = 28.5
    ph: float = 7.4
    dissolved_oxygen: float = 5.5
    ammonia: float = 0.03
    turbidity: float = 25.0


def _hash_api_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def _detect_sensor_spoof(pond_id: str, payload: IoTTelemetryPayload) -> Optional[str]:
    """Detects physically impossible readings or abrupt tampering jumps."""
    if not (-5.0 <= payload.temperature <= 60.0):
        return f"Physically impossible temperature reading: {payload.temperature} °C"
    if not (0.0 <= payload.ph <= 14.0):
        return f"Out-of-bounds pH reading: {payload.ph}"
    if not (0.0 <= payload.dissolved_oxygen <= 25.0):
        return f"Out-of-bounds Dissolved Oxygen reading: {payload.dissolved_oxygen} mg/L"
    if not (0.0 <= payload.ammonia <= 20.0):
        return f"Out-of-bounds Ammonia reading: {payload.ammonia} mg/L"
    if not (0.0 <= payload.turbidity <= 2000.0):
        return f"Out-of-bounds Turbidity reading: {payload.turbidity} NTU"

    recent = get_recent_water_readings(pond_id, limit=1)
    if recent:
        prev = recent[-1]
        if prev.get("dissolved_oxygen") is not None and abs(payload.dissolved_oxygen - float(prev["dissolved_oxygen"])) > 9.0:
            return f"Suspicious DO jump detected ({prev['dissolved_oxygen']} -> {payload.dissolved_oxygen} mg/L)"
        if prev.get("ph") is not None and abs(payload.ph - float(prev["ph"])) > 4.5:
            return f"Suspicious pH jump detected ({prev['ph']} -> {payload.ph})"
    return None


@router.get("/devices")
def get_devices(
    pond_id: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    if pond_id:
        ensure_pond_access(pond_id, current_user)
        return {"devices": list_iot_devices(pond_id=pond_id)}
    all_devs = list_iot_devices()
    if current_user["role"] == "admin":
        return {"devices": all_devs}
    from aquaculture.database.db import list_ponds
    owned_ids = {p["pond_id"] for p in list_ponds(owner_user_id=current_user["id"])}
    return {"devices": [d for d in all_devs if d.get("pond_id") in owned_ids]}


@router.post("/devices", status_code=status.HTTP_201_CREATED)
def register_device(
    payload: DeviceCreateRequest,
    current_user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    """Registers an ESP32 / IoT sensor node and issues one-time API key + HMAC secret."""
    ensure_pond_access(payload.pond_id, current_user)

    device_id = payload.device_id or f"esp32_{secrets.token_hex(4)}"
    if get_iot_device(device_id):
        raise HTTPException(status_code=409, detail=f"Device '{device_id}' already exists.")

    raw_api_key = f"aq_{secrets.token_urlsafe(24)}"
    hmac_secret = secrets.token_hex(24)

    device = create_iot_device(
        device_id=device_id,
        pond_id=payload.pond_id,
        name=payload.name.strip(),
        device_type=payload.device_type.strip(),
        api_key_hash=_hash_api_key(raw_api_key),
        hmac_secret=hmac_secret,
    )
    log_device_activity(
        device_id=device_id,
        pond_id=payload.pond_id,
        event_type="DEVICE_REGISTERED",
        severity="INFO",
        is_suspicious=False,
        details=f"Registered {payload.device_type} '{payload.name}' for pond '{payload.pond_id}'.",
    )
    return {
        "device": {
            "device_id": device["device_id"],
            "pond_id": device["pond_id"],
            "name": device["name"],
            "device_type": device["device_type"],
            "status": device["status"],
        },
        "credentials": {
            "api_key": raw_api_key,
            "hmac_secret": hmac_secret,
            "note": "Store these credentials securely on your ESP32 firmware; api_key will not be shown again.",
        },
    }


@router.patch("/devices/{device_id}/status")
def set_device_status(
    device_id: str,
    payload: DeviceStatusRequest,
    _admin: Dict[str, Any] = Depends(require_roles("admin")),
):
    if payload.status not in {"active", "revoked", "quarantined"}:
        raise HTTPException(status_code=400, detail="Status must be 'active', 'revoked', or 'quarantined'.")
    device = get_iot_device(device_id)
    if not device:
        raise HTTPException(status_code=404, detail="IoT device not found.")
    updated = update_iot_device_status(device_id, payload.status)
    log_device_activity(
        device_id=device_id,
        pond_id=device["pond_id"],
        event_type="DEVICE_STATUS_CHANGED",
        severity="WARNING" if payload.status != "active" else "INFO",
        is_suspicious=False,
        details=f"Device status set to '{payload.status}'.",
    )
    return {"device": {k: v for k, v in updated.items() if k not in {"api_key_hash", "hmac_secret"}}}  # type: ignore[union-attr]


@router.get("/activity")
def get_activity_logs(
    device_id: Optional[str] = Query(None),
    suspicious_only: bool = Query(False),
    limit: int = Query(100, ge=1, le=500),
    current_user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    logs = list_device_activity_logs(device_id=device_id, suspicious_only=suspicious_only, limit=limit)
    if current_user["role"] != "admin":
        from aquaculture.database.db import list_ponds
        owned_ids = {p["pond_id"] for p in list_ponds(owner_user_id=current_user["id"])}
        logs = [l for l in logs if l.get("pond_id") in owned_ids]
    suspicious_count = sum(1 for item in logs if item.get("is_suspicious"))
    return {"logs": logs, "suspicious_count": suspicious_count}


@router.post("/ingest")
def ingest_iot_telemetry(
    payload: IoTTelemetryPayload,
    request: Request,
    x_device_id: Optional[str] = Header(None, alias="X-Device-ID"),
    x_device_key: Optional[str] = Header(None, alias="X-Device-Key"),
    x_timestamp: Optional[str] = Header(None, alias="X-Timestamp"),
    x_signature: Optional[str] = Header(None, alias="X-Signature"),
):
    """
    ESP32 / Hardware-ready telemetry ingestion endpoint.
    Authenticates device via X-Device-ID + X-Device-Key (and optional HMAC X-Signature + X-Timestamp),
    checks for suspicious rate spikes or spoofed sensor jumps, persists readings, and fires alerts.
    """
    client_ip = request.client.host if request.client else "unknown"

    if not x_device_id or not x_device_key:
        log_device_activity(
            device_id=x_device_id or "MISSING_ID",
            ip_address=client_ip,
            event_type="MISSING_CREDENTIALS",
            severity="CRITICAL",
            is_suspicious=True,
            details="Attempted /api/iot/ingest without X-Device-ID or X-Device-Key.",
        )
        raise HTTPException(status_code=401, detail="Missing X-Device-ID or X-Device-Key header.")

    device = get_iot_device(x_device_id)
    if not device:
        log_device_activity(
            device_id=x_device_id,
            ip_address=client_ip,
            event_type="UNKNOWN_DEVICE",
            severity="CRITICAL",
            is_suspicious=True,
            details=f"Unregistered device ID '{x_device_id}' attempted ingestion.",
        )
        raise HTTPException(status_code=401, detail="Unknown IoT device.")

    pond_id = device["pond_id"]

    if device["status"] != "active":
        log_device_activity(
            device_id=x_device_id,
            pond_id=pond_id,
            ip_address=client_ip,
            event_type="BLOCKED_DEVICE_ATTEMPT",
            severity="CRITICAL",
            is_suspicious=True,
            details=f"Device in '{device['status']}' state attempted to send telemetry.",
        )
        raise HTTPException(status_code=403, detail=f"Device is {device['status']}.")

    if not hmac.compare_digest(_hash_api_key(x_device_key), device["api_key_hash"]):
        log_device_activity(
            device_id=x_device_id,
            pond_id=pond_id,
            ip_address=client_ip,
            event_type="INVALID_API_KEY",
            severity="CRITICAL",
            is_suspicious=True,
            details="Invalid X-Device-Key presented during IoT ingestion.",
        )
        raise HTTPException(status_code=401, detail="Invalid device API key.")

    # Optional HMAC-SHA256 replay/tamper verification when hardware sends X-Timestamp & X-Signature
    if x_signature is not None or x_timestamp is not None:
        if not x_signature or not x_timestamp:
            log_device_activity(
                device_id=x_device_id,
                pond_id=pond_id,
                ip_address=client_ip,
                event_type="HMAC_HEADER_INCOMPLETE",
                severity="CRITICAL",
                is_suspicious=True,
                details="Partial HMAC headers supplied.",
            )
            raise HTTPException(status_code=401, detail="Both X-Timestamp and X-Signature are required.")
        try:
            ts_int = int(x_timestamp)
        except ValueError:
            raise HTTPException(status_code=400, detail="X-Timestamp must be Unix epoch seconds.")
        if abs(int(time.time()) - ts_int) > IOT_MAX_TIMESTAMP_SKEW_SECONDS:
            log_device_activity(
                device_id=x_device_id,
                pond_id=pond_id,
                ip_address=client_ip,
                event_type="REPLAY_TIMESTAMP_SKEW",
                severity="CRITICAL",
                is_suspicious=True,
                details=f"Stale/replayed timestamp {ts_int} exceeded skew window.",
            )
            raise HTTPException(status_code=401, detail="Timestamp outside allowed window (possible replay).")

        canonical = (
            f"{x_device_id}:{x_timestamp}:{payload.temperature}:{payload.ph}:"
            f"{payload.dissolved_oxygen}:{payload.ammonia}:{payload.turbidity}"
        )
        expected_sig = hmac.new(
            device["hmac_secret"].encode("utf-8"),
            canonical.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected_sig, x_signature):
            log_device_activity(
                device_id=x_device_id,
                pond_id=pond_id,
                ip_address=client_ip,
                event_type="HMAC_SIGNATURE_MISMATCH",
                severity="CRITICAL",
                is_suspicious=True,
                details="HMAC signature verification failed.",
            )
            raise HTTPException(status_code=401, detail="Invalid HMAC signature.")

    # Rate-spike detection
    recent_count = count_recent_device_requests(x_device_id, window_seconds=60)
    if recent_count >= IOT_RATE_LIMIT_MAX_PER_MIN:
        log_device_activity(
            device_id=x_device_id,
            pond_id=pond_id,
            ip_address=client_ip,
            event_type="RATE_LIMIT_SPIKE",
            severity="WARNING",
            is_suspicious=True,
            details=f"Device exceeded {IOT_RATE_LIMIT_MAX_PER_MIN} requests/min ({recent_count} hits).",
        )
        raise HTTPException(status_code=429, detail="Device rate limit exceeded.")

    # Physically impossible / spoofing check
    spoof_reason = _detect_sensor_spoof(pond_id, payload)
    if spoof_reason:
        log_device_activity(
            device_id=x_device_id,
            pond_id=pond_id,
            ip_address=client_ip,
            event_type="SENSOR_ANOMALY_SPOOF",
            severity="WARNING",
            is_suspicious=True,
            details=spoof_reason,
        )
        raise HTTPException(status_code=422, detail=spoof_reason)

    # Persist valid telemetry reading
    source_tag = "iot_simulator" if payload.simulated else "iot_esp32"
    reading_id = save_water_reading(
        pond_id=pond_id,
        temperature=payload.temperature,
        ph=payload.ph,
        dissolved_oxygen=payload.dissolved_oxygen,
        ammonia=payload.ammonia,
        turbidity=payload.turbidity,
        timestamp=payload.timestamp,
        source=source_tag,
    )
    touch_iot_device(x_device_id, client_ip)
    log_device_activity(
        device_id=x_device_id,
        pond_id=pond_id,
        ip_address=client_ip,
        event_type="INGEST_SUCCESS",
        severity="INFO",
        is_suspicious=False,
        details=f"Ingested {source_tag} packet (DO={payload.dissolved_oxygen}, NH3={payload.ammonia}).",
    )

    # Evaluate water quality & auto-persist alert if abnormal
    wq_risk = evaluate_water_quality_risk(
        temperature=payload.temperature,
        ph=payload.ph,
        dissolved_oxygen=payload.dissolved_oxygen,
        ammonia=payload.ammonia,
        turbidity=payload.turbidity,
    )
    alert_id = None
    if wq_risk.get("overall_status") != "OPTIMAL":
        summary = "; ".join(wq_risk.get("remediation_actions", [])[:3]) or "Abnormal water telemetry detected."
        params = ", ".join(a.get("parameter", "Water") for a in wq_risk.get("active_alerts", [])) or "Water Quality"
        alert_id = save_decision_alert(
            pond_id=pond_id,
            advisory_level=wq_risk.get("overall_status", "ATTENTION"),
            composite_risk_score=int(wq_risk.get("risk_score_points", 0)),
            active_alerts_count=len(wq_risk.get("active_alerts", [])),
            remediation_summary=summary,
            alert_source=source_tag,
            affected_parameter=params,
            risk_level=wq_risk.get("overall_status", "ATTENTION"),
        )

    return {
        "accepted": True,
        "reading_id": reading_id,
        "pond_id": pond_id,
        "device_id": x_device_id,
        "water_quality_status": wq_risk.get("overall_status"),
        "risk_score": wq_risk.get("risk_score_points", 0),
        "alert_created_id": alert_id,
    }


@router.post("/simulate")
def simulate_iot_reading(
    payload: SimulateTelemetryRequest,
    request: Request,
    current_user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    """
    Simulates an ESP32 telemetry packet from the dashboard using the same validation,
    risk evaluation, and automatic alert pipeline as real hardware.
    """
    ensure_pond_access(payload.pond_id, current_user)

    client_ip = request.client.host if request.client else "127.0.0.1"
    device_id = payload.device_id or "virtual_esp32_sim"

    reading_id = save_water_reading(
        pond_id=payload.pond_id,
        temperature=payload.temperature,
        ph=payload.ph,
        dissolved_oxygen=payload.dissolved_oxygen,
        ammonia=payload.ammonia,
        turbidity=payload.turbidity,
        source="iot_simulator",
    )
    log_device_activity(
        device_id=device_id,
        pond_id=payload.pond_id,
        ip_address=client_ip,
        event_type="SIMULATED_INGEST",
        severity="INFO",
        is_suspicious=False,
        details=f"Simulated by {current_user['username']} (DO={payload.dissolved_oxygen}, NH3={payload.ammonia}).",
    )

    wq_risk = evaluate_water_quality_risk(
        temperature=payload.temperature,
        ph=payload.ph,
        dissolved_oxygen=payload.dissolved_oxygen,
        ammonia=payload.ammonia,
        turbidity=payload.turbidity,
    )
    alert_id = None
    if wq_risk.get("overall_status") != "OPTIMAL":
        summary = "; ".join(wq_risk.get("remediation_actions", [])[:3]) or "Abnormal simulated water telemetry."
        params = ", ".join(a.get("parameter", "Water") for a in wq_risk.get("active_alerts", [])) or "Water Quality"
        alert_id = save_decision_alert(
            pond_id=payload.pond_id,
            advisory_level=wq_risk.get("overall_status", "ATTENTION"),
            composite_risk_score=int(wq_risk.get("risk_score_points", 0)),
            active_alerts_count=len(wq_risk.get("active_alerts", [])),
            remediation_summary=summary,
            alert_source="iot_simulator",
            affected_parameter=params,
            risk_level=wq_risk.get("overall_status", "ATTENTION"),
        )

    return {
        "simulated": True,
        "reading_id": reading_id,
        "pond_id": payload.pond_id,
        "water_quality_status": wq_risk.get("overall_status"),
        "risk_score": wq_risk.get("risk_score_points", 0),
        "active_alerts": wq_risk.get("active_alerts", []),
        "alert_created_id": alert_id,
    }
