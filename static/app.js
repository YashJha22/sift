const promptInput = document.getElementById("prompt-input");
const liveChars = document.getElementById("live-chars");
const modelSelect = document.getElementById("model-select");
const costInput = document.getElementById("cost-input");
const callsInput = document.getElementById("calls-input");
const optimizeBtn = document.getElementById("optimize-btn");
const errorMsg = document.getElementById("error-msg");
const emptyState = document.getElementById("empty-state");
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

document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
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

function updateLiveCount() {
  const val = promptInput.value.trim();
  const words = val ? val.split(/\s+/).length : 0;
  liveChars.textContent = `${words} words`;
}

promptInput.addEventListener("input", updateLiveCount);
promptInput.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
    e.preventDefault();
    optimizeBtn.click();
  }
});

document.getElementById("sample-btn").addEventListener("click", () => {
  promptInput.value = SAMPLE_PROMPT;
  updateLiveCount();
});

document.getElementById("sample-repo-btn").addEventListener("click", () => {
  repoInput.value = "https://github.com/YashJha22/sift";
});

modelSelect.addEventListener("change", () => {
  costInput.hidden = modelSelect.value !== "custom";
});

copyBtn.addEventListener("click", async () => {
  const text = document.getElementById("out-prompt").textContent || "";
  await navigator.clipboard.writeText(text);
  copyBtn.textContent = "Copied";
  setTimeout(() => {
    copyBtn.textContent = "Copy";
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

  document.getElementById("stat-runs").textContent = `${data.totals.runs} runs`;
  document.getElementById("tab-count").textContent = data.totals.runs;
  document.getElementById("stat-usd").textContent = `$${data.totals.monthly_usd_saved.toFixed(2)}/mo`;
  document.getElementById("stat-wh").textContent = `${data.totals.monthly_wh_saved} Wh`;
  document.getElementById("stat-co2").textContent = `${data.totals.monthly_co2_saved_g} g CO₂`;

  const list = document.getElementById("history-list");
  list.innerHTML = "";
  if (!data.runs.length) {
    const empty = document.createElement("p");
    empty.className = "mono-dim";
    empty.textContent = "No runs yet.";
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
    delBtn.className = "del-btn";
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
    showError("Enter at least 10 characters.");
    return;
  }

  optimizeBtn.disabled = true;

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

    emptyState.hidden = true;
    resultPanel.hidden = false;
    document.getElementById("out-tokens").textContent = `${data.original_tokens} → ${data.optimized_tokens} tok`;
    document.getElementById("out-reduction").textContent = `-${data.reduction_pct}%`;
    document.getElementById("out-preservation").textContent = `${data.constraints.score_pct}% constraints`;
    document.getElementById("out-prompt").textContent = data.optimized_prompt;
    document.getElementById("out-tokenizer").textContent = data.tokenizer;

    const ratio = data.original_tokens
      ? Math.max(6, Math.round((data.optimized_tokens / data.original_tokens) * 100))
      : 100;
    document.getElementById("bar-fill").style.width = `${ratio}%`;

    document.getElementById("out-model").textContent = data.recommended_model;
    document.getElementById("out-caps").textContent = data.model_advice.capabilities.map((c) => `[${c}]`).join(" ");
    document.getElementById("out-rationale").textContent = data.model_advice.rationale;
    document.getElementById("out-impact").textContent =
      `-$${data.monthly_usd_saved}/mo · -${data.monthly_wh_saved} Wh · -${data.monthly_co2_saved_g} g CO₂`;
    document.getElementById("out-notes").textContent = data.notes;
    renderDiff(data.diff);

    await loadHistory();
  } catch (err) {
    showError(`Network error: ${err.message}`);
  } finally {
    optimizeBtn.disabled = false;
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
    monthly_calls: Number(callsInput.value || 50000),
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
      repoError.textContent = data.detail || "Scan failed.";
      repoError.hidden = false;
      return;
    }

    repoResults.innerHTML = "";
    const summary = document.createElement("div");
    summary.className = "repo-summary";
    summary.textContent =
      `${data.repo} · ${data.files_scanned} files · ${data.prompts_found} prompts · ` +
      `-${data.totals.tokens_saved} tok (-${data.totals.reduction_pct}%) · ` +
      `$${data.totals.monthly_usd_saved}/mo · ${data.totals.monthly_co2_saved_g} g CO₂`;
    repoResults.appendChild(summary);

    data.findings.forEach((f) => {
      const card = document.createElement("div");
      card.className = "repo-finding";

      const head = document.createElement("div");
      head.className = "repo-finding-head";

      const title = document.createElement("span");
      title.textContent = `${f.file} :: ${f.symbol}`;

      const badge = document.createElement("span");
      badge.className = "delta-green";
      badge.textContent = `-${f.reduction_pct}% → ${f.recommended_model}`;

      head.appendChild(title);
      head.appendChild(badge);

      const meta = document.createElement("p");
      meta.className = "route-note";
      meta.textContent = `${f.capabilities.map((c) => `[${c}]`).join(" ")} — ${f.rationale}`;

      card.appendChild(head);
      card.appendChild(meta);
      repoResults.appendChild(card);
    });

    repoResults.hidden = false;
  } catch (err) {
    repoError.textContent = `Network error: ${err.message}`;
    repoError.hidden = false;
  } finally {
    scanRepoBtn.disabled = false;
    scanRepoBtn.textContent = "Scan";
  }
});

loadHistory();
