/**
 * Smart Aquaculture DSS - Account-Scoped Multi-Pond, Analytics, Alerts & Bilingual Engine
 * Built on main branch's calm aqua-blue design system (#04121f / #4cc9f0).
 */

let activeFile = null;
let authToken = localStorage.getItem("aquapro_token") || null;
let currentUser = null;
let activePondId = localStorage.getItem("aquapro_pond") || "";
let currentLang = localStorage.getItem("aquapro_lang") || "en";
let soundEnabled = localStorage.getItem("aquapro_sound") !== "false";
let currentPeriod = "daily";
let paramChartInstances = {};
let growthChartInstance = null;
let lastAnalysisPayload = null;
let lastAnalysisInputs = null;

document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) lucide.createIcons();
  initQuietPondCanvas();
  setupSoundToggle();
  setupLanguageToggle();
  setupAuthHandlers();
  setupTabNavigation();
  setupFileUpload();
  setupAdjustBars();
  setupVisionSliders();
  syncAllRangeFills();
  setupAnalyzeAction();
  setupAnalyticsHandlers();
  setupPondsAndAlertsHandlers();
  setupIotAndSecurityHandlers();
  setupAdminHandlers();

  applyLanguage(currentLang);
  bootstrapSession();
});

// ----------------- AUTHENTICATED FETCH HELPER -----------------
async function apiFetch(url, options = {}) {
  const headers = new Headers(options.headers || {});
  if (authToken) headers.set("Authorization", `Bearer ${authToken}`);
  const resp = await fetch(url, { ...options, headers });
  if (resp.status === 401 && !url.includes("/api/auth/login") && !url.includes("/api/auth/register")) {
    handleLogout();
    throw new Error("Session expired. Please sign in again.");
  }
  return resp;
}

// ----------------- AUDIO & TOAST ALERT NOTIFICATIONS -----------------
function setupSoundToggle() {
  const btn = document.getElementById("soundToggleBtn");
  const updateIcon = () => {
    btn.innerHTML = `<i data-lucide="${soundEnabled ? "volume-2" : "volume-x"}" class="w-4 h-4"></i>`;
    btn.style.opacity = soundEnabled ? "1" : "0.55";
    if (window.lucide) lucide.createIcons();
  };
  btn.addEventListener("click", () => {
    soundEnabled = !soundEnabled;
    localStorage.setItem("aquapro_sound", String(soundEnabled));
    updateIcon();
  });
  updateIcon();
}

function playAlertSound(level) {
  if (!soundEnabled) return;
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const beep = (freq, startOffset, duration) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, ctx.currentTime + startOffset);
      gain.gain.setValueAtTime(0.12, ctx.currentTime + startOffset);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + startOffset + duration);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(ctx.currentTime + startOffset);
      osc.stop(ctx.currentTime + startOffset + duration);
    };
    if (level === "CRITICAL") {
      beep(880, 0.0, 0.18);
      beep(880, 0.24, 0.18);
      beep(660, 0.48, 0.28);
    } else {
      beep(620, 0.0, 0.22);
    }
  } catch {
    // Browser autoplay policy may block audio before user gesture
  }
}

function showAlertToast(title, body) {
  const toast = document.getElementById("alertToast");
  document.getElementById("alertToastTitle").textContent = title;
  document.getElementById("alertToastBody").textContent = body;
  toast.classList.remove("hidden");
  setTimeout(() => toast.classList.add("hidden"), 7000);
}

// ----------------- BILINGUAL SUPPORT (EN / తెలుగు) -----------------
function setupLanguageToggle() {
  document.getElementById("langToggleBtn").addEventListener("click", () => {
    currentLang = currentLang === "en" ? "te" : "en";
    localStorage.setItem("aquapro_lang", currentLang);
    applyLanguage(currentLang);
  });
}

function t(key) {
  return (window.AQUA_I18N?.[currentLang]?.[key]) || (window.AQUA_I18N?.en?.[key]) || key;
}

function td(text) {
  return window.translateDynamicText ? window.translateDynamicText(text, currentLang) : text;
}

function applyLanguage(lang) {
  const dict = (window.AQUA_I18N && window.AQUA_I18N[lang]) || {};
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (dict[key]) el.textContent = dict[key];
  });
  const btn = document.getElementById("langToggleBtn");
  if (btn) btn.textContent = lang === "en" ? "EN / తెలుగు" : "తెలుగు / EN";

  if (lastAnalysisPayload && lastAnalysisInputs) {
    renderResults(lastAnalysisPayload, lastAnalysisInputs, true);
  }
  if (authToken && !document.getElementById("tab-ponds").classList.contains("hidden")) {
    loadAlertsOnly();
  }
}

