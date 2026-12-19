const promptInput = document.getElementById("prompt-input");
const liveChars = document.getElementById("live-chars");
const modelSelect = document.getElementById("model-select");
const customPriceWrap = document.getElementById("custom-price-wrap");
const costInput = document.getElementById("cost-input");
const callsSlider = document.getElementById("calls-slider");
const callsDisplay = document.getElementById("calls-display");
const optimizeBtn = document.getElementById("optimize-btn");
const errorMsg = document.getElementById("error-msg");
const emptyState = document.getElementById("empty-state");
const resultPanel = document.getElementById("result-panel");
const copyBtn = document.getElementById("copy-btn");

const repoInput = document.getElementById("repo-input");
const scanRepoBtn = document.getElementById("scan-repo-btn");
const repoError = document.getElementById("repo-error");
const repoResults = document.getElementById("repo-results");

const MODEL_PRICES = {
  "gpt-4o": 2.5,
  "claude-3.5-sonnet": 3.0,
  "gemini-2.5-pro": 1.25,
  "gpt-4o-mini": 0.15,
};

const PRESETS = {
  support: [
    "You are a helpful and knowledgeable AI assistant. Please kindly read the customer support message below in order to classify it.",
    'I would like you to make sure that you return ONLY valid JSON with the keys "category", "urgency", and "summary".',
    'The "category" field must be one of: "billing", "bug", or "account".',
    'Do not forget to keep "summary" under 25 words and never include markdown code fences.',
  ].join("\n"),
  rag: [
    "As an AI language model, please kindly answer the user question using ONLY the retrieved context chunks below.",
    "It is very important that you do not invent facts. In order to help verification, make sure that you cite each claim with [doc_id].",
    'If the answer is not in the context, ensure that you return "INSUFFICIENT_CONTEXT" and nothing else.',
  ].join("\n"),
  sql: [
    "You are a helpful AI assistant. I would like you to please review the PostgreSQL query below in order to find performance issues.",
    'Make sure to return ONLY valid JSON with keys "severity", "missing_indexes", and "rewritten_sql".',
    "Do not forget to preserve exact column aliases and limit explanations to 40 words.",
  ].join("\n"),
};

let lastResult = null;

document.querySelectorAll(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-item").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const target = btn.dataset.tab;
    document.querySelectorAll(".view").forEach((v) => {
      v.hidden = v.id !== `view-${target}`;
    });
  });
});

document.querySelectorAll(".subtab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".subtab").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const showDiff = btn.dataset.subtab === "diff";
    document.getElementById("out-prompt").hidden = showDiff;
    document.getElementById("out-diff").hidden = !showDiff;
  });
});

function currentPrice() {
  if (modelSelect.value === "custom") return Number(costInput.value || 5.0);
  return MODEL_PRICES[modelSelect.value] || 2.5;
}

function updateLiveCount() {
  const val = promptInput.value.trim();
  const words = val ? val.split(/\s+/).length : 0;
  liveChars.textContent = `${words} ${words === 1 ? "word" : "words"}`;
}

function renderImpactNumbers() {
  if (!lastResult) return;
  const calls = Number(callsSlider.value);
  const savedTokens = lastResult.tokens_saved;
  const totalSaved = savedTokens * calls;
  const monthlyUsd = (totalSaved / 1_000_000) * currentPrice();
  const annualUsd = monthlyUsd * 12;
  const monthlyWh = (totalSaved / 1_000) * 0.35;
  const monthlyCo2G = monthlyWh * 0.4;
  // Average smartphone battery charge ~12 Wh.
  const phoneCharges = Math.max(1, Math.round(monthlyWh / 12));

  document.getElementById("out-annual").textContent =
    `$${monthlyUsd.toFixed(2)}/mo ($${annualUsd.toFixed(0)}/yr) saved`;
  document.getElementById("out-tangible").textContent =
    `${phoneCharges.toLocaleString()} smartphone charges / mo`;
  document.getElementById("out-energy-raw").textContent =
    `${monthlyWh.toFixed(0)} Wh GPU power · ${monthlyCo2G.toFixed(0)} g CO₂ avoided`;
}

