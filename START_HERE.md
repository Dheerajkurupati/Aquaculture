# 🐟 START HERE: Quick Client & Examiner Instructions

Welcome to the **AI-Powered Smart Aquaculture Decision Support System**.  
This project is completely self-contained. It includes the datasets, trained models, notebooks, source code, interactive dashboard, and comprehensive documentation.

---

## ⚡ Option 1: The One-Click Launch (Easiest)

### On macOS / Linux:
1. Open Terminal and navigate into this folder:
   ```bash
   cd path/to/aquaculture-ai
   ```
2. Make the script executable and run:
   ```bash
   chmod +x run_mac_linux.sh
   ./run_mac_linux.sh
   ```
*This script will automatically set up the virtual environment, install requirements, run 22 tests, and launch the production dashboard at **`http://localhost:8000`**.*

### On Windows:
Double-click **`run_windows.bat`** (or run `run_windows.bat` in Command Prompt / PowerShell).
*It will automatically verify packages, run tests, and open the dashboard in your default browser at **`http://localhost:8000`**.*

---

## 🛠️ Option 2: Manual Terminal Setup (Step-by-Step)

If you prefer to run commands manually:

```bash
# 1. Create a virtual environment (Python 3.10 or 3.11 recommended)
python3 -m venv .venv

# 2. Activate the virtual environment
# On macOS / Linux:
source .venv/bin/activate
# On Windows:
# .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
pip install -e . --no-deps

# 4. Run the automated test suite (22/22 passing)
pytest tests/

# 5. Launch the Production Dashboard
python3 -m uvicorn src.aquaculture.api.main:app --host 0.0.0.0 --port 8000 --reload
```
Open **`http://localhost:8000`** in your browser (and API docs at **`http://localhost:8000/docs`**).

---

## 📚 Key Documents Included in This Package

1. **[`COMPLETE_PROJECT_GUIDE.md`](COMPLETE_PROJECT_GUIDE.md)**:  
   The complete textbook explanation of the project covering:
   - Side-by-side comparison with the client document (`MAJOR PROJECT.docx`).
   - Every dataset used and a **1-line plain-English explanation for every single column**.
   - Simple explanations of all terms (*Dissolved Oxygen, Ammonia, pH, Turbidity, Biomass, Allometric Power Law, YOLOv8n, MobileNetV3, Nellore Retraction*).
   - Step-by-step order of what was built from start to end.
   - Proof of both research ideas and walkthrough of the client's example scenario.

2. **[`MAJOR PROJECT.docx`](MAJOR PROJECT.docx)**:  
   The original project specification provided by the client/university.

3. **[`notebooks/`](notebooks/)**:  
   - `01_eda_and_data_preprocessing.ipynb`: Exploratory data analysis, 1-graph-per-cell, diurnal oxygen curve, data cleaning, and chronological splitting.
   - `02_model_training_and_evaluation.ipynb`: Deep learning model training (YOLOv8n, MobileNetV3, Biomass, Random Forest).

4. **[`docs/`](docs/)**:  
   - `architecture.md`: Detailed system architecture and mathematical formulas.
   - `client_demo.md`: Demonstration script and examiner presentation guide.
   - `dataset_report.md`: Complete dataset manifest, licensing, and governance report.

---

## 🧪 Quick Test Check
To ensure everything is working correctly on your machine, simply run:
```bash
pytest tests/
```
Output will show:
`19 passed in ~4.0s`

