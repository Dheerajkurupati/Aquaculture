"""
Size, Biomass, and Feeding Estimation Engine.

Implements mathematically defensible and explainable calculations:
1. Physical size estimation with mandatory pixel-to-metric calibration
2. Species-specific length-weight allometric equations: W = a * L^b (FAO / ICAR standards)
3. Pond biomass calculation: Total Biomass = Count * Mean Weight
4. Daily feed recommendation with environmental adjustments (DO & Temperature factors)
"""

from typing import Dict, Any, List, Optional
import math

# Species-specific Length-Weight parameters: Weight (grams) = a * (Length in cm) ^ b
# Sources: FAO Fisheries & Aquaculture Department; Froese (2006) FishBase length-weight relationships;
# Central Institute of Freshwater Aquaculture (ICAR-CIFA), India.
SPECIES_LENGTH_WEIGHT_COEFFICIENTS = {
    "Rohu (Labeo rohita)": {
        "a": 0.0122,
        "b": 3.02,
        "source": "ICAR-CIFA & FishBase (Froese, 2006)",
        "optimal_temp_c": (25.0, 32.0),
        "standard_fcr": 1.5
    },
    "Catla (Catla catla)": {
        "a": 0.0145,
        "b": 3.08,
        "source": "ICAR-CIFA Freshwater Aquaculture Manual",
        "optimal_temp_c": (24.0, 32.0),
        "standard_fcr": 1.6
    },
    "Tilapia (Oreochromis niloticus)": {
        "a": 0.0178,
        "b": 2.97,
        "source": "FAO Fisheries Technical Paper No. 443",
        "optimal_temp_c": (26.0, 32.0),
        "standard_fcr": 1.4
    },
    "Grass Carp (Ctenopharyngodon idella)": {
        "a": 0.0115,
        "b": 3.05,
        "source": "FAO / FishBase Length-Weight database",
        "optimal_temp_c": (22.0, 30.0),
        "standard_fcr": 1.8
    }
}

# Standard recommended feeding rates by lifecycle stage (% body weight daily)
DEFAULT_FEEDING_RATES = {
    "fingerling": 0.05,  # 5.0%
    "juvenile": 0.035,   # 3.5%
    "growout": 0.025,    # 2.5%
    "adult": 0.015       # 1.5%
}

def estimate_fish_length_cm(
    bbox_pixel_length: float,
    pixels_per_cm: Optional[float] = None
) -> Dict[str, Any]:
    """
    Estimates physical fish length from bounding box pixel dimension.
    Strictly enforces calibration prerequisite to prevent uncalibrated assumptions.
    """
    if pixels_per_cm is None or pixels_per_cm <= 0:
        return {
            "calibrated": False,
            "length_cm": None,
            "pixel_length": round(bbox_pixel_length, 1),
            "warning": "Physical length unavailable: No reference calibration or scale marker provided. Showing pixel length only."
        }

    length_cm = round(bbox_pixel_length / pixels_per_cm, 2)
    return {
        "calibrated": True,
        "length_cm": length_cm,
        "pixel_length": round(bbox_pixel_length, 1),
        "pixels_per_cm": pixels_per_cm,
        "warning": None
    }

def estimate_weight_from_length(
    length_cm: float,
    species: str = "Rohu (Labeo rohita)"
) -> Dict[str, Any]:
    """
    Calculates estimated individual fish weight using allometric growth equation: W = a * L^b.
    Returns weight in grams and kilograms.
    """
    params = SPECIES_LENGTH_WEIGHT_COEFFICIENTS.get(
        species,
        SPECIES_LENGTH_WEIGHT_COEFFICIENTS["Rohu (Labeo rohita)"]
    )
    
    a = params["a"]
    b = params["b"]
    
    if length_cm <= 0:
        return {"error": "Invalid fish length (must be > 0 cm)"}

    # Weight in grams
    weight_grams = round(a * math.pow(length_cm, b), 2)
    weight_kg = round(weight_grams / 1000.0, 4)

    return {
        "species": species,
        "length_cm": length_cm,
        "estimated_weight_grams": weight_grams,
        "estimated_weight_kg": weight_kg,
        "formula": f"W = {a} * (L ^ {b})",
        "citation": params["source"]
    }

