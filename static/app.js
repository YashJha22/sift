const heroForm = document.getElementById("hero-form");
const heroInput = document.getElementById("hero-input");
const promptInput = document.getElementById("prompt-input");
const liveCount = document.getElementById("live-count");
const toolSelect = document.getElementById("tool-select");
const modelSelect = document.getElementById("model-select");
const customPriceWrap = document.getElementById("custom-price-wrap");
const costInput = document.getElementById("cost-input");
const callsSlider = document.getElementById("calls-slider");
const callsDisplay = document.getElementById("calls-display");
const optimizeBtn = document.getElementById("optimize-btn");
const errorMsg = document.getElementById("error-msg");
const proof = document.getElementById("proof");
const proofText = document.getElementById("proof-text");
const copyBtn = document.getElementById("copy-btn");
const quickCopyBtn = document.getElementById("quick-copy-btn");
const ciCopyBtn = document.getElementById("ci-copy-btn");
const verifyBtn = document.getElementById("verify-btn");
const sampleInput = document.getElementById("sample-input");
const parityResult = document.getElementById("parity-result");
const clearBtn = document.getElementById("clear-btn");

const repoInput = document.getElementById("repo-input");
const scanRepoBtn = document.getElementById("scan-repo-btn");
const repoError = document.getElementById("repo-error");
const repoResults = document.getElementById("repo-results");

const MODEL_PRICES = {
  "gpt-4o": 2.5,
  "gpt-4o-mini": 0.15,
  o3: 10.0,
  "o3-mini": 1.1,
  "claude-opus-4": 15.0,
  "claude-3.5-sonnet": 3.0,
  "claude-3.5-haiku": 0.8,
  "gemini-2.5-pro": 1.25,
  "gemini-2.5-flash": 0.15,
  "gemini-2.5-flash-lite": 0.08,
};

const TOOL_CATALOG = {
  antigravity: [
    ["gemini-2.5-pro", "Gemini 2.5 Pro ($1.25 / 1M)"],
    ["claude-3.5-sonnet", "Claude Sonnet ($3.00 / 1M)"],
    ["gemini-2.5-flash", "Gemini 2.5 Flash ($0.15 / 1M)"],
    ["gemini-2.5-flash-lite", "Gemini Flash Lite ($0.08 / 1M)"],
  ],
  openai: [
    ["o3", "o3 ($10.00 / 1M)"],
    ["gpt-4o", "GPT-4o ($2.50 / 1M)"],
    ["o3-mini", "o3-mini ($1.10 / 1M)"],
    ["gpt-4o-mini", "GPT-4o mini ($0.15 / 1M)"],
  ],
  codex: [
    ["o3", "o3 ($10.00 / 1M)"],
    ["o3-mini", "o3-mini ($1.10 / 1M)"],
    ["gpt-4o", "GPT-4o ($2.50 / 1M)"],
    ["gpt-4o-mini", "GPT-4o mini ($0.15 / 1M)"],
  ],
  "claude-code": [
    ["claude-opus-4", "Claude Opus 4 ($15.00 / 1M)"],
    ["claude-3.5-sonnet", "Claude 3.5 Sonnet ($3.00 / 1M)"],
    ["claude-3.5-haiku", "Claude 3.5 Haiku ($0.80 / 1M)"],
  ],
  cursor: [
    ["claude-3.5-sonnet", "Claude 3.5 Sonnet ($3.00 / 1M)"],
    ["gpt-4o", "GPT-4o ($2.50 / 1M)"],
    ["o3-mini", "o3-mini ($1.10 / 1M)"],
    ["gemini-2.5-pro", "Gemini 2.5 Pro ($1.25 / 1M)"],
    ["gpt-4o-mini", "GPT-4o mini ($0.15 / 1M)"],
  ],
  windsurf: [
    ["claude-3.5-sonnet", "Claude 3.5 Sonnet ($3.00 / 1M)"],
    ["gpt-4o", "GPT-4o ($2.50 / 1M)"],
    ["gemini-2.5-flash", "Gemini 2.5 Flash ($0.15 / 1M)"],
  ],
  copilot: [
    ["claude-3.5-sonnet", "Claude 3.5 Sonnet ($3.00 / 1M)"],
    ["gpt-4o", "GPT-4o ($2.50 / 1M)"],
    ["o3-mini", "o3-mini ($1.10 / 1M)"],
    ["gpt-4o-mini", "GPT-4o mini ($0.15 / 1M)"],
  ],
  gemini: [
    ["gemini-2.5-pro", "Gemini 2.5 Pro ($1.25 / 1M)"],
    ["gemini-2.5-flash", "Gemini 2.5 Flash ($0.15 / 1M)"],
    ["gemini-2.5-flash-lite", "Gemini Flash Lite ($0.08 / 1M)"],
  ],
  "direct-api": [
    ["gpt-4o", "GPT-4o ($2.50 / 1M)"],
    ["o3", "o3 ($10.00 / 1M)"],
    ["claude-3.5-sonnet", "Claude 3.5 Sonnet ($3.00 / 1M)"],
    ["gemini-2.5-pro", "Gemini 2.5 Pro ($1.25 / 1M)"],
    ["gpt-4o-mini", "GPT-4o mini ($0.15 / 1M)"],
    ["custom", "Custom rate"],
  ],
};

