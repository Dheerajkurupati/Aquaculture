"""
FastAPI Backend Application for Aquaculture AI Decision Support System.

Exposes RESTful endpoints for:
- Health and status
- Water quality validation, analysis, and forecasting
- Fish object detection and count estimation
- Fish health abnormality classification
- Multi-modal decision support
"""

from fastapi import Depends, FastAPI, UploadFile, File, Form, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
from pathlib import Path
import shutil
import tempfile
import cv2
import pandas as pd
import numpy as np
import base64

from aquaculture.config import APP_ENV, API_HOST, API_PORT, PROJECT_ROOT, SAMPLE_DATA_DIR
from fastapi.staticfiles import StaticFiles
from aquaculture.auth.security import get_current_user, require_roles
from aquaculture.water_quality.validation import validate_single_reading, validate_water_csv
from aquaculture.water_quality.alerts import evaluate_water_quality_risk
from aquaculture.water_quality.prediction import forecast_next_reading, train_baseline_forecaster
from aquaculture.water_quality.analysis import compute_water_summary_metrics
from aquaculture.vision.detection import detect_fish_in_image
from aquaculture.vision.counting import count_fish_in_video
from aquaculture.vision.disease import classify_fish_health
from aquaculture.vision.biomass import calculate_pond_biomass, calculate_feed_recommendation
from aquaculture.decision.rules import generate_smart_decision_support
from aquaculture.database.db import (
    init_db,
    get_pond,
    save_water_reading,
    get_recent_water_readings,
    save_vision_analysis,
    get_recent_vision_analyses,
    save_decision_alert,
)
from aquaculture.api.auth_routes import router as auth_router
from aquaculture.api.pond_routes import ensure_pond_access, router as pond_router
# IoT hardware router — uncomment when connecting ESP32 sensors
# from aquaculture.api.iot_routes import router as iot_router
from aquaculture.api.analytics_routes import router as analytics_router

# Initialize database
init_db()

app = FastAPI(
    title="Aquaculture AI Decision Support API",
    description="Backend inference and decision support service for smart aquaculture monitoring.",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register modular enterprise routers
app.include_router(auth_router)
app.include_router(pond_router)
# app.include_router(iot_router)  # Deferred until hardware integration
app.include_router(analytics_router)

# Pydantic Schemas
class WaterReadingInput(BaseModel):
    pond_id: str = "pond_1"
    temperature: Optional[float] = Field(None, description="Water temperature in °C")
    ph: Optional[float] = Field(None, description="Water pH (0-14)")
    dissolved_oxygen: Optional[float] = Field(None, description="Dissolved oxygen in mg/L")
    ammonia: Optional[float] = Field(None, description="Ammonia TAN in mg/L")
    turbidity: Optional[float] = Field(None, description="Turbidity in NTU or cm")
    timestamp: Optional[str] = None

class BiomassFeedInput(BaseModel):
    fish_count: int = Field(..., ge=1)
    mean_weight_kg: float = Field(..., gt=0.0)
    life_stage: str = "growout"
    water_temperature_c: Optional[float] = None
    dissolved_oxygen_mg_l: Optional[float] = None

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "app_env": APP_ENV,
        "service": "Aquaculture AI Backend API",
        "supported_modules": ["Fish Detection", "Disease Classification", "Water Quality Analytics", "Decision Support"]
    }

