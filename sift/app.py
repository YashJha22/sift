import csv
import io
import time
from collections import defaultdict
from pathlib import Path
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from sift.db import OptimizationRun, SessionLocal, init_db
from sift.optimizer import (
    build_word_diff,
    classify_task_and_model,
    compress_prompt,
    compute_savings,
    count_tokens,
    resolve_price,
    verify_constraints,
)
from sift.scanner import scan_github_repo

app = FastAPI(title="Sift", version="0.1.0")
init_db()

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

RATE_LIMIT_MAX = 20
RATE_LIMIT_WINDOW_S = 60.0
_rate_buckets: dict[str, list[float]] = defaultdict(list)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'"
    )
    return resp


def enforce_rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    cutoff = now - RATE_LIMIT_WINDOW_S
    recent = [t for t in _rate_buckets[ip] if t > cutoff]
    if len(recent) >= RATE_LIMIT_MAX:
        _rate_buckets[ip] = recent
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Try again shortly.")
    recent.append(now)
    _rate_buckets[ip] = recent


def safe_csv_cell(value: object) -> object:
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


class OptimizeRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=25_000)
    monthly_calls: int = Field(default=50_000, ge=1, le=100_000_000)
    model_preset: str = Field(default="gpt-4o")
    cost_per_1m_tokens: float | None = Field(default=None, ge=0.05, le=100.0)


class DiffSegment(BaseModel):
    kind: Literal["equal", "delete", "insert"]
    text: str


class ConstraintCheck(BaseModel):
    score_pct: float
    preserved: list[str]
    missing: list[str]


class ModelAdviceOut(BaseModel):
    task_type: str
    capabilities: list[str]
    recommended_model: str
    rationale: str


class ScanRepoRequest(BaseModel):
    repo_url: str = Field(..., min_length=15, max_length=300)
    monthly_calls: int = Field(default=50_000, ge=1, le=100_000_000)
    model_preset: str = Field(default="gpt-4o")
    cost_per_1m_tokens: float | None = Field(default=None, ge=0.05, le=100.0)


class OptimizeResponse(BaseModel):
    id: int
    original_tokens: int
    optimized_tokens: int
    tokens_saved: int
    reduction_pct: float
    tokenizer: str
    optimized_prompt: str
    recommended_model: str
    model_advice: ModelAdviceOut
    monthly_usd_saved: float
    monthly_wh_saved: float
    monthly_co2_saved_g: float
    notes: str
    constraints: ConstraintCheck
    diff: list[DiffSegment]


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/optimize", response_model=OptimizeResponse)
async def optimize_endpoint(
    req: OptimizeRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> OptimizeResponse:
    enforce_rate_limit(request)
    orig_tok, tokenizer = count_tokens(req.prompt)
    try:
        opt_prompt, rec_model, notes = await compress_prompt(req.prompt)
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Upstream compression service failed.") from exc

    opt_tok, _ = count_tokens(opt_prompt)
    saved = max(0, orig_tok - opt_tok)
    price = resolve_price(req.model_preset, req.cost_per_1m_tokens)
    savings = compute_savings(saved, req.monthly_calls, price)
    advice = classify_task_and_model(req.prompt)
    constraints = verify_constraints(req.prompt, opt_prompt)
    diff = build_word_diff(req.prompt, opt_prompt)

    run = OptimizationRun(
        original_prompt=req.prompt,
        optimized_prompt=opt_prompt,
        original_tokens=orig_tok,
        optimized_tokens=opt_tok,
        tokens_saved=saved,
        monthly_calls=req.monthly_calls,
        monthly_usd_saved=savings.usd,
        monthly_wh_saved=savings.wh,
        monthly_co2_saved_g=savings.co2_g,
        preservation_pct=constraints["score_pct"],
        recommended_model=rec_model,
        notes=notes,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    return OptimizeResponse(