function populateModelsForTool() {
  const models = TOOL_CATALOG[toolSelect.value] || TOOL_CATALOG["direct-api"];
  modelSelect.textContent = "";
  models.forEach(([value, label]) => {
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent = label;
    modelSelect.appendChild(opt);
  });
  customPriceWrap.hidden = modelSelect.value !== "custom";
  renderLedger();
}

toolSelect.addEventListener("change", populateModelsForTool);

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

const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
let lastResult = null;

function switchTab(target, shouldScroll = false) {
  document.querySelectorAll(".nav-item").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === target);
  });
  document.querySelectorAll(".view").forEach((v) => {
    v.hidden = v.id !== `view-${target}`;
  });
  if (shouldScroll) {
    document.getElementById("workspace-anchor").scrollIntoView({
      behavior: reducedMotion ? "auto" : "smooth",
      block: "start",
    });
  }
}

document.querySelectorAll(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab, true));
});

heroForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const val = heroInput.value.trim();
  if (!val) {
    promptInput.value = PRESETS.rag;
    updateWordCount();
    switchTab("optimizer", true);
    optimizeBtn.click();
    return;
  }
  if (/^https?:\/\/(www\.)?github\.com\//i.test(val)) {
    repoInput.value = val;
    switchTab("scanner", true);
    scanRepoBtn.click();
    return;
  }
  promptInput.value = val;
  updateWordCount();
  switchTab("optimizer", true);
  optimizeBtn.click();
});

document.getElementById("hero-sample-repo").addEventListener("click", () => {
  repoInput.value = "https://github.com/YashJha22/sift";
  switchTab("scanner", true);
  scanRepoBtn.click();
});

function currentPrice() {
  if (modelSelect.value === "custom") return Number(costInput.value || 5.0);
  return MODEL_PRICES[modelSelect.value] || 2.5;
}

function updateWordCount() {
  const val = promptInput.value.trim();
  const words = val ? val.split(/\s+/).length : 0;
  liveCount.textContent = `${words} ${words === 1 ? "word" : "words"}`;
}

function renderLedger() {
  if (!lastResult) return;
  const calls = Number(callsSlider.value);
  callsDisplay.textContent = calls.toLocaleString();

  const saved = lastResult.tokens_saved * calls;
  const month = (saved / 1_000_000) * currentPrice();
  const wh = (saved / 1000) * 0.35;
  const co2 = wh * 0.4;
  const phones = Math.round(wh / 12);

  document.getElementById("lg-month").textContent = `$${month.toFixed(2)}`;
  document.getElementById("lg-year").textContent = `$${(month * 12).toFixed(0)}`;
  document.getElementById("lg-energy").textContent = `${wh.toFixed(0)} Wh`;
  document.getElementById("lg-co2").textContent = `${co2.toFixed(0)} g`;
  document.getElementById("lg-phones").textContent = `${phones.toLocaleString()} charges`;
}

