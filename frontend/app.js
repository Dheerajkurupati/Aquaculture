/**
 * AquaPro AI - Enterprise Multi-Pond, IoT-Ready & RBAC Frontend Engine
 */

let activeFile = null;
let authToken = localStorage.getItem("aquapro_token") || null;
let currentUser = null;
let activePondId = localStorage.getItem("aquapro_pond") || "pond_1";
let currentLang = localStorage.getItem("aquapro_lang") || "en";
let currentPeriod = "daily";
let waterChartInstance = null;
let growthChartInstance = null;

document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) lucide.createIcons();
  initLivingWaterCanvas();
  setupLanguageToggle();
  setupAuthHandlers();
  setupTabNavigation();
  setupFileUpload();
  setupAdjustBars();
  setupVisionSliders();
  setupAnalyzeAction();
  setupAnalyticsHandlers();
  setupPondsAndAlertsHandlers();
  setupIotAndSecurityHandlers();

  applyLanguage(currentLang);
  bootstrapSession();
});

// ----------------- AUTHENTICATED FETCH HELPER -----------------
async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  if (authToken) {
    headers.set("Authorization", `Bearer ${authToken}`);
  }
  const resp = await fetch(url, { ...options, headers });
  if (resp.status === 401 && !url.includes("/api/auth/login") && !url.includes("/api/auth/register")) {
    handleLogout();
    throw new Error("Session expired. Please sign in again.");
  }
  return resp;
}

// ----------------- BILINGUAL SUPPORT (EN / తెలుగు) -----------------
function setupLanguageToggle() {
  const btn = document.getElementById("langToggleBtn");
  btn.addEventListener("click", () => {
    currentLang = currentLang === "en" ? "te" : "en";
    localStorage.setItem("aquapro_lang", currentLang);
    applyLanguage(currentLang);
  });
}

function applyLanguage(lang) {
  const dict = (window.AQUA_I18N && window.AQUA_I18N[lang]) || {};
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (dict[key]) {
      el.textContent = dict[key];
    }
  });
  const btn = document.getElementById("langToggleBtn");
  if (btn) btn.textContent = lang === "en" ? "EN / తెలుగు" : "తెలుగు / EN";
}

// ----------------- AUTHENTICATION & RBAC -----------------
function setupAuthHandlers() {
  const tabLogin = document.getElementById("authTabLogin");
  const tabReg = document.getElementById("authTabRegister");
  const loginForm = document.getElementById("loginForm");
  const regForm = document.getElementById("registerForm");
  const errBox = document.getElementById("authErrorBox");

  const showErr = (msg) => {
    errBox.textContent = msg;
    errBox.classList.remove("hidden");
  };
  const clearErr = () => errBox.classList.add("hidden");

  tabLogin.addEventListener("click", () => {
    clearErr();
    loginForm.classList.remove("hidden");
    regForm.classList.add("hidden");
    tabLogin.className = "py-2 rounded-lg bg-aqua-400/15 text-aqua-400 border border-aqua-400/30 transition-all";
    tabReg.className = "py-2 rounded-lg text-slate-400 hover:text-white transition-all";
  });

  tabReg.addEventListener("click", () => {
    clearErr();
    regForm.classList.remove("hidden");
    loginForm.classList.add("hidden");
    tabReg.className = "py-2 rounded-lg bg-aqua-400/15 text-aqua-400 border border-aqua-400/30 transition-all";
    tabLogin.className = "py-2 rounded-lg text-slate-400 hover:text-white transition-all";
  });

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearErr();
    try {
      const resp = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: document.getElementById("loginUsername").value.trim(),
          password: document.getElementById("loginPassword").value,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Login failed.");
      onAuthSuccess(data);
    } catch (err) {
      showErr(err.message);
    }
  });

  regForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearErr();
    try {
      const resp = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: document.getElementById("regFullName").value.trim(),
          username: document.getElementById("regUsername").value.trim(),
          email: document.getElementById("regEmail").value.trim(),
          password: document.getElementById("regPassword").value,
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Registration failed.");
      onAuthSuccess(data);
    } catch (err) {
      showErr(err.message);
    }
  });

  document.getElementById("logoutBtn").addEventListener("click", handleLogout);
}

async function bootstrapSession() {
  const overlay = document.getElementById("authOverlay");
  if (!authToken) {
    overlay.classList.remove("hidden");
    return;
  }
  try {
    const resp = await apiFetch("/api/auth/me");
    if (!resp.ok) throw new Error("Unauthenticated");
    const data = await resp.json();
    currentUser = data.user;
    overlay.classList.add("hidden");
    applyRoleUI();
    await loadPondsAndAlerts();
  } catch {
    handleLogout();
  }
}

function onAuthSuccess(data) {
  authToken = data.access_token;
  currentUser = data.user;
  localStorage.setItem("aquapro_token", authToken);
  document.getElementById("authOverlay").classList.add("hidden");
  applyRoleUI();
  loadPondsAndAlerts();
}

