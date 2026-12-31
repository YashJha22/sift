# Sift

Most *Rethinking Waste* tools sort physical trash. Sift targets invisible **AI compute waste**: the redundant prompt tokens, unnecessary GPU watt-hours, and over-provisioned frontier model calls buried inside modern LLM apps.

## Judge Demo Flow (60 Seconds)

1. Click **retrieval with citations** (or paste a bloated prompt) to see animated red-pen cuts, yellow protected-rule highlights (`ONLY`, `[doc_id]`, `INSUFFICIENT_CONTEXT`), and live monthly/annual + model-routing savings.
2. Drag the **Calls per month** slider to watch spend, energy (`Wh`/`kWh`), CO2, and smartphone-charge equivalents recalculate live, then click **Test both prompts** to verify parity.
3. Open **Scan repo** to audit hardcoded prompts in any public GitHub repository, or click **Copy CI gate YAML** to enforce token budgets in GitHub Actions.

## Use as a CLI & Python SDK (No Web UI Needed)

```bash
# Audit a single prompt and fail CI if over budget or too wasteful
python -m sift audit "You are a helpful AI assistant. Please kindly return ONLY valid JSON." --max-tokens 120 --max-waste-pct 25

# Scan a local codebase (Python, JS/TS, YAML) or any public GitHub repo URL
python -m sift scan ./src --max-tokens 120 --markdown
python -m sift scan https://github.com/langchain-ai/open-canvas --json
```

```python
from sift import optimize

res = optimize(system_prompt, tool="claude-code", monthly_calls=100_000)
print(res["optimized_prompt"], res["tokens_saved"], res["recommended_model"])
```

Also ships as a ready-to-use agent skill at [`skills/sift/SKILL.md`](skills/sift/SKILL.md) so coding agents (Antigravity, Claude Code, Cursor, Codex) can audit prompts automatically before you ship.

## What It Does

- **Prompt audit & markup (`POST /api/optimize`):** Counts tokens with `tiktoken` (`cl100k_base`), strips filler and duplicate sentences via Gemini 2.5 Flash (or deterministic offline rules), renders a proofreader diff with protected-rule checks, and logs runs to SQLite. Also exposes `score_prompt_waste()` (A–D efficiency grading) and `compute_annual_impact()` helpers.
- **Tool-aware model routing:** Classifies prompt capabilities and quantifies combined compression + tier-downgrade savings across Antigravity, OpenAI, Codex, Claude Code, Cursor, Windsurf, Copilot, Gemini, and Direct API.
- **A/B output parity (`POST /api/verify`):** Runs a sample input through both prompts side by side (falls back honestly to constraint checking when offline or rate-limited).
- **GitHub repo scanner (`POST /api/scan-repo`):** Uses Python `ast`, comment-stripped JS/TS, and YAML extraction with per-file deduplication, largest-finding summary totals, strict `github.com` SSRF guard, bounded concurrency, and optional `GITHUB_TOKEN`.
- **History API (`GET /api/history`, `GET /api/history/{id}`):** Supports `limit`, `offset`, and `q` search filtering, single-run detail lookups, and deletion.
- **CI gate & audit export (`GET /api/export`):** Generates a real `jq`-enforced GitHub Actions token-budget workflow (plus `--max-waste-pct` and `--markdown` PR summary flags) and streams formula-safe CSV logs.

## Methodology & Security

- **Planning estimates:** `0.35 Wh` per `1,000` prompt tokens and `400 g CO2e / kWh` global average grid intensity (~`12 Wh` per smartphone charge).
- **Security (OWASP LLM 2025):** `GEMINI_API_KEY` sent via `x-goog-api-key` header only, `systemInstruction` role separation with delimiter sanitization, `maxOutputTokens` caps, proxy-aware rate limiting (20 req/min) with stale-bucket pruning, strict CSP (`default-src 'self'`), and CSV formula escaping.

## Env Vars

- `GEMINI_API_KEY` (optional): enables semantic compression and live parity checks via Gemini 2.5 Flash; falls back locally when unset or throttled.
- `GITHUB_TOKEN` (optional): raises the GitHub repo scanner limit from 60 to 5,000 req/hr.
- `SIFT_DATABASE_URL` (optional): SQLAlchemy DB URL (defaults to `./sift.db`).

## Run Locally & Test

`requirements.txt` is kept for Render builds (`render.yaml`); `pyproject.toml` holds `pytest` and `ruff` config.

```bash
pip install -r requirements.txt
uvicorn sift.app:app --reload --port 8000
pytest
```

```bash
# Quick API smoke check
curl -s http://localhost:8000/health
curl -s -X POST http://localhost:8000/api/optimize \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Please kindly return ONLY valid JSON.","monthly_calls":100000}'
```
