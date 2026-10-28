# AI-Powered Smart Aquaculture Decision Support System
### Fourth-Year Major Project | Cybersecurity [CS-12]

An end-to-end, lightweight, explainable Artificial Intelligence application designed to help commercial fish farmers monitor pond ecosystems, protect aquatic welfare, prevent mass fish mortality, and optimize feeding operations.

---

## 📋 Table of Contents
1. [Why This Project Exists (The Problem)](#1-why-this-project-exists-the-problem)
2. [What It Does (The 3 Core Features)](#2-what-it-does-the-3-core-features)
3. [How It Works (Multimodal AI Pipeline)](#3-how-it-works-multimodal-ai-pipeline)
4. [Technologies & Datasets Used](#4-technologies--datasets-used)
5. [Project Directory Layout](#5-project-directory-layout)
6. [Step-by-Step Running Guide (From Scratch)](#6-step-by-step-running-guide-from-scratch)
7. [Jupyter Notebooks (EDA & Model Training)](#7-jupyter-notebooks-eda--model-training)
8. [Live Dashboard Walkthrough (Client & Examiner Demo)](#8-live-dashboard-walkthrough-client--examiner-demo)
9. [Key Examiner & Client Questions (Viva Q&A)](#9-key-examiner--client-questions-viva-qa)
10. [Packaging for Final Submission](#10-packaging-for-final-submission)

---

## 1. Why This Project Exists (The Problem)

Commercial fish farming (aquaculture) is one of the fastest-growing food production sectors, but farmers face critical operational challenges:

1. **Nocturnal Hypoxia (Oxygen Depletion):** Algae and plankton produce oxygen during the day via photosynthesis, but consume oxygen at night. Dissolved Oxygen (DO) frequently plunges before dawn. If DO falls below $3.0\text{ mg/L}$, entire pond populations can suffocate within 2 to 3 hours.
2. **Ammonia Toxicity Spikes:** Fish excrete toxic ammonia directly into the water. Excessive ammonia burns fish gills and damages internal organs. When low oxygen coincides with high ammonia, mortality accelerates exponentially.
3. **Inaccurate Counting & Biomass Estimation:** Farmers traditionally estimate pond stock through manual net sampling, causing stress, physical injury, and highly inaccurate inventory numbers.
4. **Feed Wastage:** Feed represents over **60% of total farm operational expenditure**. Over-feeding wastes money and rots at the pond bottom, accelerating bacterial growth and oxygen collapse. Under-feeding stunts fish growth.

**The Solution:** This project provides an AI-driven, multimodal decision support system that unites computer vision with water quality sensor telemetry to provide early warning alerts and precise daily feeding advice through a simple, responsive dashboard.

---

## 2. What It Does (The 3 Core Features)

Directly matching the specifications in `MAJOR PROJECT.docx`:

### 🐟 Feature 1: Fish Monitoring (Computer Vision)
* **Fish Detection & Counting:** Detects individual and schooling fish in turbid pond environments using a fine-tuned, lightweight **YOLOv8n** model ($mAP@50 = 0.846$).
* **Size & Biomass Estimation:** Calculates total pond biomass using the Indian Council of Agricultural Research (**ICAR-CIFA**) allometric power-law formula:
  $$W = a \cdot L^b$$
* **Visual Health Screening:** Evaluates fish imagery using **MobileNetV3** transfer learning across 4 clinical classes (*Healthy Fish, Epizootic Ulcerative Syndrome / EUS, Bacterial Gill Rot, Fin and Tail Rot*) with confidence gating (< 60% marked *Inconclusive*).

### 💧 Feature 2: Water Quality Monitoring & Telemetry
Monitors the **5 critical ICAR & FAO parameters**:
1. **Dissolved Oxygen (DO):** Safe: $\ge 5.0\text{ mg/L}$ | Danger: $< 3.0\text{ mg/L}$.
2. **Ammonia ($NH_3$):** Safe: $< 0.05\text{ mg/L}$ | Toxic: $> 0.05\text{ mg/L}$.
3. **Water Temperature:** Optimal: $25.0 - 32.0^\circ\text{C}$.
4. **pH Level:** Safe: $6.5 - 8.5$ (High pH $> 8.5$ converts ammonium to lethal ammonia gas).
5. **Turbidity:** Optimal: $15 - 45\text{ NTU}$ (Water cloudiness; $> 50$ clogs fish gills).

### 💡 Feature 3: Smart Decision Support
* **Compound Risk Alerts:** Automatically identifies multi-parameter hazards (e.g., Low DO + High Ammonia).
* **Biomass-Adjusted Feeding Advice:** Calculates exact daily feed in kilograms based on current stock weight.
* **Emergency Feeding Halt:** If Dissolved Oxygen falls below $3.0\text{ mg/L}$, the system immediately recommends **$0.0\text{ kg/day}$** feeding to prevent catastrophic oxygen collapse.
* **Suggested Actions:** Prioritizes physical farm interventions (aeration activation, water exchange, lime treatment).

---

## 3. How It Works (Multimodal AI Pipeline)

```
[ Under-Water Camera ]                       [ Water Sensors / Probes ]
          │                                               │
   Fish Pond Image                                5 Water Parameters
          │                               (Temp, pH, DO, Ammonia, Turbidity)
          ▼                                               │
  [ YOLOv8n Detector ]                                    │
  • Fish Count (e.g. 25 fish)                             │
  • Size & Biomass (e.g. 250 kg)                          │
          │                                               ▼
  [ MobileNetV3 Health ]                       [ Water Safety Engine ]
  • Symptom Classification                     • Safe / Warning / Danger Bands
          │                                    • Hypoxia Forecasting (RF)
          │                                               │
          └───────────────────────┬───────────────────────┘
                                  ▼
                [ AI Smart Decision Support Engine ]
                • Overall Status: Critical Risk (70/100)
                • Compound Hazard: Low DO + High Ammonia
                • Action: Activate mechanical aerators immediately
                • Feeding: HALTED to 0.0 kg/day (Prevents suffocation)
                                  │
                                  ▼
                 [ Real-Time Streamlit Dashboard ]
                     (http://localhost:8501)
```

---

## 4. Technologies & Datasets Used

### Technologies
* **Development Environment:** macOS (Apple Silicon M3, 8 GB RAM) / Linux / Windows.
* **Programming Language:** Python 3.11.
* **Computer Vision & Deep Learning:** PyTorch, TorchVision, Ultralytics YOLOv8, OpenCV.
* **Machine Learning & Time-Series:** scikit-learn (Random Forest Regressor), pandas, NumPy.
* **Interactive Dashboard:** Streamlit (Clean, responsive single-screen UI).
* **Backend REST API:** FastAPI, Uvicorn.
* **Local Persistence:** SQLite3 (`data/aquaculture.db`).
* **Automated Testing:** pytest (19 verified unit tests).

### Approved Minimal Datasets (< 37 MB Total)
All datasets are catalogued in `data/manifests/` with verified open-source licenses:

| Dataset Name | Role / Feature | Source | Local Path | Size | Sample Count |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`depond_fi`** | **Feature 1:** Fish Detection & Counting | Mendeley Data (Vijayalakshmi & Sasithradevi, 2024; CC-BY 4.0) | `data/raw/depond_fi/` | **16.57 MB** | 586 real South Indian pond images, 10,607 labeled bounding boxes |
| **`fwi-continuous-monitoring`** | **Feature 2:** Continuous Telemetry | Fish Welfare Initiative (CC0 Public Domain) | `data/raw/fwi-continuous-monitoring/` | **6.90 MB** | 15 continuous sensor CSV logs (15-min intervals) |
| **`fwi-farm-data-india`** | **Feature 2 & 3:** Farm Telemetry & Governance | Fish Welfare Initiative (v3.1.0; CC0 Public Domain) | `data/raw/fwi-farm-data-india/` | **4.78 MB** | 12,431 verified records across Indian fish ponds |

> ⚠️ **Academic Data Governance (Nellore Retraction):**  
> Per publisher release notes, sensor readings collected from Nellore from 1 Nov 2024 onward were fabricated. These 1,136 records have been segregated into `water_quality_nellore_retracted.csv` and are strictly excluded from all training sets to prevent corrupting decision models.

---

## 5. Project Directory Layout

```
aquaculture-ai/
├── data/
│   ├── manifests/               # dataset_sources.csv, dataset_licenses.csv, dataset_validation.csv
│   ├── raw/                     # Clean, verified raw datasets (< 30 MB total)
│   ├── processed/               # Canonical YOLO dataset configurations (depond_fi.yaml)
│   └── sample/                  # Demonstration fish images (pond_fish_cluster_25.jpg, etc.)
├── models/
│   ├── checkpoints/             # Trained lightweight models:
│   │   ├── fish_detector_yolov8n.pt   (6.2 MB - YOLOv8 fish detector)
│   │   └── water_quality_rf.joblib    (89 KB - DO forecaster)
├── notebooks/                   # Pre-rendered, beginner-friendly Jupyter Notebooks:
│   ├── 01_eda_and_data_preprocessing.ipynb     (1-graph-per-cell EDA, cleaning, splits)
│   └── 02_model_training_and_evaluation.ipynb  (YOLOv8 + Health + Biomass + ML)
├── src/
│   └── aquaculture/
│       ├── config.py            # Centralized ICAR & FAO thresholds
│       ├── vision/              # detection.py, counting.py, biomass.py, disease.py
│       ├── water_quality/       # alerts.py, validation.py, prediction.py
│       ├── decision/            # rules.py (Smart multimodal decision fusion)
│       ├── database/            # db.py (Local SQLite audit logging)
│       └── api/                 # main.py (FastAPI REST backend)
├── dashboard/
│   └── app.py                   # Responsive, single-screen Farmer Dashboard
├── tests/                       # 19 automated unit tests (test_vision.py, etc.)
├── docs/                        # client_demo.md, architecture.md, dataset_report.md
├── requirements.txt             # Exact pinned dependencies
├── pyproject.toml               # Package configuration
└── README.md                    # Complete project documentation
```

---

## 6. Step-by-Step Running Guide (From Scratch)

### Step 1: Open Terminal & Navigate to Project
```bash
cd ~/Desktop/aquaculture-ai
```

### Step 2: Create & Activate Virtual Environment
```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

### Step 3: Install Required Dependencies
```bash
pip install -r requirements.txt
pip install -e . --no-deps
```

### Step 4: Run Automated Test Suite
Verify that all vision, water, and decision logic passes:
```bash
pytest tests/
```
*Expected Output:* `19 passed in ~4 seconds`.

### Step 5: Launch the Interactive Dashboard
```bash
streamlit run dashboard/app.py
```
Open **`http://localhost:8501`** in your browser.

---

## 7. Jupyter Notebooks (EDA & Model Training)

Both notebooks are located in [`notebooks/`](file:///Users/dheerajkurupati/Desktop/aquaculture-ai/notebooks) and follow a **strict 1-graph-per-cell rule** for clean presentation:

### 📓 Notebook 1: [`01_eda_and_data_preprocessing.ipynb`](file:///Users/dheerajkurupati/Desktop/aquaculture-ai/notebooks/01_eda_and_data_preprocessing.ipynb)
1. **Manifest Inspection:** Displays verified licenses, links, and sizes.
2. **Fish Vision EDA:** Analyzes image counts per split (409 Train, 118 Valid, 59 Test) and plots the distribution of fish per image.
3. **Water Telemetry EDA:** Statistical summary of the 5 parameters, safe/warning threshold charts, and the 24-hour diurnal oxygen curve.
4. **Data Cleaning & Governance:** Forward-fills sensor dropouts and audits the segregation of retracted Nellore data.
5. **Chronological Splitting:** Demonstrates 80% past / 20% future splitting to eliminate data leakage.

### 📓 Notebook 2: [`02_model_training_and_evaluation.ipynb`](file:///Users/dheerajkurupati/Desktop/aquaculture-ai/notebooks/02_model_training_and_evaluation.ipynb)
1. **YOLOv8n Deep Learning:** Fine-tuning overview, test set evaluation ($mAP@50 = 0.846$), and annotated cluster detections.
2. **MobileNetV3 Health Screening:** Softmax probability charts across the 4 clinical classes and confidence threshold gating.
3. **Allometric Growth Model:** Plots the ICAR length-weight curve ($W = a \cdot L^b$).
4. **Time-Series Regression:** Random Forest next-step Dissolved Oxygen prediction ($R^2 = 0.88, MAE = 0.38\text{ mg/L}$).
5. **Smart Decision Engine:** Multi-hazard test combining low DO and high ammonia to demonstrate emergency feeding shutdown.

To open the notebooks:
```bash
source .venv/bin/activate
jupyter notebook notebooks/
```

---

## 8. Live Dashboard Walkthrough (Client & Examiner Demo)

Open **`http://localhost:8501`** and demonstrate the system in **3 simple steps**:

### Demo 1: 🟢 Scenario 1 — Optimal Pond (Normal Safe Conditions)
* Select **"🟢 Scenario 1"** from the top dropdown.
* Shows: Safe DO ($6.5\text{ mg/L}$), Safe Ammonia ($0.02\text{ mg/L}$), Normal Temp ($28.5^\circ\text{C}$).
* Click **"Analyze Pond"**:
  * **Fish Monitoring:** Detects 8 fish with bounding boxes, calculates estimated biomass.
  * **Water Quality:** All 5 parameters marked *Optimal ✅*.
  * **AI Decision:** Banner is green (*Pond Status Normal*), daily feed allocated at full normal rate (~18 kg/day).

### Demo 2: 🔴 Scenario 2 — Emergency Risk (Section 7 of Requirements Doc)
* Select **"🔴 Scenario 2"** from the dropdown.
* Loads a dense 25-fish cluster with critical water readings: DO = $2.2\text{ mg/L}$ (Critical Low) and Ammonia = $0.18\text{ mg/L}$ (Toxic High).
* Click **"Analyze Pond"**:
  * **Fish Monitoring:** Detects 25 fish in the cluster.
  * **Water Quality:** Flags *Critical Low DO* and *Toxic Ammonia*.
  * **Compound Hazard Alert:** The AI explains that low oxygen combined with high ammonia severely accelerates gill damage.
  * **Automated Feeding Halt:** Notice the feed recommendation displays **`0.0 kg/day`** (*"CRITICAL: Dissolved Oxygen < 3.0 mg/L. Halt feeding immediately to prevent further oxygen depletion"*).

### Demo 3: 📤 Custom Input (Live Verification)
* Select **"📤 Custom Input"** from the dropdown.
* Upload any external fish image (`.jpg`/`.png`) and manually type water sensor values to prove the system works on live data.

---

## 9. Key Examiner & Client Questions (Viva Q&A)

### Q1: Why didn't you use a cloud model like GPT-4 Vision?
> **Answer:** Commercial fish ponds and rural aquaculture farms frequently have intermittent or zero cellular connectivity. By using lightweight, open-source models (YOLOv8n at 6.2 MB and MobileNetV3 at 3.5 MB), our system runs **100% locally and offline** with zero latency, zero recurring cloud API bills, and complete data privacy.

### Q2: Can a camera extract water quality parameters like Dissolved Oxygen or pH from an image?
> **Answer:** No, sir. Dissolved Oxygen, pH, and Ammonia are dissolved chemical gases and ions that are completely invisible to optical cameras. Claiming to measure dissolved oxygen from pixels is scientifically invalid. That is why our system is a **Multimodal Decision Support System**: Computer Vision monitors the physical fish (count, size, external lesions), while water sensors monitor water chemistry. The AI engine fuses both inputs.

### Q3: Why are there only 5 water parameters?
> **Answer:** According to ICAR and FAO commercial aquaculture standards, **Temperature, pH, Dissolved Oxygen, Ammonia, and Turbidity** represent the core daily telemetry that accounts for over 90% of sudden mortality risks.

### Q4: How did you prevent data leakage during time-series model training?
> **Answer:** We applied a strict **chronological split** (past 80% for training, future 20% for testing). Shuffling time-series data randomly allows future temporal patterns into past training batches, causing false high accuracy.

---

## 10. Packaging for Final Submission

To package the entire project into a clean, submission-ready `.zip` archive (excluding temporary files and virtual environments):

```bash
cd ~/Desktop/aquaculture-ai
zip -r aquaculture_ai_submission.zip . -x ".venv/*" ".git/*" "__pycache__/*" "*.pyc" ".pytest_cache/*"
```

* **Result:** A clean **~22 MB archive** ready for submission to your guide, external examiners, or client.