function handleLogout() {
  authToken = null;
  currentUser = null;
  localStorage.removeItem("aquapro_token");
  document.getElementById("userControls").classList.add("hidden");
  document.getElementById("authOverlay").classList.remove("hidden");
}

function applyRoleUI() {
  if (!currentUser) return;
  document.getElementById("userControls").classList.remove("hidden");
  document.getElementById("currentUserBadge").textContent = `${currentUser.username} (${currentUser.role})`;

  const isViewer = currentUser.role === "viewer";
  const isAdmin = currentUser.role === "admin";

  document.getElementById("analyzeBtn").disabled = isViewer;
  document.getElementById("analyzeBtn").classList.toggle("opacity-50", isViewer);
  document.getElementById("navTabIot").classList.toggle("hidden", isViewer);
  document.getElementById("adminUsersSection").classList.toggle("hidden", !isAdmin);
}

// ----------------- TAB NAVIGATION -----------------
function setupTabNavigation() {
  const tabs = document.querySelectorAll(".nav-tab");
  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      const target = tab.getAttribute("data-tab");
      switchTab(target);
    });
  });

  document.getElementById("globalPondSelector").addEventListener("change", (e) => {
    activePondId = e.target.value;
    localStorage.setItem("aquapro_pond", activePondId);
    const activeTab = document.querySelector(".nav-tab-active")?.getAttribute("data-tab");
    if (activeTab === "analytics") loadAnalyticsAndGrowth();
    if (activeTab === "ponds") loadPondsAndAlerts();
    if (activeTab === "iot") loadIotAndSecurity();
  });
}