callsSlider.addEventListener("input", () => {
  const n = Number(callsSlider.value);
  callsDisplay.textContent = `${n.toLocaleString()} calls / month`;
  renderImpactNumbers();
});

modelSelect.addEventListener("change", () => {
  customPriceWrap.hidden = modelSelect.value !== "custom";
  renderImpactNumbers();
});

costInput.addEventListener("input", renderImpactNumbers);

promptInput.addEventListener("input", updateLiveCount);
promptInput.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
    e.preventDefault();
    optimizeBtn.click();
  }
});

document.querySelectorAll(".preset-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".preset-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    promptInput.value = PRESETS[btn.dataset.preset] || PRESETS.support;
    updateLiveCount();
    optimizeBtn.click();
  });
});

document.getElementById("sample-repo-btn").addEventListener("click", () => {
  repoInput.value = "https://github.com/YashJha22/sift";
});

copyBtn.addEventListener("click", async () => {
  const text = document.getElementById("out-prompt").textContent || "";
  await navigator.clipboard.writeText(text);
  copyBtn.textContent = "Copied";
  setTimeout(() => {
    copyBtn.textContent = "Copy prompt";
  }, 1200);
});

function showError(msg) {
  errorMsg.textContent = msg;
  errorMsg.hidden = !msg;
}

function renderDiff(segments) {
  const container = document.getElementById("out-diff");
  container.innerHTML = "";
  segments.forEach((seg, idx) => {
    const span = document.createElement("span");
    span.textContent = seg.text + (idx < segments.length - 1 ? " " : "");
    if (seg.kind === "delete") span.className = "diff-del";
    if (seg.kind === "insert") span.className = "diff-ins";
    container.appendChild(span);
  });
}

async function loadHistory() {
  const res = await fetch("/api/history");
  const data = await res.json();

  document.getElementById("tab-count").textContent = data.totals.runs;
  const headerTotal = document.getElementById("header-total");
  headerTotal.textContent = data.totals.runs
    ? `Saved $${data.totals.monthly_usd_saved.toFixed(2)}/mo across ${data.totals.runs} audits`
    : "No audits yet";

  const list = document.getElementById("history-list");
  list.innerHTML = "";
  if (!data.runs.length) {
    const empty = document.createElement("p");
    empty.className = "method-note";
    empty.textContent = "No saved audits yet.";
    list.appendChild(empty);
    return;
  }

  data.runs.forEach((run) => {
    const row = document.createElement("div");
    row.className = "history-row";

    const text = document.createElement("div");
    text.className = "history-text";
    text.textContent = run.optimized_prompt;

    const metrics = document.createElement("div");
    metrics.className = "history-metrics";
    metrics.textContent = `${run.tokens_saved} tokens saved, $${run.monthly_usd_saved}/mo`;

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "del-btn";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", async () => {
      await fetch(`/api/history/${run.id}`, { method: "DELETE" });
      await loadHistory();
    });

    row.appendChild(text);
    row.appendChild(metrics);
    row.appendChild(delBtn);
    list.appendChild(row);
  });
}

