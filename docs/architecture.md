# System Architecture & Technical Specifications
## AI-Powered Smart Aquaculture Decision Support System

---

### 1. High-Level Architecture Overview
The system follows a modular, explainable multi-modal architecture tailored for local execution on modern Apple Silicon hardware (MacBook M3, 8 GB Unified Memory).

```mermaid
graph TD
    subgraph UI_Layer ["Farmer Dashboard (Streamlit & Plotly)"]
        D1[Overview Cockpit]
        D2[Fish Vision & Counting]
        D3[Water Telemetry & Forecasts]
        D4[Smart Decision Support]
        D5[Audit Records & Export]
    end

    subgraph Service_Layer ["Backend Inference & API (FastAPI)"]
        API1[POST /api/fish/detect]
        API2[POST /api/fish/classify]
        API3[POST /api/water-quality/validate]
        API4[POST /api/water-quality/risk]
        API5[POST /api/decision/recommend]
    end

    subgraph Core_Engine ["Modular Processing Engine (src/aquaculture)"]
        V1[YOLOv8n Fish Detector]
        V2[MobileNetV3 Health Classifier]
        V3[Biomass & Allometric Size Engine]
        W1[Water Validation & Threshold Engine]
        W2[Random Forest DO Forecaster]
        DEC[Multi-Modal Decision & Alert Engine]
    end

    subgraph Data_Layer ["Storage & Local Datasets"]
        DB[(SQLite3 aquaculture.db)]
        DS1[depond_fi 586 images, 10607 annotations]
        DS2[FWI Farm Data 12431 records]
        SMP[data/sample demonstration assets]
    end

    D1 & D2 & D3 & D4 & D5 --> Service_Layer
    Service_Layer --> Core_Engine
    Core_Engine --> Data_Layer
```

---

### 2. Module Specifications

#### Module A: Fish Monitoring & Computer Vision (`src/aquaculture/vision/`)
- **Object Detection & Counting:**
  - **Architecture:** Lightweight YOLOv8n (3.0M parameters, 6.2 MB checkpoint).
  - **Dataset:** Mendeley `depond_fi` (586 images, 10,607 annotations, South Indian pond carps).
  - **Validation Metrics Achieved:** **Precision: 82.0%**, **Recall: 76.9%**, **mAP@50: 84.6%**.
  - **Inference Latency:** **8.3 ms per frame** on Apple Silicon MPS (Metal Performance Shaders).
  - **Video Analysis:** Configurable frame sampling (e.g. 1 frame every 15 frames) with simultaneous peak detection to establish a verified empirical lower bound without duplicate summation.

- **Fish Health Abnormality Screening:**
  - **Architecture:** MobileNetV3-Small (3.5 MB checkpoint).
  - **Classes:** (1) Healthy Fish, (2) Epizootic Ulcerative Syndrome (EUS), (3) Bacterial Gill Rot / Columnaris, (4) Fin and Tail Rot.
  - **Uncertainty Gating:** Softmax confidence threshold at 60%. Classifications below 60% are explicitly flagged as *Inconclusive* with veterinary disclaimers.

- **Size Calibration & Biomass Estimation:**
  - **Prerequisite Enforcement:** Physical dimensions are strictly marked as unavailable unless a validated pixel-to-centimeter calibration marker ($px/cm$) is supplied.
  - **Allometric Growth Model:** Calculates individual fish weight using FAO/ICAR species-specific length-weight equations:
    $$W = a \cdot L^b$$
    - *Rohu (Labeo rohita):* $a = 0.0122, b = 3.02$
    - *Catla (Catla catla):* $a = 0.0145, b = 3.08$
    - *Tilapia (Oreochromis niloticus):* $a = 0.0178, b = 2.97$
  - **Pond Biomass:** $\text{Total Biomass} = \text{Count} \times \text{Mean Weight}$.

---

#### Module B: Water Quality Analytics & AI Forecasting (`src/aquaculture/water_quality/`)
- **Monitored Parameters:** Temperature (°C), pH, Dissolved Oxygen (mg/L), Total Ammonia Nitrogen (mg/L), Turbidity (NTU / cm).
- **Domain Thresholds:** Standardized against Central Institute of Freshwater Aquaculture (ICAR-CIFA) and FAO standards.
- **Data Governance:** Strictly segregated and excluded 1,136 retracted Nellore measurements from model training.
- **Machine Learning Forecasting:**
  - **Model:** `RandomForestRegressor` with 50 estimators, max depth 5 (89 KB checkpoint).
  - **Feature Engineering:** Lagged historical observations ($t-1$, $t-2$), diurnal sinusoidal hour cycles ($\sin(2\pi \cdot h / 24)$, $\cos(2\pi \cdot h / 24)$), and water temperature.
  - **Validation Integrity:** Chronological train/test split (no future data leakage).

---

#### Module C: Smart Decision Support & Feeding Engine (`src/aquaculture/decision/`)
- **Compound Hazard Detection:** Detects simultaneous multi-stress events (e.g., Low DO $< 3.5\text{ mg/L}$ + Elevated Ammonia $> 0.08\text{ mg/L}$), which exponentially increases fish mortality.
- **Adaptive Feeding Recommendations:**
  $$\text{Daily Feed} = \text{Estimated Biomass} \times \text{Base Rate}$$
  - Automatically cuts feeding by 50% if DO $< 4.5\text{ mg/L}$.
  - Automatically **halts feeding (0 kg)** if DO $< 3.0\text{ mg/L}$ to prevent fatal biological oxygen demand (BOD) collapse.
  - Adjusts for temperature outside optimal metabolic windows.