function switchTab(target) {
  document.querySelectorAll(".nav-tab").forEach((t) => {
    const isMatch = t.getAttribute("data-tab") === target;
    t.classList.toggle("nav-tab-active", isMatch);
    t.classList.toggle("text-slate-300", !isMatch);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
  const panel = document.getElementById(`tab-${target}`);
  if (panel) panel.classList.remove("hidden");

  if (target === "analytics") loadAnalyticsAndGrowth();
  if (target === "ponds") loadPondsAndAlerts();
  if (target === "iot") loadIotAndSecurity();
}

// ----------------- LIVING UNDERWATER BACKGROUND CANVAS -----------------
function initLivingWaterCanvas() {
  const canvas = document.getElementById("ambientWaterCanvas");
  if (!canvas) return;

  const ctx = canvas.getContext("2d");
  let width, height;
  const mouse = { x: null, y: null };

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

  const particles = Array.from({ length: 28 }, () => ({
    x: Math.random() * width,
    y: Math.random() * height,
    radius: Math.random() * 2.5 + 1.0,
    vx: (Math.random() - 0.5) * 0.3,
    vy: -(Math.random() * 0.4 + 0.2),
    alpha: Math.random() * 0.35 + 0.1,
    phase: Math.random() * Math.PI * 2,
  }));

  const ambientFishes = [
    { x: -100, y: height * 0.25, speed: 0.6, size: 28 },
    { x: width + 100, y: height * 0.7, speed: -0.45, size: 36 },
  ];

  let frame = 0;
  function render() {
    frame++;
    ctx.clearRect(0, 0, width, height);

    const bgGrad = ctx.createLinearGradient(0, 0, 0, height);
    bgGrad.addColorStop(0, "#020713");
    bgGrad.addColorStop(0.5, "#041126");
    bgGrad.addColorStop(1, "#020815");
    ctx.fillStyle = bgGrad;
    ctx.fillRect(0, 0, width, height);

    ambientFishes.forEach((fish) => {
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
      ctx.beginPath();
      ctx.moveTo(-fish.size * 0.8, 0);
      ctx.lineTo(-fish.size * 1.3, -fish.size * 0.3);
      ctx.lineTo(-fish.size * 1.3, fish.size * 0.3);
      ctx.closePath();
      ctx.fill();
      ctx.restore();
    });

    particles.forEach((p) => {
      p.y += p.vy;
      p.x += p.vx + Math.sin(frame * 0.02 + p.phase) * 0.25;
      if (mouse.x !== null) {
        const dx = p.x - mouse.x;
        const dy = p.y - mouse.y;
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist > 0 && dist < 100) {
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
      ctx.fill();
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
    if (e.target !== removeFileBtn && !removeFileBtn.contains(e.target)) fileInput.click();
  });

  fileInput.addEventListener("change", (e) => {
    if (e.target.files && e.target.files[0]) handleUserFile(e.target.files[0]);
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
    if (e.dataTransfer.files && e.dataTransfer.files[0]) handleUserFile(e.dataTransfer.files[0]);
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
      id: "DO", slider: "sliderDO", valDisplay: "valDO", badge: "badgeDO", unit: "mg/L",
      eval: (v) => v < 3.0 ? { text: "CRITICAL HYPOXIA", cls: "bg-rose-500/25 text-rose-300 border border-rose-500/40 glow-rose" }
        : v < 5.0 ? { text: "SUBOPTIMAL", cls: "bg-amber-500/20 text-amber-300 border border-amber-500/40" }
        : { text: "OPTIMAL", cls: "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" }
    },
    {
      id: "Amm", slider: "sliderAmm", valDisplay: "valAmm", badge: "badgeAmm", unit: "mg/L",
      eval: (v) => v > 0.05 ? { text: "TOXIC HIGH", cls: "bg-rose-500/25 text-rose-300 border border-rose-500/40 glow-rose" }
        : v > 0.03 ? { text: "ATTENTION", cls: "bg-amber-500/20 text-amber-300 border border-amber-500/40" }
        : { text: "SAFE", cls: "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" }
    },
    {
      id: "Temp", slider: "sliderTemp", valDisplay: "valTemp", badge: "badgeTemp", unit: "°C",
      eval: (v) => (v < 25.0 || v > 32.0) ? { text: v < 25 ? "COLD STRESS" : "HEAT STRESS", cls: "bg-amber-500/20 text-amber-300 border border-amber-500/40" }
        : { text: "OPTIMAL", cls: "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" }
    },
    {
      id: "PH", slider: "sliderPH", valDisplay: "valPH", badge: "badgePH", unit: "pH",
      eval: (v) => v < 6.5 ? { text: "ACID STRESS", cls: "bg-rose-500/25 text-rose-300 border border-rose-500/40" }
        : v > 8.5 ? { text: "ALKALINE / NH₃ GAS", cls: "bg-rose-500/25 text-rose-300 border border-rose-500/40 glow-rose" }
        : { text: "OPTIMAL", cls: "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" }
    },
    {
      id: "Turb", slider: "sliderTurb", valDisplay: "valTurb", badge: "badgeTurb", unit: "NTU",
      eval: (v) => v > 45.0 ? { text: "MURKY (> 45)", cls: "bg-amber-500/20 text-amber-300 border border-amber-500/40" }
        : v < 15.0 ? { text: "VERY CLEAR", cls: "bg-sky-500/20 text-sky-300 border border-sky-500/30" }
        : { text: "OPTIMAL", cls: "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30" }
    },
  ];

  configs.forEach((cfg) => {
    const slider = document.getElementById(cfg.slider);
    const valDisplay = document.getElementById(cfg.valDisplay);
    const badge = document.getElementById(cfg.badge);
    const update = (val) => {
      const num = parseFloat(val);
      valDisplay.textContent = `${cfg.id === "Amm" ? num.toFixed(2) : num.toFixed(1)} ${cfg.unit}`;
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
  confSlider.addEventListener("input", (e) => {
    document.getElementById("confDisplay").textContent = `${e.target.value}%`;
  });
  const weightSlider = document.getElementById("weightSlider");
  weightSlider.addEventListener("input", (e) => {
    document.getElementById("weightDisplay").textContent = `${parseFloat(e.target.value).toFixed(2)} kg`;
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
    formData.append("pond_id", activePondId);
    formData.append("file", activeFile);
    formData.append("dissolved_oxygen", doVal);
    formData.append("temperature", tempVal);
    formData.append("turbidity", turbVal);
    formData.append("ammonia", ammVal);
    formData.append("ph", phVal);
    formData.append("mean_weight_kg", meanWeight);
    formData.append("confidence_threshold", confThreshold);

    try {
      const response = await apiFetch("/api/analyze-full", { method: "POST", body: formData });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || `HTTP ${response.status}`);
      renderResults(result, { doVal, ammVal, tempVal, phVal, turbVal });
      refreshOpenAlertsBadge();
    } catch (err) {
      alert(`AI Execution Error: ${err.message}`);
    } finally {
      btn.disabled = false;
      btnSpinner.classList.add("hidden");
      applyLanguage(currentLang);
      scanlineLaser.classList.add("hidden");
      visionLoadingOverlay.classList.add("hidden");
      visionLoadingOverlay.classList.remove("flex");
    }
  });
}

function renderResults(data, inputs) {
  const { vision, water_quality, decision, feed, performance } = data;
  const resultsSection = document.getElementById("resultsSection");
  resultsSection.classList.remove("hidden");

  document.getElementById("latencyBadge").textContent = `Latency: ${performance.total_latency_ms || vision.latency_ms} ms`;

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
    statusBannerSubtitle.textContent = decision.explanations?.[0] || "Lethal water condition detected. Immediate aeration & feeding halt required.";
    aeratorActuatorBadge.textContent = "ACTIVATED (100% DUTY)";
    aeratorActuatorBadge.className = "font-bold text-rose-400 text-sm mt-0.5 animate-pulse";
    feederActuatorBadge.textContent = "SAFETY HALTED";
    feederActuatorBadge.className = "font-bold text-rose-400 text-sm mt-0.5";
  } else if (score >= 25 || decision.advisory_level.includes("HIGH")) {
    statusBanner.className = "rounded-2xl p-5 sm:p-6 border transition-all flex flex-col md:flex-row md:items-center justify-between gap-4 bg-amber-950/50 border-amber-500/60";
    statusIconWrap.className = "p-3.5 rounded-2xl bg-amber-500/20 text-amber-400 border border-amber-500/40";
    statusIconWrap.innerHTML = `<i data-lucide="alert-triangle" class="w-8 h-8"></i>`;
    statusBannerTitle.textContent = "HIGH HEALTH ALERT";
    statusBannerTitle.className = "text-lg sm:text-xl font-extrabold text-amber-200 tracking-wide";
    statusBannerSubtitle.textContent = "Sub-optimal parameters detected. Supplemental aeration active.";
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
    statusBannerSubtitle.textContent = "All 5 critical aquaculture parameters comply with ICAR / FAO guidelines.";
    aeratorActuatorBadge.textContent = "STANDBY (ECO)";
    aeratorActuatorBadge.className = "font-bold text-slate-300 text-sm mt-0.5";
    feederActuatorBadge.textContent = "SCHEDULED";
    feederActuatorBadge.className = "font-bold text-aqua-400 text-sm mt-0.5";
  }

  document.getElementById("annotatedImage").src = vision.annotated_image_base64 || document.getElementById("previewImage").src;
  document.getElementById("annotatedCaption").textContent = `AI Vision: ${vision.fish_count} fish identified (${(vision.latency_ms || 8.3).toFixed(1)} ms)`;
  document.getElementById("resFishCount").textContent = `${vision.fish_count} fish`;
  document.getElementById("resFishConf").textContent = `Mean Conf: ${vision.mean_confidence}%`;
  document.getElementById("resBiomass").textContent = `${vision.estimated_biomass_kg.toFixed(2)} kg`;

  const diseaseClass = document.getElementById("resDiseaseClass");
  const diseaseNote = document.getElementById("resDiseaseNote");
  document.getElementById("resDiseaseConf").textContent = `${vision.disease_confidence}%`;
  if (vision.disease_class !== "Healthy Fish" && !vision.disease_inconclusive) {
    diseaseClass.className = "text-xs font-bold text-rose-400";
    diseaseClass.textContent = `⚠️ ${vision.disease_class}`;
    diseaseNote.textContent = "Visual abnormality detected. Recommend sample isolation and water treatment.";
  } else {
    diseaseClass.className = "text-xs font-bold text-emerald-400";
    diseaseClass.textContent = "✅ Healthy Fish (No external lesions)";
    diseaseNote.textContent = "Intact fins, clear operculum, and uniform pigmentation.";
  }

  document.getElementById("resDO").textContent = `${inputs.doVal.toFixed(1)} mg/L`;
  document.getElementById("resAmm").textContent = `${inputs.ammVal.toFixed(2)} mg/L`;
  document.getElementById("resTemp").textContent = `${inputs.tempVal.toFixed(1)} °C`;
  document.getElementById("resPH").textContent = `${inputs.phVal.toFixed(1)}`;
  document.getElementById("resTurb").textContent = `${inputs.turbVal.toFixed(1)} NTU`;

  const alertsContainer = document.getElementById("alertsContainer");
  alertsContainer.innerHTML = "";
  if (water_quality.alerts?.length) {
    water_quality.alerts.forEach((a) => {
      const div = document.createElement("div");
      div.className = `p-2 rounded-xl border text-xs ${a.severity === "CRITICAL" ? "bg-rose-500/15 border-rose-500/30 text-rose-200" : "bg-amber-500/15 border-amber-500/30 text-amber-200"}`;
      div.innerHTML = `<strong>${a.parameter}:</strong> ${a.explanation}`;
      alertsContainer.appendChild(div);
    });
  } else {
    alertsContainer.innerHTML = `<div class="p-2 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-300">All 5 parameters within ICAR / FAO safe limits.</div>`;
  }

  const hazardsArea = document.getElementById("hazardsArea");
  const hazardsList = document.getElementById("hazardsList");
  hazardsList.innerHTML = "";
  if (decision.identified_risk_factors?.length) {
    hazardsArea.classList.remove("hidden");
    decision.identified_risk_factors.forEach((rf) => {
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
  const actions = decision.prioritized_actions?.length ? decision.prioritized_actions : ["Maintain scheduled aeration and routine monitoring."];
  actions.forEach((act) => {
    const li = document.createElement("li");
    li.className = "p-2 rounded-xl bg-marine-950/70 border border-slate-800 text-slate-300";
    li.textContent = `🔧 ${act}`;
    remediationList.appendChild(li);
  });

  document.getElementById("feedKgDisplay").textContent = feed.daily_feed_kg.toFixed(2);
  document.getElementById("feedRateBadge").textContent = `${feed.feeding_rate_percent.toFixed(1)}% Biomass`;
  const feedHaltAlert = document.getElementById("feedHaltAlert");
  if (feed.feed_halted) {
    feedHaltAlert.classList.remove("hidden");
    document.getElementById("feedHaltReason").textContent = feed.environmental_adjustments?.join(" ") || "FEEDING HALTED due to water stress.";
  } else {
    feedHaltAlert.classList.add("hidden");
  }

  if (window.lucide) lucide.createIcons();
  resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

// ----------------- TAB 2: ANALYTICS, GROWTH PREDICTION & REPORTS -----------------
function setupAnalyticsHandlers() {
  document.querySelectorAll(".period-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentPeriod = btn.getAttribute("data-period");
      document.querySelectorAll(".period-btn").forEach((b) => {
        const active = b.getAttribute("data-period") === currentPeriod;
        b.className = active
          ? "period-btn px-3 py-1 rounded-lg bg-aqua-400/20 text-aqua-300 font-bold"
          : "period-btn px-3 py-1 rounded-lg text-slate-400 hover:text-white font-semibold";
      });
      loadAnalyticsAndGrowth();
    });
  });

  document.getElementById("seedDemoBtn").addEventListener("click", async () => {
    const resp = await apiFetch(`/api/analytics/seed-demo?pond_id=${encodeURIComponent(activePondId)}`, { method: "POST" });
    if (resp.ok) {
      await loadAnalyticsAndGrowth();
      await refreshOpenAlertsBadge();
    }
  });
}

async function loadAnalyticsAndGrowth() {
  if (!authToken) return;
  try {
    const [wResp, gResp] = await Promise.all([
      apiFetch(`/api/analytics/water?pond_id=${encodeURIComponent(activePondId)}&period=${currentPeriod}`),
      apiFetch(`/api/growth/predict?pond_id=${encodeURIComponent(activePondId)}&horizon_days=90`),
    ]);
    if (wResp.ok) renderWaterChart(await wResp.json());
    if (gResp.ok) renderGrowthChart(await gResp.json());
  } catch (err) {
    console.error("Analytics load error:", err);
  }
}

function renderWaterChart(data) {
  const s = data.summary || {};
  document.getElementById("analyticsCountBadge").textContent = `${s.total_readings || 0} readings`;
  document.getElementById("sumAvgDO").textContent = s.avg_do !== null ? `${s.avg_do} mg/L` : "--";
  document.getElementById("sumAvgTemp").textContent = s.avg_temperature !== null ? `${s.avg_temperature} °C` : "--";
  document.getElementById("sumAvgAmm").textContent = s.avg_ammonia !== null ? `${s.avg_ammonia} mg/L` : "--";
  document.getElementById("sumAvgPH").textContent = s.avg_ph !== null ? `${s.avg_ph}` : "--";

  const ctx = document.getElementById("waterHistoryChart").getContext("2d");
  if (waterChartInstance) waterChartInstance.destroy();

  const labels = data.series.map((p) => p.bucket);
  waterChartInstance = new Chart(ctx, {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "Dissolved Oxygen (mg/L)", data: data.series.map((p) => p.avg_do), borderColor: "#00F2FE", backgroundColor: "rgba(0,242,254,0.1)", tension: 0.35 },
        { label: "Temperature (°C)", data: data.series.map((p) => p.avg_temperature), borderColor: "#F59E0B", tension: 0.35 },
        { label: "pH", data: data.series.map((p) => p.avg_ph), borderColor: "#34D399", tension: 0.35 },
        { label: "Ammonia x10 (mg/L)", data: data.series.map((p) => (p.avg_ammonia != null ? +(p.avg_ammonia * 10).toFixed(2) : null)), borderColor: "#FB7185", tension: 0.35 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: "#CBD5E1" } } },
      scales: {
        x: { ticks: { color: "#94A3B8" }, grid: { color: "rgba(255,255,255,0.05)" } },
        y: { ticks: { color: "#94A3B8" }, grid: { color: "rgba(255,255,255,0.05)" } },
      },
    },
  });
}

function renderGrowthChart(g) {
  document.getElementById("growthBasisBadge").textContent =
    g.model_basis === "historical_calibrated" ? "Model: Historical + Biological Calibrated" : "Model: Biological TGC Baseline";
  document.getElementById("grCurrentWeight").textContent = `${g.current_mean_weight_kg} kg`;
  document.getElementById("grCurrentBiomass").textContent = `${g.current_total_biomass_kg} kg`;
  document.getElementById("grDailyGain").textContent = `${g.estimated_daily_growth_g} g/day`;
  document.getElementById("grDaysHarvest").textContent = `${g.days_to_target_500g} days`;

  const ctx = document.getElementById("growthForecastChart").getContext("2d");
  if (growthChartInstance) growthChartInstance.destroy();

  const labels = g.forecast_points.map((p) => p.date);
  growthChartInstance = new Chart(ctx, {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Projected Total Biomass (kg)",
          data: g.forecast_points.map((p) => p.predicted_biomass_kg),
          borderColor: "#00F2FE",
          backgroundColor: "rgba(0,242,254,0.12)",
          fill: true,
          tension: 0.35,
          yAxisID: "y",
        },
        {
          label: "Projected Mean Fish Weight (kg)",
          data: g.forecast_points.map((p) => p.predicted_mean_weight_kg),
          borderColor: "#34D399",
          borderDash: [5, 5],
          tension: 0.35,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: "#CBD5E1" } } },
      scales: {
        x: { ticks: { color: "#94A3B8" }, grid: { color: "rgba(255,255,255,0.05)" } },
        y: { type: "linear", position: "left", ticks: { color: "#00F2FE" }, grid: { color: "rgba(255,255,255,0.05)" } },
        y1: { type: "linear", position: "right", ticks: { color: "#34D399" }, grid: { drawOnChartArea: false } },
      },
    },
  });
}