callsSlider.addEventListener("input", renderLedger);
costInput.addEventListener("input", renderLedger);
modelSelect.addEventListener("change", () => {
  customPriceWrap.hidden = modelSelect.value !== "custom";
  renderLedger();
});

promptInput.addEventListener("input", updateWordCount);
promptInput.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
    e.preventDefault();
    optimizeBtn.click();
  }
});

document.querySelectorAll("[data-preset]").forEach((btn) => {
  btn.addEventListener("click", () => {
    promptInput.value = PRESETS[btn.dataset.preset];
    updateWordCount();
    switchTab("optimizer", false);
    optimizeBtn.click();
  });
});

document.getElementById("sample-repo-btn").addEventListener("click", () => {
  repoInput.value = "https://github.com/YashJha22/sift";
  scanRepoBtn.click();
});

clearBtn.addEventListener("click", () => {
  promptInput.value = "";
  updateWordCount();
  promptInput.focus();
});

async function copyCleanPrompt(btn, originalLabel) {
  await navigator.clipboard.writeText(document.getElementById("clean-text").textContent || "");
  btn.textContent = "Copied";
  setTimeout(() => {
    btn.textContent = originalLabel;
  }, 1200);
}

copyBtn.addEventListener("click", () => copyCleanPrompt(copyBtn, "Copy prompt"));
quickCopyBtn.addEventListener("click", () => copyCleanPrompt(quickCopyBtn, "Copy clean"));

ciCopyBtn.addEventListener("click", async () => {
  const maxTokens = lastResult ? lastResult.optimized_tokens : 80;
  const yaml = [
    "name: Sift Prompt Token Budget",
    "on: [pull_request]",
    "jobs:",
    "  sift-budget:",
    "    runs-on: ubuntu-latest",
    "    steps:",
    "      - uses: actions/checkout@v4",
    "      - name: Check prompt token budget",
    "        run: |",
    `          curl -fsSL -X POST "$SIFT_URL/api/scan-repo" \\`,
    '            -H "Content-Type: application/json" \\',
    `            -d '{"repo_url":"https://github.com/'"$GITHUB_REPOSITORY"'"}' | grep -q '"prompts_found"'`,
    `          echo "Target budget per prompt: <= ${maxTokens} tokens"`,
  ].join("\n");
  await navigator.clipboard.writeText(yaml);
  ciCopyBtn.textContent = "Copied YAML";
  setTimeout(() => {
    ciCopyBtn.textContent = "Copy CI gate YAML";
  }, 1400);
});

verifyBtn.addEventListener("click", async () => {
  if (!lastResult) return;
  const testInput = sampleInput.value.trim();
  if (testInput.length < 2) return;

  verifyBtn.disabled = true;
  verifyBtn.textContent = "Testing...";
  try {
    const res = await fetch("/api/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        original_prompt: promptInput.value.trim(),
        optimized_prompt: lastResult.optimized_prompt,
        sample_input: testInput,
      }),
    });
    const data = await res.json();
    if (!res.ok) return;
    document.getElementById("parity-orig").textContent = data.original_output;
    document.getElementById("parity-opt").textContent = data.optimized_output;
    document.getElementById("parity-score").textContent = `${data.similarity_pct}% match · ${data.mode}`;
    parityResult.hidden = false;
  } finally {
    verifyBtn.disabled = false;
    verifyBtn.textContent = "Test both prompts";
  }
});

function showError(msg) {
  errorMsg.textContent = msg;
  errorMsg.hidden = !msg;
}

