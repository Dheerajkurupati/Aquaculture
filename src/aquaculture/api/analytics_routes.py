"""
Historical Analytics, Fish Growth Prediction & Downloadable Reports (PDF / Excel / CSV).
"""

import io
import math
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from fpdf import FPDF

from aquaculture.auth.security import get_current_user, require_roles
from aquaculture.database.db import (
    get_pond,
    get_recent_vision_analyses,
    get_recent_water_readings,
    get_water_readings_since,
    list_alerts,
    save_decision_alert,
    save_vision_analysis,
    save_water_reading,
)

router = APIRouter(tags=["Analytics, Growth & Reports"])

# Species baseline daily growth rate (kg/day at optimal 28°C & DO >= 5.0 mg/L)
SPECIES_BASE_GROWTH_KG_DAY = {
    "Rohu (Labeo rohita)": 0.0042,
    "Catla (Catla catla)": 0.0055,
    "Mrigal (Cirrhinus mrigala)": 0.0038,
    "Tilapia (Oreochromis niloticus)": 0.0048,
    "Pangasius (Pangasianodon hypophthalmus)": 0.0062,
}


def _safe_ascii(text: Any) -> str:
    """Strips non-latin1 characters so standard PDF fonts render cleanly without errors."""
    return str(text or "").encode("latin-1", "replace").decode("latin-1")


@router.get("/api/analytics/water")
def get_water_analytics(
    pond_id: str = Query("pond_1"),
    period: str = Query("daily", pattern="^(daily|weekly|monthly)$"),
    _user: Dict[str, Any] = Depends(get_current_user),
):
    """Returns time-bucketed (daily/weekly/monthly) water telemetry aggregates and summary stats."""
    pond = get_pond(pond_id)
    if not pond:
        raise HTTPException(status_code=404, detail=f"Pond '{pond_id}' not found.")

    lookback_days = {"daily": 30, "weekly": 90, "monthly": 365}[period]
    since_iso = (datetime.utcnow() - timedelta(days=lookback_days)).isoformat()
    readings = get_water_readings_since(pond_id, since_iso)

    if not readings:
        return {
            "pond_id": pond_id,
            "period": period,
            "series": [],
            "summary": {
                "total_readings": 0,
                "avg_do": None,
                "avg_temperature": None,
                "avg_ph": None,
                "avg_ammonia": None,
                "avg_turbidity": None,
            },
        }

    df = pd.DataFrame(readings)
    df["dt"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["dt"])

    if period == "daily":
        df["bucket"] = df["dt"].dt.strftime("%Y-%m-%d")
    elif period == "weekly":
        df["bucket"] = df["dt"].dt.strftime("%Y-W%W")
    else:
        df["bucket"] = df["dt"].dt.strftime("%Y-%m")

    grouped = (
        df.groupby("bucket", sort=True)
        .agg(
            readings_count=("id", "count"),
            avg_do=("dissolved_oxygen", "mean"),
            min_do=("dissolved_oxygen", "min"),
            avg_temperature=("temperature", "mean"),
            avg_ph=("ph", "mean"),
            avg_ammonia=("ammonia", "mean"),
            max_ammonia=("ammonia", "max"),
            avg_turbidity=("turbidity", "mean"),
        )
        .reset_index()
    )

    series: List[Dict[str, Any]] = []
    for _, row in grouped.iterrows():
        series.append({
            "bucket": row["bucket"],
            "readings_count": int(row["readings_count"]),
            "avg_do": round(float(row["avg_do"]), 2) if pd.notna(row["avg_do"]) else None,
            "min_do": round(float(row["min_do"]), 2) if pd.notna(row["min_do"]) else None,
            "avg_temperature": round(float(row["avg_temperature"]), 2) if pd.notna(row["avg_temperature"]) else None,
            "avg_ph": round(float(row["avg_ph"]), 2) if pd.notna(row["avg_ph"]) else None,
            "avg_ammonia": round(float(row["avg_ammonia"]), 3) if pd.notna(row["avg_ammonia"]) else None,
            "max_ammonia": round(float(row["max_ammonia"]), 3) if pd.notna(row["max_ammonia"]) else None,
            "avg_turbidity": round(float(row["avg_turbidity"]), 1) if pd.notna(row["avg_turbidity"]) else None,
        })

    summary = {
        "total_readings": int(len(df)),
        "avg_do": round(float(df["dissolved_oxygen"].mean()), 2) if df["dissolved_oxygen"].notna().any() else None,
        "avg_temperature": round(float(df["temperature"].mean()), 2) if df["temperature"].notna().any() else None,
        "avg_ph": round(float(df["ph"].mean()), 2) if df["ph"].notna().any() else None,
        "avg_ammonia": round(float(df["ammonia"].mean()), 3) if df["ammonia"].notna().any() else None,
        "avg_turbidity": round(float(df["turbidity"].mean()), 1) if df["turbidity"].notna().any() else None,
    }

    return {"pond_id": pond_id, "period": period, "series": series, "summary": summary}


