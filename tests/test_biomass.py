import pytest
from aquaculture.vision.biomass import (
    estimate_fish_length_cm,
    estimate_weight_from_length,
    calculate_pond_biomass,
    calculate_feed_recommendation
)

def test_uncalibrated_length():
    # If no pixels_per_cm provided, calibration must fail gracefully
    res = estimate_fish_length_cm(150.0, pixels_per_cm=None)
    assert res["calibrated"] is False
    assert res["length_cm"] is None
    assert "No reference calibration" in res["warning"]

def test_calibrated_length():
    # 200 pixels with 10 px/cm = 20.0 cm
    res = estimate_fish_length_cm(200.0, pixels_per_cm=10.0)
    assert res["calibrated"] is True
    assert res["length_cm"] == 20.0
    assert res["warning"] is None

def test_allometric_weight_calculation():
    # Rohu 30cm fish
    res = estimate_weight_from_length(30.0, species="Rohu (Labeo rohita)")
    assert res["species"] == "Rohu (Labeo rohita)"
    assert res["estimated_weight_grams"] > 0
    # W = 0.0122 * 30^3.02 ≈ 350-450g
    assert 300 < res["estimated_weight_grams"] < 500
    assert res["estimated_weight_kg"] == round(res["estimated_weight_grams"] / 1000.0, 4)

def test_biomass_calculation():
    # 2000 fish at 0.5 kg each = 1000 kg total biomass
    res = calculate_pond_biomass(2000, 0.5, uncertainty_margin=0.10)
    assert res["status"] == "CALCULATED"
    assert res["total_biomass_kg"] == 1000.0
    assert res["biomass_lower_bound_kg"] == 900.0
    assert res["biomass_upper_bound_kg"] == 1100.0

def test_feeding_recommendation_normal():
    # 1000 kg biomass at 2.5% = 25 kg daily feed
    res = calculate_feed_recommendation(1000.0, life_stage="growout")
    assert res["suggested_daily_feed_kg"] == 25.0
    assert res["meals_per_day"] == 2
    assert res["feed_per_meal_kg"] == 12.5

def test_feeding_recommendation_low_do_halt():
    # Low DO (<3.0) must halt feeding completely to prevent death
    res = calculate_feed_recommendation(1000.0, life_stage="growout", dissolved_oxygen_mg_l=2.4)
    assert res["suggested_daily_feed_kg"] == 0.0
    assert any("CRITICAL: Dissolved Oxygen" in a for a in res["environmental_adjustments"])
