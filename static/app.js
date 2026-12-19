const promptInput = document.getElementById("prompt-input");
const modelSelect = document.getElementById("model-select");
const customPriceWrap = document.getElementById("custom-price-wrap");
const costInput = document.getElementById("cost-input");
const callsInput = document.getElementById("calls-input");
const optimizeBtn = document.getElementById("optimize-btn");
const errorMsg = document.getElementById("error-msg");
const resultPanel = document.getElementById("result-panel");
const copyBtn = document.getElementById("copy-btn");

const repoInput = document.getElementById("repo-input");
const scanRepoBtn = document.getElementById("scan-repo-btn");
const repoError = document.getElementById("repo-error");
const repoResults = document.getElementById("repo-results");

const SAMPLE_PROMPT = [
  "You are a helpful and knowledgeable AI assistant. Please kindly read the customer support message below in order to classify it.",
  'I would like you to make sure that you return ONLY valid JSON with the keys "category", "urgency", and "summary".',
  'The "category" field must be one of: "billing", "bug", or "account".',
  'Do not forget to keep "summary" under 25 words and never include markdown code fences.',
].join("\n");

document.getElementById("sample-btn").addEventListener("click", () => {
  promptInput.value = SAMPLE_PROMPT;
});

document.getElementById("sample-repo-btn").addEventListener("click", () => {
  repoInput.value = "https://github.com/YashJha22/sift";
});

modelSelect.addEventListener("change", () => {
  customPriceWrap.hidden = modelSelect.value !== "custom";
});

copyBtn.addEventListener("click", async () => {
  const text = document.getElementById("out-prompt").textContent || "";
  await navigator.clipboard.writeText(text);
  copyBtn.textContent = "Copied";
  setTimeout(() => {
    copyBtn.textContent = "Copy";
  }, 1400);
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

  document.getElementById("stat-runs").textContent = data.totals.runs;
  document.getElementById("stat-usd").textContent = `$${data.totals.monthly_usd_saved.toFixed(2)}`;
  document.getElementById("stat-wh").textContent = `${data.totals.monthly_wh_saved} Wh`;
  document.getElementById("stat-co2").textContent = `${data.totals.monthly_co2_saved_g} g`;

  const list = document.getElementById("history-list");
  list.innerHTML = "";
  if (!data.runs.length) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No runs yet. Paste a prompt above to start tracking.";
    list.appendChild(empty);
    return;
  }

  data.runs.forEach((run) => {
    const row = document.createElement("div");
    row.className = "history-row";

    const text = document.createElement("div");
    text.className = "history-text";
    text.textContent = run.optimized_prompt;

    const stats = document.createElement("div");
    stats.className = "history-stats";
    stats.textContent = `-${run.tokens_saved} tok · $${run.monthly_usd_saved}/mo · ${run.preservation_pct}% kept`;

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "link-btn";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", async () => {
      await fetch(`/api/history/${run.id}`, { method: "DELETE" });
      await loadHistory();
    });

    stats.appendChild(delBtn);
    row.appendChild(text);
    row.appendChild(stats);
    list.appendChild(row);
  });
}

optimizeBtn.addEventListener("click", async () => {
  showError("");
  const prompt = promptInput.value.trim();
  if (prompt.length < 10) {
    showError("Enter a prompt with at least 10 characters.");
    return;
  }

  optimizeBtn.disabled = true;
  optimizeBtn.textContent = "Sifting...";

  const payload = {
    prompt,
    monthly_calls: Number(callsInput.value || 50000),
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
      showError(data.detail || "Optimization failed.");
      return;
    }

    resultPanel.hidden = false;
    document.getElementById("out-reduction").textContent = `-${data.reduction_pct}% tokens`;
    document.getElementById("out-preservation").textContent = `${data.constraints.score_pct}% constraints preserved`;
    document.getElementById("out-prompt").textContent = data.optimized_prompt;
    document.getElementById("out-tokenizer").textContent = data.tokenizer;
    document.getElementById("out-tokens").textContent = `${data.original_tokens} → ${data.optimized_tokens}`;
    document.getElementById("out-model").textContent = data.recommended_model;
    document.getElementById("out-impact").textContent =
      `$${data.monthly_usd_saved}/mo · ${data.monthly_wh_saved} Wh · ${data.monthly_co2_saved_g} g CO₂`;
    document.getElementById("out-task-type").textContent =
      `${data.model_advice.task_type} (${data.model_advice.capabilities.join(", ")})`;
    document.getElementById("out-rationale").textContent = data.model_advice.rationale;
    document.getElementById("out-notes").textContent = data.notes;
    renderDiff(data.diff);

    await loadHistory();
  } catch (err) {
    showError(`Network error: ${err.message}`);
  } finally {
    optimizeBtn.disabled = false;
    optimizeBtn.textContent = "Sift prompt";