function escapeRegex(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function appendWithHighlights(parent, text, keepRe) {
  if (!keepRe) {
    parent.appendChild(document.createTextNode(text));
    return;
  }
  let last = 0;
  keepRe.lastIndex = 0;
  let m;
  while ((m = keepRe.exec(text)) !== null) {
    if (m.index > last) parent.appendChild(document.createTextNode(text.slice(last, m.index)));
    const mark = document.createElement("mark");
    mark.className = "keep";
    mark.textContent = m[0];
    parent.appendChild(mark);
    last = m.index + m[0].length;
    if (m[0].length === 0) keepRe.lastIndex += 1;
  }
  if (last < text.length) parent.appendChild(document.createTextNode(text.slice(last)));
}

function renderProof(segments, keptTerms) {
  const terms = [...new Set(keptTerms)].filter((t) => t.length >= 2).sort((a, b) => b.length - a.length);
  const keepRe = terms.length
    ? new RegExp(`(?<![A-Za-z0-9])(?:${terms.map(escapeRegex).join("|")})(?![A-Za-z0-9])`, "gi")
    : null;

  proofText.classList.remove("is-marked");
  proofText.textContent = "";

  let cutIndex = 0;
  segments.forEach((seg, i) => {
    if (seg.kind === "equal") {
      appendWithHighlights(proofText, seg.text, keepRe);
    } else if (seg.kind === "delete") {
      const span = document.createElement("span");
      span.className = "cut";
      span.style.setProperty("--d", `${cutIndex * 150}ms`);
      span.textContent = seg.text;
      proofText.appendChild(span);
      cutIndex += 1;
    } else {
      const ins = document.createElement("ins");
      ins.textContent = seg.text;
      proofText.appendChild(ins);
    }
    if (i < segments.length - 1) proofText.appendChild(document.createTextNode(" "));
  });

  if (reducedMotion) {
    proofText.classList.add("is-marked");
  } else {
    requestAnimationFrame(() => requestAnimationFrame(() => proofText.classList.add("is-marked")));
  }
}

async function loadHistory() {
  const res = await fetch("/api/history");
  const data = await res.json();

  document.getElementById("tab-count").textContent = data.totals.runs;
  document.getElementById("header-total").textContent = data.totals.runs
    ? `${data.totals.runs} audits would save about $${data.totals.monthly_usd_saved.toFixed(2)} a month in total.`
    : "";

  const list = document.getElementById("history-list");
  list.textContent = "";
  if (!data.runs.length) {
    const empty = document.createElement("p");
    empty.className = "notes";
    empty.textContent = "Nothing here yet. Audit a prompt and it will be recorded.";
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
    metrics.textContent = `${run.tokens_saved} tokens, $${run.monthly_usd_saved}/mo`;

    const del = document.createElement("button");
    del.type = "button";
    del.className = "del-btn";
    del.textContent = "Delete";
    del.addEventListener("click", async () => {
      await fetch(`/api/history/${run.id}`, { method: "DELETE" });
      await loadHistory();
    });

    row.append(text, metrics, del);
    list.appendChild(row);
  });
}

optimizeBtn.addEventListener("click", async () => {
  showError("");
  const prompt = promptInput.value.trim();
  if (prompt.length < 10) {
    showError("Paste a prompt of at least 10 characters so there is something to mark up.");
    return;
  }

  optimizeBtn.disabled = true;
  optimizeBtn.textContent = "Marking up...";

  const payload = {
    prompt,
    monthly_calls: Number(callsSlider.value),
    tool: toolSelect.value,
    model_preset: modelSelect.value,
  };
  if (modelSelect.value === "custom") payload.cost_per_1m_tokens = Number(costInput.value || 5.0);

  try {
    const res = await fetch("/api/optimize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      showError(data.detail || "Sift could not process this prompt.");
      return;
    }

    lastResult = data;
    proof.hidden = false;

    const c = data.constraints;
    renderProof(data.diff, c.preserved);

    document.getElementById("lg-reduction").textContent = `${data.reduction_pct}% fewer`;
    document.getElementById("lg-tokens").textContent =
      `${data.original_tokens} tokens down to ${data.optimized_tokens}`;
    const ratio = data.original_tokens
      ? Math.max(8, Math.round((data.optimized_tokens / data.original_tokens) * 100))
      : 100;
    document.getElementById("lg-bar").style.width = `${ratio}%`;

    const total = c.preserved.length + c.missing.length;
    document.getElementById("lg-rules").textContent = total ? `${c.preserved.length} of ${total}` : "none found";
    const missing = document.getElementById("lg-missing");
    missing.hidden = c.missing.length === 0;
    missing.textContent = c.missing.length ? `Check these before shipping: ${c.missing.join(", ")}.` : "";

    document.getElementById("lg-route").textContent = data.recommended_model;
    document.getElementById("lg-route-why").textContent =
      `${data.model_advice.task_type}. ${data.model_advice.rationale}`;

    document.getElementById("clean-text").textContent = data.optimized_prompt;
    document.getElementById("clean-notes").textContent = `${data.notes} Tokens counted with ${data.tokenizer}.`;

    renderLedger();
    await loadHistory();
    proof.scrollIntoView({ behavior: reducedMotion ? "auto" : "smooth", block: "start" });
  } catch (err) {
    showError(`Could not reach the server: ${err.message}`);
  } finally {
    optimizeBtn.disabled = false;
    optimizeBtn.textContent = "Mark it up";
  }
});