async function downloadReport(format) {
  try {
    const resp = await apiFetch(`/api/reports/export?pond_id=${encodeURIComponent(activePondId)}&format=${format}`);
    if (!resp.ok) throw new Error(`Export failed (${resp.status})`);
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${activePondId}_report.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  } catch (err) {
    alert(err.message);
  }
}

// ----------------- TAB 3: MULTI-POND MANAGEMENT & ALERTS -----------------
function setupPondsAndAlertsHandlers() {
  const form = document.getElementById("newPondForm");
  document.getElementById("toggleNewPondFormBtn").addEventListener("click", () => form.classList.toggle("hidden"));
  document.getElementById("cancelNewPondBtn").addEventListener("click", () => form.classList.add("hidden"));

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      name: document.getElementById("newPondName").value.trim(),
      species: document.getElementById("newPondSpecies").value,
      stocking_count: parseInt(document.getElementById("newPondStocking").value, 10) || 1000,
      initial_mean_weight_kg: parseFloat(document.getElementById("newPondWeight").value) || 0.05,
      location: document.getElementById("newPondLocation").value.trim(),
      volume_liters: parseFloat(document.getElementById("newPondVolume").value) || 50000,
    };
    const resp = await apiFetch("/api/ponds", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) {
      alert(data.detail || "Failed to create pond.");
      return;
    }
    activePondId = data.pond.pond_id;
    localStorage.setItem("aquapro_pond", activePondId);
    form.reset();
    form.classList.add("hidden");
    await loadPondsAndAlerts();
  });

  document.getElementById("alertsFilterSelect").addEventListener("change", loadAlertsOnly);
}

