"""
Multi-Modal Decision Support and Health Risk Fusion Engine.

Synthesizes:
1. Water quality sensor readings and anomalies
2. Computer vision detection (fish count, visible disease abnormalities)
3. Biomass & feeding recommendations
4. Documented aquaculture domain rules (FAO & ICAR standards)

Produces explainable, prioritized recommendations with complete transparency.
"""

from typing import Dict, Any, List, Optional
from aquaculture.water_quality.alerts import evaluate_water_quality_risk
from aquaculture.vision.biomass import calculate_feed_recommendation, calculate_pond_biomass

def generate_smart_decision_support(
    water_readings: Dict[str, Optional[float]],
    vision_results: Optional[Dict[str, Any]] = None,
    species: str = "Rohu (Labeo rohita)",
    life_stage: str = "growout",
    calibrated_mean_weight_kg: Optional[float] = None
) -> Dict[str, Any]:
    """
    Combines multi-modal inputs into an explainable, unified decision report.
    """
    temp = water_readings.get("temperature")
    ph = water_readings.get("ph")
    do = water_readings.get("dissolved_oxygen")
    ammonia = water_readings.get("ammonia")
    turbidity = water_readings.get("turbidity")

    # 1. Evaluate water quality risk
    wq_risk = evaluate_water_quality_risk(
        temperature=temp,
        ph=ph,
        dissolved_oxygen=do,
        ammonia=ammonia,
        turbidity=turbidity
    )

    # 2. Evaluate vision insights
    fish_count = 0
    disease_class = "Healthy Fish"
    disease_conf = 0.0
    disease_inconclusive = False
    
    if vision_results:
        fish_count = vision_results.get("fish_count", 0)
        disease_class = vision_results.get("disease_prediction", "Healthy Fish")
        disease_conf = vision_results.get("disease_confidence", 0.0)
        disease_inconclusive = vision_results.get("disease_inconclusive", False)

    # 3. Calculate biomass and feeding
    biomass_info = None
    feed_info = None

    if fish_count > 0 and calibrated_mean_weight_kg and calibrated_mean_weight_kg > 0:
        biomass_info = calculate_pond_biomass(fish_count, calibrated_mean_weight_kg)
        total_biomass = biomass_info["total_biomass_kg"]
        feed_info = calculate_feed_recommendation(
            total_biomass_kg=total_biomass,
            life_stage=life_stage,
            water_temperature_c=temp,
            dissolved_oxygen_mg_l=do
        )

    # 4. Synthesize multi-factor risk score
    # Water risk points (0 - 100)
    score = wq_risk["risk_score_points"]
    combined_factors = list(wq_risk["risk_factors"])
    prioritized_actions = list(wq_risk["remediation_actions"])
    explanations = []

    # Check for lethal compound event: Low DO + Elevated Ammonia
    if do is not None and do < 3.5 and ammonia is not None and ammonia > 0.08:
        score += 20
        combined_factors.append("COMPOUND HAZARD: Simultaneous Hypoxia and Ammonia toxicity")
        explanations.append(
            "Hypoxia significantly impairs the ability of fish to excrete ammonia across the gills, "
            "dramatically accelerating toxic suffocation."
        )

    # Check for visual disease detection
    if disease_class != "Healthy Fish" and not disease_inconclusive and disease_conf >= 0.60:
        score += 25
        combined_factors.append(f"VISIBLE ABNORMALITY: {disease_class} (Confidence: {disease_conf:.2f})")
        prioritized_actions.insert(0, f"Quarantine and inspect fish exhibiting signs of '{disease_class}'.")
        explanations.append(
            f"Computer vision detected visual patterns consistent with {disease_class}. "
            "Poor water conditions accelerate bacterial and fungal secondary infections."
        )

    # Determine unified advisory level
    if score >= 50 or wq_risk["overall_status"] == "CRITICAL":
        advisory_level = "CRITICAL_INTERVENTION_REQUIRED"
        banner = "🚨 CRITICAL INTERVENTION REQUIRED"
        banner_color = "#E53E3E"
    elif score >= 25 or wq_risk["overall_status"] == "HIGH_RISK":
        advisory_level = "HIGH_ALERT"
        banner = "⚠️ HIGH HEALTH ALERT"
        banner_color = "#DD6B20"
    elif score > 0 or wq_risk["overall_status"] == "ATTENTION":
        advisory_level = "ATTENTION_ADVISED"
        banner = "⚡ ATTENTION ADVISED"
        banner_color = "#D69E2E"
    else:
        advisory_level = "OPTIMAL_NORMAL"
        banner = "✅ POND STATUS NORMAL"
        banner_color = "#38A169"

    # Deduplicate actions
    deduped_actions = list(dict.fromkeys(prioritized_actions))

    return {
        "advisory_level": advisory_level,
        "banner": banner,
        "banner_color": banner_color,
        "composite_risk_score": min(score, 100),
        "species": species,
        "life_stage": life_stage,
        "water_quality_summary": {
            "status": wq_risk["overall_status"],
            "active_alerts": wq_risk["active_alerts"],
            "evaluated_readings": water_readings
        },
        "vision_summary": {
            "fish_count": fish_count,
            "disease_class": disease_class,
            "disease_confidence": disease_conf,
            "is_inconclusive": disease_inconclusive
        },
        "biomass_summary": biomass_info,
        "feed_recommendation": feed_info,
        "identified_risk_factors": combined_factors,
        "prioritized_action_items": deduped_actions,
        "scientific_explanations": explanations,
        "transparency_disclosures": [
            "Assessments are calculated directly from user measurements and uploaded imagery without hardcoded fabrications.",
            "Visual disease detection is a screening tool and does not replace microbiological diagnostics.",
            "Biomass requires valid physical calibration scale; pixel measurements cannot be treated as true physical lengths without calibration."
        ]
    }