// ----------------- AUTHENTICATION & 2-ROLE RBAC (farmer / admin) -----------------
function setupAuthHandlers() {
  const tabLogin = document.getElementById("authTabLogin");
  const tabReg = document.getElementById("authTabRegister");
  const loginForm = document.getElementById("loginForm");
  const regForm = document.getElementById("registerForm");
  const errBox = document.getElementById("authErrorBox");

  const showErr = (msg) => { errBox.textContent = msg; errBox.classList.remove("hidden"); };
  const clearErr = () => errBox.classList.add("hidden");

  tabLogin.addEventListener("click", () => {
    clearErr();
    loginForm.classList.remove("hidden");
    regForm.classList.add("hidden");
    tabLogin.className = "py-2 rounded-lg bg-[#4cc9f0]/15 text-[#4cc9f0] border border-[#4cc9f0]/30";
    tabReg.className = "py-2 rounded-lg text-[#a8bfd3] hover:text-white";
  });

  tabReg.addEventListener("click", () => {
    clearErr();
    regForm.classList.remove("hidden");
    loginForm.classList.add("hidden");
    tabReg.className = "py-2 rounded-lg bg-[#4cc9f0]/15 text-[#4cc9f0] border border-[#4cc9f0]/30";
    tabLogin.className = "py-2 rounded-lg text-[#a8bfd3] hover:text-white";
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
  activePondId = "";
  localStorage.setItem("aquapro_token", authToken);
  document.getElementById("authOverlay").classList.add("hidden");
  applyRoleUI();
  loadPondsAndAlerts();
}

function handleLogout() {
  authToken = null;
  currentUser = null;
  activePondId = "";
  localStorage.removeItem("aquapro_token");
  localStorage.removeItem("aquapro_pond");
  document.getElementById("userControls").classList.add("hidden");
  document.getElementById("authOverlay").classList.remove("hidden");
}

function applyRoleUI() {
  if (!currentUser) return;
  document.getElementById("userControls").classList.remove("hidden");
  document.getElementById("currentUserBadge").textContent = `${currentUser.username} (${currentUser.role})`;
  document.getElementById("navTabAdmin").classList.toggle("hidden", currentUser.role !== "admin");
}

// ----------------- TAB NAVIGATION -----------------
function setupTabNavigation() {
  document.querySelectorAll(".nav-tab").forEach((tab) => {
    tab.addEventListener("click", () => switchTab(tab.getAttribute("data-tab")));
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
  document.querySelectorAll(".nav-tab").forEach((tEl) => {
    tEl.classList.toggle("nav-tab-active", tEl.getAttribute("data-tab") === target);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
  const panel = document.getElementById(`tab-${target}`);
  if (panel) panel.classList.remove("hidden");

  if (target === "analytics") loadAnalyticsAndGrowth();
  if (target === "ponds") loadPondsAndAlerts();
  if (target === "iot") loadIotAndSecurity();
  if (target === "admin") loadAdminPanel();
}

// ----------------- QUIET POND CANVAS (#pond FROM MAIN) -----------------
function initQuietPondCanvas() {
  const canvas = document.getElementById("pond");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  let w, h;
  const resize = () => { w = canvas.width = window.innerWidth; h = canvas.height = window.innerHeight; };
  window.addEventListener("resize", resize);
  resize();

  const motes = Array.from({ length: 22 }, () => ({
    x: Math.random() * w,
    y: Math.random() * h,
    r: Math.random() * 2 + 0.8,
    vy: -(Math.random() * 0.25 + 0.1),
    a: Math.random() * 0.22 + 0.06,
  }));

  function draw() {
    ctx.clearRect(0, 0, w, h);
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, "#04121f");
    g.addColorStop(1, "#061a2c");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);

    motes.forEach((m) => {
      m.y += m.vy;
      if (m.y < -8) { m.y = h + 8; m.x = Math.random() * w; }
      ctx.beginPath();
      ctx.arc(m.x, m.y, m.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(76, 201, 240, ${m.a})`;
      ctx.fill();
    });
    requestAnimationFrame(draw);
  }
  draw();
}

// ----------------- IMAGE UPLOAD HANDLING (EDGE-TO-EDGE) -----------------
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
    if (e.target.files?.[0]) handleUserFile(e.target.files[0]);
  });
  dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("drag"); });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("drag"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("drag");
    if (e.dataTransfer.files?.[0]) handleUserFile(e.dataTransfer.files[0]);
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
    previewFilename.textContent = file.name;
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
  const okCls = "bg-[#45d0c0]/15 text-[#45d0c0] border border-[#45d0c0]/30";
  const warnCls = "bg-[#f2b45a]/15 text-[#f2b45a] border border-[#f2b45a]/35";
  const critCls = "bg-[#ff6b78]/20 text-[#ff6b78] border border-[#ff6b78]/40";

  const configs = [
    { id: "DO", slider: "sliderDO", valDisplay: "valDO", badge: "badgeDO", unit: "mg/L",
      eval: (v) => v < 3.0 ? { text: "CRITICAL", cls: critCls } : v < 5.0 ? { text: "LOW", cls: warnCls } : { text: "OPTIMAL", cls: okCls } },
    { id: "Amm", slider: "sliderAmm", valDisplay: "valAmm", badge: "badgeAmm", unit: "mg/L",
      eval: (v) => v > 0.05 ? { text: "TOXIC HIGH", cls: critCls } : v > 0.03 ? { text: "ATTENTION", cls: warnCls } : { text: "SAFE", cls: okCls } },
    { id: "Temp", slider: "sliderTemp", valDisplay: "valTemp", badge: "badgeTemp", unit: "°C",
      eval: (v) => (v < 25.0 || v > 32.0) ? { text: v < 25 ? "COLD" : "WARM", cls: warnCls } : { text: "OPTIMAL", cls: okCls } },
    { id: "PH", slider: "sliderPH", valDisplay: "valPH", badge: "badgePH", unit: "pH",
      eval: (v) => (v < 6.5 || v > 8.5) ? { text: v < 6.5 ? "ACIDIC" : "ALKALINE", cls: critCls } : { text: "OPTIMAL", cls: okCls } },
    { id: "Turb", slider: "sliderTurb", valDisplay: "valTurb", badge: "badgeTurb", unit: "NTU",
      eval: (v) => v > 45.0 ? { text: "MURKY", cls: warnCls } : { text: "OPTIMAL", cls: okCls } },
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
      badge.className = `text-[10px] font-mono px-2 py-0.5 rounded-full ${res.cls}`;
    };
    slider.addEventListener("input", (e) => update(e.target.value));
    update(slider.value);
  });
}

function setupVisionSliders() {
  document.getElementById("confSlider").addEventListener("input", (e) => {
    document.getElementById("confDisplay").textContent = `${e.target.value}%`;
  });
  document.getElementById("weightSlider").addEventListener("input", (e) => {
    document.getElementById("weightDisplay").textContent = `${parseFloat(e.target.value).toFixed(2)} kg`;
  });
}

function syncAllRangeFills() {
  const updateFill = (el) => {
    const min = parseFloat(el.min || "0");
    const max = parseFloat(el.max || "100");
    const val = parseFloat(el.value || "0");
    const pct = max > min ? ((val - min) / (max - min)) * 100 : 0;
    el.style.setProperty("--fill", `${pct.toFixed(1)}%`);
  };
  document.querySelectorAll('input[type="range"]').forEach((el) => {
    updateFill(el);
    el.addEventListener("input", () => updateFill(el));
  });
}

// ----------------- EXECUTE AI DIAGNOSTIC ENGINE -----------------
function setupAnalyzeAction() {
  const btn = document.getElementById("analyzeBtn");
  const btnText = document.getElementById("btnText");
  const btnSpinner = document.getElementById("btnSpinner");
  const validationWarning = document.getElementById("validationWarning");
  const scanlineLaser = document.getElementById("scanlineLaser");

  btn.addEventListener("click", async () => {
    if (!activeFile) {
      validationWarning.classList.remove("hidden");
      validationWarning.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    if (!activePondId) {
      alert("Please create or select a pond first.");
      return;
    }
    validationWarning.classList.add("hidden");

    btn.disabled = true;
    btnSpinner.classList.remove("hidden");
    btnText.textContent = currentLang === "te" ? "విశ్లేషణ జరుగుతోంది..." : "Analyzing pond image & telemetry...";
    scanlineLaser.classList.remove("hidden");

    const inputs = {
      doVal: parseFloat(document.getElementById("sliderDO").value) || 5.5,
      tempVal: parseFloat(document.getElementById("sliderTemp").value) || 29.0,
      turbVal: parseFloat(document.getElementById("sliderTurb").value) || 30.0,
      ammVal: parseFloat(document.getElementById("sliderAmm").value) || 0.03,
      phVal: parseFloat(document.getElementById("sliderPH").value) || 7.5,
    };

    const formData = new FormData();
    formData.append("pond_id", activePondId);
    formData.append("file", activeFile);
    formData.append("dissolved_oxygen", inputs.doVal);
    formData.append("temperature", inputs.tempVal);
    formData.append("turbidity", inputs.turbVal);
    formData.append("ammonia", inputs.ammVal);
    formData.append("ph", inputs.phVal);
    formData.append("mean_weight_kg", parseFloat(document.getElementById("weightSlider").value) || 0.35);
    formData.append("confidence_threshold", (parseFloat(document.getElementById("confSlider").value) / 100).toFixed(2));

    try {
      const response = await apiFetch("/api/analyze-full", { method: "POST", body: formData });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || `HTTP ${response.status}`);
      lastAnalysisPayload = result;
      lastAnalysisInputs = inputs;
      renderResults(result, inputs, false);
      refreshOpenAlertsBadge();
    } catch (err) {
      alert(`Analysis error: ${err.message}`);
    } finally {
      btn.disabled = false;
      btnSpinner.classList.add("hidden");
      applyLanguage(currentLang);
      scanlineLaser.classList.add("hidden");
    }
  });
}

function renderResults(data, inputs, silent) {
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
    statusBanner.style.borderColor = "rgba(255, 107, 120, 0.55)";
    statusIconWrap.className = "p-2.5 rounded-xl bg-[#ff6b78]/15 text-[#ff6b78]";
    statusIconWrap.innerHTML = `<i data-lucide="alert-octagon" class="w-6 h-6"></i>`;
    statusBannerTitle.textContent = t("risk_critical");
    statusRiskBadge.className = "font-mono text-xs px-2.5 py-0.5 rounded-full bg-[#ff6b78]/20 text-[#ff6b78]";
    statusBannerSubtitle.textContent = td(decision.explanations?.[0] || "Critical water condition detected. Immediate aeration & feeding halt required.");
    aeratorActuatorBadge.textContent = "ACTIVATED";
    aeratorActuatorBadge.className = "font-bold text-[#ff6b78]";
    feederActuatorBadge.textContent = "HALTED";
    feederActuatorBadge.className = "font-bold text-[#ff6b78]";
    if (!silent) {
      playAlertSound("CRITICAL");
      showAlertToast(t("risk_critical"), statusBannerSubtitle.textContent);
    }
  } else if (score >= 25 || decision.advisory_level.includes("HIGH") || score > 0) {
    statusBanner.style.borderColor = "rgba(242, 180, 90, 0.5)";
    statusIconWrap.className = "p-2.5 rounded-xl bg-[#f2b45a]/15 text-[#f2b45a]";
    statusIconWrap.innerHTML = `<i data-lucide="alert-triangle" class="w-6 h-6"></i>`;
    statusBannerTitle.textContent = score >= 25 ? t("risk_high") : t("risk_attention");
    statusRiskBadge.className = "font-mono text-xs px-2.5 py-0.5 rounded-full bg-[#f2b45a]/20 text-[#f2b45a]";
    statusBannerSubtitle.textContent = currentLang === "te" ? "నీటి పారామితులలో హెచ్చుతగ్గులు గుర్తించబడ్డాయి." : "Sub-optimal parameter deviation detected. Monitor pond and check aeration.";
    aeratorActuatorBadge.textContent = "SUPPLEMENTAL";
    aeratorActuatorBadge.className = "font-bold text-[#f2b45a]";
    feederActuatorBadge.textContent = "ADJUSTED";
    feederActuatorBadge.className = "font-bold text-[#f2b45a]";
    if (!silent) {
      playAlertSound("WARNING");
      showAlertToast(statusBannerTitle.textContent, statusBannerSubtitle.textContent);
    }
  } else {
    statusBanner.style.borderColor = "rgba(69, 208, 192, 0.45)";
    statusIconWrap.className = "p-2.5 rounded-xl bg-[#45d0c0]/15 text-[#45d0c0]";
    statusIconWrap.innerHTML = `<i data-lucide="shield-check" class="w-6 h-6"></i>`;
    statusBannerTitle.textContent = t("risk_normal");
    statusRiskBadge.className = "font-mono text-xs px-2.5 py-0.5 rounded-full bg-[#45d0c0]/15 text-[#45d0c0]";
    statusBannerSubtitle.textContent = currentLang === "te" ? "అన్ని 5 నీటి పారామితులు ICAR / FAO ప్రమాణాల ప్రకారం సురక్షితంగా ఉన్నాయి." : "All 5 critical aquaculture parameters comply with ICAR / FAO guidelines.";
    aeratorActuatorBadge.textContent = "STANDBY";
    aeratorActuatorBadge.className = "font-bold text-[#a8bfd3]";
    feederActuatorBadge.textContent = "SCHEDULED";
    feederActuatorBadge.className = "font-bold text-[#4cc9f0]";
  }

  document.getElementById("annotatedImage").src = vision.annotated_image_base64 || document.getElementById("previewImage").src;
  document.getElementById("annotatedCaption").textContent = `AI Vision: ${vision.fish_count} fish identified (${(vision.latency_ms || 8.3).toFixed(1)} ms)`;
  document.getElementById("resFishCount").textContent = `${vision.fish_count}`;
  document.getElementById("resBiomass").textContent = `${vision.estimated_biomass_kg.toFixed(2)} kg`;

  const diseaseClass = document.getElementById("resDiseaseClass");
  const diseaseNote = document.getElementById("resDiseaseNote");
  document.getElementById("resDiseaseConf").textContent = `${vision.disease_confidence}%`;
  if (vision.disease_inconclusive) {
    diseaseClass.className = "font-semibold text-[#f2b45a]";
    diseaseClass.textContent = t("health_inconclusive");
    diseaseNote.textContent = "";
  } else if (vision.disease_class !== "Healthy Fish") {
    diseaseClass.className = "font-semibold text-[#ff6b78]";
    diseaseClass.textContent = `⚠️ ${td(vision.disease_class)}`;
    diseaseNote.textContent = currentLang === "te" ? "చేపల శరీరంపై అసాధారణ లక్షణాలు కనిపించాయి." : "Visual abnormality detected. Recommend sample isolation and water treatment.";
  } else {
    diseaseClass.className = "font-semibold text-[#45d0c0]";
    diseaseClass.textContent = `✅ ${t("health_healthy")}`;
    diseaseNote.textContent = currentLang === "te" ? "రెక్కలు మరియు మొప్పలు ఆరోగ్యంగా ఉన్నాయి." : "Intact fins, clear operculum, and uniform pigmentation.";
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
      div.className = `p-2 rounded-lg border text-xs ${a.severity === "CRITICAL" ? "bg-[#ff6b78]/15 border-[#ff6b78]/35 text-[#ff6b78]" : "bg-[#f2b45a]/15 border-[#f2b45a]/35 text-[#f2b45a]"}`;
      div.innerHTML = `<strong>${td(a.parameter)}:</strong> ${td(a.explanation)}`;
      alertsContainer.appendChild(div);
    });
  } else {
    alertsContainer.innerHTML = `<div class="p-2 rounded-lg bg-[#45d0c0]/10 border border-[#45d0c0]/30 text-[#45d0c0]">${currentLang === "te" ? "అన్ని 5 పారామితులు సురక్షిత పరిధిలో ఉన్నాయి." : "All 5 parameters within ICAR / FAO safe limits."}</div>`;
  }

  const hazardsArea = document.getElementById("hazardsArea");
  const hazardsList = document.getElementById("hazardsList");
  hazardsList.innerHTML = "";
  if (decision.identified_risk_factors?.length) {
    hazardsArea.classList.remove("hidden");
    decision.identified_risk_factors.forEach((rf) => {
      const d = document.createElement("div");
      d.className = "p-1.5 rounded bg-[#ff6b78]/15 border border-[#ff6b78]/35 text-[#ff6b78]";
      d.textContent = `⚠️ ${td(rf)}`;
      hazardsList.appendChild(d);
    });
  } else {
    hazardsArea.classList.add("hidden");
  }

  const remediationList = document.getElementById("remediationList");
  remediationList.innerHTML = "";
  const actions = decision.prioritized_actions?.length ? decision.prioritized_actions : [t("default_action")];
  actions.forEach((act) => {
    const li = document.createElement("li");
    li.className = "aqua-subcard p-2 text-[#e7f2fb]";
    li.textContent = `• ${td(act)}`;
    remediationList.appendChild(li);
  });

  document.getElementById("feedKgDisplay").textContent = feed.daily_feed_kg.toFixed(2);
  document.getElementById("feedRateBadge").textContent = `${feed.feeding_rate_percent.toFixed(1)}% Biomass`;
  const feedHaltAlert = document.getElementById("feedHaltAlert");
  if (feed.feed_halted) {
    feedHaltAlert.classList.remove("hidden");
    document.getElementById("feedHaltReason").textContent = currentLang === "te"
      ? t("feed_halt_msg")
      : (feed.environmental_adjustments?.join(" ") || t("feed_halt_msg"));
  } else {
    feedHaltAlert.classList.add("hidden");
  }

  if (window.lucide) lucide.createIcons();
  if (!silent) resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

// ----------------- TAB 2: 5-PARAMETER ANALYTICS, GROWTH & REPORTS -----------------
function setupAnalyticsHandlers() {
  const customWrap = document.getElementById("customRangeInputs");
  document.querySelectorAll(".period-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentPeriod = btn.getAttribute("data-period");
      document.querySelectorAll(".period-btn").forEach((b) => {
        const active = b.getAttribute("data-period") === currentPeriod;
        b.className = active
          ? "period-btn px-3 py-1 rounded bg-[#4cc9f0]/20 text-[#4cc9f0] font-semibold"
          : "period-btn px-3 py-1 rounded text-[#a8bfd3] hover:text-white font-semibold";
      });
      customWrap.classList.toggle("hidden", currentPeriod !== "custom");
      if (currentPeriod !== "custom") loadAnalyticsAndGrowth();
    });
  });

  document.getElementById("applyCustomRangeBtn").addEventListener("click", () => {
    loadAnalyticsAndGrowth();
  });
}

function _buildRangeQueryParams() {
  const params = new URLSearchParams({
    pond_id: activePondId,
    period: currentPeriod,
  });
  if (currentPeriod === "custom") {
    const startVal = document.getElementById("filterStartDate").value;
    const endVal = document.getElementById("filterEndDate").value;
    if (startVal) params.set("start_date", startVal);
    if (endVal) params.set("end_date", endVal);
  }
  return params.toString();
}

async function loadAnalyticsAndGrowth() {
  if (!authToken || !activePondId) return;
  try {
    const qs = _buildRangeQueryParams();
    const [wResp, gResp] = await Promise.all([
      apiFetch(`/api/analytics/water?${qs}`),
      apiFetch(`/api/growth/predict?pond_id=${encodeURIComponent(activePondId)}&horizon_days=90`),
    ]);
    if (wResp.ok) renderWaterCharts(await wResp.json());
    if (gResp.ok) renderGrowthChart(await gResp.json());
  } catch (err) {
    console.error("Analytics load error:", err);
  }
}

function renderWaterCharts(data) {
  const s = data.summary || {};
  const total = s.total_readings || 0;
  document.getElementById("analyticsCountBadge").textContent = `${total} readings`;
  document.getElementById("sumAvgDO").textContent = s.avg_do !== null ? `${s.avg_do} mg/L` : "--";
  document.getElementById("sumAvgTemp").textContent = s.avg_temperature !== null ? `${s.avg_temperature} °C` : "--";
  document.getElementById("sumAvgAmm").textContent = s.avg_ammonia !== null ? `${s.avg_ammonia} mg/L` : "--";
  document.getElementById("sumAvgPH").textContent = s.avg_ph !== null ? `${s.avg_ph}` : "--";
  document.getElementById("sumAvgTurb").textContent = s.avg_turbidity !== null ? `${s.avg_turbidity} NTU` : "--";

  const emptyEl = document.getElementById("analyticsEmptyState");
  const chartsWrap = document.getElementById("analyticsChartsWrap");
  emptyEl.classList.toggle("hidden", total > 0);
  chartsWrap.classList.toggle("hidden", total === 0);

  const fcEl = document.getElementById("doForecastText");
  if (data.do_forecast?.forecast_available) {
    fcEl.textContent = `Next-step DO Prediction: ${data.do_forecast.forecasted_next_value} mg/L (${data.do_forecast.trend_direction}) — ${data.do_forecast.advisory}`;
  } else {
    fcEl.textContent = "Record 12+ sequential readings to enable RandomForest DO forecast.";
  }

  const recList = document.getElementById("trendRecommendationsList");
  recList.innerHTML = "";
  (data.recommendations || []).forEach((r) => {
    const li = document.createElement("li");
    li.textContent = `• ${td(r)}`;
    recList.appendChild(li);
  });

  if (total === 0) return;

  const labels = data.series.map((p) => p.bucket);
  const renderParamChart = (canvasId, title, values, color, safeLine, suggestedMin, suggestedMax, chartType = "line") => {
    const ctx = document.getElementById(canvasId).getContext("2d");
    if (paramChartInstances[canvasId]) paramChartInstances[canvasId].destroy();

    const datasets = [
      {
        label: title,
        data: values,
        borderColor: color,
        backgroundColor: chartType === "bar" ? "rgba(76, 201, 240, 0.35)" : `${color}22`,
        borderWidth: 2,
        pointRadius: 3.5,
        pointHoverRadius: 5,
        fill: chartType === "line",
        tension: 0.25,
      },
    ];
    if (safeLine !== null) {
      datasets.push({
        label: `Safe Limit (${safeLine.label})`,
        data: labels.map(() => safeLine.value),
        borderColor: "rgba(255, 107, 120, 0.75)",
        borderDash: [5, 5],
        borderWidth: 1.5,
        pointRadius: 0,
        fill: false,
      });
    }

    paramChartInstances[canvasId] = new Chart(ctx, {
      type: chartType,
      data: { labels, datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: true, labels: { color: "#a8bfd3", boxWidth: 12, font: { size: 10 } } },
        },
        scales: {
          x: { ticks: { color: "#7590a9", font: { size: 10 } }, grid: { color: "rgba(150,205,240,0.08)" } },
          y: {
            suggestedMin,
            suggestedMax,
            ticks: { color: "#7590a9", font: { size: 10 } },
            grid: { color: "rgba(150,205,240,0.08)" },
          },
        },
      },
    });
  };

  renderParamChart("chartDO", "Dissolved Oxygen (mg/L)", data.series.map((p) => p.avg_do), "#4cc9f0", { value: 5.0, label: "5.0 min" }, 2, 9);
  renderParamChart("chartAmm", "Ammonia (mg/L)", data.series.map((p) => p.avg_ammonia), "#ff6b78", { value: 0.05, label: "0.05 max" }, 0, 0.12);
  renderParamChart("chartTemp", "Temperature (°C)", data.series.map((p) => p.avg_temperature), "#f2b45a", { value: 32.0, label: "32 max" }, 22, 35);
  renderParamChart("chartPH", "pH", data.series.map((p) => p.avg_ph), "#45d0c0", { value: 8.5, label: "8.5 max" }, 6.0, 9.2);
  renderParamChart("chartTurb", "Turbidity (NTU)", data.series.map((p) => p.avg_turbidity), "#4cc9f0", { value: 45, label: "45 max" }, 0, 70, "bar");
}

function renderGrowthChart(g) {
  document.getElementById("growthBasisBadge").textContent =
    g.model_basis === "historical_calibrated" ? "Model: Historical + Biological" : "Model: Biological Baseline";
  document.getElementById("grCurrentWeight").textContent = `${g.current_mean_weight_kg} kg`;
  document.getElementById("grCurrentBiomass").textContent = `${g.current_total_biomass_kg} kg`;
  document.getElementById("grDailyGain").textContent = `${g.estimated_daily_growth_g} g/day`;
  document.getElementById("grDaysHarvest").textContent = `${g.days_to_target_500g} days`;

  const ctx = document.getElementById("growthForecastChart").getContext("2d");
  if (growthChartInstance) growthChartInstance.destroy();

  growthChartInstance = new Chart(ctx, {
    type: "line",
    data: {
      labels: g.forecast_points.map((p) => p.date),
      datasets: [
        {
          label: "Projected Total Biomass (kg)",
          data: g.forecast_points.map((p) => p.predicted_biomass_kg),
          borderColor: "#4cc9f0",
          backgroundColor: "rgba(76,201,240,0.12)",
          fill: true,
          tension: 0.3,
          yAxisID: "y",
        },
        {
          label: "Projected Mean Weight (kg)",
          data: g.forecast_points.map((p) => p.predicted_mean_weight_kg),
          borderColor: "#45d0c0",
          borderDash: [5, 5],
          tension: 0.3,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { labels: { color: "#a8bfd3" } } },
      scales: {
        x: { ticks: { color: "#7590a9" }, grid: { color: "rgba(150,205,240,0.08)" } },
        y: { type: "linear", position: "left", ticks: { color: "#4cc9f0" }, grid: { color: "rgba(150,205,240,0.08)" } },
        y1: { type: "linear", position: "right", ticks: { color: "#45d0c0" }, grid: { drawOnChartArea: false } },
      },
    },
  });
}

async function downloadReport(format) {
  if (!activePondId) return;
  try {
    const qs = _buildRangeQueryParams();
    const resp = await apiFetch(`/api/reports/export?${qs}&format=${format}`);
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
    if (!resp.ok) { alert(data.detail || "Failed to create pond."); return; }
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
      opt.textContent = `${p.name}`;
      if (p.pond_id === activePondId) opt.selected = true;
      sel.appendChild(opt);
    });
    if ((!activePondId || !ponds.some((p) => p.pond_id === activePondId)) && ponds.length) {
      activePondId = ponds[0].pond_id;
      localStorage.setItem("aquapro_pond", activePondId);
      sel.value = activePondId;
    }

    const grid = document.getElementById("pondsGrid");
    grid.innerHTML = "";
    ponds.forEach((p) => {
      const lw = p.latest_water;
      const isSelected = p.pond_id === activePondId;
      const rStatus = p.risk_status || "NORMAL";
      const badgeCls = rStatus === "CRITICAL" ? "bg-[#ff6b78]/20 text-[#ff6b78] border border-[#ff6b78]/40"
        : (rStatus === "HIGH" || rStatus === "ATTENTION") ? "bg-[#f2b45a]/20 text-[#f2b45a] border border-[#f2b45a]/40"
        : "bg-[#45d0c0]/15 text-[#45d0c0] border border-[#45d0c0]/30";

      const card = document.createElement("div");
      card.className = `p-4 rounded-xl border transition-all space-y-2 text-xs ${isSelected ? "bg-[#4cc9f0]/10 border-[#4cc9f0]/45" : "aqua-subcard"}`;
      card.innerHTML = `
        <div class="flex items-start justify-between gap-2">
          <div>
            <div class="font-semibold text-[#e7f2fb] text-sm">${p.name}</div>
            <div class="text-[11px] font-mono text-[#7590a9]">${p.species} · ${p.stocking_count} fish</div>
          </div>
          <span class="px-2 py-0.5 rounded-full font-mono text-[10px] ${badgeCls}">${td(rStatus)}</span>
        </div>
        <div class="text-[11px] font-mono text-[#4cc9f0]">${lw ? `DO: ${lw.dissolved_oxygen} | NH₃: ${lw.ammonia} | Temp: ${lw.temperature}°C | pH: ${lw.ph}` : "No readings yet"}</div>
        <div class="pt-1 flex items-center justify-between">
          <button type="button" onclick="selectActivePond('${p.pond_id}')" class="btn py-1 px-3 text-xs">
            ${isSelected ? "Selected" : "Select Pond"}
          </button>
          <span class="text-[10px] text-[#7590a9] font-mono">${p.open_alerts_count || 0} open alerts</span>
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
    list.innerHTML = `<div class="aqua-subcard p-4 text-[#7590a9] text-center">No alerts recorded.</div>`;
    return;
  }

  alerts.forEach((a) => {
    const isOpen = a.status === "open";
    const param = td(a.affected_parameter || "General");
    const riskLvl = td(a.risk_level || a.advisory_level);
    const actionTxt = td(a.remediation_summary);

    const item = document.createElement("div");
    item.className = `p-3 rounded-xl border space-y-1.5 ${isOpen ? "bg-[#ff6b78]/10 border-[#ff6b78]/40" : "aqua-subcard"}`;
    item.innerHTML = `
      <div class="flex items-center justify-between gap-2">
        <span class="font-semibold text-[#e7f2fb]">${param}</span>
        <span class="px-2 py-0.5 rounded text-[10px] font-mono uppercase ${isOpen ? "bg-[#ff6b78]/20 text-[#ff6b78]" : "bg-[#04121f] text-[#a8bfd3]"}">${riskLvl} (${a.status})</span>
      </div>
      <div class="text-[#a8bfd3]">${actionTxt}</div>
      <div class="flex items-center justify-between text-[10px] text-[#7590a9] font-mono">
        <span>${a.pond_id} · ${String(a.timestamp).slice(0, 16)}</span>
        ${isOpen ? `<div class="flex gap-1.5">
          <button type="button" onclick="actAlert(${a.id}, 'acknowledge')" class="px-2 py-0.5 rounded border border-[#f2b45a]/40 text-[#f2b45a]">Ack</button>
          <button type="button" onclick="actAlert(${a.id}, 'resolve')" class="px-2 py-0.5 rounded border border-[#45d0c0]/40 text-[#45d0c0]">Resolve</button>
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

// ----------------- TAB 4: ADMIN (USER ACCOUNTS & SETTINGS) -----------------
function setupAdminHandlers() {
  document.getElementById("adminSettingsForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      default_mean_weight_kg: parseFloat(document.getElementById("setDefaultWeight").value),
      do_safe_min: parseFloat(document.getElementById("setDoSafeMin").value),
      do_critical_low: parseFloat(document.getElementById("setDoCritLow").value),
      ammonia_safe_max: parseFloat(document.getElementById("setAmmSafeMax").value),
    };
    const resp = await apiFetch("/api/auth/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (resp.ok) {
      const msg = document.getElementById("settingsSavedMsg");
      msg.classList.remove("hidden");
      setTimeout(() => msg.classList.add("hidden"), 2500);
    }
  });
}

async function loadAdminPanel() {
  if (!authToken || currentUser?.role !== "admin") return;
  const [uResp, sResp] = await Promise.all([
    apiFetch("/api/auth/users"),
    apiFetch("/api/auth/settings"),
  ]);

  if (uResp.ok) {
    const { users } = await uResp.json();
    const grid = document.getElementById("adminUsersList");
    grid.innerHTML = "";
    users.forEach((u) => {
      const card = document.createElement("div");
      card.className = "aqua-subcard p-3 space-y-2";
      card.innerHTML = `
        <div class="flex items-center justify-between">
          <span class="font-semibold text-[#e7f2fb]">${u.full_name} (@${u.username})</span>
          <span class="px-2 py-0.5 rounded bg-[#4cc9f0]/15 text-[#4cc9f0] font-mono text-[10px]">${u.role}</span>
        </div>
        <div class="text-[11px] text-[#7590a9]">${u.email}</div>
        <div class="flex items-center justify-between gap-2 pt-1">
          <select onchange="changeUserRole(${u.id}, this.value)" class="bg-[#04121f] border border-[#96cdf0]/20 rounded px-2 py-1 text-[11px] text-white">
            <option value="farmer" ${u.role === "farmer" ? "selected" : ""}>farmer</option>
            <option value="admin" ${u.role === "admin" ? "selected" : ""}>admin</option>
          </select>
          <button type="button" onclick="toggleUserActive(${u.id}, ${!u.is_active})" class="px-2 py-1 rounded border text-[10px] font-semibold ${u.is_active ? "border-[#ff6b78]/40 text-[#ff6b78]" : "border-[#45d0c0]/40 text-[#45d0c0]"}">
            ${u.is_active ? "Disable" : "Enable"}
          </button>
        </div>
      `;
      grid.appendChild(card);
    });
  }

  if (sResp.ok) {
    const { settings } = await sResp.json();
    document.getElementById("setDefaultWeight").value = settings.default_mean_weight_kg || "0.35";
    document.getElementById("setDoSafeMin").value = settings.do_safe_min || "5.0";
    document.getElementById("setDoCritLow").value = settings.do_critical_low || "3.0";
    document.getElementById("setAmmSafeMax").value = settings.ammonia_safe_max || "0.05";
  }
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
  await loadAdminPanel();
}

async function toggleUserActive(userId, nextState) {
  const resp = await apiFetch(`/api/auth/users/${userId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_active: nextState }),
  });
  if (!resp.ok) {
    const err = await resp.json();
    alert(err.detail || "Status update failed.");
  }
  await loadAdminPanel();
}

// ----------------- TAB 4: IOT & SECURITY -----------------
function setupIotAndSecurityHandlers() {
  document.getElementById("registerDeviceForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!activePondId) {
      alert("Create or select a pond first before registering an ESP32 node.");
      return;
    }
    const name = document.getElementById("newDeviceName").value.trim();
    if (!name) return;

    const resp = await apiFetch("/api/iot/devices", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pond_id: activePondId, name, device_type: "ESP32_WQ_NODE" }),
    });
    if (resp.ok) {
      const data = await resp.json();
      document.getElementById("credDeviceId").textContent = data.device.device_id;
      document.getElementById("credApiKey").textContent = data.credentials.api_key;
      document.getElementById("credHmac").textContent = data.credentials.hmac_secret;
      document.getElementById("deviceCredsModal").classList.remove("hidden");
      document.getElementById("registerDeviceForm").reset();
      await loadIotAndSecurity();
    } else {
      const err = await resp.json();
      alert(err.detail || "Device registration failed.");
    }
  });

  document.getElementById("sendSimBtn").addEventListener("click", async () => {
    if (!activePondId) {
      alert("Create or select a pond first.");
      return;
    }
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
    const box = document.getElementById("simResultBox");
    if (resp.ok) {
      const res = await resp.json();
      const status = res.water_quality_status || "OPTIMAL";
      box.className = `text-xs font-mono ${status === "CRITICAL" ? "text-[#ff6b78]" : "text-[#45d0c0]"}`;
      box.textContent = `Simulated packet ingested · Status: ${status}`;
      if (status === "CRITICAL" || status === "HIGH" || status === "ATTENTION") playAlertChime();
      await Promise.all([loadIotAndSecurity(), refreshOpenAlertsBadge()]);
    } else {
      const err = await resp.json();
      box.className = "text-xs font-mono text-[#ff6b78]";
      box.textContent = err.detail || "Simulation failed.";
    }
  });

  document.getElementById("suspiciousOnlyChk").addEventListener("change", () => {
    loadIotAndSecurity();
  });
}

async function loadIotAndSecurity() {
  if (!authToken) return;
  const suspiciousOnly = document.getElementById("suspiciousOnlyChk").checked;
  const [devResp, actResp] = await Promise.all([
    apiFetch("/api/iot/devices"),
    apiFetch(`/api/iot/activity?suspicious_only=${suspiciousOnly}`),
  ]);

  if (devResp.ok) {
    const { devices } = await devResp.json();
    const list = document.getElementById("iotDevicesList");
    list.innerHTML = "";
    if (!devices.length) {
      list.innerHTML = `<div class="aqua-subcard p-3 text-[#7590a9]">No ESP32 devices registered yet. Register a node above or use the Software Twin simulator.</div>`;
    } else {
      devices.forEach((d) => {
        const isActive = d.status === "active";
        const nextStatus = isActive ? "revoked" : "active";
        const item = document.createElement("div");
        item.className = "aqua-subcard p-3 flex items-center justify-between gap-2";
        item.innerHTML = `
          <div>
            <div class="font-semibold text-[#e7f2fb]">${d.name} <span class="font-mono text-[10px] text-[#4cc9f0]">(${d.device_id})</span></div>
            <div class="text-[11px] text-[#7590a9] font-mono">Pond: ${d.pond_id} · Type: ${d.device_type} · Last seen: ${d.last_seen_at ? String(d.last_seen_at).slice(0, 16) : "never"}</div>
          </div>
          <div class="flex items-center gap-2 shrink-0">
            <span class="px-2 py-0.5 rounded font-mono text-[10px] ${isActive ? "bg-[#45d0c0]/15 text-[#45d0c0]" : "bg-[#ff6b78]/15 text-[#ff6b78]"}">${d.status.toUpperCase()}</span>
            <button type="button" onclick="toggleDeviceStatus('${d.device_id}', '${nextStatus}')" class="px-2 py-1 rounded border text-[10px] font-semibold ${isActive ? "border-[#ff6b78]/40 text-[#ff6b78]" : "border-[#45d0c0]/40 text-[#45d0c0]"}">
              ${isActive ? "Revoke" : "Activate"}
            </button>
          </div>
        `;
        list.appendChild(item);
      });
    }
  }

  if (actResp.ok) {
    const { logs } = await actResp.json();
    const logList = document.getElementById("activityLogsList");
    logList.innerHTML = "";
    if (!logs.length) {
      logList.innerHTML = `<div class="aqua-subcard p-3 text-[#7590a9]">No device activity recorded yet.</div>`;
    } else {
      logs.slice(0, 30).forEach((l) => {
        const susp = Number(l.is_suspicious) === 1;
        const row = document.createElement("div");
        row.className = `aqua-subcard p-2.5 flex items-start justify-between gap-2 ${susp ? "border-[#ff6b78]/40" : ""}`;
        row.innerHTML = `
          <div>
            <div class="font-mono text-[11px] ${susp ? "text-[#ff6b78] font-semibold" : "text-[#e7f2fb]"}">${l.event_type} · ${l.device_id}</div>
            <div class="text-[11px] text-[#a8bfd3]">${l.details || ""}</div>
          </div>
          <span class="text-[10px] text-[#7590a9] font-mono shrink-0">${String(l.timestamp).slice(11, 19)}</span>
        `;
        logList.appendChild(row);
      });
    }
  }
}

async function toggleDeviceStatus(deviceId, nextStatus) {
  const resp = await apiFetch(`/api/iot/devices/${deviceId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: nextStatus }),
  });
  if (!resp.ok) {
    const err = await resp.json();
    alert(err.detail || "Device status update failed.");
  }
  await loadIotAndSecurity();
}