async function loadPondsAndAlerts() {
  if (!authToken) return;
  const pResp = await apiFetch("/api/ponds");
  if (pResp.ok) {
    const { ponds } = await pResp.json();
    const sel = document.getElementById("globalPondSelector");
    sel.innerHTML = "";
    ponds.forEach((p) => {
      const opt = document.createElement("option");
      opt.value = p.pond_id;
      opt.className = "bg-marine-950";
      opt.textContent = `${p.name} (${p.pond_id})`;
      if (p.pond_id === activePondId) opt.selected = true;
      sel.appendChild(opt);
    });
    if (!ponds.some((p) => p.pond_id === activePondId) && ponds.length) {
      activePondId = ponds[0].pond_id;
      sel.value = activePondId;
    }

    const grid = document.getElementById("pondsGrid");
    grid.innerHTML = "";
    ponds.forEach((p) => {
      const lw = p.latest_water;
      const isSelected = p.pond_id === activePondId;
      const card = document.createElement("div");
      card.className = `p-4 rounded-xl border transition-all space-y-2 text-xs ${isSelected ? "bg-aqua-400/10 border-aqua-400/50" : "bg-marine-950/70 border-slate-800"}`;
      card.innerHTML = `
        <div class="flex items-start justify-between gap-2">
          <div>
            <div class="font-bold text-white text-sm">${p.name}</div>
            <div class="text-[11px] font-mono text-slate-400">${p.pond_id} · ${p.species}</div>
          </div>
          ${p.open_alerts_count > 0 ? `<span class="px-2 py-0.5 rounded-full bg-rose-500/20 text-rose-300 border border-rose-500/40 font-mono text-[10px]">${p.open_alerts_count} open</span>` : `<span class="px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 text-[10px]">Normal</span>`}
        </div>
        <div class="text-[11px] text-slate-300">Stocking: <span class="font-mono">${p.stocking_count}</span> · Location: ${p.location || "N/A"}</div>
        <div class="text-[11px] font-mono text-aqua-300">${lw ? `DO: ${lw.dissolved_oxygen} mg/L | NH₃: ${lw.ammonia} | Temp: ${lw.temperature}°C` : "No readings yet"}</div>
        <div class="pt-1 flex items-center justify-between">
          <button type="button" onclick="selectActivePond('${p.pond_id}')" class="px-3 py-1 rounded-lg bg-aqua-400/15 hover:bg-aqua-400/25 text-aqua-300 font-semibold">
            ${isSelected ? "Active Pond" : "Monitor Pond"}
          </button>
        </div>
      `;
      grid.appendChild(card);
    });
  }
  await loadAlertsOnly();
}

