const heroForm = document.getElementById("hero-form");
const heroInput = document.getElementById("hero-input");
const inputSheet = document.getElementById("input-sheet");
const promptPreview = document.getElementById("prompt-preview");
const toggleEditorBtn = document.getElementById("toggle-editor-btn");
const brandHomeBtn = document.getElementById("brand-home-btn");
const newAuditBtn = document.getElementById("new-audit-btn");
const heroOpenLedger = document.getElementById("hero-open-ledger");
const heroOpenIntegrate = document.getElementById("hero-open-integrate");
const bottomComposer = document.getElementById("bottom-composer");
const bottomInput = document.getElementById("bottom-input");
const quickParityBtn = document.getElementById("quick-parity-btn");
const quickScanBtn = document.getElementById("quick-scan-btn");
const quickIntegrateBtn = document.getElementById("quick-integrate-btn");
const snippetCodeEl = document.getElementById("snippet-code");
const snippetFileEl = document.getElementById("snippet-filename");
const snippetHintEl = document.getElementById("snippet-hint");
const snippetCopyBtn = document.getElementById("snippet-copy-btn");
const railEmpty = document.getElementById("rail-empty");
const railMetrics = document.getElementById("rail-metrics");
const sidebarHistory = document.getElementById("sidebar-history");
const appBody = document.getElementById("app-body");
const toggleLeftBtn = document.getElementById("toggle-left-btn");
const toggleRightBtn = document.getElementById("toggle-right-btn");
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
const ciCopyBtn = document.getElementById("ci-copy-btn");
const verifyBtn = document.getElementById("verify-btn");
const sampleInput = document.getElementById("sample-input");
const parityError = document.getElementById("parity-error");
const parityResult = document.getElementById("parity-result");
const clearBtn = document.getElementById("clear-btn");

const repoForm = document.getElementById("repo-form");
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

function switchSubtab(target) {
  document.querySelectorAll(".sub-tab").forEach((b) => {
    const active = b.dataset.subtab === target;
    b.classList.toggle("active", active);
    b.setAttribute("aria-selected", active ? "true" : "false");
  });
  document.querySelectorAll(".subpanel").forEach((p) => {
    p.hidden = p.id !== `subpanel-${target}`;
  });
}

document.querySelectorAll(".sub-tab").forEach((btn) => {
  btn.addEventListener("click", () => switchSubtab(btn.dataset.subtab));
});

function setEditorCollapsed(collapsed) {
  if (!inputSheet || !toggleEditorBtn) return;
  inputSheet.classList.toggle("is-collapsed", collapsed);
  toggleEditorBtn.textContent = collapsed ? "Edit" : "Done";
  if (promptPreview) {
    promptPreview.hidden = !collapsed || !promptInput.value.trim();
    promptPreview.textContent = promptInput.value.trim();
  }
}

function enterWorkspace(target = "optimizer") {
  document.body.classList.add("in-workspace");
  switchTab(target, false);
  window.scrollTo({ top: 0, behavior: "instant" });
}

function returnToLanding() {
  document.body.classList.remove("in-workspace");
  heroInput.value = "";
  heroInput.style.height = "auto";
  window.scrollTo({ top: 0, behavior: "instant" });
  heroInput.focus();
}

function switchTab(target, shouldScroll = false) {
  document.querySelectorAll(".nav-item").forEach((b) => {
    const active = b.dataset.tab === target;
    b.classList.toggle("active", active);
    b.setAttribute("aria-selected", active ? "true" : "false");
  });
  document.querySelectorAll(".view").forEach((v) => {
    v.hidden = v.id !== `view-${target}`;
  });
  if (shouldScroll) {
    window.scrollTo({ top: 0, behavior: reducedMotion ? "auto" : "smooth" });
  }
}

document.querySelectorAll(".nav-item").forEach((btn) => {
  btn.addEventListener("click", () => enterWorkspace(btn.dataset.tab));
});

