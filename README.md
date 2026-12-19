# Sift

Sift audits and compresses verbose LLM prompts, checks that schema and formatting rules survive, scans public GitHub repositories for hardcoded prompts, and estimates monthly API spend, GPU energy (Wh), and CO2 savings.

## What It Does

- **Prompt audit & markup (`POST /api/optimize`):** Counts tokens with `tiktoken` (`cl100k_base`), strips filler via Gemini 2.5 Flash (or deterministic offline compression), renders a red-pen diff with highlighted protected rules (JSON keys, numbers, `[doc_id]` citations), and logs runs to SQLite.
- **Tool-aware model routing:** Classifies prompt capabilities and recommends the right-sized model inside Antigravity, OpenAI, Codex, Claude Code, Cursor, Windsurf, Copilot, Gemini, or Direct API.
- **A/B output parity (`POST /api/verify`):** Runs a sample input through both the original and compressed prompts side by side (falls back to structural constraint parity when offline or rate-limited).
- **GitHub repo scanner (`POST /api/scan-repo`):** Extracts hardcoded prompts from public `.py`, `.ts`, and `.js` files (strict `github.com` SSRF guard) and aggregates repo-wide token and energy waste.
- **CI gate & audit export (`GET /api/export`):** Copies a drop-in GitHub Actions token-budget workflow and exports formula-safe CSV logs.

## Security

- `GEMINI_API_KEY` sent via `x-goog-api-key` header, never in URLs or client code.
- Top-level `systemInstruction` role separation and `maxOutputTokens` caps (OWASP LLM 2025).
- Proxy-aware per-IP rate limiting (20 req/min) with stale-bucket pruning.
- Strict CSP (`default-src 'self'`), `nosniff`, `DENY` framing, and CSV formula escaping.

## Env Vars

- `GEMINI_API_KEY` (optional): enables semantic compression and live parity checks via Gemini 2.5 Flash; falls back locally when unset or throttled.
- `GITHUB_TOKEN` (optional): raises the GitHub repo scanner limit from 60 to 5,000 req/hr.
- `SIFT_DATABASE_URL` (optional): SQLAlchemy DB URL (defaults to `./sift.db`).

## Run Locally

`requirements.txt` is kept for Render builds (`render.yaml`); `pyproject.toml` holds `pytest` and `ruff` config.

```bash
pip install -r requirements.txt
uvicorn sift.app:app --reload --port 8000
```

## Tests

```bash
pytest
```
