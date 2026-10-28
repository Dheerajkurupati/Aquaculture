"""
AI-Powered Smart Aquaculture Decision Support System
Simple Farmer Dashboard (As specified in MAJOR PROJECT.docx)
"""

import sys
from pathlib import Path
from datetime import datetime

# Ensure 'src' is in path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_SRC_DIR = _PROJECT_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

import streamlit as st
import pandas as pd
import numpy as np
import cv2
from PIL import Image

# Import core modules
from aquaculture.vision.detection import detect_fish_in_image
from aquaculture.vision.disease import classify_fish_health
from aquaculture.vision.biomass import estimate_weight_from_length, calculate_pond_biomass, calculate_feed_recommendation
from aquaculture.water_quality.validation import validate_single_reading
from aquaculture.water_quality.alerts import evaluate_water_quality_risk
from aquaculture.decision.rules import generate_smart_decision_support

# Page setup
st.set_page_config(
    page_title="Smart Aquaculture System",
    page_icon="🐟",
    layout="wide"
)

# Custom minimal styling
st.markdown("""
<style>
    .title-text {
        font-size: 2rem;
        font-weight: 700;
        color: #1E3A8A;
        margin-bottom: 0.2rem;
    }
    .subtitle-text {
        font-size: 1rem;
        color: #4B5563;
        margin-bottom: 1.5rem;
    }
    .section-card {
        background-color: #F9FAFB;
        border: 1px solid #E5E7EB;
        border-radius: 10px;
        padding: 16px;
        margin-bottom: 15px;
    }
    .metric-box {
        background-color: white;
        border: 1px solid #E5E7EB;
        border-radius: 8px;
        padding: 12px;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="title-text">🐟 Smart Aquaculture Decision Support System</div>', unsafe_allow_html=True)
st.markdown('<div class="subtitle-text">Monitor Fish Health, Count Fish, Track Water Quality & Receive AI Feeding Guidance</div>', unsafe_allow_html=True)

# Top 2 Columns Layout: Left = Fish Monitoring, Right = Water Quality
col_left, col_right = st.columns([1, 1], gap="medium")

# ================= 1. FISH MONITORING =================
with col_left:
    st.markdown("### 📷 Feature 1: Fish Monitoring")
    st.caption("AI detects fish, counts them, screens visible health, and estimates biomass.")

    input_mode = st.radio("Choose Input:", ["Use Test Sample Image", "Upload My Own Image"], horizontal=True)
    
    img_to_run = None
    if input_mode == "Use Test Sample Image":
        sample_pick = st.selectbox("Select Pond Sample Image:", [
            "Sample 1: South Indian Pond (Orange Chromide)",
            "Sample 2: Medium Density Pond",
            "Sample 3: Surface Feeding Activity"
        ])
        if "Sample 1" in sample_pick:
            img_to_run = "data/sample/fish_images/pond_fish_sample1.jpg"
        elif "Sample 2" in sample_pick:
            img_to_run = "data/sample/fish_images/pond_fish_sample2.jpg"
        else:
            img_to_run = "data/sample/fish_images/pond_fish_sample3.jpg"
    else:
        uploaded_img = st.file_uploader("Upload Fish Photo (JPG/PNG)", type=["jpg", "jpeg", "png"])
        if uploaded_img:
            img_to_run = Image.open(uploaded_img)

    # Process Vision
    fish_count = 0
    disease_name = "Healthy Fish"
    disease_confidence = 0.90
    est_biomass_kg = 0.0

    if img_to_run is not None:
        det = detect_fish_in_image(img_to_run, confidence_threshold=0.35)
        dis = classify_fish_health(img_to_run, confidence_threshold=0.55)

        if det.get("success"):
            fish_count = det["fish_count"]
            disease_name = dis.get("predicted_class", "Healthy Fish")
            disease_confidence = dis.get("confidence", 0.0)

            # Display annotated image
            st.image(
                cv2.cvtColor(det["annotated_image_bgr"], cv2.COLOR_BGR2RGB),
                caption=f"AI Detection Output — {fish_count} fish detected",
                use_container_width=True
            )

            # Biomass calculation using standard average weight (0.35 kg/fish)
            est_biomass_kg = round(fish_count * 0.35, 1)

            # Metrics
            v1, v2, v3 = st.columns(3)
            v1.metric("Fish Counted", f"{fish_count}")
            v2.metric("Estimated Biomass", f"{est_biomass_kg} kg")
            v3.metric("Health Screening", disease_name)

            if disease_name != "Healthy Fish" and not dis.get("is_inconclusive"):
                st.warning(f"⚠️ **Possible Abnormality:** {disease_name} (Confidence: {disease_confidence:.2f})")
            else:
                st.success("✅ **Fish Appearance:** Normal / No obvious external lesions")
        else:
            st.error(det.get("error", "Failed to detect fish"))

# ================= 2. WATER MONITORING =================
with col_right:
    st.markdown("### 💧 Feature 2: Water Quality Monitoring")
    st.caption("Track the 5 key parameters: Temperature, pH, Dissolved Oxygen, Ammonia, and Turbidity.")

    preset_choice = st.selectbox("Quick Preset Scenario:", [
        "Normal / Safe Pond Conditions",
        "Low Dissolved Oxygen Alert (Hypoxia)",
        "High Ammonia & Toxic Water Alert",
        "Custom Manual Entry"
    ])

    if preset_choice == "Normal / Safe Pond Conditions":
        default_temp, default_ph, default_do, default_amm, default_turb = 28.5, 7.6, 6.2, 0.02, 30.0
    elif preset_choice == "Low Dissolved Oxygen Alert (Hypoxia)":
        default_temp, default_ph, default_do, default_amm, default_turb = 29.0, 7.4, 2.4, 0.04, 45.0
    elif preset_choice == "High Ammonia & Toxic Water Alert":
        default_temp, default_ph, default_do, default_amm, default_turb = 30.5, 8.4, 3.1, 0.35, 60.0
    else:
        default_temp, default_ph, default_do, default_amm, default_turb = 28.0, 7.5, 5.5, 0.03, 35.0

    w_col1, w_col2 = st.columns(2)
    with w_col1:
        in_temp = st.number_input("Temperature (°C)", 15.0, 40.0, float(default_temp), 0.5)
        in_ph = st.number_input("pH Level", 4.0, 11.0, float(default_ph), 0.1)
        in_turb = st.number_input("Turbidity (NTU)", 5.0, 200.0, float(default_turb), 5.0)
    with w_col2:
        in_do = st.number_input("Dissolved Oxygen (mg/L)", 0.0, 15.0, float(default_do), 0.1)
        in_amm = st.number_input("Ammonia - TAN (mg/L)", 0.0, 3.0, float(default_amm), 0.01)

    # Evaluate Water
    wq_eval = evaluate_water_quality_risk(
        temperature=in_temp,
        ph=in_ph,
        dissolved_oxygen=in_do,
        ammonia=in_amm,
        turbidity=in_turb
    )

    st.markdown(f"**Current Water Status:** <span style='color:{wq_eval['status_color']}; font-weight:700;'>{wq_eval['badge']}</span>", unsafe_allow_html=True)

    if wq_eval["active_alerts"]:
        for alt in wq_eval["active_alerts"]:
            st.warning(f"⚠️ **{alt['parameter']}:** {alt['value']} — {alt['explanation']}")
    else:
        st.success("✅ All 5 water parameters are within optimal aquaculture ranges.")

st.divider()

# ================= 3. SMART DECISION SUPPORT =================
st.markdown("### 💡 Feature 3: Smart Decision Support & Feeding Guidance")
st.caption("AI combines visual fish condition, water measurements, and aquaculture rules to recommend immediate actions.")

# Run unified decision logic
water_dict = {
    "temperature": in_temp,
    "ph": in_ph,
    "dissolved_oxygen": in_do,
    "ammonia": in_amm,
    "turbidity": in_turb
}
vision_dict = {
    "fish_count": fish_count,
    "disease_prediction": disease_name,
    "disease_confidence": disease_confidence,
    "disease_inconclusive": False
}

dec = generate_smart_decision_support(
    water_readings=water_dict,
    vision_results=vision_dict,
    calibrated_mean_weight_kg=0.35 if fish_count > 0 else 0.5
)

# Overall Banner
st.markdown(
    f"""
    <div style="background-color: {dec['banner_color']}; color: white; padding: 14px 20px; border-radius: 8px; font-size: 1.2rem; font-weight: 700; margin-bottom: 15px;">
        {dec['banner']} (Risk Score: {dec['composite_risk_score']}/100)
    </div>
    """,
    unsafe_allow_html=True
)

dec_col1, dec_col2 = st.columns([1, 1], gap="medium")

with dec_col1:
    st.markdown("#### 🔍 Observed Issues & Explanations")
    if dec["identified_risk_factors"]:
        for rf in dec["identified_risk_factors"]:
            st.markdown(f"- ⚠️ **{rf}**")
        for exp in dec["scientific_explanations"]:
            st.info(f"💡 {exp}")
    else:
        st.success("✅ No environmental hazards or visible fish abnormalities detected.")

with dec_col2:
    st.markdown("#### 🛠️ Recommended Farmer Actions")
    for act in dec["prioritized_action_items"]:
        st.markdown(f"- **{act}**")

    st.markdown("#### 🍽️ Daily Feeding Recommendation")
    # Biomass for feed
    feed_biomass = est_biomass_kg if est_biomass_kg > 0 else 500.0
    feed_calc = calculate_feed_recommendation(
        total_biomass_kg=feed_biomass,
        life_stage="growout",
        water_temperature_c=in_temp,
        dissolved_oxygen_mg_l=in_do
    )

    f_box1, f_box2 = st.columns(2)
    f_box1.metric("Pond Biomass", f"{feed_biomass} kg")
    f_box2.metric("Recommended Daily Feed", f"{feed_calc['suggested_daily_feed_kg']} kg")

    if feed_calc["environmental_adjustments"]:
        for adj in feed_calc["environmental_adjustments"]:
            st.error(f"🛑 {adj}")
    else:
        st.caption(f"Suggested ration: {feed_calc['feed_per_meal_kg']} kg per meal ({feed_calc['meals_per_day']} meals/day).")

st.divider()
st.caption("AI-Powered Smart Aquaculture Decision Support System | Fourth-Year Cybersecurity Major Project | 100% Local Apple Silicon Processing")
