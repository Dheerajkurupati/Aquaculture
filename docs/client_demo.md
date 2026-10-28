# Client & Examiner Demonstration Script
## AI-Powered Smart Aquaculture Decision Support System

Use this structured script to present your Major Project to your guide, external examiners, or client.

---

### Step 1: System Initialization (Terminal)
1. Open your terminal in the project root:
   ```bash
   cd ~/Desktop/aquaculture-ai
   source .venv/bin/activate
   ```
2. Verify automated test suite (Proves software correctness):
   ```bash
   PYTHONPATH=src pytest tests/
   ```
   *Expected outcome:* All 19 tests pass in ~4 seconds.
3. Launch the Farmer Dashboard:
   ```bash
   streamlit run dashboard/app.py
   ```
   *Expected outcome:* Dashboard opens locally at `http://localhost:8501`.

---

### Step 2: Demonstration Workflow (In the Browser)

#### 1. Overview & Farm Setup (`Overview` Tab)
- **Explanation to Guide:** "The dashboard is designed for commercial fish farmers. In the sidebar, the farmer configures their pond species (e.g., Rohu, Catla, Tilapia) and life stage. The top status banner shows an aggregated composite risk score that dynamically updates as new data arrives."
- **Visuals:** Point out the color-coded parameter cards (Temperature, pH, Dissolved Oxygen, Ammonia, Turbidity) with their optimal target ranges.

#### 2. Computer Vision & Fish Counting (`Fish Monitoring` Tab)
- **Action:** In the dropdown, choose **"Sample 1: Dense Pond Cluster (South India)"**.
- **Explanation:** "Our vision module uses a lightweight YOLOv8n detector fine-tuned on the real-world South Indian `depond_fi` dataset (586 images, 10,607 annotations). On this Apple M3 laptop, inference takes just **8.3 milliseconds** per frame."
- **Demonstration:**
  - Adjust the **Confidence Slider** from `0.20` to `0.60` to show live threshold filtering.
  - Show the **Health Screening** result and the horizontal probability distribution chart across the 4 clinical classes.
  - Highlight the scientific disclaimer: *"This is an automated visual screening tool for external lesions, not a replacement for laboratory pathology."*

#### 3. Size Calibration & Biomass Estimation
- **Action:** Check **"Enable Physical Scale Calibration"** and set `12.0 px/cm`.
- **Explanation:** "Unlike naive computer-vision apps that claim pixel count is weight, our system enforces a calibration scale marker. It measures median length, applies the ICAR-CIFA allometric power-law formula ($W = a \cdot L^b$), and calculates estimated pond biomass."

#### 4. Water Quality & AI Forecasting (`Water Quality` Tab)
- **Action:** Click **"📁 Load Demonstration Time-Series Data (Continuous Pond Monitor)"**.
- **Explanation:** "This loads 24 continuous readings from real Indian pond telemetry. Notice the interactive Plotly graphs where the green shaded band represents the optimal aquaculture safe range."
- **AI Prediction Section:**
  - Point to the **Random Forest Forecaster** card.
  - "The model uses time-lagged features and diurnal solar cycles to forecast the next Dissolved Oxygen reading. It predicts whether hypoxia (< 3.0 mg/L) is anticipated, allowing the farmer to take proactive measures."

#### 5. Smart Decision Support (`Smart Decision Engine` Tab)
- **Action:** Show the multi-modal risk synthesis.
- **Explanation:** "The system detects compound hazards. For example, when low oxygen coincides with high ammonia, toxicity to fish gills multiplies exponentially. The engine translates this into prioritized action items: activating aerators, adjusting limestone, and modifying feeding."
- **Feeding Recommendation:**
  - Demonstrate entering `500 kg` biomass.
  - Notice the environmental adjustment notice: *"If Dissolved Oxygen falls below 3.0 mg/L, feeding is automatically halted to prevent catastrophic oxygen depletion."*

#### 6. Audit Trail & CSV Export (`History & Reports` Tab)
- **Action:** Click **"📥 Export Water Records (CSV)"**.
- **Explanation:** "All operations are persisted in local SQLite with parameterized queries, ensuring data safety and offline reliability without external cloud dependencies."

---

### Step 3: Key Examiner Questions & Answers

- **Q: Why didn't you use a large cloud-based model like GPT-4 Vision?**
  - **A:** Aquaculture ponds often have intermittent or zero cellular connectivity. Our system runs 100% locally on a lightweight 6.2 MB YOLO model and 3.5 MB MobileNet on Apple Silicon, requiring zero internet access, zero API costs, and guaranteeing complete data privacy.
- **Q: How did you prevent time-series data leakage in your forecasting model?**
  - **A:** We used strict chronological splitting rather than random shuffling. Future observations were never allowed into the feature matrix during training.
- **Q: How do you handle uncalibrated video counting?**
  - **A:** We do not sum detections across video frames because the same fish swims through multiple frames. Instead, we report the peak simultaneous visible count as an empirical lower bound.