function selectActivePond(pid) {
  activePondId = pid;
  localStorage.setItem("aquapro_pond", pid);
  document.getElementById("globalPondSelector").value = pid;
  loadPondsAndAlerts();
}

async function loadAlertsOnly() {
  const statusFilter = document.getElementById("alertsFilterSelect").value;
  const q = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
  const resp = await apiFetch(`/api/alerts${q}`);
  if (!resp.ok) return;
  const { alerts } = await resp.json();

  const openCount = alerts.filter((a) => a.status === "open").length;
  const pill = document.getElementById("openAlertsPill");
  pill.textContent = openCount;
  pill.classList.toggle("hidden", openCount === 0);

  const list = document.getElementById("alertsCenterList");
  list.innerHTML = "";
  if (!alerts.length) {
    list.innerHTML = `<div class="p-4 rounded-xl bg-marine-950/60 border border-slate-800 text-slate-400 text-center">No alerts recorded.</div>`;
    return;
  }

  alerts.forEach((a) => {
    const isOpen = a.status === "open";
    const item = document.createElement("div");
    item.className = `p-3 rounded-xl border space-y-1.5 ${isOpen ? "bg-rose-950/30 border-rose-500/40" : "bg-marine-950/60 border-slate-800"}`;
    item.innerHTML = `
      <div class="flex items-center justify-between">
        <span class="font-bold text-white font-mono">${a.pond_id} · ${a.advisory_level}</span>
        <span class="px-2 py-0.5 rounded text-[10px] font-mono uppercase ${isOpen ? "bg-rose-500/25 text-rose-300" : "bg-slate-800 text-slate-300"}">${a.status}</span>
      </div>
      <div class="text-slate-300">${a.remediation_summary}</div>
      <div class="flex items-center justify-between text-[10px] text-slate-400 font-mono">
        <span>Risk: ${a.composite_risk_score}/100 · ${String(a.timestamp).slice(0, 16)}</span>
        ${isOpen && currentUser?.role !== "viewer" ? `<div class="flex gap-1.5">
          <button type="button" onclick="actAlert(${a.id}, 'acknowledge')" class="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 hover:bg-amber-500/30">Ack</button>
          <button type="button" onclick="actAlert(${a.id}, 'resolve')" class="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 hover:bg-emerald-500/30">Resolve</button>
        </div>` : ""}
      </div>
    `;
    list.appendChild(item);
  });
}