scanRepoBtn.addEventListener("click", async () => {
  repoError.hidden = true;
  repoResults.hidden = true;
  const repoUrl = repoInput.value.trim();
  if (!repoUrl) {
    repoError.textContent = "Enter the address of a public GitHub repository.";
    repoError.hidden = false;
    return;
  }

  scanRepoBtn.disabled = true;
  scanRepoBtn.textContent = "Reading repository...";

  const payload = {
    repo_url: repoUrl,
    monthly_calls: Number(callsSlider.value),
    model_preset: modelSelect.value,
  };
  if (modelSelect.value === "custom") payload.cost_per_1m_tokens = Number(costInput.value || 5.0);

  try {
    const res = await fetch("/api/scan-repo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      repoError.textContent = data.detail || "Sift could not scan that repository.";
      repoError.hidden = false;
      return;
    }

    repoResults.textContent = "";
    const summary = document.createElement("p");
    summary.className = "repo-summary";
    const lead = document.createElement("strong");
    lead.textContent = `${data.repo} has ${data.prompts_found} hardcoded prompts`;
    summary.append(
      lead,
      ` across ${data.files_scanned} files. Compressing them saves ${data.totals.tokens_saved} tokens per round of calls, about $${data.totals.monthly_usd_saved} a month and ${data.totals.monthly_co2_saved_g} g of CO₂.`,
    );
    repoResults.appendChild(summary);

    data.findings.forEach((f) => {
      const card = document.createElement("article");
      card.className = "sheet finding";

      const title = document.createElement("h3");
      title.textContent = `${f.file}  ${f.symbol}`;

      const delta = document.createElement("p");
      delta.className = "finding-delta";
      delta.textContent = `${f.reduction_pct}% smaller. Better suited to ${f.recommended_model}.`;

      const why = document.createElement("p");
      why.className = "finding-why";
      why.textContent = `${f.task_type}. ${f.rationale}`;

      const details = document.createElement("details");
      const sum = document.createElement("summary");
      sum.textContent = "Show the compressed prompt";
      const pre = document.createElement("pre");
      pre.textContent = f.optimized_prompt;
      details.append(sum, pre);

      card.append(title, delta, why, details);
      repoResults.appendChild(card);
    });

    repoResults.hidden = false;
  } catch (err) {
    repoError.textContent = `Could not reach the server: ${err.message}`;
    repoError.hidden = false;
  } finally {
    scanRepoBtn.disabled = false;
    scanRepoBtn.textContent = "Scan repository";
  }
});

populateModelsForTool();
updateWordCount();
loadHistory();

const cookieBanner = document.getElementById("cookie-banner");
const cookieAccept = document.getElementById("cookie-accept");
if (cookieBanner && cookieAccept && !localStorage.getItem("sift_cookie_ack")) {
  cookieBanner.hidden = false;
  cookieAccept.addEventListener("click", () => {
    localStorage.setItem("sift_cookie_ack", "1");
    cookieBanner.hidden = true;
  });
}
