# AI-Powered Smart Aquaculture Decision Support System

Fourth-year Cybersecurity Major Project implementation for smart aquaculture management, combining computer vision, water-quality risk modeling, and explainable decision support.

---

## 1. System Requirements & Architecture
- **Hardware Profile:** Optimized for Apple Silicon (MacBook M3, 8 GB Unified Memory, 256 GB Storage).
- **Core Runtime:** Python 3.11 with Virtual Environment (`.venv`).
- **Core Stack:**
  - **Vision:** YOLOv8 (Ultralytics) / OpenCV / Pillow
  - **Water Analytics & ML:** pandas, NumPy, scikit-learn
  - **API Service:** FastAPI & Uvicorn
  - **Dashboard:** Streamlit & Plotly
  - **Database:** SQLite3

---

## 2. Verified Datasets (Local Inventory)

All datasets are mapped directly to the core requirements of `MAJOR PROJECT.docx`:

| Dataset Name | Role / Feature | Source | Local Path | Verified Size | Sample & Label Counts |
|:---|:---|:---|:---|:---|:---|
| **depond_fi** | **Feature 1:** Fish Detection & Counting | Mendeley Data (Vijayalakshmi & Sasithradevi, 2024) | `data/raw/depond_fi/` | **16.57 MB** | 586 images (409 Train, 118 Valid, 59 Test), 10,607 YOLO bounding boxes |
| **fwi-farm-data-india** | **Feature 2 & 3:** Real Water Quality & Farm Records | Fish Welfare Initiative (India Program v3.1.0) | `data/raw/fwi-farm-data-india/` | **4.78 MB** | 12,431 verified records (DO, pH, Temp, Ammonia, Turbidity, Mortalities, Feed) |
| **fwi-continuous-monitoring** | **Feature 2:** Continuous Sensor Telemetry | Fish Welfare Initiative (Campaign Data) | `data/raw/fwi-continuous-monitoring/` | **6.90 MB** | 24 pond time-series CSVs (15-min intervals) |

> ⚠️ **Data Integrity Governance (Nellore Retraction):**
> Per Fish Welfare Initiative v3.1.0 documentation, 1,136 Nellore records from Nov 1, 2024 onward are confirmed fabricated. These have been segregated into `water_quality_nellore_retracted.csv` and are strictly excluded from all training and analysis. Only the 12,431 verified records in `water_quality.csv` are utilized.

---

## 3. Directory Layout
```
aquaculture-ai/
├── data/
│   ├── raw/                 # Clean, verified raw datasets (< 30 MB total)
│   ├── processed/           # Canonical cleaned datasets
│   ├── sample/              # Demonstration images and test CSVs
│   └── manifests/           # dataset_sources.csv, dataset_licenses.csv, dataset_validation.csv
├── models/
│   ├── metadata/            # Training configurations and evaluation metrics
│   └── checkpoints/         # Lightweight model weights (.pt)
├── src/
│   └── aquaculture/
│       ├── config.py        # Centralized thresholds (FAO & ICAR standards)
│       ├── data/            # Inspection, validation, and preprocessing
│       ├── vision/          # Detection, counting, abnormality classification, biomass
│       ├── water_quality/   # Parameter validation, anomaly rules, trend models
│       ├── decision/        # Explainable multi-modal recommendation engine
│       ├── database/        # SQLite persistence and repositories
│       └── api/             # FastAPI backend
├── dashboard/               # Streamlit farmer dashboard
├── tests/                   # Automated pytest suite
└── docs/                    # Architecture, dataset reports, client demo scripts
```

---

## 4. Setup & Verification Commands

1. **Activate Virtual Environment:**
   ```bash
   source .venv/bin/activate
   ```

2. **Verify Dataset Manifests & Data Quality Report:**
   ```bash
   python src/aquaculture/data/inspect.py
   ```