optimizeBtn.addEventListener("click", async () => {
  showError("");
  const prompt = promptInput.value.trim();
  if (prompt.length < 10) {
    showError("Enter at least 10 characters so Sift has enough context to audit.");
    return;
  }

  optimizeBtn.disabled = true;
  optimizeBtn.textContent = "Auditing...";

  const payload = {
    prompt,
    monthly_calls: Number(callsSlider.value || 50000),
    model_preset: modelSelect.value,
  };
  if (modelSelect.value === "custom") {
    payload.cost_per_1m_tokens = Number(costInput.value || 5.0);
  }

  try {
    const res = await fetch("/api/optimize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      showError(data.detail || "Could not compress this prompt.");
      return;
    }

    lastResult = data;
    emptyState.hidden = true;
    resultPanel.hidden = false;

    document.getElementById("out-reduction").textContent = `${data.reduction_pct}% fewer tokens`;
    document.getElementById("out-orig-tok").textContent = `${data.original_tokens} tok`;
    document.getElementById("out-opt-tok").textContent = `${data.optimized_tokens} tok`;

    const ratio = data.original_tokens
      ? Math.max(6, Math.round((data.optimized_tokens / data.original_tokens) * 100))
      : 100;
    document.getElementById("bar-fill").style.width = `${ratio}%`;

    document.getElementById("out-model").textContent = data.recommended_model;
    document.getElementById("out-rationale").textContent = data.model_advice.rationale;
    document.getElementById("out-preservation").textContent = `${data.constraints.score_pct}% kept`;
    document.getElementById("out-caps").textContent =
      `Detected task: ${data.model_advice.task_type.toLowerCase()}.`;

    document.getElementById("out-prompt").textContent = data.optimized_prompt;
    document.getElementById("out-notes").textContent = `${data.notes} Counted with ${data.tokenizer}.`;
    renderDiff(data.diff);
    renderImpactNumbers();

    await loadHistory();
  } catch (err) {
    showError(`Network error: ${err.message}`);
  } finally {
    optimizeBtn.disabled = false;
    optimizeBtn.textContent = "Audit and compress prompt";
  }
});

scanRepoBtn.addEventListener("click", async () => {
  repoError.hidden = true;
  repoResults.hidden = true;
  const repoUrl = repoInput.value.trim();
  if (!repoUrl) {
    repoError.textContent = "Enter a public GitHub repository URL.";
    repoError.hidden = false;
    return;
  }

  scanRepoBtn.disabled = true;
  scanRepoBtn.textContent = "Scanning...";

  const payload = {
    repo_url: repoUrl,
    monthly_calls: Number(callsSlider.value || 50000),
    model_preset: modelSelect.value,
  };
  if (modelSelect.value === "custom") {
    payload.cost_per_1m_tokens = Number(costInput.value || 5.0);
  }

  try {
    const res = await fetch("/api/scan-repo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      repoError.textContent = data.detail || "Repository scan failed.";
      repoError.hidden = false;
      return;
    }

    repoResults.innerHTML = "";
    const summary = document.createElement("div");
    summary.className = "repo-summary";
    summary.textContent =
      `${data.repo}: scanned ${data.files_scanned} files, found ${data.prompts_found} prompts. ` +
      `Estimated savings: ${data.totals.tokens_saved} tokens (${data.totals.reduction_pct}%), ` +
      `$${data.totals.monthly_usd_saved}/mo, and ${data.totals.monthly_co2_saved_g} g CO₂.`;
    repoResults.appendChild(summary);

    data.findings.forEach((f) => {
      const card = document.createElement("div");
      card.className = "repo-finding";

      const head = document.createElement("div");
      head.className = "repo-finding-head";

      const title = document.createElement("span");
      title.className = "repo-finding-title";
      title.textContent = `${f.file} — ${f.symbol}`;

      const badge = document.createElement("span");
      badge.className = "repo-finding-delta";
      badge.textContent = `${f.reduction_pct}% smaller (${f.recommended_model})`;

      head.appendChild(title);
      head.appendChild(badge);

      const meta = document.createElement("p");
      meta.className = "fact-sub";
      meta.textContent = `${f.task_type}. ${f.rationale}`;

      const details = document.createElement("details");
      details.className = "repo-details";
      const sum = document.createElement("summary");
      sum.textContent = "View compressed prompt";
      const pre = document.createElement("pre");
      pre.className = "repo-code";
      pre.textContent = f.optimized_prompt;
      details.appendChild(sum);
      details.appendChild(pre);

      card.appendChild(head);
      card.appendChild(meta);
      card.appendChild(details);
      repoResults.appendChild(card);
    });

    repoResults.hidden = false;
  } catch (err) {
    repoError.textContent = `Network error: ${err.message}`;
    repoError.hidden = false;
  } finally {
    scanRepoBtn.disabled = false;
    scanRepoBtn.textContent = "Scan repository";
  }
});

loadHistory();
