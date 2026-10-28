"""
FastAPI Backend Application for Aquaculture AI Decision Support System.

Exposes RESTful endpoints for:
- Health and status
- Water quality validation, analysis, and forecasting
- Fish object detection and count estimation
- Fish health abnormality classification
- Multi-modal decision support
"""

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
from pathlib import Path
import shutil
import tempfile
import cv2
import pandas as pd
import numpy as np

from aquaculture.config import APP_ENV, API_HOST, API_PORT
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
    save_water_reading,
    get_recent_water_readings,
    save_vision_analysis,
    get_recent_vision_analyses
)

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
def validate_water(reading: WaterReadingInput):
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
def get_water_risk(reading: WaterReadingInput):
    return evaluate_water_quality_risk(
        temperature=reading.temperature,
        ph=reading.ph,
        dissolved_oxygen=reading.dissolved_oxygen,
        ammonia=reading.ammonia,
        turbidity=reading.turbidity
    )

@app.post("/api/fish/detect")
async def detect_fish(file: UploadFile = File(...), confidence_threshold: float = Form(0.35)):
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
async def classify_health(file: UploadFile = File(...), confidence_threshold: float = Form(0.60)):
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
    mean_weight_kg: Optional[float] = None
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
def get_water_records(pond_id: str = "pond_1", limit: int = 50):
    return get_recent_water_readings(pond_id, limit=limit)