@app.post("/api/water-quality/validate")
def validate_water(
    reading: WaterReadingInput,
    current_user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    ensure_pond_access(reading.pond_id, current_user)
    res = validate_single_reading(
        temperature=reading.temperature,
        ph=reading.ph,
        dissolved_oxygen=reading.dissolved_oxygen,
        ammonia=reading.ammonia,
        turbidity=reading.turbidity,
        timestamp=reading.timestamp,
        pond_id=reading.pond_id
    )
    if res["is_valid"]:
        # Persist to database
        val = res["validated_readings"]
        save_water_reading(
            pond_id=val["pond_id"],
            temperature=val["temperature"],
            ph=val["ph"],
            dissolved_oxygen=val["dissolved_oxygen"],
            ammonia=val["ammonia"],
            turbidity=val["turbidity"],
            timestamp=val["timestamp"],
            source="manual_entry"
        )
    return res

@app.post("/api/water-quality/risk")
def get_water_risk(
    reading: WaterReadingInput,
    _user: Dict[str, Any] = Depends(get_current_user),
):
    return evaluate_water_quality_risk(
        temperature=reading.temperature,
        ph=reading.ph,
        dissolved_oxygen=reading.dissolved_oxygen,
        ammonia=reading.ammonia,
        turbidity=reading.turbidity
    )

@app.post("/api/fish/detect")
async def detect_fish(
    file: UploadFile = File(...),
    confidence_threshold: float = Form(0.35),
    _user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img_bgr is None:
        raise HTTPException(status_code=400, detail="Invalid or unreadable image file.")

    det_res = detect_fish_in_image(img_bgr, confidence_threshold=confidence_threshold)
    if "error" in det_res:
        raise HTTPException(status_code=400, detail=det_res["error"])

    # Do not return large raw binary image over json; return detections and count
    return {
        "success": True,
        "fish_count": det_res["fish_count"],
        "mean_confidence": det_res["mean_confidence"],
        "detections": det_res["detections"],
        "image_dimensions": det_res["image_dimensions"]
    }

@app.post("/api/fish/classify")
async def classify_health(
    file: UploadFile = File(...),
    confidence_threshold: float = Form(0.60),
    _user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img_bgr is None:
        raise HTTPException(status_code=400, detail="Invalid or unreadable image file.")

    res = classify_fish_health(img_bgr, confidence_threshold=confidence_threshold)
    return res

@app.post("/api/decision/recommend")
def get_decision_recommendation(
    reading: WaterReadingInput,
    fish_count: int = 0,
    disease_class: str = "Healthy Fish",
    disease_confidence: float = 0.0,
    mean_weight_kg: Optional[float] = None,
    _user: Dict[str, Any] = Depends(get_current_user),
):
    water_dict = {
        "temperature": reading.temperature,
        "ph": reading.ph,
        "dissolved_oxygen": reading.dissolved_oxygen,
        "ammonia": reading.ammonia,
        "turbidity": reading.turbidity
    }
    vision_dict = {
        "fish_count": fish_count,
        "disease_prediction": disease_class,
        "disease_confidence": disease_confidence,
        "disease_inconclusive": disease_confidence < 0.60
    }
    return generate_smart_decision_support(
        water_readings=water_dict,
        vision_results=vision_dict,
        calibrated_mean_weight_kg=mean_weight_kg
    )

@app.get("/api/records/water")
def get_water_records(
    pond_id: str = "pond_1",
    limit: int = 50,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    ensure_pond_access(pond_id, current_user)
    return get_recent_water_readings(pond_id, limit=limit)

@app.get("/api/presets")
def get_presets():
    """Returns curated preset scenarios for rapid demonstration."""
    return [
        {
            "id": "optimal",
            "name": "🟢 Optimal Pond (Healthy Fish & Safe Water)",
            "filename": "pond_fish_group_8.jpg",
            "image_url": "/sample-images/pond_fish_group_8.jpg",
            "temperature": 28.5,
            "ph": 7.4,
            "dissolved_oxygen": 6.5,
            "ammonia": 0.02,
            "turbidity": 25.0,
            "description": "Safe conditions: Clean water, safe DO (> 6.0 mg/L), trace ammonia (< 0.05 mg/L), healthy active carps."
        },
        {
            "id": "emergency",
            "name": "🔴 Emergency Risk (Hypoxia & High Ammonia)",
            "filename": "pond_fish_cluster_25.jpg",
            "image_url": "/sample-images/pond_fish_cluster_25.jpg",
            "temperature": 31.0,
            "ph": 8.7,
            "dissolved_oxygen": 2.2,
            "ammonia": 0.18,
            "turbidity": 55.0,
            "description": "Critical compound hazard: Low DO (< 3.0 mg/L) + Toxic Ammonia (> 0.05 mg/L). Tests emergency aerator alerts and automated feeding halt."
        },
        {
            "id": "moderate",
            "name": "🟡 Moderate Density (15 Fish, Low DO)",
            "filename": "pond_fish_group_15.jpg",
            "image_url": "/sample-images/pond_fish_group_15.jpg",
            "temperature": 29.5,
            "ph": 7.6,
            "dissolved_oxygen": 3.4,
            "ammonia": 0.04,
            "turbidity": 38.0,
            "description": "Suboptimal warning state: Moderate biomass with borderline dissolved oxygen requiring supplemental aeration."
        },
        {
            "id": "clear",
            "name": "💧 Low Density Nursery (Clear Water)",
            "filename": "pond_fish_clear_4.jpg",
            "image_url": "/sample-images/pond_fish_clear_4.jpg",
            "temperature": 27.0,
            "ph": 7.2,
            "dissolved_oxygen": 5.8,
            "ammonia": 0.01,
            "turbidity": 18.0,
            "description": "Clear nursery pond conditions with excellent visibility and optimal water stability."
        }
    ]

@app.post("/api/analyze-full")
async def analyze_full(
    file: Optional[UploadFile] = File(None),
    sample_name: Optional[str] = Form(None),
    pond_id: str = Form("pond_1"),
    temperature: float = Form(28.5),
    ph: float = Form(7.4),
    dissolved_oxygen: float = Form(5.5),
    ammonia: float = Form(0.03),
    turbidity: float = Form(25.0),
    mean_weight_kg: float = Form(0.35),
    confidence_threshold: float = Form(0.30),
    current_user: Dict[str, Any] = Depends(require_roles("admin", "farmer")),
):
    """
    Unified full-system multi-modal analysis endpoint:
    - Runs YOLOv8 finfish detection and counting
    - Runs MobileNetV3 disease screening
    - Evaluates 5-parameter water quality risk against ICAR/FAO standards
    - Computes smart advisory, emergency aerator triggers, and feed recommendations
    - Persists water reading, vision analysis, and automatic alerts scoped to pond_id
    """
    import time
    start_time = time.time()

    ensure_pond_access(pond_id, current_user)
    
    img_bgr = None
    if file is not None and file.filename:
        contents = await file.read()
        if len(contents) > 0:
            nparr = np.frombuffer(contents, np.uint8)
            img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    elif sample_name:
        sample_path = PROJECT_ROOT / "data" / "sample" / "fish_images" / sample_name
        if sample_path.exists():
            img_bgr = cv2.imread(str(sample_path))

    fish_count = 0
    mean_confidence = 0.0
    detections = []
    img_dims = {"width": 640, "height": 480}
    disease_class = "Healthy Fish"
    disease_conf = 0.0
    disease_inconclusive = False
    vision_latency = 0.0
    annotated_image_b64 = None

    if img_bgr is not None:
        img_dims = {"width": int(img_bgr.shape[1]), "height": int(img_bgr.shape[0])}
        det_res = detect_fish_in_image(img_bgr, confidence_threshold=confidence_threshold)
        if "error" not in det_res:
            fish_count = int(det_res.get("fish_count", 0))
            mean_confidence = float(det_res.get("mean_confidence", 0.0))
            detections = det_res.get("detections", [])
            vision_latency = float(det_res.get("latency_ms", 0.0))
            if det_res.get("annotated_image_bgr") is not None:
                _, buf = cv2.imencode(".jpg", det_res["annotated_image_bgr"], [cv2.IMWRITE_JPEG_QUALITY, 90])
                annotated_image_b64 = f"data:image/jpeg;base64,{base64.b64encode(buf).decode('utf-8')}"
        
        disease_res = classify_fish_health(img_bgr, confidence_threshold=0.55)
        disease_class = disease_res.get("predicted_class", "Healthy Fish")
        disease_conf = float(disease_res.get("confidence", 0.0))
        disease_inconclusive = bool(disease_res.get("inconclusive", False))

    est_biomass = round(fish_count * mean_weight_kg, 2)

    water_dict = {
        "temperature": temperature,
        "ph": ph,
        "dissolved_oxygen": dissolved_oxygen,
        "ammonia": ammonia,
        "turbidity": turbidity
    }
    
    wq_risk = evaluate_water_quality_risk(
        temperature=temperature,
        ph=ph,
        dissolved_oxygen=dissolved_oxygen,
        ammonia=ammonia,
        turbidity=turbidity
    )

    decision = generate_smart_decision_support(
        water_readings=water_dict,
        vision_results={
            "fish_count": fish_count,
            "disease_prediction": disease_class,
            "disease_confidence": disease_conf,
            "disease_inconclusive": disease_inconclusive
        },
        calibrated_mean_weight_kg=mean_weight_kg
    )

    feed = calculate_feed_recommendation(
        total_biomass_kg=est_biomass if est_biomass > 0 else 250.0,
        water_temperature_c=temperature,
        dissolved_oxygen_mg_l=dissolved_oxygen
    )

    # Persist water reading, vision analysis, and automatic alert if abnormal
    try:
        save_water_reading(
            pond_id=pond_id,
            temperature=temperature,
            ph=ph,
            dissolved_oxygen=dissolved_oxygen,
            ammonia=ammonia,
            turbidity=turbidity,
            source="dashboard_full_analysis"
        )
        if img_bgr is not None:
            save_vision_analysis(
                pond_id=pond_id,
                fish_count=fish_count,
                mean_confidence=mean_confidence,
                disease_class=disease_class,
                disease_confidence=disease_conf,
                is_inconclusive=disease_inconclusive,
                estimated_biomass_kg=est_biomass,
            )
        if decision.get("advisory_level") != "OPTIMAL_NORMAL" or wq_risk.get("overall_status") != "OPTIMAL":
            actions_list = decision.get("prioritized_action_items", [])
            summary = "; ".join(actions_list[:3]) if actions_list else "Abnormal pond condition detected."
            affected_params = [a.get("parameter", "Water") for a in wq_risk.get("active_alerts", [])]
            if disease_class != "Healthy Fish" and not disease_inconclusive:
                affected_params.append(f"Fish Health ({disease_class})")
            param_label = ", ".join(affected_params) if affected_params else "Water & Health"
            adv = decision.get("advisory_level", "ATTENTION_ADVISED")
            risk_lvl = "CRITICAL" if "CRITICAL" in adv else ("HIGH" if "HIGH" in adv else "ATTENTION")
            save_decision_alert(
                pond_id=pond_id,
                advisory_level=adv,
                composite_risk_score=int(decision.get("composite_risk_score", 0)),
                active_alerts_count=len(wq_risk.get("active_alerts", [])),
                remediation_summary=summary,
                alert_source="dashboard_full_analysis",
                affected_parameter=param_label,
                risk_level=risk_lvl,
            )
    except Exception:
        pass

    total_latency_ms = round((time.time() - start_time) * 1000, 1)

    return {
        "success": True,
        "pond_id": pond_id,
        "vision": {
            "fish_count": fish_count,
            "mean_confidence": round(mean_confidence * 100, 1),
            "detections": detections,
            "annotated_image_base64": annotated_image_b64,
            "image_dimensions": img_dims,
            "latency_ms": vision_latency,
            "disease_class": disease_class,
            "disease_confidence": round(disease_conf * 100, 1),
            "disease_inconclusive": disease_inconclusive,
            "estimated_biomass_kg": est_biomass,
            "mean_weight_kg": mean_weight_kg
        },
        "water_quality": {
            "temperature": temperature,
            "ph": ph,
            "dissolved_oxygen": dissolved_oxygen,
            "ammonia": ammonia,
            "turbidity": turbidity,
            "risk_score": wq_risk.get("risk_score_points", 0),
            "overall_status": wq_risk.get("overall_status", "OPTIMAL"),
            "risk_factors": wq_risk.get("risk_factors", []),
            "alerts": wq_risk.get("active_alerts", []),
            "remediation_actions": wq_risk.get("remediation_actions", [])
        },
        "decision": {
            "advisory_level": decision.get("advisory_level", "OPTIMAL_NORMAL"),
            "banner": decision.get("banner", "✅ POND STATUS NORMAL"),
            "banner_color": decision.get("banner_color", "#10B981"),
            "composite_risk_score": decision.get("composite_risk_score", 0),
            "identified_risk_factors": decision.get("identified_risk_factors", []),
            "prioritized_actions": decision.get("prioritized_action_items", decision.get("prioritized_actions", [])),
            "aerator_triggered": bool(dissolved_oxygen < 3.0 or ammonia > 0.05),
            "explanations": decision.get("scientific_explanations", decision.get("explanations", []))
        },
        "feed": {
            "daily_feed_kg": float(feed.get("suggested_daily_feed_kg", 0.0)),
            "feeding_rate_percent": float(feed.get("effective_feeding_rate_percent", 0.0)),
            "feed_halted": bool(feed.get("suggested_daily_feed_kg", 0.0) == 0.0 or any("Halt" in a or "halt" in a for a in feed.get("environmental_adjustments", []))),
            "environmental_adjustments": feed.get("environmental_adjustments", []),
            "guidelines": feed.get("feeding_guidelines", [])
        },
        "performance": {
            "total_latency_ms": total_latency_ms
        }
    }

# ----------------- STATIC MOUNTS -----------------
sample_images_dir = PROJECT_ROOT / "data" / "sample" / "fish_images"
if sample_images_dir.exists():
    app.mount("/sample-images", StaticFiles(directory=str(sample_images_dir)), name="sample_images")

frontend_dir = PROJECT_ROOT / "frontend"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")

