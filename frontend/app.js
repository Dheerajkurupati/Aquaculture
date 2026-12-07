/**
 * AquaPro AI - Million-Dollar Marine Telemetry & Vision Engine
 * Pure Vanilla JavaScript (ES6) with Living Water Background Ambience
 */

let activeFile = null;

document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) {
    lucide.createIcons();
  }
  initLivingWaterCanvas();
  setupFileUpload();
  setupAdjustBars();
  setupVisionSliders();
  setupAnalyzeAction();
});

// ----------------- LIVING UNDERWATER BACKGROUND CANVAS -----------------
function initLivingWaterCanvas() {
  const canvas = document.getElementById("ambientWaterCanvas");
  if (!canvas) return;

  const ctx = canvas.getContext("2d");
  let width, height;
  let mouse = { x: null, y: null };

  const resize = () => {
    width = canvas.width = window.innerWidth;
    height = canvas.height = window.innerHeight;
  };
  window.addEventListener("resize", resize);
  window.addEventListener("mousemove", (e) => {
    mouse.x = e.clientX;
    mouse.y = e.clientY;
  });
  resize();

  // Floating Bioluminescent Water Particles / Bubbles
  const particles = [];
  const particleCount = 28;

  for (let i = 0; i < particleCount; i++) {
    particles.push({
      x: Math.random() * width,
      y: Math.random() * height,
      radius: Math.random() * 2.5 + 1.0,
      vx: (Math.random() - 0.5) * 0.3,
      vy: -(Math.random() * 0.4 + 0.2), // gentle upward float
      alpha: Math.random() * 0.35 + 0.1,
      baseAlpha: Math.random() * 0.3 + 0.1,
      phase: Math.random() * Math.PI * 2
    });
  }

  // Subtle background fish silhouette drifting across depth
  const ambientFishes = [
    { x: -100, y: height * 0.25, speed: 0.6, size: 28, angle: 0 },
    { x: width + 100, y: height * 0.7, speed: -0.45, size: 36, angle: Math.PI }
  ];

  let frame = 0;

  function render() {
    frame++;
    ctx.clearRect(0, 0, width, height);

    // Deep Underwater Ambient Gradient
    const bgGrad = ctx.createLinearGradient(0, 0, 0, height);
    bgGrad.addColorStop(0, "#020713");
    bgGrad.addColorStop(0.5, "#041126");
    bgGrad.addColorStop(1, "#020815");
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, width, height);

    // Soft Bioluminescent Light Rays / Caustics
    const causticGrad = ctx.createRadialGradient(
      width * 0.2 + Math.sin(frame * 0.005) * 60,
      height * 0.15,
      20,
      width * 0.2,
      height * 0.15,
      width * 0.55
    );
    causticGrad.addColorStop(0, "rgba(0, 242, 254, 0.04)");
    causticGrad.addColorStop(1, "transparent");
    ctx.fillStyle = causticGrad;
    ctx.fillRect(0, 0, width, height);

    // Render Subtle Swimming Fish Silhouette in Background
    ambientFishes.forEach(fish => {
      fish.x += fish.speed;
      fish.y += Math.sin(frame * 0.02 + fish.size) * 0.3;

      if (fish.speed > 0 && fish.x > width + 150) fish.x = -150;
      if (fish.speed < 0 && fish.x < -150) fish.x = width + 150;

      ctx.save();
      ctx.translate(fish.x, fish.y);
      if (fish.speed < 0) ctx.scale(-1, 1);

      ctx.fillStyle = "rgba(0, 210, 255, 0.045)";
      ctx.beginPath();
      ctx.ellipse(0, 0, fish.size, fish.size * 0.35, 0, 0, Math.PI * 2);
      ctx.fill();

      // Tail fin
      ctx.beginPath();
      ctx.moveTo(-fish.size * 0.8, 0);
      ctx.lineTo(-fish.size * 1.3, -fish.size * 0.3);
      ctx.lineTo(-fish.size * 1.3, fish.size * 0.3);
      ctx.closePath();
      ctx.fill();
      ctx.restore();
    });

    // Draw Rising Water Particles
    particles.forEach(p => {
      p.y += p.vy;
      p.x += p.vx + Math.sin(frame * 0.02 + p.phase) * 0.25;

      // Mouse repulsion wave
      if (mouse.x !== null) {
        const dx = p.x - mouse.x;
        const dy = p.y - mouse.y;
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < 100) {
          const force = (100 - dist) / 100;
          p.x += (dx / dist) * force * 1.2;
          p.y += (dy / dist) * force * 1.2;
        }
      }

      if (p.y < -10) {
        p.y = height + 10;
        p.x = Math.random() * width;
      }

      ctx.beginPath();
      ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(0, 242, 254, ${p.alpha})`;
      ctx.shadowColor = "#00F2FE";
      ctx.shadowBlur = 8;
      ctx.fill();
      ctx.shadowBlur = 0;
    });

    requestAnimationFrame(render);
  }

  render();
}

// ----------------- IMAGE UPLOAD HANDLING -----------------
function setupFileUpload() {
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("fileInput");
  const dropzoneContent = document.getElementById("dropzoneContent");
  const previewArea = document.getElementById("previewArea");
  const previewImage = document.getElementById("previewImage");
  const previewFilename = document.getElementById("previewFilename");
  const removeFileBtn = document.getElementById("removeFileBtn");
  const validationWarning = document.getElementById("validationWarning");

  dropzone.addEventListener("click", (e) => {
    if (e.target !== removeFileBtn && !removeFileBtn.contains(e.target)) {
      fileInput.click();
    }
  });

  fileInput.addEventListener("change", (e) => {
    if (e.target.files && e.target.files[0]) {
      handleUserFile(e.target.files[0]);
    }
  });

  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("border-aqua-400", "bg-marine-900/90");
  });

  dropzone.addEventListener("dragleave", () => {
    dropzone.classList.remove("border-aqua-400", "bg-marine-900/90");
  });

  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("border-aqua-400", "bg-marine-900/90");
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleUserFile(e.dataTransfer.files[0]);
    }
  });

  removeFileBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    activeFile = null;
    fileInput.value = "";
    previewImage.src = "";
    previewArea.classList.add("hidden");
    dropzoneContent.classList.remove("hidden");
  });

  function handleUserFile(file) {
    activeFile = file;
    validationWarning.classList.add("hidden");
    previewFilename.textContent = `Pond Feed: ${file.name}`;

    const reader = new FileReader();
    reader.onload = (event) => {
      previewImage.src = event.target.result;
      dropzoneContent.classList.add("hidden");
      previewArea.classList.remove("hidden");
    };
    reader.readAsDataURL(file);
  }
}

// ----------------- INTERACTIVE WATER QUALITY ADJUST BARS -----------------
function setupAdjustBars() {
  const configs = [
    {
      id: "DO",
      slider: "sliderDO",
      valDisplay: "valDO",
      badge: "badgeDO",
      unit: "mg/L",
      eval: (v) => {
        if (v < 3.0) return { text: "CRITICAL HYPOXIA", cls: "bg-rose-500/25 text-rose-300 border border-rose-500/40 glow-rose" };
        if (v < 5.0) return { text: "SUBOPTIMAL", cls: "bg-amber-500/20 text-amber-300 border border-amber-500/40" };
        return { text: "OPTIMAL", cls: "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" };
      }
    },
    {
      id: "Amm",
      slider: "sliderAmm",
      valDisplay: "valAmm",
      badge: "badgeAmm",
      unit: "mg/L",
      eval: (v) => {
        if (v > 0.05) return { text: "TOXIC HIGH", cls: "bg-rose-500/25 text-rose-300 border border-rose-500/40 glow-rose" };
        if (v > 0.03) return { text: "ATTENTION", cls: "bg-amber-500/20 text-amber-300 border border-amber-500/40" };
        return { text: "SAFE", cls: "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" };
      }
    },
    {
      id: "Temp",
      slider: "sliderTemp",
      valDisplay: "valTemp",
      badge: "badgeTemp",
      unit: "°C",
      eval: (v) => {
        if (v < 25.0) return { text: "COLD STRESS", cls: "bg-amber-500/20 text-amber-300 border border-amber-500/40" };
        if (v > 32.0) return { text: "HEAT STRESS", cls: "bg-amber-500/20 text-amber-300 border border-amber-500/40" };
        return { text: "OPTIMAL", cls: "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" };
      }
    },
    {
      id: "PH",
      slider: "sliderPH",
      valDisplay: "valPH",
      badge: "badgePH",
      unit: "pH",
      eval: (v) => {
        if (v < 6.5) return { text: "ACID STRESS", cls: "bg-rose-500/25 text-rose-300 border border-rose-500/40" };
        if (v > 8.5) return { text: "ALKALINE / NH₃ GAS", cls: "bg-rose-500/25 text-rose-300 border border-rose-500/40 glow-rose" };
        return { text: "OPTIMAL", cls: "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" };
      }
    },
    {
      id: "Turb",
      slider: "sliderTurb",
      valDisplay: "valTurb",
      badge: "badgeTurb",
      unit: "NTU",
      eval: (v) => {
        if (v > 45.0) return { text: "MURKY (> 45)", cls: "bg-amber-500/20 text-amber-300 border border-amber-500/40" };
        if (v < 15.0) return { text: "VERY CLEAR", cls: "bg-sky-500/20 text-sky-300 border border-sky-500/30" };
        return { text: "OPTIMAL", cls: "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" };
      }
    }
  ];

  configs.forEach(cfg => {
    const slider = document.getElementById(cfg.slider);
    const valDisplay = document.getElementById(cfg.valDisplay);
    const badge = document.getElementById(cfg.badge);

    const update = (val) => {
      const num = parseFloat(val);
      const formatted = cfg.id === "Amm" ? num.toFixed(2) : num.toFixed(1);
      valDisplay.textContent = `${formatted} ${cfg.unit}`;

      const res = cfg.eval(num);
      badge.textContent = res.text;
      badge.className = `text-[10px] font-mono font-bold px-2.5 py-0.5 rounded-full transition-all ${res.cls}`;
    };

    slider.addEventListener("input", (e) => update(e.target.value));
    update(slider.value);
  });
}

function setupVisionSliders() {
  const confSlider = document.getElementById("confSlider");
  const confDisplay = document.getElementById("confDisplay");
  confSlider.addEventListener("input", (e) => {
    confDisplay.textContent = `${e.target.value}%`;
  });

  const weightSlider = document.getElementById("weightSlider");
  const weightDisplay = document.getElementById("weightDisplay");
  weightSlider.addEventListener("input", (e) => {
    weightDisplay.textContent = `${parseFloat(e.target.value).toFixed(2)} kg`;
  });
}

// ----------------- EXECUTE AI DIAGNOSTIC ENGINE -----------------
function setupAnalyzeAction() {
  const btn = document.getElementById("analyzeBtn");
  const btnText = document.getElementById("btnText");
  const btnSpinner = document.getElementById("btnSpinner");
  const validationWarning = document.getElementById("validationWarning");
  const scanlineLaser = document.getElementById("scanlineLaser");
  const visionLoadingOverlay = document.getElementById("visionLoadingOverlay");

  btn.addEventListener("click", async () => {
    if (!activeFile) {
      validationWarning.classList.remove("hidden");
      validationWarning.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    validationWarning.classList.add("hidden");

    // UI Loading state & Cyber Laser Animation
    btn.disabled = true;
    btnSpinner.classList.remove("hidden");
    btnText.textContent = "SYNTHESIZING NEURAL VISION & TELEMETRY FUSION...";
    scanlineLaser.classList.remove("hidden");
    visionLoadingOverlay.classList.remove("hidden");
    visionLoadingOverlay.classList.add("flex");

    const doVal = parseFloat(document.getElementById("sliderDO").value) || 5.5;
    const tempVal = parseFloat(document.getElementById("sliderTemp").value) || 29.0;
    const turbVal = parseFloat(document.getElementById("sliderTurb").value) || 30.0;
    const ammVal = parseFloat(document.getElementById("sliderAmm").value) || 0.03;
    const phVal = parseFloat(document.getElementById("sliderPH").value) || 7.5;
    const meanWeight = parseFloat(document.getElementById("weightSlider").value) || 0.35;
    const confThreshold = (parseFloat(document.getElementById("confSlider").value) / 100).toFixed(2);

    const formData = new FormData();
    formData.append("file", activeFile);
    formData.append("dissolved_oxygen", doVal);
    formData.append("temperature", tempVal);
    formData.append("turbidity", turbVal);
    formData.append("ammonia", ammVal);
    formData.append("ph", phVal);
    formData.append("mean_weight_kg", meanWeight);
    formData.append("confidence_threshold", confThreshold);

    try {
      const response = await fetch("/api/analyze-full", {
        method: "POST",
        body: formData
      });

      if (!response.ok) {
        throw new Error(`Server returned HTTP ${response.status}`);
      }

      const result = await response.json();
      renderResults(result, { doVal, ammVal, tempVal, phVal, turbVal });

    } catch (err) {
      console.error("Pipeline failure:", err);
      alert(`AI Execution Error: ${err.message}. Please verify the Python FastAPI server is running.`);
    } finally {
      btn.disabled = false;
      btnSpinner.classList.add("hidden");
      btnText.textContent = "🚀 Analyze Pond & Generate AI Recommendations";
      scanlineLaser.classList.add("hidden");
      visionLoadingOverlay.classList.add("hidden");
      visionLoadingOverlay.classList.remove("flex");
    }
  });
}

// ----------------- RENDER RESULTS TO DOM -----------------
function renderResults(data, inputs) {
  const { vision, water_quality, decision, feed, performance } = data;

  const resultsSection = document.getElementById("resultsSection");
  resultsSection.classList.remove("hidden");

  // Latency
  document.getElementById("latencyBadge").textContent = `Latency: ${performance.total_latency_ms || vision.latency_ms} ms`;

  // Hero Status Banner
  const statusBanner = document.getElementById("statusBanner");
  const statusBannerTitle = document.getElementById("statusBannerTitle");
  const statusBannerSubtitle = document.getElementById("statusBannerSubtitle");
  const statusRiskBadge = document.getElementById("statusRiskBadge");
  const statusIconWrap = document.getElementById("statusIconWrap");
  const aeratorActuatorBadge = document.getElementById("aeratorActuatorBadge");
  const feederActuatorBadge = document.getElementById("feederActuatorBadge");

  const score = decision.composite_risk_score || 0;
  statusRiskBadge.textContent = `RISK SCORE: ${score}/100`;

  if (score >= 50 || decision.advisory_level.includes("CRITICAL")) {
    statusBanner.className = "rounded-2xl p-5 sm:p-6 border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 bg-rose-950/60 border-rose-500/60 glow-rose";
    statusIconWrap.className = "p-3.5 rounded-2xl bg-rose-500/25 text-rose-400 border border-rose-500/40";
    statusIconWrap.innerHTML = `<i data-lucide="alert-octagon" class="w-8 h-8"></i>`;
    statusBannerTitle.textContent = "CRITICAL INTERVENTION REQUIRED";
    statusBannerTitle.className = "text-lg sm:text-xl font-extrabold text-rose-200 tracking-wide";
    statusRiskBadge.className = "text-xs px-3 py-1 rounded-full font-mono font-bold bg-rose-500/30 text-rose-200 border border-rose-500/50";
    statusBannerSubtitle.textContent = decision.explanations && decision.explanations[0] 
      ? decision.explanations[0] 
      : "Lethal water condition detected. Surface aerators engaged at 100% duty cycle. Daily feeding suspended to avoid mass finfish asphyxiation.";

    aeratorActuatorBadge.textContent = "ACTIVATED (100% DUTY)";
    aeratorActuatorBadge.className = "font-bold text-rose-400 text-sm mt-0.5 animate-pulse";
    feederActuatorBadge.textContent = "SAFETY HALTED";
    feederActuatorBadge.className = "font-bold text-rose-400 text-sm mt-0.5";

  } else if (score >= 25 || decision.advisory_level.includes("HIGH")) {
    statusBanner.className = "rounded-2xl p-5 sm:p-6 border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 bg-amber-950/50 border-amber-500/60";
    statusIconWrap.className = "p-3.5 rounded-2xl bg-amber-500/20 text-amber-400 border border-amber-500/40";
    statusIconWrap.innerHTML = `<i data-lucide="alert-triangle" class="w-8 h-8"></i>`;
    statusBannerTitle.textContent = "HIGH HEALTH ALERT: CORRECTIVE ACTION REQUIRED";
    statusBannerTitle.className = "text-lg sm:text-xl font-extrabold text-amber-200 tracking-wide";
    statusRiskBadge.className = "text-xs px-3 py-1 rounded-full font-mono font-bold bg-amber-500/30 text-amber-200 border border-amber-500/50";
    statusBannerSubtitle.textContent = "Sub-optimal parameters detected. Supplemental aeration active; feeding ration reduced to control ammonia waste.";

    aeratorActuatorBadge.textContent = "SUPPLEMENTAL ACTIVE";
    aeratorActuatorBadge.className = "font-bold text-amber-400 text-sm mt-0.5";
    feederActuatorBadge.textContent = "RATION REDUCED";
    feederActuatorBadge.className = "font-bold text-amber-400 text-sm mt-0.5";

  } else {
    statusBanner.className = "rounded-2xl p-5 sm:p-6 border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 bg-emerald-950/40 border-emerald-500/50 glow-emerald";
    statusIconWrap.className = "p-3.5 rounded-2xl bg-emerald-500/20 text-emerald-400 border border-emerald-500/30";
    statusIconWrap.innerHTML = `<i data-lucide="shield-check" class="w-8 h-8"></i>`;
    statusBannerTitle.textContent = "POND STATUS NORMAL";
    statusBannerTitle.className = "text-lg sm:text-xl font-extrabold text-white tracking-wide";
    statusRiskBadge.className = "text-xs px-3 py-1 rounded-full font-mono font-bold bg-emerald-500/30 text-emerald-300 border border-emerald-500/40";
    statusBannerSubtitle.textContent = "All 5 critical aquaculture parameters comply with ICAR / FAO guidelines. Finfish school is swimming normally with zero visible pathology.";

    aeratorActuatorBadge.textContent = "STANDBY (ECO)";
    aeratorActuatorBadge.className = "font-bold text-slate-300 text-sm mt-0.5";
    feederActuatorBadge.textContent = "SCHEDULED";
    feederActuatorBadge.className = "font-bold text-aqua-400 text-sm mt-0.5";
  }

  // Card 1: 🐟 1. Finfish Computer Vision
  const annotatedImage = document.getElementById("annotatedImage");
  const annotatedCaption = document.getElementById("annotatedCaption");
  if (vision.annotated_image_base64) {
    annotatedImage.src = vision.annotated_image_base64;
  } else {
    annotatedImage.src = document.getElementById("previewImage").src;
  }
  annotatedCaption.textContent = `AI Vision: ${vision.fish_count} fish identified with bounding boxes (${(vision.latency_ms || 8.3).toFixed(1)} ms)`;

  document.getElementById("resFishCount").innerHTML = `${vision.fish_count} <span class="text-xs font-normal text-slate-400">fish</span>`;
  document.getElementById("resFishConf").textContent = `Mean Conf: ${vision.mean_confidence}% (${vision.latency_ms.toFixed(1)} ms)`;
  document.getElementById("resBiomass").innerHTML = `${vision.estimated_biomass_kg.toFixed(2)} <span class="text-xs font-normal text-slate-400">kg</span>`;

  const diseaseClass = document.getElementById("resDiseaseClass");
  const diseaseConf = document.getElementById("resDiseaseConf");
  const diseaseNote = document.getElementById("resDiseaseNote");
  diseaseConf.textContent = `${vision.disease_confidence}%`;

  if (vision.disease_class !== "Healthy Fish" && !vision.disease_inconclusive) {
    diseaseClass.className = "text-xs font-bold text-rose-400 flex items-center space-x-1.5";
    diseaseClass.innerHTML = `<i data-lucide="alert-circle" class="w-4 h-4 flex-shrink-0"></i><span>⚠️ ${vision.disease_class}</span>`;
    diseaseNote.textContent = "Visual abnormality detected on operculum, fins, or skin tissue. Recommend sample isolation and pond disinfection.";
  } else {
    diseaseClass.className = "text-xs font-bold text-emerald-400 flex items-center space-x-1.5";
    diseaseClass.innerHTML = `<i data-lucide="shield-check" class="w-4 h-4 flex-shrink-0"></i><span>Healthy Fish (No external lesions)</span>`;
    diseaseNote.textContent = "Underwater morphology exhibits intact dorsal, caudal fins, clear operculum, and uniform pigmentation.";
  }

  // Card 2: 💧 2. Water Quality
  const doBadge = inputs.doVal < 3.0 ? "🚨 Critical Low" : (inputs.doVal < 5.0 ? "⚠️ Low" : "✅ Optimal");
  const ammBadge = inputs.ammVal > 0.05 ? "🚨 Toxic High" : "✅ Safe";
  const tempBadge = (inputs.tempVal >= 25.0 && inputs.tempVal <= 32.0) ? "✅ Optimal" : "⚠️ Suboptimal";
  const phBadge = (inputs.phVal >= 6.5 && inputs.phVal <= 8.5) ? "✅ Optimal" : "⚠️ Suboptimal";
  const turbBadge = (inputs.turbVal >= 15.0 && inputs.turbVal <= 45.0) ? "✅ Optimal" : "⚠️ Suboptimal";

  document.getElementById("resDO").textContent = `${inputs.doVal.toFixed(1)} mg/L (${doBadge})`;
  document.getElementById("resAmm").textContent = `${inputs.ammVal.toFixed(2)} mg/L (${ammBadge})`;
  document.getElementById("resTemp").textContent = `${inputs.tempVal.toFixed(1)} °C (${tempBadge})`;
  document.getElementById("resPH").textContent = `${inputs.phVal.toFixed(1)} (${phBadge})`;
  document.getElementById("resTurb").textContent = `${inputs.turbVal.toFixed(1)} NTU (${turbBadge})`;

  const alertsContainer = document.getElementById("alertsContainer");
  alertsContainer.innerHTML = "";
  if (water_quality.alerts && water_quality.alerts.length > 0) {
    water_quality.alerts.forEach(alert => {
      const isCrit = alert.severity === "CRITICAL";
      const div = document.createElement("div");
      div.className = `p-2.5 rounded-xl border text-xs leading-relaxed ${
        isCrit ? "bg-rose-500/15 border-rose-500/30 text-rose-200" : "bg-amber-500/15 border-amber-500/30 text-amber-200"
      }`;
      div.innerHTML = `
        <div class="flex items-start space-x-1.5">
          <i data-lucide="${isCrit ? 'alert-octagon' : 'alert-triangle'}" class="w-3.5 h-3.5 mt-0.5 flex-shrink-0 text-${isCrit ? 'rose' : 'amber'}-400"></i>
          <div>
            <strong class="font-bold">${alert.parameter}:</strong> ${alert.explanation}
          </div>
        </div>
      `;
      alertsContainer.appendChild(div);
    });
  } else {
    alertsContainer.innerHTML = `
      <div class="p-2.5 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 flex items-center space-x-2">
        <i data-lucide="check-circle" class="w-4 h-4 text-emerald-400 flex-shrink-0"></i>
        <span>All 5 parameters comply with ICAR / FAO aquaculture norms.</span>
      </div>
    `;
  }

  // Card 3: 💡 3. AI Recommendations
  const hazardsArea = document.getElementById("hazardsArea");
  const hazardsList = document.getElementById("hazardsList");
  hazardsList.innerHTML = "";
  if (decision.identified_risk_factors && decision.identified_risk_factors.length > 0) {
    hazardsArea.classList.remove("hidden");
    decision.identified_risk_factors.forEach(rf => {
      const d = document.createElement("div");
      d.className = "p-1.5 rounded bg-rose-500/15 border border-rose-500/30 text-rose-300";
      d.textContent = `⚠️ ${rf}`;
      hazardsList.appendChild(d);
    });
  } else {
    hazardsArea.classList.add("hidden");
  }

  const remediationList = document.getElementById("remediationList");
  remediationList.innerHTML = "";
  const actions = decision.prioritized_actions && decision.prioritized_actions.length > 0
    ? decision.prioritized_actions
    : ["Maintain scheduled aeration cycle and routine water monitoring."];

  actions.forEach(action => {
    const li = document.createElement("li");
    li.className = "p-2.5 rounded-xl bg-marine-950/70 border border-slate-800 flex items-start space-x-2";
    li.innerHTML = `
      <i data-lucide="check-circle" class="w-4 h-4 text-aqua-400 flex-shrink-0 mt-0.5"></i>
      <span>${action}</span>
    `;
    remediationList.appendChild(li);
  });

  // Feed Section
  document.getElementById("feedKgDisplay").textContent = feed.daily_feed_kg.toFixed(2);
  document.getElementById("feedRateBadge").textContent = `${feed.feeding_rate_percent.toFixed(1)}% Biomass`;

  const feedHaltAlert = document.getElementById("feedHaltAlert");
  const feedHaltReason = document.getElementById("feedHaltReason");
  if (feed.feed_halted) {
    feedHaltAlert.classList.remove("hidden");
    const reasons = feed.environmental_adjustments || [];
    feedHaltReason.textContent = reasons.length > 0 ? reasons.join(" ") : "FEEDING HALTED: High ammonia or low DO suppresses feeding appetite.";
  } else {
    feedHaltAlert.classList.add("hidden");
  }

  // Refresh Lucide Icons
  if (window.lucide) {
    lucide.createIcons();
  }

  // Smooth scroll
  resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
}
