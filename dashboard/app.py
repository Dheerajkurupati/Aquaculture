"""
AI-Powered Smart Aquaculture Decision Support System
Farmer Dashboard & Decision Cockpit
"""

import sys
from pathlib import Path
from datetime import datetime

# Automatically ensure 'src' is in sys.path regardless of how dashboard is launched
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_SRC_DIR = _PROJECT_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

import streamlit as st
import pandas as pd
import numpy as np
import cv2
from PIL import Image
import plotly.express as px

# Import backend modules
from aquaculture.config import (
    WATER_QUALITY_THRESHOLDS,
    CONFIDENCE_THRESHOLD_DETECTION,
    CONFIDENCE_THRESHOLD_DISEASE,
    FEEDING_RATES_PERCENT,
    DISEASE_CLASSES,
    SAMPLE_DATA_DIR
)
from aquaculture.water_quality.validation import validate_single_reading, validate_water_csv
from aquaculture.water_quality.alerts import evaluate_water_quality_risk
from aquaculture.water_quality.analysis import compute_water_summary_metrics, build_parameter_trend_chart
from aquaculture.water_quality.prediction import train_baseline_forecaster, forecast_next_reading
from aquaculture.vision.detection import detect_fish_in_image
from aquaculture.vision.counting import count_fish_in_video
from aquaculture.vision.disease import classify_fish_health
from aquaculture.vision.biomass import (
    estimate_fish_length_cm,
    estimate_weight_from_length,
    calculate_pond_biomass,
    calculate_feed_recommendation,
    SPECIES_LENGTH_WEIGHT_COEFFICIENTS
)
from aquaculture.decision.rules import generate_smart_decision_support
from aquaculture.database.db import (
    init_db,
    save_water_reading,
    get_recent_water_readings,
    save_vision_analysis,
    get_recent_vision_analyses
)

