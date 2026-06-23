/* ═══════════════════════════════════════════════════════════════════════
   Multi-Agent Pipeline — Client-side SocketIO Logic
   ═══════════════════════════════════════════════════════════════════════ */

(() => {
  "use strict";

  // ── DOM refs ────────────────────────────────────────────────────────
  const chatEl        = document.getElementById("chat");
  const emptyState    = document.getElementById("emptyState");
  const promptInput   = document.getElementById("promptInput");
  const sendBtn       = document.getElementById("sendBtn");
  const modeSelect    = document.getElementById("modeSelect");
  const statusDot     = document.getElementById("statusDot");
  const statusText    = document.getElementById("statusText");
  const stepper       = document.getElementById("stepper");
  const projectActions = document.getElementById("projectActions");
  const openProjectBtn = document.getElementById("openProjectBtn");

  // Modal
  const modalOverlay  = document.getElementById("reviewModal");
  const modalTitle    = document.getElementById("modalTitle");
  const modalBadge    = document.getElementById("modalBadge");
  const modalReport   = document.getElementById("modalReport");
  const modalTextarea = document.getElementById("modalTextarea");
  const modalApprove  = document.getElementById("modalApproveBtn");
  const modalEdit     = document.getElementById("modalEditBtn");

  // ── State ───────────────────────────────────────────────────────────
  let isRunning = false;
  let currentOutputDir = "";
  const AGENT_ORDER = ["conceiver", "developer", "tester", "deployer"];
  const AGENT_ICONS = {
    conceiver: "🧠",
    developer: "💻",
    tester:    "🧪",
    deployer:  "🚀",
    system:    "⚙️",
    user:      "👤",
    developer_fix: "🔧",
    plan_approval: "📋",
    tester_review: "👁️",
  };
  const AGENT_LABELS = {
    conceiver: "Conceiver",
    developer: "Developer",
    tester:    "Tester",
    deployer:  "Deployer",
    system:    "System",
    user:      "You",
    developer_fix: "Developer Fix",
    plan_approval: "Plan Approval",
    tester_review: "Tester Review",
  };

  // ── SocketIO ────────────────────────────────────────────────────────
  const socket = io();

  socket.on("connect", () => {
    console.log("[WS] Connected:", socket.id);
  });

  socket.on("disconnect", () => {
    console.log("[WS] Disconnected");
    setIdle();
  });

  // Agent finished a step
  socket.on("agent_update", (data) => {
    /*  data = { agent, status, output }  */
    hideEmptyState();
    addMessage(data.agent, data.output, agentClass(data.agent));
    updateStepper(data.agent, data.status);
    removeTypingIndicator();

    // Show typing indicator for the next expected agent
    if (data.status === "done") {
      const idx = AGENT_ORDER.indexOf(data.agent);
      if (idx >= 0 && idx < AGENT_ORDER.length - 1) {
        showTypingIndicator(AGENT_ORDER[idx + 1]);
      }
    }
  });

  // Human review needed
  socket.on("human_review_request", (data) => {
    removeTypingIndicator();
    openModal(data);
  });

  // Pipeline finished
  socket.on("pipeline_complete", (data) => {
    removeTypingIndicator();
    addMessage("system", "✅  Pipeline complete! All agents have finished.", "system");
    if (data && data.summary) {
      addMessage("system", data.summary, "system");
    }
    if (data && data.output_dir) {
      currentOutputDir = data.output_dir;
      projectActions.style.display = "flex";
    }
    setIdle();
    completeAllSteps();
  });

  // Error
  socket.on("pipeline_error", (data) => {
    removeTypingIndicator();
    addMessage("system", `❌  Error: ${data.error}`, "system");
    setIdle();
  });

  // ── Actions ─────────────────────────────────────────────────────────

  openProjectBtn.addEventListener("click", () => {
    if (!currentOutputDir) return;
    fetch("/open-project/" + encodeURIComponent(currentOutputDir))
      .then(r => r.json())
      .then(res => {
        if (res.status === "error") alert("Error opening folder: " + res.message);
      })
      .catch(err => alert("Failed to open folder: " + err));
  });

  // ── Send prompt ─────────────────────────────────────────────────────
  function sendPrompt() {
    const prompt = promptInput.value.trim();
    if (!prompt || isRunning) return;

    const mode = modeSelect.value;

    hideEmptyState();
    projectActions.style.display = "none";
    currentOutputDir = "";
    addMessage("user", prompt, "user");
    addMessage("system", `Mode: ${modeLabel(mode)}  —  Starting pipeline…`, "system");

    socket.emit("start_pipeline", { prompt, mode });

    promptInput.value = "";
    setRunning();
    resetStepper();
    showTypingIndicator("conceiver");
  }

  sendBtn.addEventListener("click", sendPrompt);
  promptInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendPrompt(); }
  });

  // ── Chat helpers ────────────────────────────────────────────────────
  function addMessage(agent, text, variant) {
    const wrap = document.createElement("div");
    const isUser = variant === "user";
    wrap.className = `msg ${isUser ? "msg--user" : ""}`;

    // Determine the visual class — map fix/review/approval to their parent category
    let colorClass = variant;
    if (variant === "developer_fix") colorClass = "fix";
    if (variant === "plan_approval") colorClass = "system";
    if (variant === "tester_review") colorClass = "tester";

    const avatarLabel = AGENT_ICONS[agent] || agent.charAt(0).toUpperCase();

    wrap.innerHTML = `
      <div class="msg__avatar msg__avatar--${colorClass}">${avatarLabel}</div>
      <div class="msg__body">
        <div class="msg__name msg__name--${colorClass}">${AGENT_LABELS[agent] || agent}</div>
        <div class="msg__text"></div>
      </div>
    `;

    // Set text safely while converting URLs to clickable links
    const textEl = wrap.querySelector(".msg__text");
    
    // Basic HTML escaping
    const escapedText = text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
      
    // Convert URLs to anchor tags
    const linkedText = escapedText.replace(
      /(https?:\/\/[^\s\n]+)/g, 
      '<a href="$1" target="_blank" style="color: #6c8cff; text-decoration: underline;">$1</a>'
    );
    
    textEl.innerHTML = linkedText;

    // If the text contains a mermaid block, try to render it
    if (text.includes("```mermaid")) {
      renderMermaidInMessage(textEl, text);
    }

    chatEl.appendChild(wrap);
    scrollToBottom();
  }

  async function renderMermaidInMessage(el, text) {
    const match = text.match(/```mermaid\s*([\s\S]*?)```/);
    if (!match) return;

    const code = match[1].trim();
    const container = document.createElement("div");
    container.className = "mermaid-container";

    try {
      const { svg } = await mermaid.render("mermaid-" + Date.now(), code);
      container.innerHTML = svg;
    } catch {
      container.textContent = code;
    }

    // Replace the raw text with pre-text + rendered diagram
    const preText = text.substring(0, text.indexOf("```mermaid"));
    const postText = text.substring(text.indexOf("```", text.indexOf("```mermaid") + 10) + 3);
    el.textContent = preText;
    el.appendChild(container);
    if (postText.trim()) {
      const postEl = document.createElement("span");
      postEl.textContent = postText;
      el.appendChild(postEl);
    }
    scrollToBottom();
  }

  function showTypingIndicator(agent) {
    removeTypingIndicator();
    const wrap = document.createElement("div");
    wrap.className = "msg";
    wrap.id = "typingIndicator";

    const colorClass = agentClass(agent);
    const avatarLabel = AGENT_ICONS[agent] || agent.charAt(0).toUpperCase();

    wrap.innerHTML = `
      <div class="msg__avatar msg__avatar--${colorClass}">${avatarLabel}</div>
      <div class="msg__body">
        <div class="msg__name msg__name--${colorClass}">${AGENT_LABELS[agent] || agent} is working…</div>
        <div class="typing">
          <div class="typing__dot"></div>
          <div class="typing__dot"></div>
          <div class="typing__dot"></div>
        </div>
      </div>
    `;
    chatEl.appendChild(wrap);
    scrollToBottom();
  }

  function removeTypingIndicator() {
    const el = document.getElementById("typingIndicator");
    if (el) el.remove();
  }

  function hideEmptyState() {
    if (emptyState) emptyState.style.display = "none";
  }

  function scrollToBottom() {
    requestAnimationFrame(() => {
      chatEl.scrollTop = chatEl.scrollHeight;
    });
  }

  // ── Stepper ─────────────────────────────────────────────────────────
  function resetStepper() {
    stepper.querySelectorAll(".stepper__step").forEach((s) => {
      s.classList.remove("stepper__step--active", "stepper__step--done");
    });
    stepper.querySelectorAll(".stepper__line").forEach((l) => {
      l.classList.remove("stepper__line--done", "stepper__line--active");
    });
  }

  function updateStepper(agent, status) {
    const idx = AGENT_ORDER.indexOf(agent);
    if (idx < 0) return;

    const steps = stepper.querySelectorAll(".stepper__step");
    const lines = stepper.querySelectorAll(".stepper__line");

    // Mark all previous as done
    for (let i = 0; i < idx; i++) {
      steps[i].classList.remove("stepper__step--active");
      steps[i].classList.add("stepper__step--done");
      if (lines[i]) {
        lines[i].classList.remove("stepper__line--active");
        lines[i].classList.add("stepper__line--done");
      }
    }

    // Current step
    if (status === "done") {
      steps[idx].classList.remove("stepper__step--active");
      steps[idx].classList.add("stepper__step--done");
      if (lines[idx]) {
        lines[idx].classList.remove("stepper__line--active");
        lines[idx].classList.add("stepper__line--done");
      }
    } else {
      steps[idx].classList.add("stepper__step--active");
      if (idx > 0 && lines[idx - 1]) {
        lines[idx - 1].classList.add("stepper__line--done");
      }
    }
  }

  function completeAllSteps() {
    stepper.querySelectorAll(".stepper__step").forEach((s) => {
      s.classList.remove("stepper__step--active");
      s.classList.add("stepper__step--done");
    });
    stepper.querySelectorAll(".stepper__line").forEach((l) => {
      l.classList.remove("stepper__line--active");
      l.classList.add("stepper__line--done");
    });
  }

  // ── Status ──────────────────────────────────────────────────────────
  function setRunning() {
    isRunning = true;
    statusDot.className = "status-dot status-dot--running";
    statusText.textContent = "Running";
    promptInput.disabled = true;
    sendBtn.disabled = true;
  }

  function setIdle() {
    isRunning = false;
    statusDot.className = "status-dot status-dot--idle";
    statusText.textContent = "Idle";
    promptInput.disabled = false;
    sendBtn.disabled = false;
    promptInput.focus();
  }

  // ── Modal ───────────────────────────────────────────────────────────
  let currentReviewType = null;

  function openModal(data) {
    currentReviewType = data.type;

    if (data.type === "plan_approval") {
      modalTitle.textContent = "Architecture Plan Review";
      modalBadge.textContent = "PLAN";
      modalBadge.style.background = "rgba(108, 140, 255, 0.15)";
      modalBadge.style.color = "var(--clr-conceiver)";
      modalReport.textContent = data.specs + "\n\n" + (data.mermaid || "");
    } else {
      modalTitle.textContent = "Test Report Review";
      modalBadge.textContent = "TESTER";
      modalBadge.style.background = "rgba(251, 191, 36, 0.15)";
      modalBadge.style.color = "var(--clr-tester)";
      const errText = (data.errors || []).join("\n") || "No structured errors.";
      modalReport.textContent = data.test_reports + "\n\n— Errors —\n" + errText;
    }

    modalTextarea.value = "";
    modalOverlay.classList.add("modal-overlay--open");
  }

  function closeModal() {
    modalOverlay.classList.remove("modal-overlay--open");
    currentReviewType = null;
  }

  modalApprove.addEventListener("click", () => {
    socket.emit("human_review_response", { action: "approve", content: "" });
    addMessage("user", "✅ Approved as-is.", "user");
    closeModal();
    showTypingIndicator(currentReviewType === "plan_approval" ? "developer" : "developer_fix");
  });

  modalEdit.addEventListener("click", () => {
    const content = modalTextarea.value.trim();
    socket.emit("human_review_response", { action: "edit", content });
    addMessage("user", `✏️ Edited and sent: ${content || "(no changes)"}`, "user");
    closeModal();
    showTypingIndicator(currentReviewType === "plan_approval" ? "developer" : "developer_fix");
  });

  // Close modal on overlay click
  modalOverlay.addEventListener("click", (e) => {
    if (e.target === modalOverlay) { /* don't close — force a decision */ }
  });

  // ── Utility ─────────────────────────────────────────────────────────
  function agentClass(agent) {
    if (["conceiver", "developer", "tester", "deployer", "system", "user"].includes(agent)) return agent;
    if (agent === "developer_fix") return "fix";
    if (agent === "plan_approval") return "system";
    if (agent === "tester_review") return "tester";
    return "system";
  }

  function modeLabel(mode) {
    const map = {
      full_access: "🔓 Full Access (human reviews tester reports)",
      limited:     "🔒 Limited (approve architecture plan)",
      no_human:    "⚡ No Human Interact (fully autonomous)",
    };
    return map[mode] || mode;
  }
})();
