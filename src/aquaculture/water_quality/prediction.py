"""
Water Quality Forecasting and Risk Prediction Engine.

Uses scikit-learn (RandomForestRegressor) with temporal feature engineering
(lagged DO, temperature, diurnal sine/cosine hour cycles) to forecast near-future
Dissolved Oxygen levels and predict hypoxia risk.
"""

from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
import joblib
from pathlib import Path
from aquaculture.config import MODELS_DIR

MODEL_SAVE_PATH = MODELS_DIR / "checkpoints" / "water_quality_rf.joblib"

def prepare_time_series_features(df: pd.DataFrame, target_col: str = "dissolved_oxygen") -> Tuple[pd.DataFrame, pd.Series]:
    """
    Creates temporal lagged features for supervised regression without future data leakage.
    Lag 1: previous observation (t-1)
    Lag 2: previous observation (t-2)
    Diurnal features: sin/cos of hour to capture daylight photosynthesis and night respiration
    """
    clean = df.dropna(subset=["timestamp", target_col]).sort_values("timestamp").copy()
    if len(clean) < 8:
        return pd.DataFrame(), pd.Series()

    # Time-of-day features
    clean["hour"] = clean["timestamp"].dt.hour
    clean["sin_hour"] = np.sin(2 * np.pi * clean["hour"] / 24.0)
    clean["cos_hour"] = np.cos(2 * np.pi * clean["hour"] / 24.0)

    # Lag features
    clean["lag_1"] = clean[target_col].shift(1)
    clean["lag_2"] = clean[target_col].shift(2)
    
    # Feature for temperature if present
    if "temperature" in clean.columns and clean["temperature"].notna().sum() > 5:
        clean["temp_filled"] = clean["temperature"].ffill().bfill()
        features = ["lag_1", "lag_2", "sin_hour", "cos_hour", "temp_filled"]
    else:
        features = ["lag_1", "lag_2", "sin_hour", "cos_hour"]

    dataset = clean.dropna(subset=features + [target_col])
    X = dataset[features]
    y = dataset[target_col]
    return X, y

def train_baseline_forecaster(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Trains a lightweight Random Forest model on historical time-series data.
    Evaluates strictly on chronological test split to prevent temporal leakage.
    """
    X, y = prepare_time_series_features(df, target_col="dissolved_oxygen")
    if len(X) < 15:
        return {
            "trained": False,
            "message": f"Insufficient historical observations ({len(X)} available, minimum 15 required). Supervised forecasting disabled to prevent overfitting."
        }

    # Chronological 80/20 train/test split (no random shuffle)
    split_idx = int(len(X) * 0.8)
    X_train, X_test = X.iloc[:split_idx], X.iloc[split_idx:]
    y_train, y_test = y.iloc[:split_idx], y.iloc[split_idx:]

    model = RandomForestRegressor(n_estimators=50, max_depth=5, random_state=42)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    mae = round(float(mean_absolute_error(y_test, y_pred)), 3)
    r2 = round(float(r2_score(y_test, y_pred)), 3) if len(y_test) > 2 else 0.0

    # Save lightweight model
    MODEL_SAVE_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_SAVE_PATH)

    return {
        "trained": True,
        "model_type": "RandomForestRegressor (n_estimators=50, max_depth=5)",
        "train_samples": len(X_train),
        "test_samples": len(X_test),
        "mae_mg_l": mae,
        "r2_score": r2,
        "features": list(X.columns),
        "saved_path": str(MODEL_SAVE_PATH)
    }

def forecast_next_reading(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Forecasts the next anticipated Dissolved Oxygen level and alerts if hypoxia is projected.
    """
    X, y = prepare_time_series_features(df, target_col="dissolved_oxygen")
    if len(X) < 10:
        return {
            "forecast_available": False,
            "reason": "Insufficient observations. Minimum 10 sequential readings required for forecast."
        }

    if not MODEL_SAVE_PATH.exists():
        train_res = train_baseline_forecaster(df)
        if not train_res.get("trained"):
            return {
                "forecast_available": False,
                "reason": train_res.get("message")
            }

    model = joblib.load(MODEL_SAVE_PATH)
    latest_features = X.iloc[[-1]]
    predicted_val = round(float(model.predict(latest_features)[0]), 2)
    current_val = round(float(y.iloc[-1]), 2)

    trend = "DECREASING" if predicted_val < (current_val - 0.2) else ("INCREASING" if predicted_val > (current_val + 0.2) else "STABLE")
    is_hypoxia_projected = predicted_val < 3.0

    return {
        "forecast_available": True,
        "parameter": "Dissolved Oxygen",
        "current_value": current_val,
        "forecasted_next_value": predicted_val,
        "unit": "mg/L",
        "trend_direction": trend,
        "hypoxia_projected": is_hypoxia_projected,
        "model_info": "Random Forest Regressor (Lagged features, 0 future data leakage)",
        "advisory": "Projected Dissolved Oxygen drop below 3.0 mg/L in next cycle. Prepare aeration." if is_hypoxia_projected else "Projected water parameters remain within manageable range."
    }