if (brandHomeBtn) brandHomeBtn.addEventListener("click", returnToLanding);
if (newAuditBtn) newAuditBtn.addEventListener("click", returnToLanding);
if (heroOpenLedger) heroOpenLedger.addEventListener("click", () => enterWorkspace("history"));
if (heroOpenIntegrate) heroOpenIntegrate.addEventListener("click", () => {
  renderSnippet();
  enterWorkspace("integrate");
});
if (quickParityBtn) quickParityBtn.addEventListener("click", () => switchSubtab("parity"));
if (quickScanBtn) quickScanBtn.addEventListener("click", () => enterWorkspace("scanner"));
if (quickIntegrateBtn) quickIntegrateBtn.addEventListener("click", () => {
  renderSnippet();
  enterWorkspace("integrate");
});
if (toggleLeftBtn && appBody) {
  toggleLeftBtn.addEventListener("click", () => {
    const hidden = appBody.classList.toggle("hide-left");
    toggleLeftBtn.setAttribute("aria-pressed", String(hidden));
  });
}
if (toggleRightBtn && appBody) {
  toggleRightBtn.addEventListener("click", () => {
    const hidden = appBody.classList.toggle("hide-right");
    toggleRightBtn.setAttribute("aria-pressed", String(hidden));
  });
}
if (bottomComposer && bottomInput) {
  bottomComposer.addEventListener("submit", (e) => {
    e.preventDefault();
    const val = bottomInput.value.trim();
    if (!val) return;
    bottomInput.value = "";
    if (/^https?:\/\/(www\.)?github\.com\//i.test(val)) {
      repoInput.value = val;
      enterWorkspace("scanner");
      scanRepoBtn.click();
      return;
    }
    promptInput.value = val;
    updateWordCount();
    enterWorkspace("optimizer");
    optimizeBtn.click();
  });
}
if (toggleEditorBtn) {
  toggleEditorBtn.addEventListener("click", () => {
    const willOpen = inputSheet.classList.contains("is-collapsed");
    setEditorCollapsed(!willOpen);
    if (willOpen) promptInput.focus();
  });
}

heroInput.addEventListener("input", () => {
  heroInput.style.height = "auto";
  heroInput.style.height = `${Math.min(220, heroInput.scrollHeight)}px`;
});

heroInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    heroForm.requestSubmit();
  }
});

heroForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const val = heroInput.value.trim();
  if (!val) {
    promptInput.value = PRESETS.rag;
    updateWordCount();
    enterWorkspace("optimizer");
    optimizeBtn.click();
    return;
  }
  if (/^https?:\/\/(www\.)?github\.com\//i.test(val)) {
    repoInput.value = val;
    enterWorkspace("scanner");
    scanRepoBtn.click();
    return;
  }
  promptInput.value = val;
  updateWordCount();
  enterWorkspace("optimizer");
  optimizeBtn.click();
});

document.getElementById("hero-sample-repo").addEventListener("click", () => {
  repoInput.value = "https://github.com/YashJha22/sift";
  enterWorkspace("scanner");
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

const PRESET_SAMPLES = {
  support: "My invoice #4821 was charged twice today and I need a refund.",
  rag: "What is the refund window for annual plans?",
  sql: "SELECT * FROM orders WHERE user_id = 42 ORDER BY created_at DESC;",
};

function renderLedger() {
  if (!lastResult) return;
  const calls = Number(callsSlider.value);
  callsDisplay.textContent = calls.toLocaleString();

  const saved = lastResult.tokens_saved * calls;
  const price = currentPrice();
  const month = (saved / 1_000_000) * price;
  const targetPrice = lastResult.model_advice ? lastResult.model_advice.recommended_price_per_1m : price;
  const origCost = (lastResult.original_tokens * calls / 1_000_000) * price;
  const routedCost = (lastResult.optimized_tokens * calls / 1_000_000) * Math.min(price, targetPrice);
  const routedMonth = Math.max(0, origCost - routedCost);
  const wh = (saved / 1000) * 0.35;
  const co2 = wh * 0.4;
  const phones = Math.round(wh / 12);

  document.getElementById("lg-month").textContent = `$${month.toFixed(2)}`;
  document.getElementById("lg-routed").textContent = `up to $${routedMonth.toFixed(2)}/mo`;
  document.getElementById("lg-year").textContent = `$${(month * 12).toFixed(0)} / yr`;
  document.getElementById("lg-energy").textContent =
    wh >= 1000 ? `${(wh / 1000).toFixed(2)} kWh` : `${wh.toFixed(0)} Wh`;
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
    const key = btn.dataset.preset;
    promptInput.value = PRESETS[key];
    if (PRESET_SAMPLES[key]) sampleInput.value = PRESET_SAMPLES[key];
    updateWordCount();
    enterWorkspace("optimizer");
    optimizeBtn.click();
  });
});

document.getElementById("sample-repo-btn").addEventListener("click", () => {
  repoInput.value = "https://github.com/YashJha22/sift";
  repoForm.requestSubmit();
});

clearBtn.addEventListener("click", () => {
  promptInput.value = "";
  updateWordCount();
  promptInput.focus();
});

async function copyText(text, btn, originalLabel) {
  try {
    await navigator.clipboard.writeText(text);
    btn.textContent = "Copied";
  } catch {
    btn.textContent = "Copy blocked";
  }
  setTimeout(() => {
    btn.textContent = originalLabel;
  }, 1400);
}

