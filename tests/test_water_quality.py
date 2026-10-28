import pytest
import pandas as pd
from aquaculture.water_quality.validation import validate_single_reading, validate_water_csv
from aquaculture.water_quality.alerts import evaluate_water_quality_risk
from aquaculture.water_quality.prediction import train_baseline_forecaster, forecast_next_reading

def test_validate_single_reading_valid():
    res = validate_single_reading(
        temperature=28.5,
        ph=7.4,
        dissolved_oxygen=6.2,
        ammonia=0.02,
        turbidity=25.0
    )
    assert res["is_valid"] is True
    assert res["has_missing"] is False
    assert len(res["errors"]) == 0
    assert len(res["warnings"]) == 0

def test_validate_single_reading_critical_do():
    res = validate_single_reading(
        temperature=29.0,
        ph=7.5,
        dissolved_oxygen=2.1,  # Critical low (< 3.0)
        ammonia=0.65,          # Toxic (> 0.5)
        turbidity=30.0
    )
    assert res["is_valid"] is True
    assert any("CRITICAL: Dissolved Oxygen" in w for w in res["warnings"])
    assert any("CRITICAL: Ammonia" in w for w in res["warnings"])

def test_validate_single_reading_impossible_values():
    res = validate_single_reading(
        temperature=85.0,  # Impossible water temp
        ph=-2.0,          # Impossible pH
        dissolved_oxygen=5.0,
        ammonia=0.01,
        turbidity=20.0
    )
    assert res["is_valid"] is False
    assert len(res["errors"]) >= 2

def test_evaluate_water_quality_risk_optimal():
    res = evaluate_water_quality_risk(
        temperature=28.0,
        ph=7.5,
        dissolved_oxygen=6.5,
        ammonia=0.01,
        turbidity=30.0
    )
    assert res["overall_status"] == "OPTIMAL"
    assert res["risk_score_points"] == 0
    assert len(res["active_alerts"]) == 0

def test_evaluate_water_quality_risk_critical():
    res = evaluate_water_quality_risk(
        temperature=31.0,
        ph=8.2,
        dissolved_oxygen=1.8,  # Critical
        ammonia=0.35,          # Critical
        turbidity=50.0
    )
    assert res["overall_status"] == "CRITICAL"
    assert res["risk_score_points"] >= 40
    assert any("aeration" in act.lower() for act in res["remediation_actions"])

def test_forecasting_pipeline_on_sample_data():
    df = pd.read_csv("data/sample/water_quality/sample_continuous_water_data.csv")
    clean_df, report = validate_water_csv(df)
    assert report["valid_rows"] > 0
    
    # Run training
    train_res = train_baseline_forecaster(clean_df)
    assert train_res["trained"] is True
    assert "mae_mg_l" in train_res

    # Run forecast
    fc = forecast_next_reading(clean_df)
    assert fc["forecast_available"] is True
    assert "forecasted_next_value" in fc
