"""
Explainable Water Quality Alert and Health Risk Engine.

Combines physical water measurements with aquaculture agronomic thresholds to evaluate:
1. Individual parameter anomalies
2. Combined environmental risk score (Multi-factor risk assessment)
3. Actionable remediation steps with traceable explanations
"""

from typing import Dict, Any, List, Optional
from aquaculture.config import WATER_QUALITY_THRESHOLDS

def evaluate_water_quality_risk(
    temperature: Optional[float],
    ph: Optional[float],
    dissolved_oxygen: Optional[float],
    ammonia: Optional[float],
    turbidity: Optional[float]
) -> Dict[str, Any]:
    """
    Evaluates current water quality and generates explainable risk assessments.
    Produces risk categories: OPTIMAL, ATTENTION, HIGH_RISK, CRITICAL_EMERGENCY.
    """
    alerts = []
    remediation_actions = []
    risk_factors = []
    risk_points = 0
    total_evaluated_params = 0

    # 1. Dissolved Oxygen (Most critical parameter in aquaculture finfish survival)
    if dissolved_oxygen is not None:
        total_evaluated_params += 1
        thr = WATER_QUALITY_THRESHOLDS["dissolved_oxygen"]
        if dissolved_oxygen < thr["lethal_low"]:
            risk_points += 50
            risk_factors.append("CRITICAL: Lethal low Dissolved Oxygen")
            alerts.append({
                "parameter": "Dissolved Oxygen",
                "severity": "CRITICAL",
                "value": f"{dissolved_oxygen} mg/L",
                "threshold": f"< {thr['lethal_low']} mg/L",
                "explanation": "Dissolved oxygen is at lethal depletion levels. Fish will asphyxiate rapidly without immediate aeration."
            })
            remediation_actions.append("Turn on all mechanical paddlewheel/diffused aerators immediately.")
            remediation_actions.append("Halt feeding completely to stop biological oxygen demand (BOD) surge.")
        elif dissolved_oxygen < thr["critical_low"]:
            risk_points += 30
            risk_factors.append("HIGH: Depressed Dissolved Oxygen")
            alerts.append({
                "parameter": "Dissolved Oxygen",
                "severity": "HIGH",
                "value": f"{dissolved_oxygen} mg/L",
                "threshold": f"< {thr['critical_low']} mg/L",
                "explanation": f"Dissolved oxygen ({dissolved_oxygen} mg/L) is below the minimum safe threshold ({thr['critical_low']} mg/L). Fish respiratory stress likely."
            })
            remediation_actions.append("Activate supplemental aeration equipment.")
            remediation_actions.append("Reduce feed quantity by 50% until DO rises above 5.0 mg/L.")
        elif dissolved_oxygen < thr["optimal_min"]:
            risk_points += 10
            alerts.append({
                "parameter": "Dissolved Oxygen",
                "severity": "WARNING",
                "value": f"{dissolved_oxygen} mg/L",
                "threshold": f"< {thr['optimal_min']} mg/L",
                "explanation": f"Dissolved oxygen is sub-optimal ({dissolved_oxygen} mg/L). Normal growth requires ≥ {thr['optimal_min']} mg/L."
            })

    # 2. Ammonia (Highly toxic to gills and nervous system)
    if ammonia is not None:
        total_evaluated_params += 1
        thr = WATER_QUALITY_THRESHOLDS["ammonia"]
        if ammonia >= thr["critical_high"]:
            risk_points += 40
            risk_factors.append("CRITICAL: Severe Ammonia Toxicity")
            alerts.append({
                "parameter": "Ammonia (TAN)",
                "severity": "CRITICAL",
                "value": f"{ammonia} mg/L",
                "threshold": f"≥ {thr['critical_high']} mg/L",
                "explanation": f"Ammonia concentration ({ammonia} mg/L) exceeds lethal toxicity thresholds. Damage to gills and systemic osmoregulatory failure imminent."
            })
            remediation_actions.append("Perform 20-30% pond water exchange with clean, pre-conditioned water if feasible.")
            remediation_actions.append("Cease feeding for 24-48 hours to eliminate protein nitrogen waste.")
        elif ammonia >= thr["warning_high"]:
            risk_points += 20
            risk_factors.append("HIGH: Elevated Ammonia")
            alerts.append({
                "parameter": "Ammonia (TAN)",
                "severity": "HIGH",
                "value": f"{ammonia} mg/L",
                "threshold": f"≥ {thr['warning_high']} mg/L",
                "explanation": f"Ammonia level ({ammonia} mg/L) is elevated above safe limits ({thr['optimal_max']} mg/L)."
            })
            remediation_actions.append("Check bottom sludge accumulation and decrease daily feeding ration.")

    # 3. pH (Direct stress + affects unionized ammonia fraction)
    if ph is not None:
        total_evaluated_params += 1
        thr = WATER_QUALITY_THRESHOLDS["ph"]
        if ph < thr["critical_low"]:
            risk_points += 25
            risk_factors.append("HIGH: Acidic Water Stress")
            alerts.append({
                "parameter": "pH",
                "severity": "HIGH",
                "value": f"{ph}",
                "threshold": f"< {thr['critical_low']}",
                "explanation": f"Water is dangerously acidic (pH {ph}). Inhibits respiration and damages gill filaments."
            })
            remediation_actions.append("Apply agricultural limestone (CaCO3) based on pond alkalinity needs.")
        elif ph > thr["critical_high"]:
            risk_points += 25
            risk_factors.append("HIGH: Alkaline Spike")
            alerts.append({
                "parameter": "pH",
                "severity": "HIGH",
                "value": f"{ph}",
                "threshold": f"> {thr['critical_high']}",
                "explanation": f"Water is excessively alkaline (pH {ph}). Dramatically multiplies the toxicity of any dissolved ammonia."
            })
            remediation_actions.append("Verify algal bloom density; introduce fresh neutral water exchange.")

    # 4. Temperature
    if temperature is not None:
        total_evaluated_params += 1
        thr = WATER_QUALITY_THRESHOLDS["temperature"]
        if temperature < thr["critical_low"] or temperature > thr["critical_high"]:
            risk_points += 15
            alerts.append({
                "parameter": "Temperature",
                "severity": "WARNING",
                "value": f"{temperature} °C",
                "threshold": f"{thr['critical_low']} - {thr['critical_high']} °C",
                "explanation": f"Temperature ({temperature} °C) is outside typical metabolic tolerance."
            })

    # 5. Turbidity
    if turbidity is not None:
        total_evaluated_params += 1
        thr = WATER_QUALITY_THRESHOLDS["turbidity"]
        if turbidity > thr["critical_high"]:
            risk_points += 10
            alerts.append({
                "parameter": "Turbidity",
                "severity": "WARNING",
                "value": f"{turbidity} NTU",
                "threshold": f"> {thr['critical_high']} NTU",
                "explanation": f"High suspended solids ({turbidity} NTU) can clog gills and decrease light penetration."
            })

    # Calculate overall risk status
    if risk_points >= 40:
        overall_status = "CRITICAL"
        status_color = "#E53E3E"  # Red
        badge = "🚨 CRITICAL RISK"
    elif risk_points >= 20:
        overall_status = "HIGH_RISK"
        status_color = "#DD6B20"  # Orange
        badge = "⚠️ HIGH RISK"
    elif risk_points > 0:
        overall_status = "ATTENTION"
        status_color = "#D69E2E"  # Yellow
        badge = "⚡ ATTENTION REQUIRED"
    else:
        overall_status = "OPTIMAL"
        status_color = "#38A169"  # Green
        badge = "✅ OPTIMAL WATER QUALITY"

    # Deduplicate actions
    deduped_actions = list(dict.fromkeys(remediation_actions))
    if not deduped_actions and overall_status == "OPTIMAL":
        deduped_actions.append("Maintain routine monitoring schedule and normal feeding.")

    return {
        "overall_status": overall_status,
        "badge": badge,
        "status_color": status_color,
        "risk_score_points": risk_points,
        "evaluated_parameters_count": total_evaluated_params,
        "active_alerts": alerts,
        "remediation_actions": deduped_actions,
        "risk_factors": risk_factors,
        "methodology": "Rule-Based Aquaculture Threshold Engine (Derived from FAO and ICAR standards)"
    }