def _compute_growth_forecast(pond: Dict[str, Any], horizon_days: int = 90) -> Dict[str, Any]:
    """Computes hybrid biological + historical fish growth forecast for a pond."""
    pond_id = pond["pond_id"]
    species = pond.get("species") or "Rohu (Labeo rohita)"
    stocking_count = int(pond.get("stocking_count") or 1000)
    initial_weight = float(pond.get("initial_mean_weight_kg") or 0.05)

    recent_water = get_recent_water_readings(pond_id, limit=30)
    recent_vision = list(reversed(get_recent_vision_analyses(pond_id, limit=30)))  # chronological

    # 1. Environmental growth modifier from recent water quality (DO & Temperature)
    env_factor = 1.0
    if recent_water:
        dos = [float(r["dissolved_oxygen"]) for r in recent_water if r.get("dissolved_oxygen") is not None]
        temps = [float(r["temperature"]) for r in recent_water if r.get("temperature") is not None]
        amms = [float(r["ammonia"]) for r in recent_water if r.get("ammonia") is not None]
        if dos:
            avg_do = sum(dos) / len(dos)
            if avg_do < 3.0:
                env_factor *= 0.45
            elif avg_do < 5.0:
                env_factor *= 0.78
        if temps:
            avg_temp = sum(temps) / len(temps)
            if avg_temp < 22.0 or avg_temp > 34.0:
                env_factor *= 0.65
        if amms:
            avg_amm = sum(amms) / len(amms)
            if avg_amm > 0.05:
                env_factor *= 0.72

    base_daily_gain = SPECIES_BASE_GROWTH_KG_DAY.get(species, 0.0042) * env_factor

    # 2. Extract historical weight snapshots from vision_analyses if available
    historical_points: List[Dict[str, Any]] = []
    for v in recent_vision:
        fc = int(v.get("fish_count") or 0)
        bm = v.get("estimated_biomass_kg")
        if fc > 0 and bm is not None and float(bm) > 0:
            mean_w = float(bm) / fc
            historical_points.append({
                "date": str(v["timestamp"])[:10],
                "mean_weight_kg": round(mean_w, 3),
                "biomass_kg": round(mean_w * stocking_count, 2),
                "detected_sample_count": fc,
            })

    # Determine current mean weight and calibrated growth slope
    model_basis = "biological_tgc_baseline"
    effective_daily_gain = base_daily_gain

    if len(historical_points) >= 2:
        first_pt = historical_points[0]
        last_pt = historical_points[-1]
        try:
            d0 = datetime.fromisoformat(first_pt["date"])
            d1 = datetime.fromisoformat(last_pt["date"])
            days_elapsed = max((d1 - d0).days, 1)
            empirical_gain = (last_pt["mean_weight_kg"] - first_pt["mean_weight_kg"]) / days_elapsed
            if empirical_gain > 0:
                # Blend empirical slope with biological baseline for stability
                effective_daily_gain = round(0.6 * empirical_gain + 0.4 * base_daily_gain, 5)
                model_basis = "historical_calibrated"
        except Exception:
            pass
        current_mean_weight = last_pt["mean_weight_kg"]
    elif len(historical_points) == 1:
        current_mean_weight = historical_points[0]["mean_weight_kg"]
    else:
        # Estimate growth since stocked_at if available
        stocked_at = pond.get("stocked_at")
        days_stocked = 0
        if stocked_at:
            try:
                days_stocked = max((datetime.utcnow().date() - datetime.fromisoformat(stocked_at[:10]).date()).days, 0)
            except Exception:
                days_stocked = 0
        current_mean_weight = round(initial_weight + min(days_stocked, 180) * base_daily_gain, 3)

    current_biomass = round(current_mean_weight * stocking_count, 2)

    # 3. Project future weight & biomass curve (every 15 days up to horizon_days)
    forecast_points: List[Dict[str, Any]] = []
    today = datetime.utcnow().date()
    step = 15
    for d in range(0, horizon_days + 1, step):
        # Mild logistic damping as fish approach market size (~1.2 kg)
        damped_gain = effective_daily_gain * max(0.35, 1.0 - (current_mean_weight + d * effective_daily_gain) / 2.0)
        proj_weight = round(current_mean_weight + d * damped_gain, 3)
        proj_biomass = round(proj_weight * stocking_count, 2)
        forecast_points.append({
            "day_offset": d,
            "date": (today + timedelta(days=d)).isoformat(),
            "predicted_mean_weight_kg": proj_weight,
            "predicted_biomass_kg": proj_biomass,
        })

    target_market_kg = 0.50
    if current_mean_weight >= target_market_kg:
        days_to_harvest = 0
    elif effective_daily_gain > 0:
        days_to_harvest = int(math.ceil((target_market_kg - current_mean_weight) / effective_daily_gain))
    else:
        days_to_harvest = 90

    return {
        "pond_id": pond_id,
        "species": species,
        "stocking_count": stocking_count,
        "current_mean_weight_kg": round(current_mean_weight, 3),
        "current_total_biomass_kg": current_biomass,
        "estimated_daily_growth_g": round(effective_daily_gain * 1000, 2),
        "environment_growth_factor": round(env_factor, 2),
        "model_basis": model_basis,
        "days_to_target_500g": days_to_harvest,
        "historical_points": historical_points,
        "forecast_points": forecast_points,
    }


