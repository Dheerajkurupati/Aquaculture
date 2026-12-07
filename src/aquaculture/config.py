"""
Core Configuration Module for Aquaculture AI Decision Support System.

Centralizes paths, water-quality thresholds, feeding rates, model configurations,
and application settings.
"""

from pathlib import Path
import os

# Ensure Ultralytics writes cache/settings to safe writable directory
os.environ.setdefault("YOLO_CONFIG_DIR", "/tmp/ultralytics")

# Base paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
SAMPLE_DATA_DIR = DATA_DIR / "sample"
MANIFESTS_DIR = DATA_DIR / "manifests"

MODELS_DIR = PROJECT_ROOT / "models"
CHECKPOINTS_DIR = MODELS_DIR / "checkpoints"
METADATA_DIR = MODELS_DIR / "metadata"
DOCS_DIR = PROJECT_ROOT / "docs"

# Application Settings
APP_ENV = os.getenv("APP_ENV", "development")
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", 8000))
DASHBOARD_PORT = int(os.getenv("DASHBOARD_PORT", 8501))
DATABASE_PATH = DATA_DIR / "aquaculture.db"

# Upload and Security Constraints (MacBook M3 resource safe)
MAX_IMAGE_SIZE_MB = 15
MAX_VIDEO_SIZE_MB = 100
MAX_CSV_SIZE_MB = 25
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv"}
ALLOWED_DATA_EXTENSIONS = {".csv"}

# Documented Aquaculture Water Quality Thresholds
# Standard ranges primarily referenced from FAO and Indian freshwater aquaculture practices
# (Indian Major Carps: Catla, Rohu, Mrigal, and Tilapia / Pangasius)
WATER_QUALITY_THRESHOLDS = {
    "temperature": {
        "unit": "°C",
        "optimal_min": 24.0,
        "optimal_max": 32.0,
        "critical_low": 18.0,
        "critical_high": 36.0,
        "description": "Water Temperature"
    },
    "ph": {
        "unit": "pH",
        "optimal_min": 6.5,
        "optimal_max": 8.5,
        "critical_low": 6.0,
        "critical_high": 9.5,
        "description": "Potential of Hydrogen (Acidity/Alkalinity)"
    },
    "dissolved_oxygen": {
        "unit": "mg/L",
        "optimal_min": 5.0,
        "optimal_max": 12.0,
        "critical_low": 3.0,
        "lethal_low": 1.5,
        "description": "Dissolved Oxygen (DO)"
    },
    "ammonia": {
        "unit": "mg/L",
        "optimal_min": 0.0,
        "optimal_max": 0.05,
        "warning_high": 0.1,
        "critical_high": 0.5,
        "description": "Total Ammonia Nitrogen (TAN / NH3)"
    },
    "turbidity": {
        "unit": "NTU",
        "optimal_min": 10.0,
        "optimal_max": 50.0,
        "critical_high": 100.0,
        "description": "Turbidity / Suspended Solids"
    }
}

# Standard Feeding Guidelines (% body weight per day based on life stage and biomass)
FEEDING_RATES_PERCENT = {
    "fingerling": 0.05,  # 5% of body weight daily
    "growout": 0.025,    # 2.5% of body weight daily
    "adult": 0.015       # 1.5% of body weight daily
}

# Disease Class Mapping (Aligned with MatsyaDx / Bangladeshi freshwater fish health dataset)
# 4 classes: Healthy, Epizootic Ulcerative Syndrome (EUS), Columnaris (Bacterial Gill Rot), Fin/Tail Rot
DISEASE_CLASSES = [
    "Healthy Fish",
    "Epizootic Ulcerative Syndrome (EUS)",
    "Bacterial Gill Rot / Columnaris",
    "Fin and Tail Rot"
]

# Model Configuration
YOLO_MODEL_PATH = CHECKPOINTS_DIR / "fish_detector_yolov8n.pt"
DISEASE_MODEL_PATH = CHECKPOINTS_DIR / "fish_disease_mobilenetv3.pt"
CONFIDENCE_THRESHOLD_DETECTION = 0.35
CONFIDENCE_THRESHOLD_DISEASE = 0.60

# Security & Authentication Settings
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "aquaculture-ai-dev-secret-change-in-production-2026")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 720))
DEFAULT_ADMIN_USERNAME = os.getenv("DEFAULT_ADMIN_USERNAME", "admin")
DEFAULT_ADMIN_PASSWORD = os.getenv("DEFAULT_ADMIN_PASSWORD", "Admin@123")

# IoT Telemetry & Anomaly Guardrails
IOT_RATE_LIMIT_MAX_PER_MIN = int(os.getenv("IOT_RATE_LIMIT_MAX_PER_MIN", 30))
IOT_MAX_TIMESTAMP_SKEW_SECONDS = int(os.getenv("IOT_MAX_TIMESTAMP_SKEW_SECONDS", 300))
