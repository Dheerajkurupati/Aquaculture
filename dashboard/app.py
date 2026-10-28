"""
AI-Powered Smart Aquaculture Decision Support System
Streamlined Dashboard matching MAJOR PROJECT.docx specifications.

Core Requirements:
1. Fish Monitoring: Detection, Counting, Biomass Estimation, Visual Health Screening
2. Water Quality Monitoring: 5 Parameters (Temp, pH, DO, Ammonia, Turbidity)
3. Smart Decision Support: Hazard alerts, actionable interventions, biomass-adjusted feeding advice
"""

import sys
from pathlib import Path

# Add src to path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_SRC_DIR = _PROJECT_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

import streamlit as st
import cv2
import numpy as np
from PIL import Image

# Import core project modules
from aquaculture.vision.detection import detect_fish_in_image
from aquaculture.vision.disease import classify_fish_health
from aquaculture.vision.biomass import calculate_feed_recommendation
from aquaculture.water_quality.alerts import evaluate_water_quality_risk
from aquaculture.decision.rules import generate_smart_decision_support

# Page configuration
st.set_page_config(
    page_title="Aquaculture AI Decision System",
    page_icon="🐟",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom styling for high contrast, clean cards
st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .status-card {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 16px;
        margin-bottom: 12px;
    }
    .metric-value { font-size: 1.4rem; font-weight: 700; color: #0f172a; }
    .metric-label { font-size: 0.85rem; color: #64748b; font-weight: 500; }
</style>
""", unsafe_allow_html=True)

# Header
st.title("🐟 AI-Powered Smart Aquaculture Decision Support System")
st.caption("Automated Fish Monitoring, Water Quality Telemetry & AI Advisory | Fourth-Year Major Project")
st.divider()

# ----------------- QUICK PRESET SCENARIO SELECTOR -----------------
st.subheader("📋 Select Test Scenario or Upload Custom Data")

preset_options = {
    "🟢 Scenario 1: Optimal Pond (Healthy Fish & Safe Water)": {
        "image": "data/sample/fish_images/pond_fish_group_8.jpg",
        "temp": 28.5,
        "ph": 7.4,
        "turb": 25.0,
        "do": 6.5,
        "ammonia": 0.02,
        "desc": "Normal conditions: Clean water, safe DO, safe ammonia, healthy schooling fish."
    },
    "🔴 Scenario 2: Emergency Risk (High Density, Hypoxia & High Ammonia)": {
        "image": "data/sample/fish_images/pond_fish_cluster_25.jpg",
        "temp": 31.0,
        "ph": 8.7,
        "turb": 55.0,
        "do": 2.2,
        "ammonia": 0.18,
        "desc": "Critical compound hazard: Low DO (< 3.0 mg/L) + Toxic Ammonia (> 0.05 mg/L). Tests emergency aerator alerts and automated feeding halt."
    },
    "🟡 Scenario 3: Moderate Density (16 Fish with Low Dissolved Oxygen)": {
        "image": "data/sample/fish_images/pond_fish_group_15.jpg",
        "temp": 29.5,
        "ph": 7.6,
        "turb": 38.0,
        "do": 3.4,
        "ammonia": 0.04,
        "desc": "Warning state: Borderline hypoxia requiring supplemental aeration."
    },
    "📤 Custom Input: Upload Your Own Fish Image & Enter Custom Values": {
        "image": None,
        "temp": 29.0,
        "ph": 7.5,
        "turb": 30.0,
        "do": 5.5,
        "ammonia": 0.03,
        "desc": "Upload any custom fish image (.jpg/.png) and manually input pond water readings."
    }
}

selected_scenario_name = st.selectbox(
    "Choose a pre-configured test scenario or test custom data:",
    list(preset_options.keys()),
    index=0
)
scenario = preset_options[selected_scenario_name]
st.info(f"ℹ️ **Scenario Details:** {scenario['desc']}")

# ----------------- INPUT SECTION -----------------
col_input1, col_input2 = st.columns([1, 1], gap="large")

with col_input1:
    st.subheader("1. Fish Monitoring Input")
    uploaded_file = None
    img_to_process = None

    if scenario["image"] is None:
        uploaded_file = st.file_uploader("Upload Fish Pond Image", type=["jpg", "jpeg", "png"])
        if uploaded_file is not None:
            img_to_process = Image.open(uploaded_file)
    else:
        sample_path = Path(scenario["image"])
        if sample_path.exists():
            img_to_process = str(sample_path)
            st.image(str(sample_path), caption=f"Selected Dataset Image: {sample_path.name}", width=340)

with col_input2:
    st.subheader("2. Water Quality Telemetry (5 Parameters)")
    w1, w2 = st.columns(2)
    with w1:
        in_temp = st.number_input("Water Temperature (°C)", value=scenario["temp"], step=0.5)
        in_ph = st.number_input("pH Level", value=scenario["ph"], step=0.1)
        in_turb = st.number_input("Turbidity (NTU)", value=scenario["turb"], step=1.0)
    with w2:
        in_do = st.number_input("Dissolved Oxygen (mg/L)", value=scenario["do"], step=0.1)
        in_amm = st.number_input("Ammonia (mg/L)", value=scenario["ammonia"], step=0.01)

st.divider()

# ----------------- RUN ANALYSIS -----------------
run_button = st.button("🚀 Analyze Pond & Generate AI Recommendations", type="primary")

if (run_button or img_to_process is not None) and img_to_process is not None:
    with st.spinner("Executing Computer Vision & Aquaculture Decision Logic..."):
        # 1. Vision: Detection & Counting
        det_result = detect_fish_in_image(img_to_process, confidence_threshold=0.30)
        fish_count = det_result.get("fish_count", 0)

        # 2. Vision: Health & Disease Screening
        disease_result = classify_fish_health(img_to_process, confidence_threshold=0.55)
        disease_class = disease_result.get("predicted_class", "Healthy Fish")
        disease_conf = disease_result.get("confidence", 0.0)

        # Biomass estimation: Fish count * standard harvest weight (0.35 kg/fish)
        est_biomass = round(fish_count * 0.35, 1)

        # 3. Water Quality Risk Evaluation
        water_dict = {
            "temperature": in_temp,
            "ph": in_ph,
            "dissolved_oxygen": in_do,
            "ammonia": in_amm,
            "turbidity": in_turb
        }
        wq_result = evaluate_water_quality_risk(
            temperature=in_temp,
            ph=in_ph,
            dissolved_oxygen=in_do,
            ammonia=in_amm,
            turbidity=in_turb
        )

        # 4. Multi-Modal Decision Fusion
        decision = generate_smart_decision_support(
            water_readings=water_dict,
            vision_results={
                "fish_count": fish_count,
                "disease_prediction": disease_class,
                "disease_confidence": disease_conf
            },
            calibrated_mean_weight_kg=0.35
        )

        # 5. Biomass-Adjusted Feeding Advice
        feed = calculate_feed_recommendation(
            total_biomass_kg=est_biomass if est_biomass > 0 else 250.0,
            water_temperature_c=in_temp,
            dissolved_oxygen_mg_l=in_do
        )

    # ----------------- RESULTS PRESENTATION (3 CARDS) -----------------
    st.subheader("📊 Pond Analysis Results")

    # Banner
    st.markdown(
        f"""
        <div style="background-color: {decision['banner_color']}; color: white; padding: 12px 20px; border-radius: 8px; font-size: 1.2rem; font-weight: 700; margin-bottom: 20px;">
            {decision['banner']} (Risk Score: {decision['composite_risk_score']}/100)
        </div>
        """,
        unsafe_allow_html=True
    )

    col_out1, col_out2, col_out3 = st.columns([1.2, 1, 1], gap="medium")

    # Feature 1: Fish Monitoring Card
    with col_out1:
        st.markdown("### 🐟 1. Fish Monitoring")
        if det_result.get("annotated_image_bgr") is not None:
            st.image(
                cv2.cvtColor(det_result["annotated_image_bgr"], cv2.COLOR_BGR2RGB),
                caption=f"AI Vision: {fish_count} fish identified with bounding boxes"
            )
        
        st.markdown(f"**Fish Count:** `{fish_count} fish`")
        st.markdown(f"**Estimated Biomass:** `{est_biomass} kg`")
        if disease_class != "Healthy Fish":
            st.markdown(f"**Health Screening:** ⚠️ *{disease_class}* (Conf: {disease_conf:.2f})")
        else:
            st.markdown("**Health Screening:** ✅ Normal / No external lesions")

    # Feature 2: Water Quality Monitoring Card
    with col_out2:
        st.markdown("### 💧 2. Water Quality")
        
        do_badge = "🚨 Critical Low" if in_do < 3.0 else ("⚠️ Low" if in_do < 5.0 else "✅ Optimal")
        amm_badge = "🚨 Toxic High" if in_amm > 0.05 else "✅ Safe"
        temp_badge = "✅ Optimal" if 25.0 <= in_temp <= 32.0 else "⚠️ Suboptimal"
        ph_badge = "✅ Optimal" if 6.5 <= in_ph <= 8.5 else "⚠️ Suboptimal"
        turb_badge = "✅ Optimal" if 15.0 <= in_turb <= 45.0 else "⚠️ Suboptimal"

        st.write(f"• **Dissolved Oxygen:** {in_do} mg/L ({do_badge})")
        st.write(f"• **Ammonia:** {in_amm} mg/L ({amm_badge})")
        st.write(f"• **Temperature:** {in_temp} °C ({temp_badge})")
        st.write(f"• **pH Level:** {in_ph} ({ph_badge})")
        st.write(f"• **Turbidity:** {in_turb} NTU ({turb_badge})")

        st.markdown("---")
        st.markdown("**Active Parameter Alerts:**")
        if wq_result["active_alerts"]:
            for alert in wq_result["active_alerts"]:
                st.warning(f"⚠️ **{alert['parameter']}:** {alert['explanation']}")
        else:
            st.success("✅ All 5 parameters within standard aquaculture ranges.")

    # Feature 3: Smart Decision Support Card
    with col_out3:
        st.markdown("### 💡 3. AI Recommendations")
        
        # Risk factors
        for rf in decision["identified_risk_factors"]:
            st.markdown(f"⚠️ **{rf}**")

        st.markdown("**Prioritized Farm Interventions:**")
        for item in decision["prioritized_action_items"]:
            st.markdown(f"- 🔧 {item}")

        st.markdown("---")
        st.markdown("**Biomass-Adjusted Feeding Advice:**")
        st.markdown(f"🍽️ **Suggested Feed:** `{feed['suggested_daily_feed_kg']} kg/day`")
        if feed["environmental_adjustments"]:
            for adj in feed["environmental_adjustments"]:
                st.error(f"🛑 {adj}")

st.divider()
st.caption("AI-Powered Smart Aquaculture Decision Support System | Ready for Client & Examiner Demonstration")