copyBtn.addEventListener("click", () =>
  copyText(document.getElementById("clean-text").textContent || "", copyBtn, "Copy clean prompt")
);

ciCopyBtn.addEventListener("click", async () => {
  const maxTokens = lastResult ? lastResult.optimized_tokens : 120;
  const yaml = [
    "name: Sift Prompt Token Budget",
    "on: [pull_request]",
    "jobs:",
    "  sift-budget:",
    "    runs-on: ubuntu-latest",
    "    env:",
    `      MAX_TOKENS: "${maxTokens}"`,
    "      SIFT_URL: ${{ secrets.SIFT_URL }}",
    "    steps:",
    "      - uses: actions/checkout@v4",
    "      - name: Enforce prompt token budget",
    "        run: |",
    '          report=$(curl -fsSL -X POST "$SIFT_URL/api/scan-repo" \\',
    '            -H "Content-Type: application/json" \\',
    '            -d "{\"repo_url\":\"https://github.com/$GITHUB_REPOSITORY\"}")',
    '          over=$(echo "$report" | jq --argjson max "$MAX_TOKENS" \'[.findings[] | select(.original_tokens > $max)] | length\')',
    '          echo "Prompts exceeding $MAX_TOKENS tokens: $over"',
    '          test "$over" -eq 0',
  ].join("\n");
  await copyText(yaml, ciCopyBtn, "Copy CI gate YAML");
});