async function actAlert(id, action) {
  await apiFetch(`/api/alerts/${id}/${action}`, { method: "POST" });
  await loadAlertsOnly();
}

async function refreshOpenAlertsBadge() {
  const resp = await apiFetch("/api/alerts?status=open");
  if (!resp.ok) return;
  const { count } = await resp.json();
  const pill = document.getElementById("openAlertsPill");
  pill.textContent = count;
  pill.classList.toggle("hidden", count === 0);
}

// ----------------- TAB 4: IOT & SECURITY MONITORING -----------------
function setupIotAndSecurityHandlers() {
  document.getElementById("registerDeviceForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const name = document.getElementById("newDeviceName").value.trim();
    const resp = await apiFetch("/api/iot/devices", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pond_id: activePondId, name, device_type: "ESP32_WQ_NODE" }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      alert(data.detail || "Device registration failed.");
      return;
    }
    document.getElementById("deviceCredsModal").classList.remove("hidden");
    document.getElementById("credDeviceId").textContent = `X-Device-ID: ${data.device.device_id}`;
    document.getElementById("credApiKey").textContent = `X-Device-Key: ${data.credentials.api_key}`;
    document.getElementById("credHmac").textContent = `HMAC Secret: ${data.credentials.hmac_secret}`;
    document.getElementById("newDeviceName").value = "";
    await loadIotAndSecurity();
  });

  document.getElementById("sendSimBtn").addEventListener("click", async () => {
    const payload = {
      pond_id: activePondId,
      dissolved_oxygen: parseFloat(document.getElementById("simDO").value),
      ammonia: parseFloat(document.getElementById("simAmm").value),
      temperature: parseFloat(document.getElementById("simTemp").value),
      ph: parseFloat(document.getElementById("simPH").value),
      turbidity: parseFloat(document.getElementById("simTurb").value),
    };
    const resp = await apiFetch("/api/iot/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    const box = document.getElementById("simResultBox");
    box.classList.remove("hidden");
    if (resp.ok) {
      box.className = "p-2.5 rounded-lg text-xs font-mono bg-aqua-400/10 border border-aqua-400/30 text-aqua-200";
      box.textContent = `Simulated packet saved (Reading #${data.reading_id}) · Status: ${data.water_quality_status} · Risk: ${data.risk_score}/100${data.alert_created_id ? ` · Alert #${data.alert_created_id} created!` : ""}`;
      await loadIotAndSecurity();
      await refreshOpenAlertsBadge();
    } else {
      box.className = "p-2.5 rounded-lg text-xs font-mono bg-rose-500/15 border border-rose-500/40 text-rose-300";
      box.textContent = data.detail || "Simulation error";
    }
  });

  document.getElementById("suspiciousOnlyChk").addEventListener("change", loadIotAndSecurity);
}

