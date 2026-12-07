#!/usr/bin/env bash
# ==============================================================================
# One-Click Setup & Launch Script for macOS and Linux
# AI-Powered Smart Aquaculture Decision Support System
# ==============================================================================

set -e

echo "=========================================================="
echo "  AI-Powered Smart Aquaculture Decision Support System"
echo "  Automatic Setup & Launch Script"
echo "=========================================================="
echo ""

# 1. Check Python version
if ! command -v python3 &> /dev/null; then
    echo "❌ Error: python3 is not installed or not in PATH."
    echo "Please install Python 3.10 or 3.11 from https://www.python.org/downloads/"
    exit 1
fi

echo "✅ Python detected: $(python3 --version)"

# 2. Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "📦 Creating virtual environment (.venv)..."
    python3 -m venv .venv
fi

# 3. Activate virtual environment
echo "🔄 Activating virtual environment..."
source .venv/bin/activate

# 4. Install / Update dependencies
echo "📥 Checking and installing required dependencies (this may take 1-2 minutes on first run)..."
pip install --upgrade pip --quiet
pip install -r requirements.txt --quiet
pip install -e . --no-deps --quiet

# 5. Run test suite to verify everything is working
echo "🧪 Running automated verification tests..."
pytest tests/ -q

echo ""
echo "=========================================================="
echo "  ✅ Verification passed! Launching Production Dashboard..."
echo "  URL: http://localhost:8000"
echo "=========================================================="
echo ""

# Open browser in the background
(sleep 1.5 && (open http://localhost:8000 2>/dev/null || xdg-open http://localhost:8000 2>/dev/null || true)) &

# 6. Launch FastAPI Production Server
python3 -m uvicorn src.aquaculture.api.main:app --host 0.0.0.0 --port 8000 --reload

