# Sift

Compresses verbose LLM prompts, checks that schema/format constraints are preserved, and logs estimated monthly spend, energy (Wh), and CO2 savings to SQLite.

## Env Vars

- `GEMINI_API_KEY` (optional): enables semantic compression via Gemini 2.5 Flash; falls back to rule-based compression when unset.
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