async function loadIotAndSecurity() {
  if (!authToken || currentUser?.role === "viewer") return;
  const suspiciousOnly = document.getElementById("suspiciousOnlyChk").checked;
  const [devResp, actResp] = await Promise.all([
    apiFetch("/api/iot/devices"),
    apiFetch(`/api/iot/activity?suspicious_only=${suspiciousOnly}`),
  ]);

  if (devResp.ok) {
    const { devices } = await devResp.json();
    const list = document.getElementById("iotDevicesList");
    list.innerHTML = devices.length ? "" : `<div class="text-slate-400 p-2">No ESP32 devices registered yet.</div>`;
    devices.forEach((d) => {
      const row = document.createElement("div");
      row.className = "p-2.5 rounded-xl bg-marine-950/70 border border-slate-800 flex items-center justify-between gap-2";
      row.innerHTML = `
        <div>
          <div class="font-bold text-white">${d.name} <span class="font-mono text-aqua-400">(${d.device_id})</span></div>
          <div class="text-[10px] text-slate-400 font-mono">Pond: ${d.pond_id} · Status: ${d.status} · Last Seen: ${d.last_seen_at ? d.last_seen_at.slice(0, 16) : "Never"}</div>
        </div>
        ${currentUser?.role === "admin" ? `<button type="button" onclick="toggleDeviceStatus('${d.device_id}', '${d.status === "active" ? "revoked" : "active"}')" class="px-2.5 py-1 rounded-lg border text-[10px] font-bold ${d.status === "active" ? "border-rose-500/40 text-rose-300" : "border-emerald-500/40 text-emerald-300"}">${d.status === "active" ? "Revoke" : "Activate"}</button>` : ""}
      `;
      list.appendChild(row);
    });
  }

  if (actResp.ok) {
    const { logs } = await actResp.json();
    const list = document.getElementById("activityLogsList");
    list.innerHTML = logs.length ? "" : `<div class="text-slate-400 p-2">No device activity recorded yet.</div>`;
    logs.forEach((l) => {
      const row = document.createElement("div");
      row.className = `p-2.5 rounded-xl border ${l.is_suspicious ? "bg-rose-950/40 border-rose-500/50 text-rose-200" : "bg-marine-950/70 border-slate-800 text-slate-300"}`;
      row.innerHTML = `
        <div class="flex items-center justify-between">
          <span class="font-bold">${l.is_suspicious ? "🚨 " : ""}${l.event_type} (${l.device_id})</span>
          <span class="text-[10px] text-slate-400">${String(l.timestamp).slice(0, 19)}</span>
        </div>
        <div class="text-[11px] mt-0.5">${l.details} · IP: ${l.ip_address || "internal"}</div>
      `;
      list.appendChild(row);
    });
  }

  if (currentUser?.role === "admin") {
    const uResp = await apiFetch("/api/auth/users");
    if (uResp.ok) {
      const { users } = await uResp.json();
      const grid = document.getElementById("adminUsersList");
      grid.innerHTML = "";
      users.forEach((u) => {
        const card = document.createElement("div");
        card.className = "p-3 rounded-xl bg-marine-950/70 border border-slate-800 space-y-2";
        card.innerHTML = `
          <div class="flex items-center justify-between">
            <span class="font-bold text-white">${u.full_name} (@${u.username})</span>
            <span class="px-2 py-0.5 rounded bg-aqua-400/15 text-aqua-300 font-mono text-[10px]">${u.role}</span>
          </div>
          <div class="text-[11px] text-slate-400">${u.email}</div>
          <div class="flex items-center gap-2 pt-1">
            <select onchange="changeUserRole(${u.id}, this.value)" class="bg-marine-900 border border-slate-700 rounded px-2 py-1 text-[11px] text-white">
              <option value="admin" ${u.role === "admin" ? "selected" : ""}>admin</option>
              <option value="operator" ${u.role === "operator" ? "selected" : ""}>operator</option>
              <option value="viewer" ${u.role === "viewer" ? "selected" : ""}>viewer</option>
            </select>
          </div>
        `;
        grid.appendChild(card);
      });
    }
  }
}

async function toggleDeviceStatus(deviceId, nextStatus) {
  await apiFetch(`/api/iot/devices/${deviceId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: nextStatus }),
  });
  await loadIotAndSecurity();
}

async function changeUserRole(userId, role) {
  const resp = await apiFetch(`/api/auth/users/${userId}/role`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ role }),
  });
  if (!resp.ok) {
    const err = await resp.json();
    alert(err.detail || "Role update failed.");
  }
  await loadIotAndSecurity();
}