def calculate_pond_biomass(
    fish_count: int,
    mean_weight_kg: float,
    uncertainty_margin: float = 0.10
) -> Dict[str, Any]:
    """
    Calculates total biomass in kilograms: Biomass = Count * Mean Weight.
    Includes upper and lower confidence bounds reflecting sampling uncertainty.
    """
    if fish_count <= 0 or mean_weight_kg <= 0:
        return {
            "biomass_kg": 0.0,
            "status": "INSUFFICIENT_INPUTS",
            "message": "Fish count and mean weight must both be greater than 0."
        }

    total_biomass = round(fish_count * mean_weight_kg, 2)
    lower_bound = round(total_biomass * (1.0 - uncertainty_margin), 2)
    upper_bound = round(total_biomass * (1.0 + uncertainty_margin), 2)

    return {
        "fish_count": fish_count,
        "mean_weight_kg": mean_weight_kg,
        "total_biomass_kg": total_biomass,
        "biomass_lower_bound_kg": lower_bound,
        "biomass_upper_bound_kg": upper_bound,
        "uncertainty_margin_percent": round(uncertainty_margin * 100, 1),
        "status": "CALCULATED"
    }

def calculate_feed_recommendation(
    total_biomass_kg: float,
    life_stage: str = "growout",
    custom_feeding_rate: Optional[float] = None,
    water_temperature_c: Optional[float] = None,
    dissolved_oxygen_mg_l: Optional[float] = None
) -> Dict[str, Any]:
    """
    Calculates daily feed recommendation: Suggested Daily Feed = Biomass * Feeding Rate.
    Includes aquaculture safety adjustments based on water temperature and dissolved oxygen.
    """
    base_rate = custom_feeding_rate if custom_feeding_rate is not None else DEFAULT_FEEDING_RATES.get(life_stage, 0.025)
    effective_rate = base_rate
    adjustments = []

    # Environmental safety checks
    # 1. Dissolved Oxygen check (Fish stop feeding when DO is low)
    if dissolved_oxygen_mg_l is not None:
        if dissolved_oxygen_mg_l < 3.0:
            effective_rate = 0.0
            adjustments.append("CRITICAL: Dissolved Oxygen < 3.0 mg/L. Halt feeding immediately to prevent further oxygen depletion and mortality.")
        elif dissolved_oxygen_mg_l < 4.5:
            effective_rate *= 0.5
            adjustments.append("WARNING: Sub-optimal Dissolved Oxygen (< 4.5 mg/L). Reduced feeding rate by 50% to prevent unconsumed feed decay.")

    # 2. Temperature check (Metabolic rate decreases below 22°C and above 34°C)
    if water_temperature_c is not None and effective_rate > 0:
        if water_temperature_c < 20.0 or water_temperature_c > 34.0:
            effective_rate *= 0.6
            adjustments.append(f"Temperature advisory ({water_temperature_c}°C): Outside optimal metabolic range. Reduced feeding rate by 40%.")

    daily_feed_kg = round(total_biomass_kg * effective_rate, 2)
    split_meals = 2 if life_stage in {"growout", "adult"} else 3

    return {
        "total_biomass_kg": total_biomass_kg,
        "life_stage": life_stage,
        "base_feeding_rate_percent": round(base_rate * 100, 2),
        "effective_feeding_rate_percent": round(effective_rate * 100, 2),
        "suggested_daily_feed_kg": daily_feed_kg,
        "meals_per_day": split_meals,
        "feed_per_meal_kg": round(daily_feed_kg / split_meals, 2) if split_meals > 0 else 0.0,
        "environmental_adjustments": adjustments,
        "explanation": f"Daily feed calculated as {round(effective_rate * 100, 2)}% of estimated biomass ({total_biomass_kg} kg)."
    }