# Page configuration
st.set_page_config(
    page_title="AquaAI - Smart Aquaculture Cockpit",
    page_icon="🐟",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Ensure database is initialized
init_db()

# Custom CSS for styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.1rem;
        font-weight: 700;
        color: #1A365D;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        font-size: 1.05rem;
        color: #4A5568;
        margin-bottom: 1.5rem;
    }
    .card-metric {
        background-color: #F7FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 14px;
        text-align: center;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    .status-badge {
        display: inline-block;
        padding: 6px 14px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.95rem;
    }
</style>
""", unsafe_allow_html=True)

# ----------------- SIDEBAR CONTROLS -----------------
with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/fish.png", width=64)
    st.title("AquaAI Cockpit")
    st.caption("AI-Powered Decision Support Prototype")
    st.divider()

    selected_species = st.selectbox(
        "Farmed Species",
        options=list(SPECIES_LENGTH_WEIGHT_COEFFICIENTS.keys()),
        index=0
    )

    selected_life_stage = st.selectbox(
        "Life Stage",
        options=["fingerling", "juvenile", "growout", "adult"],
        index=2
    )

    pond_identifier = st.text_input("Pond Identifier", value="Pond_A1")

    st.divider()
    st.markdown("### Detection Settings")
    conf_detect = st.slider("Fish Detection Confidence", 0.15, 0.90, 0.35, 0.05)
    conf_disease = st.slider("Disease Reporting Threshold", 0.40, 0.95, 0.60, 0.05)

    st.divider()
    st.caption("Designed for Apple Silicon M3 (Local Inference)")

# ----------------- SESSION STATE MANAGEMENT -----------------
if "current_water" not in st.session_state:
    st.session_state.current_water = {
        "temperature": 28.5,
        "ph": 7.6,
        "dissolved_oxygen": 5.4,
        "ammonia": 0.03,
        "turbidity": 32.0,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

if "latest_vision" not in st.session_state:
    st.session_state.latest_vision = {
        "fish_count": 0,
        "mean_confidence": 0.0,
        "disease_prediction": "Healthy Fish",
        "disease_confidence": 0.0,
        "disease_inconclusive": False,
        "annotated_image": None
    }

# ----------------- MAIN TABS -----------------
st.markdown('<div class="main-header">Smart Aquaculture Decision Support System</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Multi-Modal Computer Vision, Water-Quality Telemetry & Explainable Decision Support</div>', unsafe_allow_html=True)

tabs = st.tabs([
    "📊 Overview & Status",
    "🐟 Fish Monitoring & Vision",
    "💧 Water Quality & Prediction",
    "💡 Smart Decision Engine",
    "📜 History & Reports"
])

# ================= TAB 1: OVERVIEW & STATUS =================
with tabs[0]:
    # Evaluate current state
    current_water = st.session_state.current_water
    current_vision = st.session_state.latest_vision

    decision_res = generate_smart_decision_support(
        water_readings=current_water,
        vision_results=current_vision,
        species=selected_species,
        life_stage=selected_life_stage
    )

    # Top Status Banner
    st.markdown(
        f"""
        <div style="background-color: {decision_res['banner_color']}; color: white; padding: 12px 20px; border-radius: 8px; font-size: 1.15rem; font-weight: 600; margin-bottom: 18px;">
            {decision_res['banner']} — Composite Risk Score: {decision_res['composite_risk_score']}/100
        </div>
        """,
        unsafe_allow_html=True
    )

    # Water Parameter Snapshot Cards
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        val = current_water.get("temperature")
        st.metric("Temperature", f"{val} °C" if val else "N/A", delta="Optimal (24-32°C)" if 24 <= (val or 0) <= 32 else "Out of Range", delta_color="normal" if 24 <= (val or 0) <= 32 else "inverse")
    with col2:
        val = current_water.get("ph")
        st.metric("pH", f"{val}" if val else "N/A", delta="Safe (6.5-8.5)" if 6.5 <= (val or 0) <= 8.5 else "Abnormal", delta_color="normal" if 6.5 <= (val or 0) <= 8.5 else "inverse")
    with col3:
        val = current_water.get("dissolved_oxygen")
        st.metric("Dissolved Oxygen", f"{val} mg/L" if val else "N/A", delta="Safe (≥ 5.0)" if (val or 0) >= 5.0 else ("CRITICAL" if (val or 0) < 3.0 else "Sub-optimal"), delta_color="normal" if (val or 0) >= 5.0 else "inverse")
    with col4:
        val = current_water.get("ammonia")
        st.metric("Ammonia (TAN)", f"{val} mg/L" if val else "N/A", delta="Safe (< 0.05)" if (val or 0) <= 0.05 else "ELEVATED", delta_color="normal" if (val or 0) <= 0.05 else "inverse")
    with col5:
        val = current_water.get("turbidity")
        st.metric("Turbidity", f"{val} NTU" if val else "N/A", delta="Safe (< 50)" if (val or 0) <= 50 else "High", delta_color="normal" if (val or 0) <= 50 else "inverse")

    st.divider()

    # Two column overview: Vision summary + Prioritized actions
    o_col1, o_col2 = st.columns([1, 1])

    with o_col1:
        st.subheader("Latest Fish Monitoring Insights")
        if current_vision.get("fish_count", 0) > 0:
            st.success(f"**Fish Detected:** {current_vision['fish_count']} fish (Mean Conf: {current_vision['mean_confidence']:.2f})")
            disease_pred = current_vision.get("disease_prediction", "Healthy Fish")
            disease_conf = current_vision.get("disease_confidence", 0.0)
            if disease_pred == "Healthy Fish":
                st.info(f"**Health Screening:** No visible lesions detected ({disease_conf:.2f} conf)")
            else:
                st.warning(f"**Possible Visible Abnormality:** {disease_pred} ({disease_conf:.2f} conf)")
        else:
            st.info("No fish image analyzed in current session. Upload an image in the 'Fish Monitoring' tab or load a test sample.")

    with o_col2:
        st.subheader("Immediate Action Checklist")
        actions = decision_res.get("prioritized_action_items", [])
        if actions:
            for act in actions:
                st.markdown(f"- 📋 **{act}**")
        else:
            st.write("All parameters optimal. Continue scheduled feeding and aeration checks.")

# ================= TAB 2: FISH MONITORING & VISION =================
with tabs[1]:
    st.subheader("Fish Detection, Counting & Health Abnormality Screening")

    v_mode = st.radio("Input Source", ["Upload Image / Choose Sample", "Upload Video Stream"], horizontal=True)

    if v_mode == "Upload Image / Choose Sample":
        img_col1, img_col2 = st.columns([1, 1])
        
        with img_col1:
            sample_choice = st.selectbox(
                "Quick Test with Sample Dataset Images",
                ["None (Upload My Own)", "Sample 1: Dense Pond Cluster (South India)", "Sample 2: Medium Density Pond", "Sample 3: Surface Feeding Activity"]
            )

            uploaded_file = st.file_uploader("Or Upload Fish Image", type=["jpg", "jpeg", "png"])

            image_to_process = None
            if sample_choice == "Sample 1: Dense Pond Cluster (South India)":
                image_to_process = "data/sample/fish_images/pond_fish_sample1.jpg"
            elif sample_choice == "Sample 2: Medium Density Pond":
                image_to_process = "data/sample/fish_images/pond_fish_sample2.jpg"
            elif sample_choice == "Sample 3: Surface Feeding Activity":
                image_to_process = "data/sample/fish_images/pond_fish_sample3.jpg"
            elif uploaded_file is not None:
                image_to_process = Image.open(uploaded_file)

            # Calibration input for physical size & biomass
            st.markdown("#### Optional Length & Biomass Calibration")
            use_calibration = st.checkbox("Enable Physical Scale Calibration", value=False)
            pixels_per_cm = None
            if use_calibration:
                pixels_per_cm = st.number_input("Pixels per Centimeter (px/cm)", min_value=1.0, max_value=200.0, value=12.0, step=0.5)
                st.caption("Tip: Measure a known reference marker (e.g. 10 cm plate or aerator float) in the camera field of view.")

        with img_col2:
            if image_to_process is not None:
                # Run Detection
                with st.spinner("Running YOLOv8 fish detector..."):
                    det_result = detect_fish_in_image(image_to_process, confidence_threshold=conf_detect)

                # Run Disease Classification
                with st.spinner("Evaluating visible health abnormalities..."):
                    disease_result = classify_fish_health(image_to_process, confidence_threshold=conf_disease)

                if det_result.get("success"):
                    st.image(
                        cv2.cvtColor(det_result["annotated_image_bgr"], cv2.COLOR_BGR2RGB),
                        caption=f"Detections: {det_result['fish_count']} fish identified",
                        use_container_width=True
                    )

                    # Update session state
                    st.session_state.latest_vision = {
                        "fish_count": det_result["fish_count"],
                        "mean_confidence": det_result["mean_confidence"],
                        "disease_prediction": disease_result.get("predicted_class", "Healthy Fish"),
                        "disease_confidence": disease_result.get("confidence", 0.0),
                        "disease_inconclusive": disease_result.get("is_inconclusive", False),
                        "annotated_image": det_result["annotated_image_bgr"]
                    }

                    # Metrics Row
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Fish Counted", det_result["fish_count"])
                    m2.metric("Mean Confidence", f"{det_result['mean_confidence']:.2f}")
                    m3.metric("Screening Result", disease_result["predicted_class"])

                    # Disease Probabilities Distribution
                    st.markdown("##### Disease Classification Softmax Distribution")
                    probs_df = pd.DataFrame([
                        {"Condition": k, "Probability": v}
                        for k, v in disease_result["class_probabilities"].items()
                    ])
                    fig_probs = px.bar(
                        probs_df, x="Probability", y="Condition", orientation="h",
                        color="Probability", color_continuous_scale="Blues", range_x=[0, 1]
                    )
                    fig_probs.update_layout(height=200, margin=dict(l=20, r=20, t=10, b=20))
                    st.plotly_chart(fig_probs, use_container_width=True)

                    st.info(f"ℹ️ **Advisory:** {disease_result['advisory']}")
                    st.caption(disease_result["disclaimer"])

                    # Biomass Calculation Section
                    if det_result["fish_count"] > 0:
                        st.divider()
                        st.markdown("#### Biomass & Size Estimation")
                        
                        # Get median pixel length from detections
                        pixel_lengths = [d["pixel_length"] for d in det_result["detections"]]
                        median_px = float(np.median(pixel_lengths)) if pixel_lengths else 0.0
                        
                        length_res = estimate_fish_length_cm(median_px, pixels_per_cm)
                        if length_res["calibrated"]:
                            est_length_cm = length_res["length_cm"]
                            weight_res = estimate_weight_from_length(est_length_cm, species=selected_species)
                            biomass_res = calculate_pond_biomass(det_result["fish_count"], weight_res["estimated_weight_kg"])
                            
                            b1, b2, b3 = st.columns(3)
                            b1.metric("Est. Median Length", f"{est_length_cm} cm")
                            b2.metric("Est. Mean Weight", f"{weight_res['estimated_weight_grams']:.1f} g")
                            b3.metric("Est. Total Biomass", f"{biomass_res['total_biomass_kg']} kg")
                            st.caption(f"Calculated via allometric growth equation: {weight_res['formula']} ({weight_res['citation']}).")
                        else:
                            st.warning(f"Median bounding-box dimension: {median_px:.1f} px. {length_res['warning']}")
                else:
                    st.error(det_result.get("error", "Failed to process image."))
            else:
                st.info("Select a sample image from the dropdown or upload an image to view detection results.")

    else:
        # Video Stream Mode
        st.markdown("#### Sampled Video Analysis")
        st.write("Extracts keyframes at regular intervals, evaluates simultaneous fish density, and computes conservative population lower bounds.")
        uploaded_video = st.file_uploader("Upload Underwater Video (MP4 / AVI / MOV)", type=["mp4", "avi", "mov"])
        sample_interval = st.slider("Sampling Interval (Process 1 frame every N frames)", 5, 60, 20)

        if uploaded_video is not None:
            # Save uploaded video temporarily
            tfile = Path("temp_uploaded_video.mp4")
            tfile.write_bytes(uploaded_video.read())

            with st.spinner("Processing video frames..."):
                vid_res = count_fish_in_video(tfile, sample_interval_frames=sample_interval)

            if vid_res.get("success"):
                st.success("Video processed successfully!")
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("Total Frames", vid_res["total_video_frames"])
                c2.metric("Sampled Frames", vid_res["sampled_frames_count"])
                c3.metric("Peak Simultaneous Fish", vid_res["peak_simultaneous_count"])
                c4.metric("Mean Count / Frame", vid_res["mean_count_per_frame"])

                if vid_res.get("best_frame_annotated_bgr") is not None:
                    st.image(
                        cv2.cvtColor(vid_res["best_frame_annotated_bgr"], cv2.COLOR_BGR2RGB),
                        caption=f"Frame #{vid_res['peak_frame_number']} with Peak Simultaneous Count: {vid_res['peak_simultaneous_count']} fish",
                        use_container_width=True
                    )

                # Timeline chart
                tl_df = pd.DataFrame({
                    "Sampled Frame": vid_res["sampled_frame_indices"],
                    "Fish Count": vid_res["frame_counts_timeline"]
                })
                fig_tl = px.line(tl_df, x="Sampled Frame", y="Fish Count", title="Fish Count Across Sampled Frames", markers=True)
                st.plotly_chart(fig_tl, use_container_width=True)

                st.warning(vid_res["methodology_and_limitations"])
            else:
                st.error(vid_res.get("error"))

            if tfile.exists():
                tfile.unlink()

# ================= TAB 3: WATER QUALITY & PREDICTION =================
with tabs[2]:
    st.subheader("Water Quality Telemetry, Anomaly Detection & AI Forecasting")

    wq_sub1, wq_sub2 = st.tabs(["Manual Reading Entry", "Historical CSV Upload & Forecasting"])

    with wq_sub1:
        st.markdown("#### Enter Current Water Readings")
        with st.form("manual_reading_form"):
            fc1, fc2, fc3 = st.columns(3)
            with fc1:
                in_temp = st.number_input("Water Temperature (°C)", 10.0, 45.0, float(current_water["temperature"]), 0.1)
                in_ph = st.number_input("pH Level", 3.0, 12.0, float(current_water["ph"]), 0.1)
            with fc2:
                in_do = st.number_input("Dissolved Oxygen (mg/L)", 0.0, 20.0, float(current_water["dissolved_oxygen"]), 0.1)
                in_ammonia = st.number_input("Total Ammonia Nitrogen (mg/L)", 0.0, 5.0, float(current_water["ammonia"]), 0.01)
            with fc3:
                in_turbidity = st.number_input("Turbidity (NTU)", 0.0, 250.0, float(current_water["turbidity"]), 1.0)
                submit_reading = st.form_submit_button("Validate & Apply Readings")

        if submit_reading:
            val_res = validate_single_reading(
                temperature=in_temp,
                ph=in_ph,
                dissolved_oxygen=in_do,
                ammonia=in_ammonia,
                turbidity=in_turbidity,
                pond_id=pond_identifier
            )
            if val_res["is_valid"]:
                st.session_state.current_water = {
                    "temperature": in_temp,
                    "ph": in_ph,
                    "dissolved_oxygen": in_do,
                    "ammonia": in_ammonia,
                    "turbidity": in_turbidity,
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                save_water_reading(
                    pond_id=pond_identifier,
                    temperature=in_temp,
                    ph=in_ph,
                    dissolved_oxygen=in_do,
                    ammonia=in_ammonia,
                    turbidity=in_turbidity,
                    source="manual_entry"
                )
                st.success("Readings validated and saved to database!")
                if val_res["warnings"]:
                    for w in val_res["warnings"]:
                        st.warning(w)
            else:
                for err in val_res["errors"]:
                    st.error(err)

    with wq_sub2:
        st.markdown("#### Historical Water Quality Logs & Machine Learning Forecast")
        
        c_up1, c_up2 = st.columns([1, 1])
        with c_up1:
            load_sample_csv = st.button("📁 Load Demonstration Time-Series Data (Continuous Pond Monitor)")
        with c_up2:
            uploaded_csv = st.file_uploader("Or Upload Custom CSV", type=["csv"])

        df_water = None
        if load_sample_csv:
            df_water = pd.read_csv("data/sample/water_quality/sample_continuous_water_data.csv")
            st.success("Loaded 24-point continuous telemetry log!")
        elif uploaded_csv is not None:
            df_water = pd.read_csv(uploaded_csv)

        if df_water is not None:
            clean_df, rep = validate_water_csv(df_water)
            st.write(f"Validated **{rep['valid_rows']} rows** across parameters.")

            # Parameter Trend Charts
            ch_col1, ch_col2 = st.columns(2)
            with ch_col1:
                fig_do = build_parameter_trend_chart(clean_df, "dissolved_oxygen")
                st.plotly_chart(fig_do, use_container_width=True)
            with ch_col2:
                fig_temp = build_parameter_trend_chart(clean_df, "temperature")
                st.plotly_chart(fig_temp, use_container_width=True)

            ch_col3, ch_col4 = st.columns(2)
            with ch_col3:
                fig_ph = build_parameter_trend_chart(clean_df, "ph")
                st.plotly_chart(fig_ph, use_container_width=True)
            with ch_col4:
                fig_amm = build_parameter_trend_chart(clean_df, "ammonia")
                st.plotly_chart(fig_amm, use_container_width=True)

            # Machine Learning Next-Cycle Forecast
            st.divider()
            st.markdown("#### AI Next-Cycle Forecasting (Random Forest Model)")
            with st.spinner("Calculating temporal lagged predictions..."):
                fc_res = forecast_next_reading(clean_df)

            if fc_res.get("forecast_available"):
                f1, f2, f3 = st.columns(3)
                f1.metric("Current Observed DO", f"{fc_res['current_value']} mg/L")
                f2.metric("Forecasted Next DO", f"{fc_res['forecasted_next_value']} mg/L", delta=fc_res["trend_direction"])
                f3.metric("Hypoxia Projected?", "YES 🚨" if fc_res["hypoxia_projected"] else "NO ✅")

                if fc_res["hypoxia_projected"]:
                    st.error(f"⚠️ {fc_res['advisory']}")
                else:
                    st.info(f"ℹ️ {fc_res['advisory']}")
                st.caption(f"Model: {fc_res['model_info']}")
            else:
                st.info(fc_res.get("reason", "Forecast unavailable."))

# ================= TAB 4: SMART DECISION ENGINE =================
with tabs[3]:
    st.subheader("Smart Aquaculture Decision Engine & Feeding Advisor")

    # Generate full report
    dec_report = generate_smart_decision_support(
        water_readings=st.session_state.current_water,
        vision_results=st.session_state.latest_vision,
        species=selected_species,
        life_stage=selected_life_stage
    )

    # Risk Score & Banner
    st.markdown(
        f"""
        <div style="border-left: 6px solid {dec_report['banner_color']}; background-color: #F8FAFC; padding: 16px 20px; border-radius: 6px; margin-bottom: 20px;">
            <h3 style="margin: 0; color: {dec_report['banner_color']};">{dec_report['banner']}</h3>
            <p style="margin: 4px 0 0 0; color: #4A5568;">Composite Multi-Factor Risk Score: <b>{dec_report['composite_risk_score']} / 100</b></p>
        </div>
        """,
        unsafe_allow_html=True
    )

    d_col1, d_col2 = st.columns([1, 1])

    with d_col1:
        st.markdown("#### 🚨 Identified Risk Factors")
        factors = dec_report.get("identified_risk_factors", [])
        if factors:
            for factor in factors:
                st.markdown(f"- ⚠️ **{factor}**")
        else:
            st.success("No critical or elevated risk factors identified in current parameters.")

        st.markdown("#### 🔍 Explainable Scientific Rationale")
        exps = dec_report.get("scientific_explanations", [])
        if exps:
            for exp in exps:
                st.markdown(f"> {exp}")
        else:
            st.write("Water parameters and visual indicators align with optimal growth guidelines.")

    with d_col2:
        st.markdown("#### 📋 Prioritized Action Checklist")
        for idx, act in enumerate(dec_report.get("prioritized_action_items", []), start=1):
            st.checkbox(f"{act}", key=f"action_{idx}")

        st.divider()
        st.markdown("#### 🍽️ Daily Feeding Recommendation")
        
        # Biomass input or override
        c_bio = st.number_input("Estimated Pond Biomass (kg)", min_value=10.0, max_value=20000.0, value=500.0, step=25.0)
        
        feed_calc = calculate_feed_recommendation(
            total_biomass_kg=c_bio,
            life_stage=selected_life_stage,
            water_temperature_c=st.session_state.current_water.get("temperature"),
            dissolved_oxygen_mg_l=st.session_state.current_water.get("dissolved_oxygen")
        )

        fd1, fd2 = st.columns(2)
        fd1.metric("Suggested Daily Feed", f"{feed_calc['suggested_daily_feed_kg']} kg")
        fd2.metric("Feed / Meal", f"{feed_calc['feed_per_meal_kg']} kg ({feed_calc['meals_per_day']} meals)")

        if feed_calc["environmental_adjustments"]:
            for adj in feed_calc["environmental_adjustments"]:
                st.warning(f"⚠️ {adj}")

    st.divider()
    st.markdown("##### System Transparency & Limitations")
    for disc in dec_report["transparency_disclosures"]:
        st.caption(f"• {disc}")

# ================= TAB 5: HISTORY & REPORTS =================
with tabs[4]:
    st.subheader("Audit Logs, Database Records & Report Export")

    h_col1, h_col2 = st.columns([1, 1])

    with h_col1:
        st.markdown("#### Recent Water Measurements (SQLite)")
        records = get_recent_water_readings(pond_id=pond_identifier, limit=50)
        if records:
            rec_df = pd.DataFrame(records)
            st.dataframe(rec_df[["timestamp", "temperature", "ph", "dissolved_oxygen", "ammonia", "turbidity", "source"]], use_container_width=True)
            csv_data = rec_df.to_csv(index=False).encode('utf-8')
            st.download_button(
                "📥 Export Water Records (CSV)",
                data=csv_data,
                file_name=f"aquaculture_water_records_{pond_identifier}.csv",
                mime="text/csv"
            )
        else:
            st.info("No recorded readings in database yet. Add readings in the 'Water Quality' tab.")

    with h_col2:
        st.markdown("#### Verified Project Specifications")
        st.markdown("""
        - **Project Title:** AI-Powered Smart Aquaculture Decision Support System
        - **Primary Frameworks:** PyTorch, YOLOv8, scikit-learn, FastAPI, Streamlit
        - **Detection Model:** Fine-Tuned YOLOv8n (3.0M params, 6.2 MB) trained on `depond_fi`
        - **Disease Model:** MobileNetV3-Small (4-class health screening, 3.5 MB)
        - **Water Model:** Random Forest Regressor (Lagged time-series DO forecasting)
        - **Data Governance:** Strictly excluded retracted Nellore farm records from model training.
        """)