@router.get("/api/growth/predict")
def predict_fish_growth(
    pond_id: str = Query("pond_1"),
    horizon_days: int = Query(90, ge=30, le=180),
    _user: Dict[str, Any] = Depends(get_current_user),
):
    pond = get_pond(pond_id)
    if not pond:
        raise HTTPException(status_code=404, detail=f"Pond '{pond_id}' not found.")
    return _compute_growth_forecast(pond, horizon_days=horizon_days)


@router.get("/api/reports/export")
def export_pond_report(
    pond_id: str = Query("pond_1"),
    format: str = Query("pdf", pattern="^(csv|xlsx|pdf)$"),
    _user: Dict[str, Any] = Depends(get_current_user),
):
    """Generates downloadable CSV, Excel (.xlsx), or PDF report for a pond."""
    pond = get_pond(pond_id)
    if not pond:
        raise HTTPException(status_code=404, detail=f"Pond '{pond_id}' not found.")

    water_rows = get_recent_water_readings(pond_id, limit=200)
    vision_rows = get_recent_vision_analyses(pond_id, limit=50)
    alert_rows = list_alerts(pond_id=pond_id, limit=50)
    growth = _compute_growth_forecast(pond, horizon_days=90)
    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M")

    if format == "csv":
        df_water = pd.DataFrame(water_rows) if water_rows else pd.DataFrame(
            columns=["pond_id", "timestamp", "temperature", "ph", "dissolved_oxygen", "ammonia", "turbidity", "source"]
        )
        csv_bytes = df_water.to_csv(index=False).encode("utf-8")
        return StreamingResponse(
            io.BytesIO(csv_bytes),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{pond_id}_report_{stamp}.csv"'},
        )

    if format == "xlsx":
        buf = io.BytesIO()
        df_summary = pd.DataFrame([{
            "Pond ID": pond["pond_id"],
            "Pond Name": pond["name"],
            "Species": pond["species"],
            "Location": pond.get("location"),
            "Stocking Count": pond.get("stocking_count"),
            "Current Mean Weight (kg)": growth["current_mean_weight_kg"],
            "Current Biomass (kg)": growth["current_total_biomass_kg"],
            "Est. Daily Growth (g/day)": growth["estimated_daily_growth_g"],
            "Days to 500g Harvest": growth["days_to_target_500g"],
        }])
        df_water = pd.DataFrame(water_rows) if water_rows else pd.DataFrame(columns=["pond_id", "timestamp", "dissolved_oxygen", "ammonia", "temperature", "ph", "turbidity", "source"])
        df_vision = pd.DataFrame(vision_rows) if vision_rows else pd.DataFrame(columns=["pond_id", "timestamp", "fish_count", "disease_class", "estimated_biomass_kg"])
        df_alerts = pd.DataFrame(alert_rows) if alert_rows else pd.DataFrame(columns=["pond_id", "timestamp", "advisory_level", "composite_risk_score", "status", "remediation_summary"])

        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df_summary.to_excel(writer, sheet_name="Pond Summary", index=False)
            df_water.to_excel(writer, sheet_name="Water Telemetry", index=False)
            df_vision.to_excel(writer, sheet_name="Vision History", index=False)
            df_alerts.to_excel(writer, sheet_name="Alerts", index=False)

        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{pond_id}_report_{stamp}.xlsx"'},
        )

    # PDF generation using fpdf2
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, _safe_ascii(f"AquaPro AI - Pond Health & Advisory Report ({pond['name']})"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, _safe_ascii(f"Generated (UTC): {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} | Pond ID: {pond_id} | Species: {pond['species']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Section 1: Growth & Stocking Summary
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "1. Stocking & Fish Growth Outlook", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, _safe_ascii(f"Stocking Count: {growth['stocking_count']} fish | Current Mean Weight: {growth['current_mean_weight_kg']} kg | Est. Biomass: {growth['current_total_biomass_kg']} kg"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, _safe_ascii(f"Daily Growth Rate: {growth['estimated_daily_growth_g']} g/day | Env Factor: {growth['environment_growth_factor']} | Est. Days to 500g: {growth['days_to_target_500g']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Section 2: Recent Water Quality Readings
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "2. Recent Water Quality Telemetry (Latest 10)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    if water_rows:
        for r in water_rows[-10:]:
            line = (
                f"{str(r.get('timestamp', ''))[:16]} | DO: {r.get('dissolved_oxygen')} mg/L | "
                f"NH3: {r.get('ammonia')} mg/L | Temp: {r.get('temperature')} C | "
                f"pH: {r.get('ph')} | Turb: {r.get('turbidity')} NTU ({r.get('source')})"
            )
            pdf.cell(0, 5, _safe_ascii(line), new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 6, "No water telemetry recorded for this pond yet.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Section 3: Recent Vision & Health Screening
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "3. Recent Fish Vision & Health Analyses (Latest 5)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    if vision_rows:
        for v in vision_rows[:5]:
            line = (
                f"{str(v.get('timestamp', ''))[:16]} | Count: {v.get('fish_count')} | "
                f"Health: {v.get('disease_class')} ({v.get('disease_confidence')}) | "
                f"Est. Biomass: {v.get('estimated_biomass_kg')} kg"
            )
            pdf.cell(0, 5, _safe_ascii(line), new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 6, "No vision analyses recorded for this pond yet.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Section 4: Active & Recent Alerts
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "4. Alerts & Advisories (Latest 8)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    if alert_rows:
        for a in alert_rows[:8]:
            line = f"[{str(a.get('status', '')).upper()}] {str(a.get('timestamp', ''))[:16]} | {a.get('advisory_level')} (Score {a.get('composite_risk_score')}) - {a.get('remediation_summary')}"
            pdf.multi_cell(0, 5, _safe_ascii(line))
    else:
        pdf.cell(0, 6, "No alerts recorded for this pond.", new_x="LMARGIN", new_y="NEXT")

    pdf_bytes = bytes(pdf.output())
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{pond_id}_report_{stamp}.pdf"'},
    )


@router.post("/api/analytics/seed-demo")
def seed_demo_history(
    pond_id: str = Query("pond_1"),
    _user: Dict[str, Any] = Depends(require_roles("admin", "operator")),
):
    """Optional helper: populates 14 days of realistic water & vision history for immediate chart/growth demo."""
    pond = get_pond(pond_id)
    if not pond:
        raise HTTPException(status_code=404, detail=f"Pond '{pond_id}' not found.")

    now = datetime.utcnow()
    base_weight = float(pond.get("initial_mean_weight_kg") or 0.12)
    for days_ago in range(14, 0, -1):
        ts = (now - timedelta(days=days_ago)).isoformat()
        do_val = round(5.8 + 0.5 * math.sin(days_ago * 0.6), 2)
        amm_val = round(0.025 + 0.01 * abs(math.cos(days_ago * 0.5)), 3)
        temp_val = round(28.5 + 1.1 * math.sin(days_ago * 0.4), 1)
        ph_val = round(7.4 + 0.2 * math.cos(days_ago * 0.3), 2)
        turb_val = round(26.0 + 4.0 * math.sin(days_ago * 0.7), 1)
        save_water_reading(
            pond_id=pond_id,
            temperature=temp_val,
            ph=ph_val,
            dissolved_oxygen=do_val,
            ammonia=amm_val,
            turbidity=turb_val,
            timestamp=ts,
            source="demo_history",
        )
        if days_ago % 3 == 0:
            est_w = base_weight + (14 - days_ago) * 0.0045
            save_vision_analysis(
                pond_id=pond_id,
                fish_count=10,
                mean_confidence=0.91,
                disease_class="Healthy Fish",
                disease_confidence=0.92,
                is_inconclusive=False,
                estimated_biomass_kg=round(10 * est_w, 2),
                timestamp=ts,
            )

    save_decision_alert(
        pond_id=pond_id,
        advisory_level="ATTENTION",
        composite_risk_score=20,
        active_alerts_count=1,
        remediation_summary="Routine DO check advised during late-night respiration peak.",
        alert_source="demo_history",
        timestamp=(now - timedelta(days=2)).isoformat(),
    )
    return {"seeded": True, "pond_id": pond_id, "days": 14}
