"""
Historical Analytics (5 Water Parameters), Fish Growth Prediction & Downloadable Reports (PDF / CSV).
"""

import csv
import io
import math
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from fpdf import FPDF

from aquaculture.api.pond_routes import ensure_pond_access
from aquaculture.auth.security import get_current_user
from aquaculture.config import WATER_QUALITY_THRESHOLDS
from aquaculture.database.db import (
    get_recent_vision_analyses,
    get_recent_water_readings,
    get_water_readings_since,
    list_alerts,
)
from aquaculture.water_quality.prediction import forecast_next_reading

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
    """Strips non-latin1 characters so standard PDF fonts render cleanly."""
    return str(text or "").encode("latin-1", "replace").decode("latin-1")


def _filter_readings_by_range(
    pond_id: str,
    period: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Tuple[List[Dict[str, Any]], str]:
    """Fetches pond water readings filtered by period or custom date range."""
    if start_date or end_date:
        since_iso = f"{start_date}T00:00:00" if start_date else "1970-01-01T00:00:00"
        readings = get_water_readings_since(pond_id, since_iso)
        if end_date:
            end_iso = f"{end_date}T23:59:59.999999"
            readings = [r for r in readings if str(r.get("timestamp", "")) <= end_iso]
        label = f"{start_date or 'start'} to {end_date or 'today'}"
        return readings, label

    lookback_days = {"daily": 30, "weekly": 90, "monthly": 365, "custom": 30}.get(period, 30)
    since_iso = (datetime.utcnow() - timedelta(days=lookback_days)).isoformat()
    readings = get_water_readings_since(pond_id, since_iso)
    return readings, period.capitalize()


@router.get("/api/analytics/water")
def get_water_analytics(
    pond_id: str = Query("pond_1"),
    period: str = Query("daily", pattern="^(daily|weekly|monthly|custom)$"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """
    Returns time-bucketed (daily/weekly/monthly/custom) aggregates for all 5 water parameters
    (temperature, pH, dissolved oxygen, ammonia, turbidity), plus DO forecast and trend advice.
    """
    ensure_pond_access(pond_id, current_user)
    readings, range_label = _filter_readings_by_range(pond_id, period, start_date, end_date)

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
            "thresholds": WATER_QUALITY_THRESHOLDS,
            "do_forecast": None,
            "recommendations": ["Record pond water readings on the Live Monitor tab to view historical trends."],
        }

    df = pd.DataFrame(readings)
    df["dt"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["dt"]).sort_values("dt")

    if period in ("daily", "custom"):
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
            avg_temperature=("temperature", "mean"),
            avg_ph=("ph", "mean"),
            avg_ammonia=("ammonia", "mean"),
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
            "avg_temperature": round(float(row["avg_temperature"]), 2) if pd.notna(row["avg_temperature"]) else None,
            "avg_ph": round(float(row["avg_ph"]), 2) if pd.notna(row["avg_ph"]) else None,
            "avg_ammonia": round(float(row["avg_ammonia"]), 3) if pd.notna(row["avg_ammonia"]) else None,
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

    # Near-term DO prediction using existing RandomForest model (requires >= 10 lagged rows)
    do_forecast = None
    try:
        df_fc = df.copy()
        df_fc["timestamp"] = df_fc["dt"]
        fc_res = forecast_next_reading(df_fc)
        if fc_res.get("forecast_available"):
            do_forecast = fc_res
    except Exception:
        do_forecast = None

    # Trend-based recommendations
    recommendations: List[str] = []
    if summary["avg_do"] is not None and summary["avg_do"] < 5.0:
        recommendations.append("Average Dissolved Oxygen is below 5.0 mg/L; increase aerator runtime.")
    if summary["avg_ammonia"] is not None and summary["avg_ammonia"] > 0.05:
        recommendations.append("Average Ammonia exceeds 0.05 mg/L; reduce feeding and perform partial water exchange.")
    if summary["avg_ph"] is not None and (summary["avg_ph"] < 6.5 or summary["avg_ph"] > 8.5):
        recommendations.append("Average pH is outside 6.5 - 8.5 safe band; stabilize pond alkalinity.")
    if summary["avg_turbidity"] is not None and summary["avg_turbidity"] > 50.0:
        recommendations.append("High average turbidity (> 50 NTU) detected; check suspended solids.")
    if not recommendations:
        recommendations.append("All 5 water parameters are trending within safe ICAR / FAO aquaculture thresholds.")

    return {
        "pond_id": pond_id,
        "period": period,
        "series": series,
        "summary": summary,
        "thresholds": WATER_QUALITY_THRESHOLDS,
        "do_forecast": do_forecast,
        "recommendations": recommendations,
    }


def _compute_growth_forecast(pond: Dict[str, Any], horizon_days: int = 90) -> Dict[str, Any]:
    """Computes hybrid biological + historical fish growth forecast for a pond."""
    pond_id = pond["pond_id"]
    species = pond.get("species") or "Rohu (Labeo rohita)"
    stocking_count = int(pond.get("stocking_count") or 1000)
    initial_weight = float(pond.get("initial_mean_weight_kg") or 0.05)

    recent_water = get_recent_water_readings(pond_id, limit=30)
    recent_vision = list(reversed(get_recent_vision_analyses(pond_id, limit=30)))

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
                effective_daily_gain = round(0.6 * empirical_gain + 0.4 * base_daily_gain, 5)
                model_basis = "historical_calibrated"
        except Exception:
            pass
        current_mean_weight = last_pt["mean_weight_kg"]
    elif len(historical_points) == 1:
        current_mean_weight = historical_points[0]["mean_weight_kg"]
    else:
        stocked_at = pond.get("stocked_at")
        days_stocked = 0
        if stocked_at:
            try:
                days_stocked = max((datetime.utcnow().date() - datetime.fromisoformat(stocked_at[:10]).date()).days, 0)
            except Exception:
                days_stocked = 0
        current_mean_weight = round(initial_weight + min(days_stocked, 180) * base_daily_gain, 3)

    current_biomass = round(current_mean_weight * stocking_count, 2)

    forecast_points: List[Dict[str, Any]] = []
    today = datetime.utcnow().date()
    for d in range(0, horizon_days + 1, 15):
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
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    pond = ensure_pond_access(pond_id, current_user)
    return _compute_growth_forecast(pond, horizon_days=horizon_days)


@router.get("/api/reports/export")
def export_pond_report(
    pond_id: str = Query("pond_1"),
    format: str = Query("pdf", pattern="^(csv|xlsx|pdf)$"),
    period: str = Query("daily", pattern="^(daily|weekly|monthly|custom)$"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Generates downloadable PDF or CSV report matching the selected period or custom date range."""
    pond = ensure_pond_access(pond_id, current_user)
    water_rows, range_label = _filter_readings_by_range(pond_id, period, start_date, end_date)
    vision_rows = get_recent_vision_analyses(pond_id, limit=50)
    alert_rows = list_alerts(pond_id=pond_id, limit=50)
    growth = _compute_growth_forecast(pond, horizon_days=90)
    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M")

    latest_vision = vision_rows[0] if vision_rows else None
    open_alerts = [a for a in alert_rows if a.get("status") == "open"]
    risk_status = open_alerts[0].get("risk_level", "NORMAL") if open_alerts else "NORMAL"

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)

        def _fmt_ts(val: Any) -> str:
            return str(val or "").replace("T", " ")[:16]

        writer.writerow(["SMART AQUACULTURE - POND REPORT"])
        writer.writerow(["Field", "Value"])
        writer.writerow(["Pond Name", pond.get("name", "")])
        writer.writerow(["Pond ID", pond.get("pond_id", "")])
        writer.writerow(["Species", pond.get("species", "")])
        writer.writerow(["Stocking Count", pond.get("stocking_count", 0)])
        writer.writerow(["Report Period", range_label])
        writer.writerow(["Risk Status", risk_status])
        writer.writerow(["Current Mean Weight (kg)", growth.get("current_mean_weight_kg", "")])
        writer.writerow(["Current Biomass (kg)", growth.get("current_total_biomass_kg", "")])
        writer.writerow(["Est. Daily Growth (g/day)", growth.get("estimated_daily_growth_g", "")])
        writer.writerow(["Days to 500g Market Size", growth.get("days_to_target_500g", "")])
        writer.writerow(["Latest Fish Count", latest_vision.get("fish_count", 0) if latest_vision else 0])
        writer.writerow(["Latest Health Status", latest_vision.get("disease_class", "N/A") if latest_vision else "N/A"])
        writer.writerow([])

        writer.writerow(["WATER QUALITY READINGS"])
        writer.writerow([
            "Date & Time",
            "Dissolved Oxygen (mg/L)",
            "Ammonia (mg/L)",
            "Temperature (C)",
            "pH",
            "Turbidity (NTU)",
            "Source",
        ])
        if water_rows:
            for r in water_rows:
                writer.writerow([
                    _fmt_ts(r.get("timestamp")),
                    r.get("dissolved_oxygen", ""),
                    r.get("ammonia", ""),
                    r.get("temperature", ""),
                    r.get("ph", ""),
                    r.get("turbidity", ""),
                    r.get("source", "manual"),
                ])
        else:
            writer.writerow(["No readings recorded for this period"])
        writer.writerow([])

        writer.writerow(["FISH DETECTION & HEALTH HISTORY"])
        writer.writerow(["Date & Time", "Fish Count", "Est. Biomass (kg)", "Health Status", "Confidence (%)"])
        if vision_rows:
            for v in vision_rows[:20]:
                writer.writerow([
                    _fmt_ts(v.get("timestamp")),
                    v.get("fish_count", ""),
                    v.get("estimated_biomass_kg", ""),
                    v.get("disease_class", ""),
                    v.get("disease_confidence", ""),
                ])
        else:
            writer.writerow(["No fish detection snapshots recorded yet"])
        writer.writerow([])

        writer.writerow(["ALERTS & RECOMMENDATIONS"])
        writer.writerow(["Date & Time", "Affected Parameter", "Risk Level", "Status", "Recommended Action"])
        if alert_rows:
            for a in alert_rows:
                writer.writerow([
                    _fmt_ts(a.get("timestamp")),
                    a.get("affected_parameter", ""),
                    a.get("risk_level", ""),
                    a.get("status", ""),
                    a.get("remediation_summary", ""),
                ])
        else:
            writer.writerow(["No alerts recorded"])

        csv_bytes = buf.getvalue().encode("utf-8-sig")
        return StreamingResponse(
            io.BytesIO(csv_bytes),
            media_type="text/csv; charset=utf-8",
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
            "Risk Status": risk_status,
            "Current Mean Weight (kg)": growth["current_mean_weight_kg"],
            "Current Biomass (kg)": growth["current_total_biomass_kg"],
        }])
        df_water = pd.DataFrame(water_rows) if water_rows else pd.DataFrame(columns=["pond_id", "timestamp", "dissolved_oxygen", "ammonia", "temperature", "ph", "turbidity"])
        df_vision = pd.DataFrame(vision_rows) if vision_rows else pd.DataFrame(columns=["pond_id", "timestamp", "fish_count", "disease_class", "estimated_biomass_kg"])
        df_alerts = pd.DataFrame(alert_rows) if alert_rows else pd.DataFrame(columns=["timestamp", "affected_parameter", "risk_level", "status", "remediation_summary"])

        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df_summary.to_excel(writer, sheet_name="Pond Summary", index=False)
            df_water.to_excel(writer, sheet_name="Water Readings", index=False)
            df_vision.to_excel(writer, sheet_name="Fish Detection", index=False)
            df_alerts.to_excel(writer, sheet_name="Alerts & Advice", index=False)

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
    pdf.cell(0, 10, _safe_ascii(f"AquaPro AI - Pond Monitoring Report ({pond['name']})"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, _safe_ascii(f"Generated (UTC): {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} | Filter: {range_label} | Pond ID: {pond_id} | Species: {pond['species']} | Risk: {risk_status}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # 1. Pond Details & Growth
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "1. Pond Details & Growth Outlook", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, _safe_ascii(f"Location: {pond.get('location')} | Stocking: {growth['stocking_count']} fish | Mean Weight: {growth['current_mean_weight_kg']} kg | Est. Biomass: {growth['current_total_biomass_kg']} kg"), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, _safe_ascii(f"Daily Growth: {growth['estimated_daily_growth_g']} g/day | Days to 500g Market Size: {growth['days_to_target_500g']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # 2. Water Readings
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "2. Recent Water Quality Readings (Latest 10)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    if water_rows:
        for r in water_rows[-10:]:
            line = (
                f"{str(r.get('timestamp', ''))[:16]} | DO: {r.get('dissolved_oxygen')} mg/L | "
                f"NH3: {r.get('ammonia')} mg/L | Temp: {r.get('temperature')} C | "
                f"pH: {r.get('ph')} | Turb: {r.get('turbidity')} NTU"
            )
            pdf.cell(0, 5, _safe_ascii(line), new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 6, "No water readings recorded yet.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # 3. Fish Detection Results
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "3. Fish Detection & Health Screening Results", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    if vision_rows:
        for v in vision_rows[:5]:
            line = (
                f"{str(v.get('timestamp', ''))[:16]} | Fish Count: {v.get('fish_count')} | "
                f"Health: {v.get('disease_class')} | Est. Biomass: {v.get('estimated_biomass_kg')} kg"
            )
            pdf.cell(0, 5, _safe_ascii(line), new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 6, "No fish image analyses recorded yet.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # 4. Alerts & Recommendations
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "4. Risk Status, Alerts & Recommendations", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    if alert_rows:
        for a in alert_rows[:8]:
            line = f"[{str(a.get('risk_level', a.get('advisory_level'))).upper()}] {a.get('affected_parameter', 'General')} - {a.get('remediation_summary')}"
            pdf.multi_cell(0, 5, _safe_ascii(line))
    else:
        pdf.cell(0, 6, "No abnormal alerts recorded. Maintain standard feeding and monitoring.", new_x="LMARGIN", new_y="NEXT")

    pdf_bytes = bytes(pdf.output())
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{pond_id}_report_{stamp}.pdf"'},
    )
