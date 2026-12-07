"""
Multi-Pond Management & Automatic Alerts API Router (Account-Scoped).
"""

import re
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from aquaculture.auth.security import get_current_user, require_roles
from aquaculture.database.db import (
    create_pond,
    delete_pond,
    get_pond,
    get_recent_vision_analyses,
    get_recent_water_readings,
    list_alerts,
    list_ponds,
    update_alert_status,
    update_pond,
)
from aquaculture.water_quality.alerts import evaluate_water_quality_risk

router = APIRouter(tags=["Multi-Pond Management & Alerts"])


class PondCreateRequest(BaseModel):
    pond_id: Optional[str] = Field(None, min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=100)
    species: str = Field("Rohu (Labeo rohita)", min_length=2, max_length=80)
    volume_liters: float = Field(50000.0, gt=0)
    location: str = Field("Main Farm Sector", max_length=100)
    stocking_count: int = Field(1000, ge=1)
    initial_mean_weight_kg: float = Field(0.05, gt=0.0, le=20.0)
    stocked_at: Optional[str] = None


class PondUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    species: Optional[str] = Field(None, min_length=2, max_length=80)
    volume_liters: Optional[float] = Field(None, gt=0)
    location: Optional[str] = Field(None, max_length=100)
    stocking_count: Optional[int] = Field(None, ge=1)
    initial_mean_weight_kg: Optional[float] = Field(None, gt=0.0, le=20.0)
    status: Optional[str] = None


def _slugify_pond_id(name: str, user_id: int) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:22] or "pond"
    return f"u{user_id}_{slug}_{uuid.uuid4().hex[:4]}"


def ensure_pond_access(pond_id: str, user: Dict[str, Any]) -> Dict[str, Any]:
    """Verifies pond exists and belongs to the current farmer (or user is admin)."""
    pond = get_pond(pond_id)
    if not pond:
        raise HTTPException(status_code=404, detail=f"Pond '{pond_id}' not found.")
    if user["role"] != "admin" and pond.get("owner_user_id") != user["id"]:
        raise HTTPException(status_code=403, detail="You do not have access to this pond.")
    return pond


@router.get("/api/ponds")
def get_all_ponds(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Lists ponds belonging to the authenticated farmer (or all ponds for admin)."""
    owner_filter = None if current_user["role"] == "admin" else current_user["id"]
    ponds = list_ponds(owner_user_id=owner_filter)
    enriched = []
    for p in ponds:
        pid = p["pond_id"]
        recent_water = get_recent_water_readings(pid, limit=1)
        recent_vision = get_recent_vision_analyses(pid, limit=1)
        open_alerts = list_alerts(pond_id=pid, status="open", limit=50)

        latest_w = recent_water[-1] if recent_water else None
        risk_status = "NORMAL"
        if open_alerts:
            top_level = str(open_alerts[0].get("risk_level") or open_alerts[0].get("advisory_level") or "HIGH").upper()
            risk_status = "CRITICAL" if "CRITICAL" in top_level else ("HIGH" if "HIGH" in top_level else "ATTENTION")
        elif latest_w:
            wq = evaluate_water_quality_risk(
                temperature=latest_w.get("temperature"),
                ph=latest_w.get("ph"),
                dissolved_oxygen=latest_w.get("dissolved_oxygen"),
                ammonia=latest_w.get("ammonia"),
                turbidity=latest_w.get("turbidity"),
            )
            risk_status = wq.get("overall_status", "OPTIMAL")
            if risk_status == "OPTIMAL":
                risk_status = "NORMAL"

        enriched.append({
            **p,
            "latest_water": latest_w,
            "latest_vision": recent_vision[0] if recent_vision else None,
            "open_alerts_count": len(open_alerts),
            "risk_status": risk_status,
        })
    return {"ponds": enriched}


@router.post("/api/ponds", status_code=status.HTTP_201_CREATED)
def add_pond(
    payload: PondCreateRequest,
    current_user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    """Creates a new pond owned by the authenticated farmer."""
    pid = payload.pond_id.strip() if payload.pond_id else _slugify_pond_id(payload.name, current_user["id"])
    if not re.match(r"^[a-zA-Z0-9_-]+$", pid):
        raise HTTPException(status_code=400, detail="pond_id may only contain letters, numbers, underscores, and hyphens.")
    if get_pond(pid):
        raise HTTPException(status_code=409, detail=f"Pond '{pid}' already exists.")

    created = create_pond(
        pond_id=pid,
        name=payload.name.strip(),
        species=payload.species.strip(),
        volume_liters=payload.volume_liters,
        location=payload.location.strip(),
        stocking_count=payload.stocking_count,
        initial_mean_weight_kg=payload.initial_mean_weight_kg,
        stocked_at=payload.stocked_at,
        owner_user_id=current_user["id"],
    )
    return {"pond": created}


@router.get("/api/ponds/{pond_id}")
def get_pond_detail(pond_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    pond = ensure_pond_access(pond_id, current_user)
    return {
        "pond": pond,
        "recent_water": get_recent_water_readings(pond_id, limit=25),
        "recent_vision": get_recent_vision_analyses(pond_id, limit=10),
        "open_alerts": list_alerts(pond_id=pond_id, status="open", limit=20),
    }


@router.put("/api/ponds/{pond_id}")
def edit_pond(
    pond_id: str,
    payload: PondUpdateRequest,
    current_user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    ensure_pond_access(pond_id, current_user)
    updated = update_pond(pond_id, payload.model_dump())
    return {"pond": updated}


@router.delete("/api/ponds/{pond_id}")
def remove_pond(
    pond_id: str,
    current_user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    ensure_pond_access(pond_id, current_user)
    owner_filter = None if current_user["role"] == "admin" else current_user["id"]
    if len(list_ponds(owner_user_id=owner_filter)) <= 1:
        raise HTTPException(status_code=400, detail="Cannot delete your only remaining pond.")
    delete_pond(pond_id)
    return {"deleted": True, "pond_id": pond_id}


@router.get("/api/alerts")
def get_alerts(
    pond_id: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(100, ge=1, le=500),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Returns persisted water-quality and fish-health alerts scoped to the user's ponds."""
    if pond_id:
        ensure_pond_access(pond_id, current_user)
    owner_filter = None if current_user["role"] == "admin" else current_user["id"]
    alerts = list_alerts(pond_id=pond_id, status=status_filter, limit=limit, owner_user_id=owner_filter)
    return {"alerts": alerts, "count": len(alerts)}


def _get_alert_with_access(alert_id: int, user: Dict[str, Any]) -> Dict[str, Any]:
    owner_filter = None if user["role"] == "admin" else user["id"]
    all_user_alerts = list_alerts(limit=500, owner_user_id=owner_filter)
    for a in all_user_alerts:
        if a["id"] == alert_id:
            return a
    raise HTTPException(status_code=404, detail="Alert not found or access denied.")


@router.post("/api/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: int,
    current_user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    _get_alert_with_access(alert_id, current_user)
    updated = update_alert_status(alert_id, "acknowledged", current_user["username"])
    return {"alert": updated}


@router.post("/api/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: int,
    current_user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    _get_alert_with_access(alert_id, current_user)
    updated = update_alert_status(alert_id, "resolved", current_user["username"])
    return {"alert": updated}