verifyBtn.addEventListener("click", async () => {
  parityError.hidden = true;
  if (!lastResult) return;
  const testInput = sampleInput.value.trim();
  if (testInput.length < 2) {
    parityError.textContent = "Enter at least 2 characters of sample input.";
    parityError.hidden = false;
    return;
  }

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
    if (!res.ok) {
      parityError.textContent = data.detail || "Could not verify output parity.";
      parityError.hidden = false;
      return;
    }
    const modeLabel = data.mode === "live-gemini" ? "live Gemini A/B" : "constraint check only";
    document.getElementById("parity-orig").textContent = data.original_output;
    document.getElementById("parity-opt").textContent = data.optimized_output;
    document.getElementById("parity-score").textContent = `${data.similarity_pct}% · ${modeLabel}`;
    parityResult.hidden = false;
  } catch (err) {
    parityError.textContent = `Could not reach the server: ${err.message}`;
    parityError.hidden = false;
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

  const count = data.totals.runs;
  document.getElementById("tab-count").textContent = count;
  const heroCount = document.getElementById("hero-tab-count");
  if (heroCount) heroCount.textContent = count;
  document.getElementById("header-total").textContent = count
    ? `${count} ${count === 1 ? "audit" : "audits"} would save about $${data.totals.monthly_usd_saved.toFixed(2)} a month in total.`
    : "";

  const list = document.getElementById("history-list");
  list.textContent = "";
  if (sidebarHistory) sidebarHistory.textContent = "";
  if (!data.runs.length) {
    const empty = document.createElement("p");
    empty.className = "notes";
    empty.textContent = "Nothing here yet. Audit a prompt and it will be recorded.";
    list.appendChild(empty);
    return;
  }

  data.runs.forEach((run) => {
    if (sidebarHistory) {
      const sbtn = document.createElement("button");
      sbtn.type = "button";
      sbtn.className = "sidebar-item";
      const stitle = document.createElement("span");
      stitle.className = "sidebar-item-title";
      stitle.textContent = run.optimized_prompt;
      const smeta = document.createElement("span");
      smeta.className = "sidebar-item-meta";
      smeta.textContent = `-${run.tokens_saved} tok · $${run.monthly_usd_saved}/mo`;
      sbtn.append(stitle, smeta);
      sbtn.addEventListener("click", () => enterWorkspace("history"));
      sidebarHistory.appendChild(sbtn);
    }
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
    if (railEmpty) railEmpty.hidden = true;
    if (railMetrics) railMetrics.hidden = false;
    parityResult.hidden = true;
    parityError.hidden = true;

    const c = data.constraints;
    renderProof(data.diff, c.preserved);

    document.getElementById("lg-reduction").textContent = `${data.reduction_pct}% fewer`;
    document.getElementById("lg-tokens").textContent =
      `${data.original_tokens} tokens down to ${data.optimized_tokens}`;
    document.getElementById("compare-orig-tok").textContent = `${data.original_tokens} tok`;
    document.getElementById("compare-opt-tok").textContent = `${data.optimized_tokens} tok`;
    const ratio = data.original_tokens
      ? Math.max(8, Math.round((data.optimized_tokens / data.original_tokens) * 100))
      : 100;
    document.getElementById("lg-bar").style.width = `${ratio}%`;

    const total = c.preserved.length + c.missing.length;
    const rulesTxt = total ? `${c.preserved.length}/${total} rules kept` : "No strict rules";
    document.getElementById("lg-rules").textContent = rulesTxt;
    document.getElementById("lg-rules-badge").textContent = rulesTxt;
    const missing = document.getElementById("lg-missing");
    missing.hidden = c.missing.length === 0;
    missing.textContent = c.missing.length ? `Check these before shipping: ${c.missing.join(", ")}.` : "";

    document.getElementById("lg-route").textContent = data.recommended_model;
    document.getElementById("lg-route-why").textContent =
      `${data.model_advice.task_type}. ${data.model_advice.rationale}`;

    document.getElementById("clean-text").textContent = data.optimized_prompt;
    const engineLabel = data.mode === "gemini-2.5-flash" ? "Gemini 2.5 Flash" : "offline rules";
    document.getElementById("clean-notes").textContent =
      `${data.notes} Engine: ${engineLabel}. Tokens counted with ${data.tokenizer}.`;

    renderLedger();
    renderSnippet();
    switchSubtab("diff");
    if (toggleEditorBtn) toggleEditorBtn.hidden = false;
    setEditorCollapsed(true);
    await loadHistory();
  } catch (err) {
    showError(`Could not reach the server: ${err.message}`);
  } finally {
    optimizeBtn.disabled = false;
    optimizeBtn.textContent = "Mark it up";
  }
});

repoForm.addEventListener("submit", async (e) => {
  e.preventDefault();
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
    tool: toolSelect.value,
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
    const n = data.prompts_found;
    const summary = document.createElement("p");
    summary.className = "repo-summary";
    const lead = document.createElement("strong");
    lead.textContent = `${data.repo} has ${n} hardcoded ${n === 1 ? "prompt" : "prompts"}`;
    summary.append(
      lead,
      n
        ? ` across ${data.files_scanned} files. Compressing them saves ${data.totals.tokens_saved} tokens per round of calls, about $${data.totals.monthly_usd_saved}/mo (up to $${data.totals.routed_monthly_usd_saved}/mo routed) and ${data.totals.monthly_co2_saved_g} g CO₂.`
        : ` across ${data.files_scanned} scanned files. Try a repo with Python/TS LLM prompt assignments.`,
    );
    repoResults.appendChild(summary);

    data.findings.forEach((f) => {
      const card = document.createElement("article");
      card.className = "sheet finding";

      const title = document.createElement("h3");
      title.textContent = `${f.file}  ${f.symbol}`;

      const delta = document.createElement("p");
      delta.className = "finding-delta";
      const shrink = f.reduction_pct >= 1 ? `${f.reduction_pct}% smaller` : "Already lean";
      delta.textContent = `${shrink}. Better suited to ${f.recommended_model}.`;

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


if (heroForm && !reducedMotion) {
  heroForm.addEventListener("pointermove", (e) => {
    const r = heroForm.getBoundingClientRect();
    heroForm.style.setProperty("--mx", `${e.clientX - r.left}px`);
    heroForm.style.setProperty("--my", `${e.clientY - r.top}px`);
  });
}


(function initRevolvingEarth() {
  const canvas = document.getElementById("sift-bg-canvas");
  if (!canvas) return;
  const gl = canvas.getContext("webgl", { alpha: true, antialias: true, premultipliedAlpha: true });
  if (!gl) return;

  const eraPill = document.getElementById("earth-era-pill");

  const VS = `
    attribute vec2 a_pos;
    varying vec2 v_uv;
    void main() {
      v_uv = a_pos * 0.5 + 0.5;
      gl_Position = vec4(a_pos, 0.0, 1.0);
    }
  `;

  const FS = `
    precision highp float;
    varying vec2 v_uv;
    uniform vec2 u_res;
    uniform float u_rot;
    uniform float u_evo;
    uniform sampler2D u_green;
    uniform sampler2D u_modern;
    uniform sampler2D u_jupiter;
    uniform sampler2D u_mercury;

    const float PI = 3.14159265359;

    float hash(vec2 p) {
      return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
    }

    float noise(vec2 p) {
      vec2 i = floor(p);
      vec2 f = fract(p);
      f = f * f * (3.0 - 2.0 * f);
      return mix(
        mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
        mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x),
        f.y
      );
    }

    float fbm(vec2 p) {
      float v = 0.0;
      float a = 0.5;
      for (int i = 0; i < 4; i++) {
        v += a * noise(p);
        p *= 2.05;
        a *= 0.5;
      }
      return v;
    }

    void main() {
      vec2 px = v_uv * u_res;
      // Dramatic side-angled sunlight for real 3D day/night terminators
      vec3 lightDir = normalize(vec3(-0.68, 0.34, 0.65));
      vec3 viewDir = vec3(0.0, 0.0, 1.0);

      // 1. Deep space black-grey dark matter nebula + crisp pinpoint stars
      vec2 uvN = px / min(u_res.x, u_res.y);
      float neb1 = fbm(uvN * 2.0 + vec2(u_rot * 0.04, 0.25));
      float neb2 = fbm(uvN * 4.2 - vec2(0.15, u_rot * 0.025));
      vec3 bg = mix(vec3(0.02, 0.024, 0.028), vec3(0.085, 0.098, 0.108), neb1 * 0.85);
      bg += vec3(0.04, 0.045, 0.052) * smoothstep(0.48, 0.88, neb2);

      // Clean sub-pixel stars (two scales, zero blocky squares)
      vec2 s1 = floor(px * 0.5);
      float r1 = hash(s1);
      if (r1 > 0.9978) {
        vec2 f1 = fract(px * 0.5) - 0.5;
        float d1 = exp(-dot(f1, f1) * 18.0);
        float tw = 0.6 + 0.4 * sin(u_rot * 5.0 + r1 * 800.0);
        bg += vec3(0.88, 0.92, 0.98) * d1 * tw * 0.95;
      }

      // 2. Mercury (left flank — real cratered texture with dramatic solar crescent)
      float rMerc = min(u_res.x * 0.054, u_res.y * 0.078);
      vec2 cMerc = vec2(u_res.x * 0.145, u_res.y * 0.58 + sin(u_rot) * 7.0);
      vec2 pm = (px - cMerc) / rMerc;
      float rm2 = dot(pm, pm);
      if (rm2 <= 1.0) {
        float zm = sqrt(max(0.0, 1.0 - rm2));
        vec3 nm = vec3(pm.x, pm.y, zm);
        float lonM = atan(nm.x, nm.z) + u_rot * 0.35;
        float latM = asin(clamp(nm.y, -1.0, 1.0));
        vec2 uvM = vec2(fract(lonM / (2.0 * PI) + 0.5), 0.5 - latM / PI);
        vec3 rock = texture2D(u_mercury, uvM).rgb;
        float diffM = max(dot(nm, lightDir), 0.0);
        float shadeM = 0.05 + 1.02 * pow(diffM, 0.92);
        vec3 colM = rock * shadeM + vec3(0.55, 0.58, 0.62) * pow(1.0 - zm, 3.5) * diffM * 0.14;
        bg = mix(bg, colM, smoothstep(1.0, 0.94, sqrt(rm2)));
      }

      // 3. Jupiter (right flank — real NASA Juno/Cassini texture with dramatic 3D terminator)
      float rJup = min(u_res.x * 0.112, u_res.y * 0.16);
      vec2 cJup = vec2(u_res.x * 0.86, u_res.y * 0.35 - sin(u_rot) * 9.0);
      vec2 pj = (px - cJup) / rJup;
      float rj2 = dot(pj, pj);
      if (rj2 <= 1.0) {
        float zj = sqrt(max(0.0, 1.0 - rj2));
        vec3 nj = vec3(pj.x, pj.y, zj);
        float tiltJ = 0.12;
        vec3 njt = vec3(nj.x, nj.y * cos(tiltJ) - nj.z * sin(tiltJ), nj.y * sin(tiltJ) + nj.z * cos(tiltJ));
        float lonJ = atan(njt.x, njt.z) + u_rot * 0.65;
        float latJ = asin(clamp(njt.y, -1.0, 1.0));
        vec2 uvJ = vec2(fract(lonJ / (2.0 * PI) + 0.5), 0.5 - latJ / PI);
        vec3 jCol = texture2D(u_jupiter, uvJ).rgb;
        float diffJ = max(dot(nj, lightDir), 0.0);
        float shadeJ = 0.05 + 1.04 * pow(diffJ, 0.88);
        vec3 colJ = jCol * shadeJ + vec3(0.86, 0.72, 0.56) * pow(1.0 - zj, 3.0) * diffJ * 0.22;
        bg = mix(bg, colJ, smoothstep(1.0, 0.96, sqrt(rj2)));
      } else {
        float dJ = sqrt(rj2) - 1.0;
        bg += vec3(0.76, 0.58, 0.42) * exp(-dJ * 10.0) * 0.12;
      }

      // 4. Centerpiece: Real 3D Photorealistic Revolving Earth (1926 -> 2026)
      float R = min(u_res.x * 0.295, u_res.y * 0.425);
      vec2 center = vec2(u_res.x * 0.5, u_res.y * 0.49);
      vec2 p = (px - center) / R;
      float r2 = dot(p, p);

      if (r2 > 1.0) {
        float dist = sqrt(r2) - 1.0;
        // Sunlit-side atmospheric scatter glow
        float sunSide = clamp(dot(normalize(vec3(p, 0.2)), lightDir) * 0.65 + 0.55, 0.15, 1.0);
        float glow = exp(-dist * 7.8) * 0.46 * sunSide;
        vec3 atmo = mix(vec3(0.22, 0.66, 0.88), vec3(0.88, 0.48, 0.24), u_evo * 0.75);
        bg += atmo * glow;
        gl_FragColor = vec4(bg, 1.0);
        return;
      }

      float z = sqrt(max(0.0, 1.0 - r2));
      vec3 n = vec3(p.x, p.y, z);
      float tilt = 0.26;
      float ct = cos(tilt), stT = sin(tilt);
      vec3 nt = vec3(n.x, n.y * ct - n.z * stT, n.y * stT + n.z * ct);

      float lon = atan(nt.x, nt.z) + u_rot;
      float lat = asin(clamp(nt.y, -1.0, 1.0));
      vec2 texUV = vec2(fract(lon / (2.0 * PI) + 0.5), 0.5 - lat / PI);

      vec3 colGreen = texture2D(u_green, texUV).rgb;
      vec3 colModern = texture2D(u_modern, texUV).rgb;

      // Boost lush green forests on 1926 map
      float isGreenLand = clamp((colGreen.g - colGreen.b) * 3.2, 0.0, 1.0);
      colGreen = mix(colGreen, colGreen * vec3(0.76, 1.24, 0.70), isGreenLand * 0.52);

      // Extract urban city lights from modern map & intensify ochre deforestation
      float cityLight = clamp((colModern.r + colModern.g - colModern.b * 1.95 - 0.32) * 2.5, 0.0, 1.0);
      vec3 deforested = colModern * vec3(1.14, 0.92, 0.74);

      vec3 surf = mix(colGreen, deforested, u_evo);

      // Ocean mask for realistic sunlight specular glint
      float isOcean = clamp((surf.b - max(surf.r, surf.g) * 0.92) * 4.5, 0.0, 1.0);
      vec3 halfVec = normalize(lightDir + viewDir);
      float spec = pow(max(dot(n, halfVec), 0.0), 42.0) * isOcean * 0.55;

      // True day/night terminator lighting
      float ndl = dot(n, lightDir);
      float dayFactor = smoothstep(-0.14, 0.28, ndl);
      float nightFactor = 1.0 - smoothstep(-0.18, 0.16, ndl);
      float diffuse = max(ndl, 0.0);

      // Independent drifting translucent cloud layer (seamless 3D sphere coords, zero seam or snap)
      float cAngle = u_rot * 0.24;
      float cc = cos(cAngle), cs = sin(cAngle);
      vec3 nc = vec3(nt.x * cc + nt.z * cs, nt.y, -nt.x * cs + nt.z * cc);
      float clouds = fbm(vec2(nc.x * 2.6 + nc.z * 1.4, nc.y * 3.1 - nc.z * 1.2) + vec2(3.7, 1.9));
      clouds = smoothstep(0.48, 0.78, clouds) * (0.48 - u_evo * 0.12);

      vec3 dayCol = mix(surf, vec3(0.95, 0.97, 0.99), clouds * 0.72) * (0.10 + 0.96 * diffuse) + vec3(0.95, 0.97, 1.0) * spec;

      // Night-side city lights glowing in warm amber ONLY on the dark terminator side
      vec3 nightCol = surf * 0.06 + vec3(1.0, 0.64, 0.22) * cityLight * u_evo * 1.65;
      vec3 col = mix(nightCol, dayCol, dayFactor) + vec3(1.0, 0.62, 0.20) * cityLight * u_evo * nightFactor * 0.95;

      // Rayleigh atmospheric Fresnel rim (blue-cyan on sunlit limb, warming with 2026 haze)
      float fresnel = pow(1.0 - z, 2.8);
      vec3 rimCol = mix(vec3(0.32, 0.76, 0.96), vec3(0.94, 0.50, 0.24), u_evo * 0.78);
      col += rimCol * fresnel * (0.18 + 0.72 * max(ndl + 0.25, 0.0));

      float edge = smoothstep(1.0, 0.985, sqrt(r2));
      gl_FragColor = vec4(mix(bg, col, edge), 1.0);
    }
  `;

  function compile(type, src) {
    const sh = gl.createShader(type);
    gl.shaderSource(sh, src);
    gl.compileShader(sh);
    return sh;
  }

  const prog = gl.createProgram();
  gl.attachShader(prog, compile(gl.VERTEX_SHADER, VS));
  gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, FS));
  gl.linkProgram(prog);
  gl.useProgram(prog);

  const buf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const locPos = gl.getAttribLocation(prog, "a_pos");
  gl.enableVertexAttribArray(locPos);
  gl.vertexAttribPointer(locPos, 2, gl.FLOAT, false, 0, 0);

  const uRes = gl.getUniformLocation(prog, "u_res");
  const uRot = gl.getUniformLocation(prog, "u_rot");
  const uEvo = gl.getUniformLocation(prog, "u_evo");
  gl.uniform1i(gl.getUniformLocation(prog, "u_green"), 0);
  gl.uniform1i(gl.getUniformLocation(prog, "u_modern"), 1);
  gl.uniform1i(gl.getUniformLocation(prog, "u_jupiter"), 2);
  gl.uniform1i(gl.getUniformLocation(prog, "u_mercury"), 3);

  let loaded = 0;
  function loadTex(unit, url) {
    const tex = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([42, 110, 92, 255]));
    const img = new Image();
    img.onload = () => {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      loaded += 1;
      if (loaded === 4 && reducedMotion) render(0, 0);
    };
    img.src = url;
  }

  loadTex(0, "/static/earth-green.jpg");
  loadTex(1, "/static/earth-modern.jpg");
  loadTex(2, "/static/jupiter.jpg");
  loadTex(3, "/static/mercury.jpg");

  let w = 0;
  let h = 0;
  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = Math.round((canvas.clientWidth || window.innerWidth) * dpr);
    h = Math.round((canvas.clientHeight || window.innerHeight) * dpr);
    canvas.width = w;
    canvas.height = h;
    gl.viewport(0, 0, w, h);
  }
  resize();
  window.addEventListener("resize", resize);

  function render(rot, evo) {
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.uniform2f(uRes, w, h);
    gl.uniform1f(uRot, rot);
    gl.uniform1f(uEvo, evo);
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  }

  // Continuous, never-resetting orbital rotation + smooth 24s breathing evolution cycle
  const TURN_S = 22;   // 1 full Earth revolution = 22s (unbounded, never wraps/snaps!)
  const CYCLE_S = 24;  // Full 1926 -> 2026 -> restored breathing cycle
  let elapsed = 0;
  let lastTs = performance.now();
  let lastPillText = "";

  function smootherstep(x) {
    const t = Math.max(0, Math.min(1, x));
    return t * t * t * (t * (t * 6 - 15) + 10);
  }

  function loop(now) {
    requestAnimationFrame(loop);
    if (document.body.classList.contains("in-workspace") || document.hidden) {
      lastTs = now;
      return;
    }
    const dt = Math.min(0.05, (now - lastTs) / 1000);
    lastTs = now;
    elapsed += dt;

    // Continuous unbounded rotation so Earth, Mercury, Jupiter, clouds & nebula NEVER snap
    const rot = (elapsed / TURN_S) * Math.PI * 2;

    // Smooth 4-phase cycle with zero sudden jump:
    // 0.00..0.12: hold pristine 1926 green
    // 0.12..0.58: smooth quintic rise 1926 -> 2026
    // 0.58..0.72: hold peak 2026 compute load
    // 0.72..1.00: gentle quintic restoration back to green
    const p = (elapsed % CYCLE_S) / CYCLE_S;
    let evo = 0;
    let restoring = false;
    if (p < 0.12) {
      evo = 0;
    } else if (p < 0.58) {
      evo = smootherstep((p - 0.12) / 0.46);
    } else if (p < 0.72) {
      evo = 1;
    } else {
      restoring = true;
      evo = 1 - smootherstep((p - 0.72) / 0.28);
    }

    if (eraPill) {
      let nextText;
      if (restoring && evo > 0.06) {
        nextText = "Sifting Waste · Restoring Balance";
      } else {
        const year = Math.round(1926 + evo * 100);
        const label = evo < 0.22
          ? "Pristine Green Earth"
          : evo < 0.65
            ? "Deforestation & Urban Growth"
            : "Megacities & AI Compute Load";
        nextText = `${year} · ${label}`;
      }
      if (nextText !== lastPillText) {
        eraPill.textContent = nextText;
        lastPillText = nextText;
      }
      eraPill.classList.toggle("is-restoring", restoring && evo > 0.06);
    }

    render(rot, evo);
  }

  if (!reducedMotion) requestAnimationFrame(loop);
})();


let activeSnippet = "cli";

function buildCiYaml(maxTokens) {
  return [
    "name: Sift Prompt Token Budget",
    "on: [pull_request]",
    "jobs:",
    "  sift-budget:",
    "    runs-on: ubuntu-latest",
    "    env:",
    `      MAX_TOKENS: "${maxTokens}"`,
    "      SIFT_URL: ${{ secrets.SIFT_URL }}",
    "    steps:",
    "      - uses: actions/checkout@v4",
    "      - name: Enforce prompt token budget",
    "        run: |",
    '          report=$(curl -fsSL -X POST "$SIFT_URL/api/scan-repo" \\',
    '            -H "Content-Type: application/json" \\',
    '            -d "{\\"repo_url\\":\\"https://github.com/$GITHUB_REPOSITORY\\"}")',
    '          over=$(echo "$report" | jq --argjson max "$MAX_TOKENS" \'[.findings[] | select(.original_tokens > $max)] | length\')',
    '          echo "Prompts exceeding $MAX_TOKENS tokens: $over"',
    '          test "$over" -eq 0',
  ].join("\n");
}

function getSnippetData(kind) {
  const tool = toolSelect.value || "direct-api";
  const model = modelSelect.value || "gpt-4o";
  const calls = Number(callsSlider.value || 50000);
  const maxTokens = lastResult ? lastResult.optimized_tokens : 120;

  if (kind === "sdk") {
    return {
      file: "audit.py",
      hint: "Import sift directly inside your Python app or evaluation script.",
      code: [
        "from sift import optimize, scan",
        "",
        `res = optimize(system_prompt, tool="${tool}", model_preset="${model}", monthly_calls=${calls})`,
        'print(res["tokens_saved"], res["recommended_model"])',
        'assert res["constraints"]["score_pct"] == 100.0',
        "",
        'report = scan("./src")',
        'print(report["totals"]["monthly_usd_saved"])',
      ].join("\n"),
    };
  }
  if (kind === "skill") {
    return {
      file: "skills/sift/SKILL.md",
      hint: "Drop this skill file into Antigravity, Claude Code, or Cursor so your agent runs Sift before shipping prompts.",
      code: [
        "# Clone Sift and copy the skill into your agent's skills folder",
        "git clone https://github.com/YashJha22/sift.git",
        "cp -r sift/skills/sift ~/.gemini/antigravity/skills/",
        "",
        "# Or ask your agent directly:",
        '# "Run python -m sift scan ./src --max-tokens ' + maxTokens + ' and fix any bloated prompts."',
      ].join("\n"),
    };
  }
  if (kind === "ci") {
    return {
      file: ".github/workflows/sift-budget.yml",
      hint: `Fails any pull request that introduces a hardcoded prompt above ${maxTokens} tokens.`,
      code: buildCiYaml(maxTokens),
    };
  }
  return {
    file: "terminal",
    hint: "Runs locally with zero browser needed. Add --max-tokens to fail CI if a prompt exceeds your budget.",
    code: [
      "# Audit a single prompt from stdin",
      `python -m sift audit --stdin \\`,
      `  --tool ${tool} --model ${model} \\`,
      `  --calls ${calls} < prompt.txt`,
      "",
      "# Scan a local folder or public GitHub repo",
      `python -m sift scan ./src --max-tokens ${maxTokens}`,
      "python -m sift scan https://github.com/langchain-ai/open-canvas --json",
    ].join("\n"),
  };
}

function renderSnippet() {
  if (!snippetCodeEl || !snippetFileEl || !snippetHintEl) return;
  const info = getSnippetData(activeSnippet);
  snippetFileEl.textContent = info.file;
  snippetCodeEl.textContent = info.code;
  snippetHintEl.textContent = info.hint;
}

document.querySelectorAll(".snippet-tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    activeSnippet = btn.dataset.snippet;
    document.querySelectorAll(".snippet-tab").forEach((b) => {
      const active = b.dataset.snippet === activeSnippet;
      b.classList.toggle("active", active);
      b.setAttribute("aria-selected", active ? "true" : "false");
    });
    renderSnippet();
  });
});

if (snippetCopyBtn) {
  snippetCopyBtn.addEventListener("click", async () => {
    const text = snippetCodeEl ? snippetCodeEl.textContent : "";
    try {
      await navigator.clipboard.writeText(text);
      snippetCopyBtn.textContent = "Copied";
      snippetCopyBtn.classList.add("is-copied");
    } catch {
      snippetCopyBtn.textContent = "Copy blocked";
    }
    setTimeout(() => {
      snippetCopyBtn.textContent = "Copy";
      snippetCopyBtn.classList.remove("is-copied");
    }, 1400);
  });
}

[toolSelect, modelSelect, callsSlider].forEach((el) => {
  if (el) el.addEventListener("input", renderSnippet);
  if (el) el.addEventListener("change", renderSnippet);
});
renderSnippet();
